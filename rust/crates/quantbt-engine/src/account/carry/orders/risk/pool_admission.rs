//! Compare pooled margin from native books while preserving each owner's liquidity.
use super::invalid;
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
// clipping shortfalls to zero, so it cannot reopen that deficit.
pub(super) fn nonworsening_close(old: &RiskMarginPoolV1, new: &RiskMarginPoolV1) -> bool {
    old.eligible_collateral
        .zip(new.eligible_collateral)
        .is_some_and(|(a, b)| b >= a)
        && old
            .initial_margin
            .zip(new.initial_margin)
            .is_some_and(|(a, b)| b <= a)
        && old
            .maintenance_margin
            .zip(new.maintenance_margin)
            .is_some_and(|(a, b)| b <= a)
}

pub(super) fn check_pool_transition(
    before: &RiskSnapshotV1,
    after: &RiskSnapshotV1,
    id: u64,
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
        if new_im <= tolerance(new_im, 0.0) {
            continue;
        }
        let (_, member_closes, member_reverses) = position_transition(a, b);
        closes |= member_closes;
        reverses |= member_reverses;
    }
    let requirement_improves = new_req < old_req - tolerance(old_req, new_req);
    let requirement_not_worse = new_req <= old_req + tolerance(old_req, new_req);
    let reducing = !reverses && (requirement_improves || (closes && requirement_not_worse));
    if new_im > tolerance(new_im, 0.0)
        && states_changed
        && (old_im <= tolerance(old_im, 0.0) || !reducing)
    {
        return invalid("pooled initial deficit requires a nonreversing risk reduction");
    }
    Ok(())
}
