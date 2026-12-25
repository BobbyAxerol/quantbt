//! Shared collateral across separately held native position and cash books.
use super::{exact_margin, types::*, validation::finite};
use crate::account::finite_sum::FiniteSum;
use crate::account::native_currency::FinancialResult;
use quantbt_domain::ids::AccountId;
use std::collections::BTreeMap;

/// Identify the explicit same-pool roster used by a composed hedge request.
pub fn declared_hedge_pool(request: &RiskRequestV1, accounts: &[AccountId]) -> Option<u64> {
    let method = &request.profiles.first()?.method;
    let pool = method.pool_id()?;
    (accounts.len() > 1
        && request.profiles.len() == accounts.len()
        && method.is_pooled_scenario() != request.scenarios.is_empty()
        && request.factor_bands.is_empty()
        && request.planner.is_none()
        && request
            .profiles
            .iter()
            .all(|profile| &profile.method == method)
        && accounts.iter().all(|account| {
            request
                .profiles
                .iter()
                .any(|profile| profile.account == *account)
        }))
    .then_some(pool)
}

pub(super) fn margin_pools(
    units: &[RiskUnitReportV1],
    request: &RiskRequestV1,
    completed: u16,
) -> FinancialResult<Vec<RiskMarginPoolV1>> {
    let mut owners = BTreeMap::<u64, Vec<&RiskUnitReportV1>>::new();
    for unit in units {
        if let Some(pool_id) = unit.method.as_ref().and_then(RiskMethodV1::pool_id) {
            owners.entry(pool_id).or_default().push(unit);
        }
    }
    owners
        .into_iter()
        .map(|(pool_id, members)| {
            let nav = add_member_values(&members, |unit| unit.nav)?;
            let collateral = add_member_values(&members, |unit| unit.eligible_collateral)?;
            let gross = add_member_values(&members, |unit| unit.gross_exposure)?;
            let policy = request
                .profiles
                .iter()
                .find(|profile| profile.account == members[0].account)
                .expect("validated pool member has a policy");
            let scenarios = if policy.method.is_pooled_scenario() {
                joint_scenarios(&members, request, nav, collateral)?
            } else {
                Vec::new()
            };
            let (initial, maintenance) = if policy.method.is_pooled_scenario() {
                let loss = scenarios
                    .iter()
                    .try_fold(0.0_f64, |worst, row| row.loss.map(|v| worst.max(v)));
                joint_margin(&members, request, completed, &policy.margin, loss)?
            } else {
                (
                    add_member_values(&members, |unit| unit.initial_margin)?,
                    add_member_values(&members, |unit| unit.maintenance_margin)?,
                )
            };
            let shortfall = |margin: Option<f64>| {
                margin
                    .zip(collateral)
                    .map(|(needed, eligible)| finite((needed - eligible).max(0.0)))
                    .transpose()
            };
            let joint = policy.method.is_pooled_scenario().then(|| {
                let owns = |id| members.iter().any(|unit| unit.account == id);
                let charges = exact_margin::charges(request, completed, owns);
                (&policy.margin, charges)
            });
            let exact = exact_margin::pooled(&members, joint);
            let shortfall = |margin, gap: Option<f64>| match gap {
                Some(gap) => Ok(Some(gap.max(0.0))),
                None => shortfall(margin),
            };
            Ok(RiskMarginPoolV1 {
                pool_id,
                accounts: members.iter().map(|unit| unit.account).collect(),
                nav,
                eligible_collateral: collateral,
                gross_exposure: gross,
                initial_margin: initial,
                maintenance_margin: maintenance,
                initial_shortfall: shortfall(initial, exact.as_ref().map(|row| row.initial_gap()))?,
                maintenance_shortfall: shortfall(
                    maintenance,
                    exact.as_ref().map(|row| row.maintenance_gap()),
                )?,
                exact_margin: exact,
                scenarios,
            })
        })
        .collect()
}

