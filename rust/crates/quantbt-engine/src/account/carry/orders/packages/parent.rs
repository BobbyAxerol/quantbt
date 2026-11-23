//! Parent controls schedule existing-session actions; fills are never reversed.
use super::*;

impl CarrySessionV1 {
    pub(in crate::account::carry::orders) fn configure_package_parent_controls(
        &mut self,
        commands: &[PackageParentCommandV1],
    ) -> FinancialResult<()> {
        if commands.is_empty() || commands.len() > MAX_PARENT_COMMANDS_V1 {
            return invalid("parent command capacity");
        }
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        if order.packages.values().any(|s| s.parent_control.is_some()) {
            return invalid("parent configuration lifetime");
        }
        let mut states = order.packages.clone();
        let mut ids = BTreeMap::new();
        for command in commands {
            command.validate()?;
            if let Some(old) = ids.insert(command.command_id, command) {
                if old != command {
                    return Err(FinancialErrorV1::DuplicateConflict);
                }
            }
            let state = states
                .get_mut(&command.package_id)
                .ok_or(FinancialErrorV1::InvalidInput("unknown parent package"))?;
            if state.spec.account != command.account {
                return invalid("parent account binding");
            }
            if state.parent_control.is_none() {
                state.parent_control = Some(PackageParentStateV1::new(
                    state.spec.target_units,
                    state.spec.policy,
                )?);
            }
            state
                .parent_control
                .as_mut()
                .expect("parent")
                .register(command)?;
        }
        self.order_execution.as_mut().expect("orders").packages = states;
        Ok(())
    }

