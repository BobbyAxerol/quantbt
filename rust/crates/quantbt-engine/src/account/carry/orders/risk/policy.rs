use super::invalid;
use super::money_units::{MarginV1, MoneyUnitsV1, unit_gaps};
use crate::account::{native_currency::*, risk::*};
use quantbt_domain::ids::AccountId;
use std::collections::BTreeSet;

/// The order may be funded, but the account's numbers cannot show it.
pub(super) const UNRESOLVED_MARGIN: &str =
    "order risk margin gap is below the resolution of the account values";

pub(super) fn check_transition(
    before: &RiskSnapshotV1,
    after: &RiskSnapshotV1,
    account_scope: Option<AccountId>,
    money: &MoneyUnitsV1,
) -> FinancialResult<()> {
    if before.units.len() != after.units.len()
        || (account_scope.is_none() && (before.flags.unavailable || after.flags.unavailable))
    {
        return invalid("order risk valuation/profile unavailable");
    }
    for (before, after) in before.units.iter().zip(&after.units) {
        if before.account != after.account {
            return invalid("order risk unit identity mismatch");
        }
        if account_scope.is_some_and(|selected| selected != before.account) {
            continue;
        }
        if before.flags.unavailable || after.flags.unavailable {
            return invalid("order risk valuation/profile unavailable");
        }
        let (
            Some(before_mm),
            Some(after_mm),
            Some(before_requirement),
            Some(after_requirement),
            Some([before_im, _]),
            Some([after_im, _]),
        ) = (
            before.maintenance_shortfall,
            after.maintenance_shortfall,
            before.initial_margin,
            after.initial_margin,
            unit_gaps(before),
            unit_gaps(after),
        )
        else {
            return invalid("order risk margin unavailable");
        };
        if after_mm > before_mm + tolerance(before_mm, after_mm) {
            return invalid("order risk worsens maintenance deficit");
        }
        if before
            .method
            .as_ref()
            .is_some_and(RiskMethodV1::is_binance_account)
            && let (Some(a), Some(b), Some(am), Some(bm)) = (
                before.eligible_collateral,
                after.eligible_collateral,
                before.maintenance_margin,
                after.maintenance_margin,
            )
        {
            let old = (1.05 * am - a).max(0.0);
            let new = (1.05 * bm - b).max(0.0);
            if new > old + tolerance(old, new) {
                return invalid("order risk worsens Binance liquidation headroom");
            }
        }
        check_native_liquidity_transition(before, after)?;
        let state = money.state_after(std::iter::once(before), std::iter::once(after), after_im);
        if state == MarginV1::Funded {
            continue;
        }
        let (changes, closes, reverses) = position_transition(before, after);
        let requirement_improves = after_requirement
            < before_requirement - tolerance(before_requirement, after_requirement);
        let requirement_not_worse = after_requirement
            <= before_requirement + tolerance(before_requirement, after_requirement);
        let reducing = !reverses && (requirement_improves || (closes && requirement_not_worse));
        // An unchanged other physical unit must not veto a close in this one.
        let unchanged = !changes && before == after;
        if unchanged {
            continue;
        }
        let was = money.state(std::iter::once(before), before_im);
        match state {
            MarginV1::Short if was == MarginV1::Funded || !reducing => {
                return invalid(
                    "order risk initial deficit requires a nonreversing risk reduction",
                );
            }
            MarginV1::Unresolved if !reducing => return invalid(UNRESOLVED_MARGIN),
            _ => {}
        }
    }
    Ok(())
}

pub(super) fn check_native_liquidity_transition(
    before: &RiskUnitReportV1,
    after: &RiskUnitReportV1,
) -> FinancialResult<()> {
    if before.liquidity.len() != after.liquidity.len() {
        return invalid("order risk liquidity horizons differ");
    }
    for (a, b) in before.liquidity.iter().zip(&after.liquidity) {
        if (a.account, a.currency, a.horizon) != (b.account, b.currency, b.horizon) {
            return invalid("order risk liquidity identity mismatch");
        }
        if a.shortfall_count == 0 && b.shortfall_count > 0 {
            return invalid("order risk introduces native currency shortfall");
        }
    }
    Ok(())
}

pub(super) fn position_transition(
    before: &RiskUnitReportV1,
    after: &RiskUnitReportV1,
) -> (bool, bool, bool) {
    let mut closes = false;
    let mut changes = false;
    let mut reverses = false;
    let instruments: BTreeSet<_> = before
        .position_lots
        .iter()
        .chain(&after.position_lots)
        .map(|&(instrument, _)| instrument)
        .collect();
    for instrument in instruments {
        let lots = |unit: &RiskUnitReportV1| {
            unit.position_lots
                .iter()
                .find(|&&(id, _)| id == instrument)
                .map_or(0, |&(_, lots)| lots)
        };
        let (a, b) = (lots(before), lots(after));
        changes |= a != b;
        closes |= strict_close(a, i128::from(b));
        reverses |= a != 0 && b != 0 && a.signum() != b.signum();
    }
    (changes, closes, reverses)
}

pub(super) fn strict_close(before: i64, after: i128) -> bool {
    before != 0
        && (after == 0 || after.signum() == i128::from(before.signum()))
        && after.abs() < i128::from(before).abs()
}

pub(super) fn tolerance(a: f64, b: f64) -> f64 {
    1e-8 + 1e-12 * a.abs().max(b.abs())
}
