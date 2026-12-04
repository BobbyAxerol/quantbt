//! Token-aware feedback retains committed facts even after parent supersession.
use super::*;

impl CarrySessionV1 {
    pub(super) fn finish_controlled_atomic(
        &mut self,
        event: &CarryEventV1,
        id: u64,
        units: i64,
        token: u64,
        success: bool,
        reason: Option<&'static str>,
    ) -> FinancialResult<()> {
        let received = event
            .available_at
            .checked_add(self.atomic_orders()?.profile.feedback_latency_ns)
            .ok_or(FinancialErrorV1::Overflow)?;
        let state =
            self.atomic_orders()?
                .packages
                .get(&id)
                .ok_or(FinancialErrorV1::InvalidInput(
                    "unknown controlled atomic package",
                ))?;
        let parent = state
            .parent_control
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput(
                "parent controls not configured",
            ))?;
        let attempt = parent
            .attempts
            .get(&token)
            .ok_or(FinancialErrorV1::InvalidInput("unknown atomic token"))?;
        if attempt.units != units || attempt.committed.is_some() {
            return invalid("atomic token units/already finished");
        }
        let current = parent.active_attempt == Some(token) && attempt.revision == parent.revision;
        self.schedule_order_actions(
            ActorV1::Exchange,
            event.event_id,
            vec![(
                OrderActionV1::PackageAtomicControlledFeedback {
                    package_id: id,
                    units,
                    success,
                    token,
                },
                EventTimesV1 {
                    economic: TimestampNs(event.economic_at),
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
        let parent = state.parent_control.as_mut().expect("parent");
        let attempt = parent.attempts.get_mut(&token).expect("attempt");
        attempt.committed = Some(success);
        attempt.cause_event_id = Some(event.event_id);
        let native = state.spec.locus == AlgorithmLocusV1::Native;
        if current {
            for node in state.nodes.values_mut() {
                node.event_ids.push(event.event_id);
                node.physical_disposition = if success {
                    "FILLED"
                } else {
                    "REJECTED_OR_UNFILLED"
                };
                node.physical_at = Some(event.available_at);
                if native {
                    node.disposition = node.physical_disposition;
                }
            }
            if native {
                parent.active_attempt = None;
                state.pending_atomic = false;
                state.failed = !success;
                state.reason = reason;
                state.known_matched_units = state.matched_units;
                state.stopped |= state.matched_units == parent.accepted_target_units
                    || (!success && state.spec.recovery_policy != PackageRecoveryV1::Retry);
            }
        }
        state.trace(
            event.available_at,
            None,
            None,
            if !current {
                "ATOMIC_SUPERSEDED"
            } else if success {
                "ATOMIC_COMMITTED"
            } else {
                "ATOMIC_REJECTED"
            },
            units,
            reason,
            self.retention == FinancialRetentionV1::Audit,
        );
        if native && current {
            self.atomic_schedule_review(event, id, event.available_at)?;
        }
        Ok(())
    }

    pub(in crate::account::carry::orders) fn package_controlled_atomic_feedback(
        &mut self,
        event: &CarryEventV1,
        id: u64,
        units: i64,
        success: bool,
        token: u64,
    ) -> FinancialResult<()> {
        let cause = event
            .causes
            .first()
            .and_then(|id| self.economic.get(id))
            .ok_or(FinancialErrorV1::InvalidInput(
                "controlled atomic feedback cause",
            ))?;
        if !matches!(cause.action,CarryActionV1::Order(OrderActionV1::PackageAtomicControlled {package_id,units:original,token:original_token,..})
            if package_id==id && original==units && original_token==token)
            || event.available_at != cause.available_at
            || event.received_at < cause.available_at
        {
            return invalid("controlled atomic feedback identity/clock");
        }
        let state = self
            .order_execution
            .as_mut()
            .expect("orders")
            .packages
            .get_mut(&id)
            .ok_or(FinancialErrorV1::InvalidInput("unknown controlled package"))?;
        let parent = state
            .parent_control
            .as_mut()
            .ok_or(FinancialErrorV1::InvalidInput(
                "parent controls not configured",
            ))?;
        let attempt = parent
            .attempts
            .get_mut(&token)
            .ok_or(FinancialErrorV1::InvalidInput("unknown atomic token"))?;
        if attempt.cause_event_id != Some(cause.event_id)
            || attempt.committed != Some(success)
            || attempt.units != units
        {
            return invalid("controlled atomic receipt outcome");
        }
        if attempt.delivered {
            return Ok(());
        }
        attempt.delivered = true;
        let current = parent.active_attempt == Some(token) && attempt.revision == parent.revision;
        if state.spec.locus == AlgorithmLocusV1::Client {
            if success {
                state.known_matched_units = state
                    .known_matched_units
                    .checked_add(units)
                    .filter(|v| *v <= state.matched_units)
                    .ok_or(FinancialErrorV1::Overflow)?;
            }
            state.actor_at = Some(event.received_at);
            if current {
                parent.active_attempt = None;
                state.pending_atomic = false;
                state.failed = !success;
                state.stopped |= parent.known_canceled
                    || state.known_matched_units == parent.known_target_units
                    || (!success && state.spec.recovery_policy != PackageRecoveryV1::Retry);
                state.reason = if success {
                    None
                } else {
                    Some("ATOMIC_REJECTED")
                };
                for node in state.nodes.values_mut() {
                    node.disposition = if success {
                        "FILLED"
                    } else {
                        "REJECTED_OR_UNFILLED"
                    };
                }
            }
        }
        state.trace(
            event.received_at,
            None,
            None,
            "ATOMIC_RECEIVED",
            units,
            (!success).then_some("ATOMIC_REJECTED"),
            self.retention == FinancialRetentionV1::Audit,
        );
        if state.spec.locus == AlgorithmLocusV1::Client {
            self.atomic_schedule_review(event, id, event.received_at)?;
        }
        Ok(())
    }
}
