//! Compare pooled margin from native books while preserving each owner's liquidity.
use super::invalid;
use super::money_units::MoneyUnitsV1;
use super::policy::{check_native_liquidity_transition, position_transition, tolerance};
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
    let not_above = |a: Option<f64>, b: Option<f64>| {
        a.zip(b).is_some_and(|(a, b)| {
            let accounts = members(before, old).chain(members(after, new));
            !money.above(accounts, a, b)
        })
    };
    Ok(not_above(old.eligible_collateral, new.eligible_collateral)
        && not_above(new.initial_margin, old.initial_margin)
        && not_above(new.maintenance_margin, old.maintenance_margin))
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

/// A missing margin or collateral value is never treated as funded.
pub(super) fn has_deficit(
    snapshot: &RiskSnapshotV1,
    id: u64,
    money: &MoneyUnitsV1,
) -> FinancialResult<bool> {
    let pool = find_pool(snapshot, id)?;
    let short = |shortfall: Option<f64>, margin: Option<f64>| {
        shortfall.zip(margin).is_none_or(|(shortfall, margin)| {
            money.short(
                members(snapshot, pool),
                shortfall,
                margin,
                pool.eligible_collateral,
            )
        })
    };
    Ok(short(pool.initial_shortfall, pool.initial_margin)
        || short(pool.maintenance_shortfall, pool.maintenance_margin))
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
    let (Some(old_mm), Some(new_mm), Some(old_im), Some(new_im), Some(old_req), Some(new_req)) = (
        old.maintenance_shortfall,
        new.maintenance_shortfall,
        old.initial_shortfall,
        new.initial_shortfall,
        old.initial_margin,
        new.initial_margin,
    ) else {
        return invalid("shared collateral pool valuation unavailable");
    };
    if new_mm > old_mm + tolerance(old_mm, new_mm) {
        return invalid("order risk worsens pooled maintenance deficit");
    }
    let old_deficit = money.short(
        members(before, old),
        old_im,
        old_req,
        old.eligible_collateral,
    );
    let new_deficit = money.short(
        members(after, new),
        new_im,
        new_req,
        new.eligible_collateral,
    );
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
        if !new_deficit {
            continue;
        }
        let (_, member_closes, member_reverses) = position_transition(a, b);
        closes |= member_closes;
        reverses |= member_reverses;
    }
    let requirement_improves = new_req < old_req - tolerance(old_req, new_req);
    let requirement_not_worse = new_req <= old_req + tolerance(old_req, new_req);
    let reducing = !reverses && (requirement_improves || (closes && requirement_not_worse));
    if new_deficit && states_changed && (!old_deficit || !reducing) {
        return invalid("pooled initial deficit requires a nonreversing risk reduction");
    }
    Ok(())
}