    pub(in crate::account::carry::orders) fn package_parent_request(
        &mut self,
        event: &CarryEventV1,
        command: &PackageParentCommandV1,
    ) -> FinancialResult<()> {
        let at = event.available_at.max(event.received_at);
        let order = self.atomic_orders()?;
        let state = order
            .packages
            .get(&command.package_id)
            .ok_or(FinancialErrorV1::InvalidInput("unknown parent package"))?;
        let parent = state
            .parent_control
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput(
                "parent controls not configured",
            ))?;
        let receipt =
            parent
                .commands
                .get(&command.command_id)
                .ok_or(FinancialErrorV1::InvalidInput(
                    "unregistered parent command",
                ))?;
        if receipt.command != *command {
            return Err(FinancialErrorV1::DuplicateConflict);
        }
        if receipt.requested_at.is_some() {
            return Ok(());
        }
        if at < state.spec.starts_at || at >= state.spec.deadline_at {
            return invalid("parent request outside horizon");
        }
        let cancel = command.action == PackageParentActionV1::Cancel;
        let latency = if cancel {
            order.profile.cancel_latency_ns
        } else {
            order.profile.amend_latency_ns
        };
        let effective = at.checked_add(latency).ok_or(FinancialErrorV1::Overflow)?;
        let received = effective
            .checked_add(order.profile.feedback_latency_ns)
            .ok_or(FinancialErrorV1::Overflow)?;
        self.schedule_order_actions(
            ActorV1::Client,
            event.event_id,
            vec![(
                OrderActionV1::PackageParentEffective {
                    package_id: command.package_id,
                    command_id: command.command_id,
                    cancel,
                },
                times(effective),
            )],
        )?;
        let state = self
            .order_execution
            .as_mut()
            .expect("orders")
            .packages
            .get_mut(&command.package_id)
            .expect("package");
        let receipt = state
            .parent_control
            .as_mut()
            .expect("parent")
            .commands
            .get_mut(&command.command_id)
            .expect("command");
        receipt.request_event_id = Some(event.event_id);
        receipt.requested_at = Some(at);
        receipt.effective_at = Some(effective);
        receipt.received_at = Some(received);
        state.trace(
            at,
            None,
            None,
            "PARENT_REQUEST",
            0,
            None,
            self.retention == FinancialRetentionV1::Audit,
        );
        Ok(())
    }

    pub(in crate::account::carry::orders) fn package_parent_effective(
        &mut self,
        event: &CarryEventV1,
        id: u64,
        command_id: u64,
        cancel: bool,
    ) -> FinancialResult<()> {
        let mut workspace = self.checkpoint()?;
        workspace.stage_package_parent_effective(event, id, command_id, cancel)?;
        *self = workspace;
        Ok(())
    }

    fn stage_package_parent_effective(
        &mut self,
        event: &CarryEventV1,
        id: u64,
        command_id: u64,
        cancel: bool,
    ) -> FinancialResult<()> {
        let state = self
            .atomic_orders()?
            .packages
            .get(&id)
            .ok_or(FinancialErrorV1::InvalidInput("unknown parent package"))?;
        let parent = state
            .parent_control
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput(
                "parent controls not configured",
            ))?;
        let receipt = parent
            .commands
            .get(&command_id)
            .ok_or(FinancialErrorV1::InvalidInput("unknown parent command"))?;
        if receipt.effective_at != Some(event.available_at)
            || receipt.request_event_id != event.causes.first().copied()
            || (receipt.command.action == PackageParentActionV1::Cancel) != cancel
            || receipt.accepted.is_some()
        {
            return invalid("parent effective cause/clock/state");
        }
        let received = receipt.received_at.ok_or(FinancialErrorV1::InvalidInput(
            "parent receipt clock missing",
        ))?;
        self.schedule_order_actions(
            ActorV1::Exchange,
            event.event_id,
            vec![(
                OrderActionV1::PackageParentFeedback {
                    package_id: id,
                    command_id,
                },
                EventTimesV1 {
                    economic: TimestampNs(event.available_at),
                    available: TimestampNs(event.available_at),
                    received: TimestampNs(received),
                },
            )],
        )?;
        let state = self
            .order_execution
            .as_mut()
            .expect("orders")
            .packages
            .get_mut(&id)
            .expect("package");
        let terminal = state.stopped
            || event.available_at >= state.spec.deadline_at
            || state.matched_units
                == state
                    .parent_control
                    .as_ref()
                    .expect("parent")
                    .accepted_target_units;
        let parent = state.parent_control.as_mut().expect("parent");
        let accepted = parent.apply(command_id, state.matched_units, terminal)?;
        let reason = parent.commands[&command_id].reason;
        if accepted {
            state.pending_atomic = false;
            state.stopped = parent.canceled || state.matched_units == parent.accepted_target_units;
            state.reason = if parent.canceled {
                Some("PARENT_CANCELED")
            } else if state.stopped {
                Some("PARENT_TARGET_MATCHED")
            } else {
                None
            };
            if state.spec.locus == AlgorithmLocusV1::Native {
                parent.known_revision = parent.revision;
                parent.known_target_units = parent.accepted_target_units;
                parent.known_canceled = parent.canceled;
            }
        }
        state.trace(
            event.available_at,
            None,
            None,
            if accepted {
                "PARENT_ACCEPTED"
            } else {
                "PARENT_REJECTED"
            },
            0,
            reason,
            self.retention == FinancialRetentionV1::Audit,
        );
        if accepted {
            self.atomic_schedule_review(event, id, event.available_at)?;
        }
        Ok(())
    }

    pub(in crate::account::carry::orders) fn package_parent_feedback(
        &mut self,
        event: &CarryEventV1,
        id: u64,
        command_id: u64,
    ) -> FinancialResult<()> {
        let cause = event
            .causes
            .first()
            .and_then(|id| self.economic.get(id))
            .ok_or(FinancialErrorV1::InvalidInput("parent feedback cause"))?;
        if !matches!(cause.action,CarryActionV1::Order(OrderActionV1::PackageParentEffective {package_id,command_id:original,..}) if package_id==id && original==command_id)
        {
            return invalid("parent feedback identity");
        }
        let state = self
            .order_execution
            .as_mut()
            .expect("orders")
            .packages
            .get_mut(&id)
            .ok_or(FinancialErrorV1::InvalidInput("unknown parent package"))?;
        let parent = state
            .parent_control
            .as_mut()
            .ok_or(FinancialErrorV1::InvalidInput(
                "parent controls not configured",
            ))?;
        let receipt = parent
            .commands
            .get_mut(&command_id)
            .ok_or(FinancialErrorV1::InvalidInput("unknown parent command"))?;
        if receipt.effective_at != Some(event.available_at)
            || receipt.received_at != Some(event.received_at)
            || receipt.accepted.is_none()
        {
            return invalid("parent feedback clock/state");
        }
        if receipt.delivered {
            return Ok(());
        }
        receipt.delivered = true;
        if state.spec.locus == AlgorithmLocusV1::Client {
            state.actor_at = Some(event.received_at);
            if receipt.accepted == Some(true)
                && receipt.command.new_revision > parent.known_revision
            {
                parent.known_revision = receipt.command.new_revision;
                parent.known_target_units = receipt.accepted_target_units.expect("applied target");
                parent.known_canceled = receipt.command.action == PackageParentActionV1::Cancel;
            }
        }
        state.trace(
            event.received_at,
            None,
            None,
            "PARENT_RECEIVED",
            0,
            None,
            self.retention == FinancialRetentionV1::Audit,
        );
        if state.spec.locus == AlgorithmLocusV1::Client {
            self.atomic_schedule_review(event, id, event.received_at)?;
        }
        Ok(())
    }
}
