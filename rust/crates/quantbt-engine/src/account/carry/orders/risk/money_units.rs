//! Tell a real lack of margin from float rounding.
//!
//! A shortage is real when it is at least one native unit of a currency the
//! account holds. Anything smaller is rounding, and rounding grows with the
//! amounts the values were computed from, not with their difference. A large
//! account brings an exact margin instead, and then only an averaged entry
//! price can still hide a unit.
use super::{invalid, policy::tolerance, pool_admission::pool_is};
use crate::account::{native_currency::*, risk::*};

/// What the numbers of an account say about its margin.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum MarginV1 {
    Funded,
    Short,
    /// The gap is smaller than what the inputs have already lost.
    Unresolved,
}

fn margin_state(gap: f64, margin: f64, collateral: f64, quantum: f64, rounding: f64) -> MarginV1 {
    let money = tolerance(margin, collateral).min(quantum * 0.5);
    if gap > money.max(rounding) {
        MarginV1::Short
    } else if rounding > money && gap >= -rounding {
        MarginV1::Unresolved
    } else {
        MarginV1::Funded
    }
}

/// A margin, the collateral behind it and their difference.
#[derive(Clone, Copy)]
pub(super) struct MarginGapV1 {
    margin: f64,
    collateral: f64,
    gap: f64,
}

/// Initial and maintenance gaps. None when a value is missing.
pub(super) fn gaps(
    exact: Option<&RiskExactMarginV1>,
    collateral: Option<f64>,
    margins: (Option<f64>, Option<f64>),
) -> Option<[MarginGapV1; 2]> {
    let (collateral, initial, maintenance) = (collateral?, margins.0?, margins.1?);
    let row = |margin: f64, exact: Option<f64>| MarginGapV1 {
        margin,
        collateral,
        gap: exact.unwrap_or(margin - collateral),
    };
    Some([
        row(initial, exact.map(RiskExactMarginV1::initial_gap)),
        row(maintenance, exact.map(RiskExactMarginV1::maintenance_gap)),
    ])
}

pub(super) fn unit_gaps(unit: &RiskUnitReportV1) -> Option<[MarginGapV1; 2]> {
    gaps(
        unit.exact_margin.as_ref(),
        unit.eligible_collateral,
        (unit.initial_margin, unit.maintenance_margin),
    )
}

/// One native unit of every priced currency, in the reporting currency.
pub(in crate::account::carry::orders) struct MoneyUnitsV1(Vec<Option<f64>>);

impl MoneyUnitsV1 {
    pub(in crate::account::carry::orders) fn new(
        plan: &FinancialPlanV1,
        frame: &FinancialValuationFrameV1,
    ) -> FinancialResult<Self> {
        let values = plan
            .currencies
            .iter()
            .enumerate()
            .map(|(index, spec)| {
                let rate = if index == frame.reporting_currency.0 as usize {
                    Some(1.0)
                } else {
                    frame
                        .fx_to_reporting
                        .get(index)
                        .and_then(|row| row.as_ref())
                        .map(|row| row.value)
                };
                rate.filter(|rate| rate.is_finite() && *rate > 0.0)
                    .map(|rate| native_float(spec, 1).map(|unit| unit * rate))
                    .transpose()
            })
            .collect::<FinancialResult<Vec<_>>>()?;
        if values.iter().all(Option::is_none) {
            return invalid("order risk reporting currency");
        }
        Ok(Self(values))
    }

