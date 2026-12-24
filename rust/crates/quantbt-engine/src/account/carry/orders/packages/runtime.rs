use super::super::scheduling::SubmissionActor;
use super::*;

impl CarrySessionV1 {
    pub(in crate::account::carry::orders) fn configure_packages(
        &mut self,
        event: &CarryEventV1,
        specs: &[PackageSpecV1],
    ) -> FinancialResult<()> {
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        if specs.is_empty() || specs.len() > 64 || !order.packages.is_empty() {
            return invalid("package configuration lifetime/capacity");
        }
        if self.synthetic_stp_accounts().is_some()
            && specs.iter().any(|plan| plan.policy.uses_atomic_execution())
        {
            return invalid("synthetic depth STP cannot combine with atomic package matching");
        }
        self.validate_package_namespaces(specs)?;
        let mut states = BTreeMap::new();
        for spec in specs {
            self.validate_package_spec(spec, event.available_at)?;
            if states
                .insert(spec.package_id, PackageStateV1::new(spec.clone())?)
                .is_some()
            {
                return Err(FinancialErrorV1::DuplicateConflict);
            }
        }
        // Every later wake ranks packages by ID; the supplied tuple is not a priority key.
        let actions = states
            .values()
            .map(|state| {
                let spec = &state.spec;
                (
                    OrderActionV1::PackageWake {
                        package_id: spec.package_id,
                        locus: spec.locus,
                    },
                    times(spec.starts_at),
                )
            })
            .collect();
        let live_client_frame = order
            .risk
            .as_deref()
            .map(|template| self.package_live_risk_v2(template, event.available_at, false))
            .transpose()?
            .flatten()
            .map(|request| request.frame);
        self.schedule_order_actions(ActorV1::Exchange, event.event_id, actions)?;
        let order = self.order_execution.as_mut().expect("orders");
        let live_v2 = live_client_frame.is_some();
        order.package_client_frame = live_client_frame.or_else(|| {
            Some(
                order
                    .risk
                    .as_deref()
                    .map_or_else(|| self.frame.clone(), |r| r.frame.clone()),
            )
        });
        order.package_client_risk = order.risk.clone();
        if !live_v2 {
            let mut display = self.frame.clone();
            display.as_of = event.available_at;
            order.package_client_display_frame = Some(display);
        }
        order
            .package_timers
            .extend(specs.iter().map(|s| (s.package_id, s.starts_at)));
        order.packages = states;
        Ok(())
    }

