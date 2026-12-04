//! Opt-in dependency facts from the existing carry owner, never another book.
use super::{CarrySessionV1, CarryStateV1};
use crate::{
    account::{native_currency::*, products::ProductStateV1},
    orders::execution_v1::OrderExecutionAuditLinksV1,
    session::causal_clock::{ActorV1, ClockInstantV1, EventTimesV1},
};
use std::collections::BTreeMap;

#[derive(Debug, PartialEq)]
#[expect(
    clippy::large_enum_variant,
    reason = "Keep the public capture variant and its inline owned snapshot."
)]
pub enum CarryAuditCaptureV1 {
    Omitted { retention: FinancialRetentionV1 },
    Complete(CarryAuditSnapshotV1),
}

/// Complete retained current dependencies, not event history, action closure,
/// request success or a historical view. Account journal/opening/terminal facts
/// must be joined separately using the account owner and generation. There is
/// no independent carry generation authority; none is synthesized here.
#[derive(Debug, PartialEq)]
pub struct CarryAuditSnapshotV1 {
    state: CarryStateV1,
    pending_order_quota: BTreeMap<BalanceKeyV1, i64>,
    execution_links: Option<OrderExecutionAuditLinksV1>,
    account_owner: u64,
    account_generation: u64,
    last_committed_operation: Option<u64>,
    last_available_at: Option<i64>,
    observed_at: i64,
    frontier: Option<i64>,
    clock_frontier: Option<ClockInstantV1>,
    actor_frontiers: [Option<ClockInstantV1>; 3],
    dispatch_times: Option<EventTimesV1>,
    pending_events: usize,
    dispatched_events: usize,
    rows: usize,
}

impl CarryAuditSnapshotV1 {
    pub fn state(&self) -> &CarryStateV1 {
        &self.state
    }
    pub fn pending_order_quota(&self) -> &BTreeMap<BalanceKeyV1, i64> {
        &self.pending_order_quota
    }
    /// None means no configured execution owner, not omitted link retention.
    pub fn execution_links(&self) -> Option<&OrderExecutionAuditLinksV1> {
        self.execution_links.as_ref()
    }
    pub const fn account_owner(&self) -> u64 {
        self.account_owner
    }
    pub const fn account_generation(&self) -> u64 {
        self.account_generation
    }
    pub const fn last_committed_operation(&self) -> Option<u64> {
        self.last_committed_operation
    }
    pub const fn last_available_at(&self) -> Option<i64> {
        self.last_available_at
    }
    pub const fn observed_at(&self) -> i64 {
        self.observed_at
    }
    pub const fn frontier(&self) -> Option<i64> {
        self.frontier
    }
    pub const fn clock_frontier(&self) -> Option<ClockInstantV1> {
        self.clock_frontier
    }
    pub fn actor_frontier(&self, actor: ActorV1) -> Option<ClockInstantV1> {
        self.actor_frontiers[match actor {
            ActorV1::Exchange => 0,
            ActorV1::Native => 1,
            ActorV1::Client => 2,
        }]
    }
    /// Original last-dispatch economic/publication/receipt times. A future
    /// receipt is retained as metadata, not claimed as client knowledge.
    pub const fn dispatch_times(&self) -> Option<EventTimesV1> {
        self.dispatch_times
    }
    pub const fn pending_events(&self) -> usize {
        self.pending_events
    }
    pub const fn dispatched_events(&self) -> usize {
        self.dispatched_events
    }
    pub const fn rows(&self) -> usize {
        self.rows
    }
}