    /// The least unit the accounts hold, what their exact margins have lost
    /// (None unless all have one) and the amounts behind their doubles.
    /// A currency without a balance cannot decide: it moved no money.
    fn scale<'a>(
        &self,
        accounts: impl Iterator<Item = &'a RiskUnitReportV1>,
    ) -> (f64, Option<f64>, f64) {
        let (mut quantum, mut gross) = (f64::INFINITY, 0.0);
        let mut lost = Some(0.0);
        for unit in accounts {
            lost = lost
                .zip(unit.exact_margin.as_ref())
                .map(|(sum, row)| sum + row.rounding());
            gross += unit.gross_exposure.unwrap_or(0.0).abs();
            let horizon = unit.liquidity.first().map(|row| row.horizon);
            for row in &unit.liquidity {
                let count = [row.available_count, row.reserved_count, row.locked_count]
                    .iter()
                    .fold(0.0_f64, |sum, count| sum.max((*count as f64).abs()));
                let held = count != 0.0 || row.due_outflow_count != 0 || row.settlement_pending;
                if Some(row.horizon) != horizon || !held {
                    continue;
                }
                if let Some(Some(value)) = self.0.get(row.currency.0 as usize) {
                    quantum = quantum.min(*value);
                    gross += count * value;
                }
            }
        }
        if quantum.is_infinite() {
            quantum = self.0.iter().flatten().copied().fold(quantum, f64::min);
        }
        (quantum, lost, gross)
    }

    pub(super) fn state<'a>(
        &self,
        accounts: impl Iterator<Item = &'a RiskUnitReportV1>,
        row: MarginGapV1,
    ) -> MarginV1 {
        let (quantum, lost, gross) = self.scale(accounts);
        let largest = row.margin.abs().max(row.collateral.abs());
        let rounding = lost.unwrap_or(2.0 * f64::EPSILON * (gross + largest));
        margin_state(row.gap, row.margin, row.collateral, quantum, rounding)
    }

    /// Evaluate `after` while preserving any rounding uncertainty already
    /// carried by `before` (for example, closing or reversing an averaged entry
    /// into a traded price books the rounded PnL into cash).
    pub(super) fn state_after<'a>(
        &self,
        before: impl Iterator<Item = &'a RiskUnitReportV1>,
        after: impl Iterator<Item = &'a RiskUnitReportV1>,
        row: MarginGapV1,
    ) -> MarginV1 {
        let (_, before_lost, _) = self.scale(before);
        let (quantum, after_lost, gross) = self.scale(after);
        let largest = row.margin.abs().max(row.collateral.abs());
        let rounding = match after_lost {
            Some(after_r) => after_r.max(before_lost.unwrap_or(0.0)),
            None => 2.0 * f64::EPSILON * (gross + largest),
        };
        margin_state(row.gap, row.margin, row.collateral, quantum, rounding)
    }

    /// Whether `a` exceeds `b` by more than rounding. `exact` is their
    /// difference when both come from exact margins.
    pub(super) fn above<'a>(
        &self,
        accounts: impl Iterator<Item = &'a RiskUnitReportV1>,
        a: f64,
        b: f64,
        exact: Option<f64>,
    ) -> bool {
        let (quantum, lost, gross) = self.scale(accounts);
        let money = tolerance(a, b).min(quantum * 0.5);
        match exact.zip(lost) {
            Some((growth, lost)) => growth > money.max(lost),
            None => {
                let largest = a.abs().max(b.abs());
                a > b + money.max(2.0 * f64::EPSILON * (gross + largest))
            }
        }
    }

    /// Whether the margin deficit of one account really grew. None when a
    /// value is missing.
    pub(in crate::account::carry::orders) fn worsened(
        &self,
        before: &RiskUnitReportV1,
        after: &RiskUnitReportV1,
    ) -> Option<bool> {
        let (old, new) = (unit_gaps(before)?, unit_gaps(after)?);
        Some(old.into_iter().zip(new).any(|(old, new)| {
            let was = self.state(std::iter::once(before), old);
            match self.state_after(std::iter::once(before), std::iter::once(after), new) {
                MarginV1::Funded => false,
                MarginV1::Unresolved => was == MarginV1::Funded,
                MarginV1::Short => {
                    let (new, old) = (new.gap, old.gap.max(0.0));
                    let units = [before, after];
                    let exact = units.iter().all(|unit| unit.exact_margin.is_some());
                    self.above(units.into_iter(), new, old, exact.then_some(new - old))
                }
            }
        }))
    }

    /// Whether any account, or the pool it belongs to, really lacks margin.
    pub(in crate::account::carry::orders) fn breached(
        &self,
        snapshot: &RiskSnapshotV1,
    ) -> FinancialResult<bool> {
        for pool in &snapshot.pools {
            if pool_is(snapshot, pool.pool_id, self, MarginV1::Short)? {
                return Ok(true);
            }
        }
        Ok(snapshot
            .units
            .iter()
            .filter(|unit| {
                let pooled = |pool: &RiskMarginPoolV1| pool.accounts.contains(&unit.account);
                !snapshot.pools.iter().any(pooled)
            })
            .any(|unit| self.unit_is(unit, MarginV1::Short)))
    }

    fn unit_is(&self, unit: &RiskUnitReportV1, state: MarginV1) -> bool {
        unit_gaps(unit).is_none_or(|rows| {
            rows.into_iter()
                .any(|row| self.state(std::iter::once(unit), row) == state)
        })
    }

    /// A missing or unresolved margin is never treated as funded.
    pub(super) fn has_deficit(&self, unit: &RiskUnitReportV1) -> bool {
        self.unit_is(unit, MarginV1::Short) || self.unit_is(unit, MarginV1::Unresolved)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn short(margin: f64, collateral: f64, quantum: f64, gross: f64) -> bool {
        let rounding = 2.0 * f64::EPSILON * (gross + margin.max(collateral));
        margin_state(margin - collateral, margin, collateral, quantum, rounding) == MarginV1::Short
    }

    #[test]
    fn rounding_is_forgiven_and_one_quantum_is_not() {
        // 2 x 99.1 against 1000 - 801.8: equal money, different last digits.
        assert!(!short(198.200_000_000_000_02, 198.2, 0.01, 0.0));
        assert!(short(198.21, 198.2, 0.01, 0.0));
        for quantum in [0.01, 1e-6, 1e-8] {
            for scale in [1.0, 1e3, 1e5] {
                assert!(
                    short(scale + quantum, scale, quantum, scale),
                    "{quantum} {scale}"
                );
                assert!(!short(scale, scale + quantum, quantum, scale));
            }
        }
        // At 2e9 one step of a double is 2.4e-7: a cent and a millionth still
        // count, equality at that spacing passes.
        assert!(short(2e9 + 0.01, 2e9, 0.01, 0.0));
        assert!(short(2e9 + 1e-6, 2e9, 1e-6, 0.0));
        assert!(!short(2e9 + 2.4e-7, 2e9, 1e-6, 0.0));
        assert!(!short(2e9 + 2.4e-7, 2e9, 1e-8, 0.0));
    }

    #[test]
    fn rounding_follows_the_amounts_behind_a_small_result() {
        // 29 495.48 of cash minus 29 277.90 of loss against 217.58 of margin.
        let collateral = 29_495.48 - 29_277.90;
        let margin = 217.58;
        let gap = f64::abs(margin - collateral);
        assert!(gap > 2.0 * f64::EPSILON * margin);
        assert!(!short(
            margin.max(collateral),
            margin.min(collateral),
            1e-13,
            29_495.48
        ));
        assert!(short(217.59, 217.58, 1e-13, 29_495.48));
    }

    #[test]
    fn state_after_and_transitions_retain_before_averaged_entry_rounding() {
        use super::super::policy::{UNRESOLVED_MARGIN, check_transition};
        use super::super::pool_admission::check_pool_transition;
        use quantbt_domain::{
            ids::{AccountId, CurrencyId, InstrumentId},
            quantity_contract::{DecimalQuantumV1, PriceDomain, RoundingMode},
        };
        use std::{collections::BTreeMap, sync::Arc};

        const PER_UNIT: i64 = 100_000_000;
        let a = AccountId(0);
        let b = AccountId(1);
        let usd = CurrencyId(0);
        let q = DecimalQuantumV1::new("0.00000001".parse().unwrap()).unwrap();
        let plan = Arc::new(FinancialPlanV1 {
            accounts: vec![a, b],
            currencies: vec![NativeCurrencySpecV1 {
                quantum: q,
                rounding: RoundingMode::HalfEven,
                principal_limit: 0,
            }],
            instruments: vec![FinancialInstrumentV1 {
                settlement: usd,
                quantity_quantum: q,
                multiplier: "1".parse().unwrap(),
                product: FinancialProductV1::Linear,
                price_domain: PriceDomain::Positive,
            }],
            maximum_operations: 64,
        });
        let price = |value: f64| {
            Some(FinancialPriceV1 {
                value,
                economic_at: 100,
                available_at: 100,
                revision: 1,
                maximum_age_ns: 1000,
            })
        };
        let make_req = |method: RiskMethodV1| RiskRequestV1 {
            version: 1,
            frame: FinancialValuationFrameV1 {
                as_of: 100,
                reporting_currency: usd,
                fx_to_reporting: vec![price(1.0)],
                instrument_marks: vec![price(100.0)],
                collateral_haircuts: vec![1.0],
                locked_collateral_eligible: vec![false],
                profile_revision: 1,
            },
            profiles: [a, b]
                .into_iter()
                .map(|account| RiskProfileV1 {
                    account,
                    profile_id: 10 + u64::from(account.0),
                    revision: 1,
                    effective_at: 100,
                    available_at: 100,
                    maximum_age_ns: 1000,
                    method: method.clone(),
                    collateral: vec![RiskCollateralScheduleV1 {
                        currency: usd,
                        mode: RiskTierModeV1::Marginal,
                        tiers: vec![RiskCollateralTierV1 {
                            upper_bound: None,
                            factor: 1.0,
                        }],
                        locked_eligible: false,
                    }],
                    margin: RiskMarginParametersV1 {
                        initial_rate: 0.2,
                        maintenance_rate: 0.05,
                        initial_floor: 0.0,
                        maintenance_floor: 0.0,
                        initial_addon: 0.0,
                        maintenance_addon: 0.0,
                    },
                })
                .collect(),
            scenarios: vec![],
            obligations: vec![],
            horizons: vec![100],
            commitments: vec![],
            planner: None,
            factor_bands: vec![],
        };
        let make_acct = |lots: i64, entry: f64, cash_a: i64| {
            let mut balances = BTreeMap::new();
            balances.insert(
                (a, usd),
                NativeBalanceV1 {
                    available: cash_a,
                    ..NativeBalanceV1::default()
                },
            );
            balances.insert((b, usd), NativeBalanceV1::default());
            let positions = BTreeMap::from([(
                (a, InstrumentId(0)),
                FinancialPositionV1 {
                    lots,
                    average_entry: entry,
                    realized_native_count: 0,
                },
            )]);
            FinancialAccountV1::new(
                plan.clone(),
                FinancialStateV1 {
                    balances,
                    positions,
                    reservations: BTreeMap::new(),
                    transfer_claims: BTreeMap::new(),
                },
                FinancialRetentionV1::Audit,
            )
            .unwrap()
        };

        // Long 3e7 @ 302/3 (excess cash -> Funded, yet carries exact_margin.rounding() > 1e-8)
        // reversing to Short 4e7 @ 100.0 (mark 100.0 -> IM = 800M, rounding == 0.0).
        let base_lots = 3 * 10_000_000_i64 * PER_UNIT;
        let rev_lots = -4 * 10_000_000_i64 * PER_UNIT;
        let need_cash = 800_000_000_i64 * PER_UNIT;

        for method in [RiskMethodV1::Gross, RiskMethodV1::CrossGross(7)] {
            let req = make_req(method.clone());
            let money = MoneyUnitsV1::new(&plan, &req.frame).unwrap();
            let before = assess_risk_v1(
                &make_acct(base_lots, 302.0 / 3.0, 2_000_000_000 * PER_UNIT),
                &req,
                &[],
            )
            .unwrap()
            .actual;
            assert!(
                before.units[0].exact_margin.as_ref().unwrap().rounding() > 1e-8,
                "before snapshot must carry averaged-entry rounding"
            );

            for (gap, want_state, want_ok) in [
                (-1_i64, MarginV1::Unresolved, false),
                (0_i64, MarginV1::Unresolved, false),
                (1_i64, MarginV1::Unresolved, false),
                (10_000_i64, MarginV1::Short, false),
                (-10_000_i64, MarginV1::Funded, true),
            ] {
                // gap = margin - collateral, so cash = need_cash - gap
                let after = assess_risk_v1(&make_acct(rev_lots, 100.0, need_cash - gap), &req, &[])
                    .unwrap()
                    .actual;
                if gap.abs() <= 1 {
                    assert_eq!(
                        after.units[0].exact_margin.as_ref().unwrap().rounding(),
                        0.0
                    );
                } else if let Some(exact) = after.units[0].exact_margin.as_ref() {
                    assert_eq!(exact.rounding(), 0.0);
                }
                let [after_im, _] = unit_gaps(&after.units[0]).unwrap();
                assert_eq!(
                    money.state_after(
                        std::iter::once(&before.units[0]),
                        std::iter::once(&after.units[0]),
                        after_im,
                    ),
                    want_state,
                    "{method:?} gap={gap}"
                );
                let res = match method {
                    RiskMethodV1::Gross => check_transition(&before, &after, Some(a), &money),
                    RiskMethodV1::CrossGross(id) => {
                        check_pool_transition(&before, &after, id, &money)
                    }
                    _ => unreachable!(),
                };
                if want_ok {
                    assert!(res.is_ok(), "{method:?} gap={gap}: {res:?}");
                } else if want_state == MarginV1::Unresolved {
                    assert_eq!(res, Err(FinancialErrorV1::InvalidInput(UNRESOLVED_MARGIN)));
                } else {
                    assert!(res.is_err(), "{method:?} gap={gap} must reject as Short");
                }
            }
        }
    }
}
