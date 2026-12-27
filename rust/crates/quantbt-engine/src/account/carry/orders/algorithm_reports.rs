//! One report projection law for precommit admission and actual actor delivery.
use super::{quantities::price_eligible, reports::bound_identity};
use crate::{
    account::{carry::*, native_currency::*},
    orders::{algorithms_v1::*, execution_v1::*},
    session::causal_clock::*,
};
use quantbt_domain::ids::TimestampNs;
use std::collections::BTreeMap;

// A cancel submitted before its target existed stays in the command
// journal. It cannot become a quantity snapshot for a later child.
fn child_report(report: &OrderReportV1) -> bool {
    !(report.kind == OrderReportKindV1::Rejected
        && report.reason == Some("UNKNOWN_ORDER")
        && !bound_identity(report))
}

impl OrderExecutionStateV1 {
    pub(crate) fn prepare_algorithm_reports(
        &self,
        locus: AlgorithmLocusV1,
        reports: &[OrderReportV1],
        at: i64,
        market: bool,
    ) -> FinancialResult<Vec<(u64, AlgorithmStateV1)>> {
        let mut updates = Vec::new();
        for (&id, state) in &self.algorithms {
            if state.spec().locus != locus || at < state.spec().starts_at {
                continue;
            }
            let mut next = state.clone();
            for report in reports {
                if !child_report(report) || !next.owns_order(report.order_id) {
                    continue;
                }
                if !next.has_report(report.report_id) {
                    next.establish_frontier(at)?;
                }
                if let Some(submitted) = self.commands.get(&report.command_id)
                    && matches!(submitted.command.kind, OrderCommandKindV1::Cancel { .. })
                {
                    next.observe_external_cancel(&submitted.command)?;
                }
                if self.modeled_path_protection_enabled() {
                    next.on_modeled_path_report(report)?;
                } else {
                    next.on_report(report)?;
                }
            }
            if market || next != *state {
                updates.push((id, next));
            }
        }
        Ok(updates)
    }
}

impl CarrySessionV1 {
    /// Probe mandatory controller facts and same-dispatch wake/admission nodes
    /// before committing the financial packet. No account or market is cloned.
    pub(super) fn preflight_algorithm_reports(
        &self,
        cause: u64,
        prospective: &[OrderReportV1],
        next_event: &mut u64,
        nodes: &mut Vec<ClockEventV1>,
    ) -> FinancialResult<()> {
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        if order.algorithms.is_empty() {
            return Ok(());
        }
        let frontier = self
            .clock
            .frontier()
            .ok_or(FinancialErrorV1::InvalidInput("algorithm report frontier"))?;
        let all: BTreeMap<_, _> = order
            .reports
            .values()
            .map(|row| (row.report.report_id, row.report.clone()))
            .chain(prospective.iter().map(|row| (row.report_id, row.clone())))
            .collect();
        // Client projections are not populated from physical facts. Check only
        // their required immutable report-ID capacity, without fitting future
        // knowledge or making an early policy decision.
        for state in order.algorithms.values() {
            if all
                .values()
                .filter(|report| child_report(report) && state.owns_order(report.order_id))
                .count()
                > state.report_capacity()
            {
                return Err(FinancialErrorV1::Capacity);
            }
        }
        let updates = order.prepare_algorithm_reports(
            AlgorithmLocusV1::Native,
            &all.into_values().collect::<Vec<_>>(),
            frontier.ts.0,
            false,
        )?;
        let mut planned = Vec::new();
        for report in prospective {
            if report.working_count <= 0
                || !matches!(
                    report.kind,
                    OrderReportKindV1::Accepted | OrderReportKindV1::Amended
                )
            {
                continue;
            }
            if order.liquidity.is_some() && !self.modeled_bar_path_enabled() {
                planned.push((ActorV1::Exchange, ClockPhaseV1::Execution, frontier.ts.0));
            }
            if let Some(native) = order
                .aliases
                .resolve(report.order_id as i64)
                .and_then(|handle| order.orders.get(handle))
            {
                let mut prospective_order = native.clone();
                if let Some(submitted) = order.commands.get(&report.command_id)
                    && let OrderCommandKindV1::Amend {
                        total,
                        price_ticks,
                        revision_id,
                        ..
                    } = submitted.command.kind
                {
                    prospective_order.place.demand = total;
                    prospective_order.place.revision_id = revision_id;
                    if let Some(price_ticks) = price_ticks {
                        prospective_order.place.style = OrderStyleV1::Limit { price_ticks };
                    }
                }
                for row in order.current_liquidity.values() {
                    if price_eligible(&prospective_order, &row.opportunity) {
                        planned.push((ActorV1::Exchange, ClockPhaseV1::Execution, frontier.ts.0));
                    }
                }
                if report.kind == OrderReportKindV1::Accepted
                    && let OrderTimeInForceV1::Gtd { expires_at } = native.place.tif
                {
                    planned.push((ActorV1::Exchange, ClockPhaseV1::ExpiryBoundary, expires_at));
                }
            }
        }
        if !order.modeled_path_protection_enabled() {
            planned.extend(
                updates
                    .iter()
                    .map(|_| (ActorV1::Native, ClockPhaseV1::Decision, frontier.ts.0)),
            );
        }
        for (actor, phase, at) in planned {
            let id = *next_event;
            *next_event = id
                .checked_add(1)
                .filter(|value| *value < (1 << 58))
                .ok_or(FinancialErrorV1::Capacity)?;
            let microstep = if at == frontier.ts.0 {
                frontier
                    .microstep
                    .checked_add(1)
                    .ok_or(FinancialErrorV1::Overflow)?
            } else {
                0
            };
            nodes.push(ClockEventV1 {
                id: EventIdV1(id),
                source: SourceIdV1((1 << 63) | id),
                source_sequence: 0,
                actor,
                times: EventTimesV1 {
                    economic: TimestampNs(at),
                    available: TimestampNs(at),
                    received: TimestampNs(at),
                },
                at: ClockInstantV1 {
                    ts: TimestampNs(at),
                    microstep,
                },
                phase,
                causes: vec![EventIdV1(cause)],
            });
        }
        Ok(())
    }
}