fn joint_scenarios(
    members: &[&RiskUnitReportV1],
    request: &RiskRequestV1,
    nav: Option<f64>,
    collateral: Option<f64>,
) -> FinancialResult<Vec<RiskScenarioResultV1>> {
    request
        .scenarios
        .iter()
        .enumerate()
        .map(|(index, scenario)| {
            let stressed_nav = add_member_values(members, |member| member.scenarios[index].nav)?;
            let stressed_collateral = add_member_values(members, |member| {
                member.scenarios[index].eligible_collateral
            })?;
            let loss = |base: Option<f64>, stressed: Option<f64>| {
                base.zip(stressed)
                    .map(|(a, b)| finite((a - b).max(0.0)))
                    .transpose()
            };
            let nav_loss = loss(nav, stressed_nav)?;
            let collateral_loss = loss(collateral, stressed_collateral)?;
            Ok(RiskScenarioResultV1 {
                scenario_id: scenario.scenario_id,
                nav: stressed_nav,
                eligible_collateral: stressed_collateral,
                nav_loss,
                collateral_loss,
                loss: nav_loss.zip(collateral_loss).map(|(a, b)| a.max(b)),
            })
        })
        .collect()
}

fn joint_margin(
    members: &[&RiskUnitReportV1],
    request: &RiskRequestV1,
    completed: u16,
    terms: &RiskMarginParametersV1,
    loss: Option<f64>,
) -> FinancialResult<(Option<f64>, Option<f64>)> {
    let Some(loss) = loss else {
        return Ok((None, None));
    };
    let mut initial = FiniteSum::default();
    let mut maintenance = FiniteSum::default();
    initial
        .add(finite(terms.initial_rate * loss + terms.initial_addon)?.max(terms.initial_floor))?;
    maintenance.add(
        finite(terms.maintenance_rate * loss + terms.maintenance_addon)?
            .max(terms.maintenance_floor),
    )?;
    for (index, commitment) in request.commitments.iter().enumerate() {
        if completed & (1 << index) == 0
            && members
                .iter()
                .any(|member| member.account == commitment.account)
        {
            initial.add(commitment.initial_charge)?;
            maintenance.add(commitment.maintenance_charge)?;
        }
    }
    Ok((Some(initial.value()?), Some(maintenance.value()?)))
}

fn add_member_values(
    members: &[&RiskUnitReportV1],
    value: impl Fn(&RiskUnitReportV1) -> Option<f64>,
) -> FinancialResult<Option<f64>> {
    let mut sum = FiniteSum::default();
    for member in members {
        let Some(amount) = value(member) else {
            return Ok(None);
        };
        sum.add(amount)?;
    }
    Ok(Some(sum.value()?))
}

#[cfg(test)]
mod tests {
    use super::super::{assess_risk_v1, test_support::*};
    use super::*;
    use quantbt_domain::ids::InstrumentId;

    fn cross_request() -> RiskRequestV1 {
        let mut input = request();
        for profile in &mut input.profiles {
            profile.method = RiskMethodV1::CrossGross(71);
            profile.margin.initial_rate = 0.50;
            profile.margin.maintenance_rate = 0.25;
        }
        input
    }

    #[test]
    fn shared_gross_margin_keeps_opposing_physical_lots_and_pools_collateral() {
        let instrument = InstrumentId(0);
        let account = account(
            vec![((A, USD), cash(90)), ((B, USD), cash(410))],
            vec![((A, instrument), 2), ((B, instrument), -3)],
        );
        let input = cross_request();
        let report = assess_risk_v1(&account, &input, &[]).unwrap();
        let [pool] = report.actual.pools.as_slice() else {
            panic!("one pool required")
        };
        assert_eq!(pool.accounts, [A, B]);
        near(pool.gross_exposure, 500.0);
        near(pool.eligible_collateral, 500.0);
        near(pool.initial_margin, 250.0);
        near(pool.maintenance_margin, 125.0);
        near(pool.initial_shortfall, 0.0);
        assert!(!report.actual.flags.margin_breach);
        assert_eq!(report.actual.units[0].position_lots, [(instrument, 2)]);
        assert_eq!(report.actual.units[1].position_lots, [(instrument, -3)]);
        near(report.actual.units[0].initial_shortfall, 10.0);
        assert_eq!(account.state().positions[&(A, instrument)].lots, 2);
        assert_eq!(account.state().positions[&(B, instrument)].lots, -3);
    }

    #[test]
    fn stale_fx_of_pledged_member_does_not_disappear_in_pool() {
        let account = account(vec![((A, ALT), cash(25)), ((B, USD), cash(410))], vec![]);
        let mut input = cross_request();
        input.frame.fx_to_reporting[1] = None;
        let report = assess_risk_v1(&account, &input, &[]).unwrap();
        assert!(report.actual.flags.unavailable);
        assert!(report.actual.units.iter().all(|row| row.flags.unavailable));
        assert_eq!(report.actual.pools[0].eligible_collateral, None);
    }
}
