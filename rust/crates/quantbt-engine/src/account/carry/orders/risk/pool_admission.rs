//! Compare pooled margin from native books while preserving each owner's liquidity.
use super::invalid;
use super::money_units::{MarginGapV1, MarginV1, MoneyUnitsV1, gaps};
use super::policy::{
    UNRESOLVED_MARGIN, check_native_liquidity_transition, position_transition, tolerance,
};
use crate::account::{native_currency::FinancialResult, risk::*};
use quantbt_domain::ids::AccountId;

pub(in crate::account::carry::orders) fn pool_id(
    request: &RiskRequestV1,
    account: AccountId,
) -> Option<u64> {
    request.profiles.iter().find_map(|profile| {
        if profile.account != account {
            return None;
        }
        profile.method.pool_id()
    })
}

pub(super) fn find_pool(snapshot: &RiskSnapshotV1, id: u64) -> FinancialResult<&RiskMarginPoolV1> {
    snapshot.pools.iter().find(|pool| pool.pool_id == id).ok_or(
        crate::account::native_currency::FinancialErrorV1::InvalidInput(
            "missing shared collateral risk pool",
        ),
    )
}

// A better sibling sell can cure a deficit. For independent physical
// closes it adds the same collateral to both snapshots. Require the
// candidate to preserve collateral and reduce requirements even without
// clipping shortfalls to zero, so it cannot reopen that deficit. The pool
// value is a sum over wallets, so equal money can differ in its last digits.
pub(super) fn nonworsening_close(
    before: &RiskSnapshotV1,
    after: &RiskSnapshotV1,
    id: u64,
    money: &MoneyUnitsV1,
) -> FinancialResult<bool> {
    let (old, new) = (find_pool(before, id)?, find_pool(after, id)?);
    let exact = old.exact_margin.as_ref().zip(new.exact_margin.as_ref());
    let drop = exact.map(|(old, new)| old.collateral_drop(new));
    let growth = exact.map(|(old, new)| old.margin_growth(new));
    let not_above = |a: Option<f64>, b: Option<f64>, exact: Option<f64>| {
        a.zip(b).is_some_and(|(a, b)| {
            let accounts = members(before, old).chain(members(after, new));
            !money.above(accounts, a, b, exact)
        })
    };
    Ok(
        not_above(old.eligible_collateral, new.eligible_collateral, drop)
            && not_above(
                new.initial_margin,
                old.initial_margin,
                growth.map(|row| row.0),
            )
            && not_above(
                new.maintenance_margin,
                old.maintenance_margin,
                growth.map(|row| row.1),
            ),
    )
}

fn members<'a>(
    snapshot: &'a RiskSnapshotV1,
    pool: &'a RiskMarginPoolV1,
) -> impl Iterator<Item = &'a RiskUnitReportV1> {
    snapshot
        .units
        .iter()
        .filter(|unit| pool.accounts.contains(&unit.account))
}

fn pool_gaps(pool: &RiskMarginPoolV1) -> Option<[MarginGapV1; 2]> {
    gaps(
        pool.exact_margin.as_ref(),
        pool.eligible_collateral,
        (pool.initial_margin, pool.maintenance_margin),
    )
}

/// Whether a margin of the pool is in `state`. A missing value always is.
pub(super) fn pool_is(
    snapshot: &RiskSnapshotV1,
    id: u64,
    money: &MoneyUnitsV1,
    state: MarginV1,
) -> FinancialResult<bool> {
    let pool = find_pool(snapshot, id)?;
    Ok(pool_gaps(pool).is_none_or(|rows| {
        rows.into_iter()
            .any(|row| money.state(members(snapshot, pool), row) == state)
    }))
}

/// A missing or unresolved margin is never treated as funded.
pub(super) fn has_deficit(
    snapshot: &RiskSnapshotV1,
    id: u64,
    money: &MoneyUnitsV1,
) -> FinancialResult<bool> {
    Ok(pool_is(snapshot, id, money, MarginV1::Short)?
        || pool_is(snapshot, id, money, MarginV1::Unresolved)?)
}

pub(super) fn check_pool_transition(
    before: &RiskSnapshotV1,
    after: &RiskSnapshotV1,
    id: u64,
    money: &MoneyUnitsV1,
) -> FinancialResult<()> {
    let old = find_pool(before, id)?;
    let new = find_pool(after, id)?;
    if old.accounts != new.accounts || before.units.len() != after.units.len() {
        return invalid("shared collateral pool membership changed");
    }
    let (
        Some(old_mm),
        Some(new_mm),
        Some(old_req),
        Some(new_req),
        Some([old_im, _]),
        Some([new_im, _]),
    ) = (
        old.maintenance_shortfall,
        new.maintenance_shortfall,
        old.initial_margin,
        new.initial_margin,
        pool_gaps(old),
        pool_gaps(new),
    )
    else {
        return invalid("shared collateral pool valuation unavailable");
    };
    if new_mm > old_mm + tolerance(old_mm, new_mm) {
        return invalid("order risk worsens pooled maintenance deficit");
    }
    let old_state = money.state(members(before, old), old_im);
    let new_state = money.state_after(members(before, old), members(after, new), new_im);
    let mut closes = false;
    let mut reverses = false;
    let mut states_changed = false;
    for (a, b) in before.units.iter().zip(&after.units) {
        if a.account != b.account {
            return invalid("shared collateral pool unit identity changed");
        }
        if !old.accounts.contains(&a.account) {
            continue;
        }
        if a.flags.unavailable || b.flags.unavailable {
            return invalid("shared collateral member risk unavailable");
        }
        check_native_liquidity_transition(a, b)?;
        states_changed |= a != b;
        if new_state == MarginV1::Funded {
            continue;
        }
        let (_, member_closes, member_reverses) = position_transition(a, b);
        closes |= member_closes;
        reverses |= member_reverses;
    }
    let requirement_improves = new_req < old_req - tolerance(old_req, new_req);
    let requirement_not_worse = new_req <= old_req + tolerance(old_req, new_req);
    let reducing = !reverses && (requirement_improves || (closes && requirement_not_worse));
    if states_changed {
        match new_state {
            MarginV1::Short if old_state == MarginV1::Funded || !reducing => {
                return invalid("pooled initial deficit requires a nonreversing risk reduction");
            }
            MarginV1::Unresolved if !reducing => return invalid(UNRESOLVED_MARGIN),
            _ => {}
        }
    }
    Ok(())
}