    pub(in crate::account::carry::orders) fn package_wake(
        &mut self,
        event: &CarryEventV1,
        id: u64,
        locus: AlgorithmLocusV1,
    ) -> FinancialResult<()> {
        let at = event.available_at.max(event.received_at);
        let order = self
            .order_execution
            .as_mut()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        order.package_timers.remove(&(id, at));
        let mut next = order
            .packages
            .get(&id)
            .ok_or(FinancialErrorV1::InvalidInput("unknown package"))?
            .clone();
        if next.spec.locus != locus {
            return invalid("package actor mismatch");
        }
        self.sync_package_reports(&mut next, at)?;
        if next.stopped {
            self.order_execution
                .as_mut()
                .expect("orders")
                .packages
                .insert(id, next);
            return Ok(());
        }
        next.failed |= next
            .spec
            .nodes
            .iter()
            .filter(|n| !n.recovery)
            .any(|n| next.nodes[&n.node_id].disposition == "REJECTED_OR_UNFILLED");
        let audit = self.retention == FinancialRetentionV1::Audit;
        let mut commands = Vec::new();
        let mut extra = Vec::new();
        if at >= next.spec.deadline_at {
            next.stopped = true;
            next.reason = Some("PACKAGE_DEADLINE");
            commands = self.package_cancels(&mut next, at)?;
        } else if !next.stopped && !next.pending_atomic {
            if next.spec.policy.uses_atomic_execution() {
                self.plan_package_atomic(&mut next, at, &mut extra)?;
            } else {
                let risk_breach = if next.spec.risk_recovery {
                    self.package_risk_breached(&next, at)?
                } else {
                    false
                };
                if risk_breach {
                    for node in next
                        .spec
                        .nodes
                        .clone()
                        .iter()
                        .filter(|node| {
                            !node.recovery
                                && next
                                    .spec
                                    .hedge
                                    .as_ref()
                                    .is_none_or(|h| h.node_id != node.node_id)
                        })
                        .cloned()
                        .collect::<Vec<_>>()
                    {
                        commands.extend(self.package_node_cancels(&mut next, &node, at)?);
                    }
                    next.reason = Some("PACKAGE_RISK_RECOVERY");
                }
                let nodes = next.spec.nodes.clone();
                for (index, node) in nodes.iter().enumerate() {
                    if next
                        .spec
                        .hedge
                        .as_ref()
                        .is_some_and(|h| h.node_id == node.node_id)
                    {
                        continue;
                    }
                    if node.not_before > at
                        || node.recovery
                            && (!(next.failed || risk_breach)
                                || !matches!(
                                    next.spec.recovery_policy,
                                    PackageRecoveryV1::Hedge | PackageRecoveryV1::Unwind
                                ))
                        || risk_breach && !node.recovery
                    {
                        continue;
                    }
                    if node.after.iter().any(|id| {
                        !(matches!(
                            next.nodes[id].disposition,
                            "FILLED" | "APPLIED" | "TERMINAL_PARTIAL"
                        ) || node.recovery
                            && matches!(
                                next.nodes[id].disposition,
                                "REJECTED_OR_UNFILLED" | "NO_NET_OUTPUT"
                            ))
                    }) {
                        continue;
                    }
                    if next.spec.policy == PackagePolicyV1::Sequential
                        && !node.recovery
                        && nodes[..index].iter().filter(|n| !n.recovery).any(|n| {
                            !matches!(
                                next.nodes[&n.node_id].disposition,
                                "FILLED" | "APPLIED" | "TERMINAL_PARTIAL"
                            )
                        })
                    {
                        continue;
                    }
                    let old = &next.nodes[&node.node_id];
                    if matches!(
                        old.disposition,
                        "FILLED" | "APPLIED" | "WORKING" | "FINANCIAL_PENDING" | "NO_NET_OUTPUT"
                    ) {
                        continue;
                    }
                    if old.attempts > 0 {
                        if next.spec.recovery_policy != PackageRecoveryV1::Retry
                            || old.attempts >= next.spec.maximum_attempts
                        {
                            next.failed = true;
                            continue;
                        }
                        if old
                            .last_at
                            .is_some_and(|last| at < last.saturating_add(next.spec.retry_delay_ns))
                        {
                            continue;
                        }
                    }
                    if next.steps >= next.spec.maximum_steps {
                        next.stopped = true;
                        next.reason = Some("PACKAGE_STEP_BUDGET");
                        break;
                    }
                    match &node.action {
                        PackageLegActionV1::Trade(_) => {
                            if let Some(command) = self.package_trade(&mut next, node, at)? {
                                commands.push(command);
                            }
                        }
                        PackageLegActionV1::Financial {
                            action,
                            fees,
                            reference_node,
                        } => {
                            let mut action = *action.clone();
                            self.size_package_financial(
                                &mut next,
                                node,
                                &mut action,
                                *reference_node,
                            )?;
                            let state = next.nodes.get_mut(&node.node_id).expect("node");
                            if state.disposition == "NO_NET_OUTPUT" {
                                continue;
                            }
                            state.attempts += 1;
                            state.last_at = Some(at);
                            state.disposition = "FINANCIAL_PENDING";
                            next.steps += 1;
                            let effective = at
                                .checked_add(
                                    self.order_execution
                                        .as_ref()
                                        .expect("orders")
                                        .profile
                                        .submit_latency_ns,
                                )
                                .ok_or(FinancialErrorV1::Overflow)?;
                            extra.push((
                                OrderActionV1::PackageFinancial {
                                    package_id: id,
                                    node_id: node.node_id,
                                    action: Box::new(action),
                                    fees: fees.clone(),
                                },
                                times(effective),
                            ));
                            next.trace(
                                at,
                                Some(node.node_id),
                                None,
                                "FINANCIAL_REQUEST",
                                0,
                                None,
                                audit,
                            );
                        }
                    }
                }
                if next.spec.hedge.is_some() {
                    commands.extend(self.package_hedge_commands(&mut next, at)?);
                }
            }
        }
        let mut review = (!next.stopped).then_some(next.spec.deadline_at);
        for node in &next.spec.nodes {
            if node.not_before > at {
                review = Some(review.map_or(node.not_before, |v| v.min(node.not_before)));
            }
            let state = &next.nodes[&node.node_id];
            if next.spec.recovery_policy == PackageRecoveryV1::Retry
                && state.attempts > 0
                && state.attempts < next.spec.maximum_attempts
                && matches!(
                    state.disposition,
                    "TERMINAL_PARTIAL" | "REJECTED_OR_UNFILLED"
                )
            {
                let t = at
                    .checked_add(next.spec.retry_delay_ns)
                    .ok_or(FinancialErrorV1::Overflow)?;
                review = Some(review.map_or(t, |v| v.min(t)));
            }
        }
        let timer = review.filter(|t| *t > at).filter(|t| {
            !self
                .order_execution
                .as_ref()
                .expect("orders")
                .package_timers
                .contains(&(id, *t))
        });
        if let Some(t) = timer {
            extra.push((
                OrderActionV1::PackageWake {
                    package_id: id,
                    locus,
                },
                times(t),
            ));
        }
        self.stage_actor_order_step(
            event.event_id,
            &commands,
            at,
            SubmissionActor {
                by: actor(locus),
                local: locus == AlgorithmLocusV1::Native,
            },
            extra,
            CommandWorkOriginV1::Package,
        )?;
        let order = self.order_execution.as_mut().expect("orders");
        order.packages.insert(id, next);
        if let Some(t) = timer {
            order.package_timers.insert((id, t));
        }
        Ok(())
    }

