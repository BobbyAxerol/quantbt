//! Scenario-local displayed-overlay and conservative queue primitives.
//! No account, reservation, fee, scheduler, market loader or financial book.
//!
//! Sides are +1 bid/buy and -1 ask/sell; V1 requires positive price ticks.
//! `maximum_levels` bounds accessible positive levels PER SIDE, not retained
//! reconstruction/history. Hard retained bounds fail Capacity; no identity or
//! overlay is silently pruned. Preview uses state clones, not bounded streaming.
//! All getters are internal/audit views, not a received-fact strategy projection.
//! The session owner must enforce causal admission and client delivery clocks.
//!
//! Preview plans own private before/after states. Commit checks the entire base
//! (not just a branch-local generation), calls the financial owner, and only
//! then publishes matching state without further fallible arithmetic. A closure
//! returning Err must itself obey the financial journal's rollback contract.

mod book;
mod events;
mod queue;
mod transaction;
mod types;
mod checkpoint;
pub(crate) use checkpoint::rebind_durable_liquidity_v1;

pub use book::LiquidityStateV1;
pub use queue::{
    QualifiedQueueTradeV1, QueueStateV1, QueueTradeCursorV1, QueueTradePlanV1, QueueTradeStepPlanV1,
};
pub use transaction::{LiquidityConsumptionPlanV1, commit_liquidity_and_queue_v1};
pub use types::*;

use crate::account::native_currency::{FinancialErrorV1, FinancialResult};

fn invalid<T>(reason: &'static str) -> FinancialResult<T> {
    Err(FinancialErrorV1::InvalidInput(reason))
}

fn check_side(side: i8) -> FinancialResult<()> {
    if side != 1 && side != -1 {
        return invalid("liquidity side must be +1 or -1");
    }
    Ok(())
}

fn check_price(price: i64) -> FinancialResult<()> {
    if price <= 0 {
        return invalid("liquidity V1 requires positive price ticks");
    }
    Ok(())
}

fn increment(value: &mut u64, amount: u64) -> FinancialResult<()> {
    *value = value
        .checked_add(amount)
        .ok_or(FinancialErrorV1::Overflow)?;
    Ok(())
}

#[cfg(test)]
mod tests;