impl CarrySessionV1 {
    /// Explicit read-only capture. max_rows must be positive and charges every
    /// map/set entry, product-risk header/vector element and execution-link row
    /// in aggregate, before ANY clone. Fixed-size payloads belong to their row.
    /// Excess is an error, never truncation. Omitted retention copies no rows.
    /// observed_at must cover the current committed native frontier; it never
    /// filters later state into a historical snapshot or advances the session.
    pub fn capture_audit_dependencies(
        &self,
        observed_at: i64,
        max_rows: usize,
    ) -> FinancialResult<CarryAuditCaptureV1> {
        if self.poisoned || self.account.poisoned() {
            return Err(FinancialErrorV1::Poisoned);
        }
        if max_rows == 0 {
            return Err(FinancialErrorV1::InvalidInput(
                "carry audit budget must be positive",
            ));
        }
        let clock_frontier = self.clock.frontier();
        if self.frontier.is_some_and(|at| at > observed_at)
            || clock_frontier.is_some_and(|at| at.ts.0 > observed_at)
            || self
                .account
                .last_available_at
                .is_some_and(|at| at > observed_at)
            || self.frame.as_of > observed_at
        {
            return Err(FinancialErrorV1::InvalidInput(
                "carry audit knowledge frontier",
            ));
        }
        if self.retention != self.account.retention {
            return Err(FinancialErrorV1::InvalidInput(
                "carry audit retention authority",
            ));
        }
        if let Some(order) = &self.order_execution {
            if order.owner != self.account.owner {
                return Err(FinancialErrorV1::StalePreview);
            }
            if order.callback_failed() {
                return Err(FinancialErrorV1::Poisoned);
            }
        }
        if self.retention != FinancialRetentionV1::Audit {
            return Ok(CarryAuditCaptureV1::Omitted {
                retention: self.retention,
            });
        }
        let mut rows = state_rows(&self.state, max_rows)?;
        if let Some(order) = &self.order_execution {
            charge(&mut rows, order.audit_link_rows(), max_rows)?;
        }
        let execution_links = self
            .order_execution
            .as_ref()
            .map(|order| {
                order.capture_audit_links(
                    &self.account,
                    max_rows,
                    self.imported_correction().map(|handoff| &handoff.journal),
                )
            })
            .transpose()?;
        let pending_order_quota = self
            .state
            .borrow
            .iter()
            .filter(|(_, loan)| loan.terms.law.order_quota().is_some())
            .map(|(&key, _)| Ok((key, self.pending_order_quota(key, None)?)))
            .collect::<FinancialResult<_>>()?;
        Ok(CarryAuditCaptureV1::Complete(CarryAuditSnapshotV1 {
            state: self.state.clone(),
            pending_order_quota,
            execution_links,
            account_owner: self.account.owner,
            account_generation: self.account.generation,
            last_committed_operation: self.account.last_committed_operation(),
            last_available_at: self.account.last_available_at,
            observed_at,
            frontier: self.frontier,
            clock_frontier,
            actor_frontiers: [
                self.clock.actor_frontier(ActorV1::Exchange),
                self.clock.actor_frontier(ActorV1::Native),
                self.clock.actor_frontier(ActorV1::Client),
            ],
            dispatch_times: self.dispatch_times,
            pending_events: self.clock.pending_len(),
            dispatched_events: self.clock.dispatched_count(),
            rows,
        }))
    }
}

fn state_rows(state: &CarryStateV1, max_rows: usize) -> FinancialResult<usize> {
    // Exhaustive destructuring forces review when canonical state grows.
    let CarryStateV1 {
        products,
        borrow,
        entitlements,
        funding_payments,
        claims,
        redemptions,
        withdrawals,
        estimates,
        share_ratios,
    } = state;
    let ProductStateV1 {
        managed,
        profiles,
        fixings,
        claims: product_claims,
        closed,
        halted,
        trade_basis,
        position_changed_at,
        risk,
        risk_event: _,
    } = products;
    let mut rows = 0;
    for count in [
        borrow.len(),
        entitlements.len(),
        funding_payments.len(),
        claims.len(),
        redemptions.len(),
        withdrawals.len(),
        estimates.len(),
        share_ratios.len(),
        managed.len(),
        profiles.len(),
        fixings.len(),
        product_claims.len(),
        closed.len(),
        halted.len(),
        trade_basis.len(),
        position_changed_at.len(),
    ] {
        charge(&mut rows, count, max_rows)?;
    }
    if let Some(crate::account::products::risk::ProductRiskOutputV1 {
        base_nav: _,
        factors,
        scenarios,
    }) = risk
    {
        charge(&mut rows, 1, max_rows)?;
        charge(&mut rows, factors.len(), max_rows)?;
        charge(&mut rows, scenarios.len(), max_rows)?;
    }
    Ok(rows)
}

fn charge(rows: &mut usize, count: usize, max_rows: usize) -> FinancialResult<()> {
    *rows = rows.checked_add(count).ok_or(FinancialErrorV1::Capacity)?;
    if *rows > max_rows {
        return Err(FinancialErrorV1::Capacity);
    }
    Ok(())
}

#[cfg(test)]
#[path = "audit_snapshot_tests.rs"]
mod tests;