    pub(in crate::account::carry::orders) fn refresh_packages(
        &mut self,
        event: &CarryEventV1,
        action: &OrderActionV1,
    ) -> FinancialResult<()> {
        let at = EventTimesV1 {
            economic: TimestampNs(event.economic_at),
            available: TimestampNs(event.available_at),
            received: TimestampNs(event.received_at),
        }
        .known_at(action.actor_phase().0)
        .0;
        self.observe_package_physical(at)?;
        if matches!(
            action,
            OrderActionV1::ConfigurePackages(_)
                | OrderActionV1::ConfigurePackageParentControls(_)
                | OrderActionV1::ConfigurePackagesControlled { .. }
                | OrderActionV1::ConfigurePackagesBudgeted { .. }
                | OrderActionV1::PackageWake { .. }
        ) {
            return Ok(());
        }
        let Some(order) = &self.order_execution else {
            return Ok(());
        };
        if order.packages.is_empty() {
            return Ok(());
        }
        let client = matches!(
            action,
            OrderActionV1::Feedback { .. }
                | OrderActionV1::AccountFeedback { .. }
                | OrderActionV1::LiquidityFeedback { .. }
                | OrderActionV1::BarLiquidityFeedback { .. }
                | OrderActionV1::BarLiquidityFeedbackV2 { .. }
                | OrderActionV1::PackageFinancialFeedback { .. }
                | OrderActionV1::PackageValuationFeedback { .. }
                | OrderActionV1::PackageAtomicFeedback { .. }
                | OrderActionV1::PackageAtomicControlledFeedback { .. }
                | OrderActionV1::PackageParentFeedback { .. }
        );
        let native = matches!(
            action,
            OrderActionV1::CommandArrival(_)
                | OrderActionV1::BusinessResponse { .. }
                | OrderActionV1::Match { .. }
                | OrderActionV1::LiquidityMatch { .. }
                | OrderActionV1::Liquidity(_)
                | OrderActionV1::LiquidityPrint { .. }
                | OrderActionV1::ObservedReport { .. }
                | OrderActionV1::Expire { .. }
                | OrderActionV1::Definition { .. }
                | OrderActionV1::PackageFinancial { .. }
                | OrderActionV1::PackageAtomic { .. }
                | OrderActionV1::PackageAtomicControlled { .. }
                | OrderActionV1::PackageParentEffective { .. }
                | OrderActionV1::PackageQuote(_)
                | OrderActionV1::PackageRiskUpdate(_)
                | OrderActionV1::PackageHedgeUpdate { .. }
        );
        if !(client || native) {
            return Ok(());
        }
        let pending: Vec<_> = order
            .packages
            .values()
            .filter(|s| {
                at >= s.spec.starts_at
                    && at <= s.spec.deadline_at
                    && !s.stopped
                    && ((client && s.spec.locus == AlgorithmLocusV1::Client)
                        || (native && s.spec.locus == AlgorithmLocusV1::Native))
            })
            .filter(|s| !order.package_timers.contains(&(s.spec.package_id, at)))
            .map(|s| (s.spec.package_id, s.spec.locus))
            .collect();
        if pending.is_empty() {
            return Ok(());
        }
        self.schedule_order_actions(
            if client {
                ActorV1::Client
            } else {
                ActorV1::Exchange
            },
            event.event_id,
            pending
                .iter()
                .map(|(id, locus)| {
                    (
                        OrderActionV1::PackageWake {
                            package_id: *id,
                            locus: *locus,
                        },
                        times(at),
                    )
                })
                .collect(),
        )?;
        self.order_execution
            .as_mut()
            .expect("orders")
            .package_timers
            .extend(pending.into_iter().map(|(id, _)| (id, at)));
        Ok(())
    }
}
