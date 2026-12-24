//! Parent policies share the existing clock, command staging and financial owner.
//! Physical reports and received projections are deliberately separate inputs.
use super::scheduling::SubmissionActor;
use crate::{
    account::{carry::*, native_currency::*},
    orders::{algorithms_v1::*, execution_v1::*},
    session::causal_clock::*,
};
use quantbt_domain::ids::TimestampNs;
use std::collections::BTreeMap;

fn actor(locus: AlgorithmLocusV1) -> ActorV1 {
    match locus {
        AlgorithmLocusV1::Client => ActorV1::Client,
        AlgorithmLocusV1::Native => ActorV1::Native,
    }
}

fn times(at: i64) -> EventTimesV1 {
    EventTimesV1 {
        economic: TimestampNs(at),
        available: TimestampNs(at),
        received: TimestampNs(at),
    }
}

impl CarrySessionV1 {
    pub(super) fn configure_algorithms(
        &mut self,
        event: &CarryEventV1,
        specs: &[AlgorithmSpecV1],
    ) -> FinancialResult<()> {
        self.check_algorithm_initial_specs(specs)?;
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        if !order.algorithms.is_empty() || specs.is_empty() || specs.len() > 64 {
            return Err(FinancialErrorV1::InvalidInput(
                "algorithm configuration lifetime/capacity",
            ));
        }
        let mut states = BTreeMap::new();
        let mut actions = Vec::new();
        let mut timers = Vec::new();
        for spec in specs {
            if spec.starts_at < event.available_at
                || !order.bindings.contains_key(&spec.template.symbol)
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "algorithm time/instrument binding",
                ));
            }
            let mut state = AlgorithmStateV1::new(spec.clone())?;
            state.initialize_submit_latency(order.profile.submit_latency_ns)?;
            // The first transactional decision freezes the then-effective grid.
            state.set_audit(self.retention == FinancialRetentionV1::Audit);
            if states.insert(spec.policy_id, state).is_some() {
                return Err(FinancialErrorV1::DuplicateConflict);
            }
            let first = if spec.uses_arrival_reference() {
                spec.submit_at
                    .checked_add(order.profile.submit_latency_ns)
                    .ok_or(FinancialErrorV1::Overflow)?
                    .min(spec.deadline_at)
            } else {
                spec.starts_at
            };
            actions.push((
                OrderActionV1::AlgorithmWake {
                    policy_id: spec.policy_id,
                    locus: spec.locus,
                },
                times(first),
            ));
            timers.push((spec.policy_id, first));
        }
        self.schedule_order_actions(ActorV1::Exchange, event.event_id, actions)?;
        let order = self.order_execution.as_mut().expect("configured orders");
        order.algorithms = states;
        order.algorithm_timers.extend(timers);
        Ok(())
    }

    pub(super) fn algorithm_wake(
        &mut self,
        event: &CarryEventV1,
        policy_id: u64,
        locus: AlgorithmLocusV1,
    ) -> FinancialResult<()> {
        let at = event.available_at.max(event.received_at);
        let order = self
            .order_execution
            .as_mut()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        order.algorithm_timers.remove(&(policy_id, at));
        let mut next = order
            .algorithms
            .get(&policy_id)
            .ok_or(FinancialErrorV1::InvalidInput("unknown algorithm"))?
            .clone();
        if next.spec().locus != locus {
            return Err(FinancialErrorV1::InvalidInput("algorithm actor mismatch"));
        }
        let book = match locus {
            AlgorithmLocusV1::Native => order.liquidity.as_ref(),
            AlgorithmLocusV1::Client => order.received_liquidity.as_ref(),
        };
        let multiple = *order
            .price_tick_multiples
            .get(&next.spec().template.symbol)
            .ok_or(FinancialErrorV1::InvalidInput("algorithm price grid"))?;
        let rules_at = if next.has_refused_exit() {
            order.known_rules_at(next.spec().template.symbol, locus, at, &self.economic)
        } else {
            i64::MIN
        };
        let decision = next.decide_on_book(at, book, multiple, rules_at)?;
        let mut extra = Vec::new();
        let wake = decision
            .next_wake_at
            .filter(|next_at| *next_at > at)
            .filter(|next_at| !order.algorithm_timers.contains(&(policy_id, *next_at)));
        if let Some(next_at) = wake {
            extra.push((
                OrderActionV1::AlgorithmWake { policy_id, locus },
                times(next_at),
            ));
        }
        // The policy clone, command metadata and generated timers publish only
        // after one complete clock admission. No account checkpoint/replay.
        self.stage_actor_order_step(
            event.event_id,
            &decision.commands,
            at,
            SubmissionActor {
                by: actor(locus),
                local: locus == AlgorithmLocusV1::Native,
            },
            extra,
            CommandWorkOriginV1::Algorithm,
        )?;
        let order = self.order_execution.as_mut().expect("orders");
        order.algorithms.insert(policy_id, next);
        if let Some(next_at) = wake {
            order.algorithm_timers.insert((policy_id, next_at));
        }
        Ok(())
    }

    pub(super) fn algorithm_observation(
        &mut self,
        event: &CarryEventV1,
        symbol: u32,
        source: TriggerSourceV1,
        price_ticks: i64,
    ) -> FinancialResult<()> {
        if price_ticks <= 0 {
            return Err(FinancialErrorV1::InvalidInput(
                "positive algorithm trigger observation",
            ));
        }
        self.close_all_observation(event, symbol, source, price_ticks)?;
        self.feed_algorithm_observation(
            event,
            AlgorithmLocusV1::Native,
            symbol,
            source,
            price_ticks,
        )?;
        self.schedule_order_actions(
            ActorV1::Exchange,
            event.event_id,
            vec![(
                OrderActionV1::AlgorithmObservationFeedback {
                    source_event_id: event.event_id,
                },
                super::metadata::event_times(event),
            )],
        )
    }

    pub(super) fn receive_algorithm_observation(
        &mut self,
        event: &CarryEventV1,
        source_event_id: u64,
    ) -> FinancialResult<()> {
        let source_event =
            self.economic
                .get(&source_event_id)
                .ok_or(FinancialErrorV1::InvalidInput(
                    "algorithm observation source",
                ))?;
        let (symbol, source, price_ticks) = match &source_event.action {
            CarryActionV1::Order(OrderActionV1::AlgorithmObservation {
                symbol,
                source,
                price_ticks,
            }) => (*symbol, *source, *price_ticks),
            _ => {
                return Err(FinancialErrorV1::InvalidInput(
                    "algorithm observation source kind",
                ));
            }
        };
        if (
            source_event.economic_at,
            source_event.available_at,
            source_event.received_at,
        ) != (event.economic_at, event.available_at, event.received_at)
        {
            return Err(FinancialErrorV1::DuplicateConflict);
        }
        self.feed_algorithm_observation(
            event,
            AlgorithmLocusV1::Client,
            symbol,
            source,
            price_ticks,
        )
    }

    fn feed_algorithm_observation(
        &mut self,
        event: &CarryEventV1,
        locus: AlgorithmLocusV1,
        symbol: u32,
        source: TriggerSourceV1,
        price: i64,
    ) -> FinancialResult<()> {
        let at = if locus == AlgorithmLocusV1::Client {
            event.received_at
        } else {
            event.available_at
        };
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        if !order.bindings.contains_key(&symbol) {
            return Err(FinancialErrorV1::InvalidInput("trigger symbol binding"));
        }
        let mut updates = Vec::new();
        let mut early = Vec::new();
        for (&id, state) in &order.algorithms {
            if state.spec().locus != locus || state.spec().template.symbol != symbol {
                continue;
            }
            // A price known before the task starts can still be the latest one
            // when its entry fills. Keep it, but do not wake a task early.
            if at < state.spec().starts_at {
                early.push(id);
                continue;
            }
            let mut next = state.clone();
            next.on_observation(source, price, at)?;
            updates.push((id, next));
        }
        let actions = updates
            .iter()
            .map(|(id, _)| {
                (
                    OrderActionV1::AlgorithmWake {
                        policy_id: *id,
                        locus,
                    },
                    times(at),
                )
            })
            .collect();
        self.schedule_order_actions(
            if locus == AlgorithmLocusV1::Client {
                ActorV1::Client
            } else {
                ActorV1::Exchange
            },
            event.event_id,
            actions,
        )?;
        let algorithms = &mut self.order_execution.as_mut().expect("orders").algorithms;
        for id in early {
            algorithms
                .get_mut(&id)
                .expect("algorithm")
                .remember_price(source, price, at);
        }
        for (id, next) in updates {
            algorithms.insert(id, next);
        }
        Ok(())
    }

    /// Invoke after real order dispatch; no callback can inspect an undelivered
    /// physical report. Incomplete execution-detail prefixes remain withheld.
    pub(super) fn refresh_algorithms(
        &mut self,
        event: &CarryEventV1,
        action: &OrderActionV1,
    ) -> FinancialResult<()> {
        let Some(order) = self.order_execution.as_ref() else {
            return Ok(());
        };
        if order.algorithms.is_empty() {
            return Ok(());
        }
        if order.modeled_path_protection_enabled() {
            return self.reconcile_modeled_protection_reports(event);
        }
        let (locus, reports, market) = match action {
            OrderActionV1::CommandArrival(_)
            | OrderActionV1::BusinessResponse { .. }
            | OrderActionV1::Match { .. }
            | OrderActionV1::LiquidityMatch { .. }
            | OrderActionV1::LiquidityPrint { .. }
            | OrderActionV1::Expire { .. }
            | OrderActionV1::Definition { .. }
            | OrderActionV1::ObservedReport { .. } => (
                AlgorithmLocusV1::Native,
                order
                    .reports
                    .values()
                    .map(|row| row.report.clone())
                    .collect::<Vec<_>>(),
                false,
            ),
            OrderActionV1::Feedback { .. } => {
                let reports = order
                    .received_reports_snapshot()
                    .into_iter()
                    .filter_map(|row| {
                        let q = row.known_quantities?;
                        Some(OrderReportV1 {
                            report_id: row.report_id,
                            order_id: row.order_id,
                            task_id: row.task_id,
                            command_id: row.command_id,
                            revision_id: row.revision_id,
                            kind: row.kind,
                            economic_at: row.economic_at,
                            available_at: row.available_at,
                            received_at: row.received_at,
                            symbol: row.symbol,
                            account: row.account,
                            side: row.side,
                            accepted_count: q.accepted_count,
                            filled_count: q.filled_count,
                            working_count: q.working_count,
                            terminal_unfilled_count: q.terminal_unfilled_count,
                            actual_fill_lots: q.actual_fill_lots,
                            fill_delta_lots: row.fill_delta_lots,
                            execution_detail_watermark: row.execution_detail_watermark,
                            fill_price_ticks: row.fill_price_ticks,
                            liquidity_role: row.liquidity_role,
                            fees: row.fees,
                            reason: row.reason,
                        })
                    })
                    .collect();
                (AlgorithmLocusV1::Client, reports, false)
            }
            OrderActionV1::Liquidity(_) => (AlgorithmLocusV1::Native, Vec::new(), true),
            OrderActionV1::LiquidityFeedback { .. }
            | OrderActionV1::BarLiquidityFeedback { .. }
            | OrderActionV1::BarLiquidityFeedbackV2 { .. } => {
                (AlgorithmLocusV1::Client, Vec::new(), true)
            }
            _ => return Ok(()),
        };
        let at = if locus == AlgorithmLocusV1::Client {
            event.received_at
        } else {
            event.available_at
        };
        let updates = order.prepare_algorithm_reports(locus, &reports, at, market)?;
        let actions = updates
            .iter()
            .map(|(id, _)| {
                (
                    OrderActionV1::AlgorithmWake {
                        policy_id: *id,
                        locus,
                    },
                    times(at),
                )
            })
            .collect();
        // Receiving source facts is already committed. Keep that knowledge even
        // if a later bounded wake cannot be scheduled; never backdate or replay.
        for (id, next) in updates {
            self.order_execution
                .as_mut()
                .expect("orders")
                .algorithms
                .insert(id, next);
        }
        self.schedule_order_actions(
            if locus == AlgorithmLocusV1::Client {
                ActorV1::Client
            } else {
                ActorV1::Exchange
            },
            event.event_id,
            actions,
        )?;
        Ok(())
    }
}
