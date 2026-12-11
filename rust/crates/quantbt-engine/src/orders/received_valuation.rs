//! Actor-known valuation input only, never execution or cash authority.
//! Numerical failures mean report uncertainty, not zero or spendable money.

use super::ReceivedProjectionV1;
use crate::account::native_currency::{
    FinancialErrorV1, FinancialInstrumentV1, FinancialPlanV1, FinancialPositionV1,
    FinancialProductV1, FinancialResult, FinancialStateV1, NativeBalanceV1, PositionKeyV1,
    decimal_float, split_position_key_v1,
};
use std::collections::BTreeMap;

fn uncertainty() -> FinancialErrorV1 {
    FinancialErrorV1::InvalidInput("received valuation numerical uncertainty")
}

#[derive(Default)]
struct Compensated {
    sum: f64,
    correction: f64,
}

impl Compensated {
    fn add(&mut self, value: f64) -> FinancialResult<()> {
        let next = self.sum + value;
        let error = if self.sum.abs() >= value.abs() {
            (self.sum - next) + value
        } else {
            (value - next) + self.sum
        };
        self.correction += error;
        self.sum = next;
        self.value().map(|_| ())
    }

    fn value(&self) -> FinancialResult<f64> {
        let value = self.sum + self.correction;
        if !self.sum.is_finite() || !self.correction.is_finite() || !value.is_finite() {
            return Err(uncertainty());
        }
        Ok(value)
    }
}

fn definition(
    plan: &FinancialPlanV1,
    key: PositionKeyV1,
) -> FinancialResult<&FinancialInstrumentV1> {
    let (account, instrument, _) = split_position_key_v1(key)?;
    if !plan.accounts.contains(&account) {
        return Err(FinancialErrorV1::UnknownAccount);
    }
    let definition = plan
        .instruments
        .get(instrument.0 as usize)
        .ok_or(FinancialErrorV1::UnknownInstrument)?;
    if definition.settlement.0 as usize >= plan.currencies.len() {
        return Err(FinancialErrorV1::UnknownCurrency);
    }
    Ok(definition)
}

fn quantity(definition: &FinancialInstrumentV1, lots: i64) -> FinancialResult<f64> {
    if lots.unsigned_abs() > 9_007_199_254_740_991 {
        return Err(uncertainty());
    }
    let q = decimal_float(definition.quantity_quantum.amount(lots)?)?;
    if !q.is_finite() || (lots != 0 && (q == 0.0 || q.signum() != (lots as f64).signum())) {
        return Err(uncertainty());
    }
    Ok(q)
}

fn position_basis(
    definition: &FinancialInstrumentV1,
    position: FinancialPositionV1,
) -> FinancialResult<f64> {
    let q = quantity(definition, position.lots)?;
    let entry = position.average_entry;
    if !entry.is_finite()
        || (position.lots == 0 && entry != 0.0)
        || (position.lots != 0
            && (!definition.accepts_price(entry)
                || (definition.product == FinancialProductV1::Inverse && entry <= 0.0)))
    {
        return Err(uncertainty());
    }
    if position.lots == 0 {
        return Ok(0.0);
    }
    let basis = match definition.product {
        FinancialProductV1::Linear | FinancialProductV1::Premium => q * entry,
        FinancialProductV1::Inverse => q / entry,
    };
    if !basis.is_finite() || (basis == 0.0 && entry != 0.0) {
        return Err(uncertainty());
    }
    Ok(basis)
}

#[derive(Default)]
struct KnownPosition {
    basis: Compensated,
    lots: i128,
    realized: i128,
}

impl KnownPosition {
    fn include(
        &mut self,
        definition: &FinancialInstrumentV1,
        position: FinancialPositionV1,
        sign: i128,
    ) -> FinancialResult<()> {
        self.basis
            .add(position_basis(definition, position)? * sign as f64)?;
        self.lots = self
            .lots
            .checked_add(i128::from(position.lots) * sign)
            .ok_or(FinancialErrorV1::Overflow)?;
        self.realized = self
            .realized
            .checked_add(i128::from(position.realized_native_count) * sign)
            .ok_or(FinancialErrorV1::Overflow)?;
        Ok(())
    }
}

impl ReceivedProjectionV1 {
    /// Fold received before/after facts, not fills, fees, PnL or physical history.
    /// Errors must remain visible as uncertainty to the actor-risk caller.
    pub(crate) fn valuation_snapshot(
        &self,
        opening: &FinancialStateV1,
        plan: &FinancialPlanV1,
    ) -> FinancialResult<FinancialStateV1> {
        let mut balances = BTreeMap::new();
        for (&key, fields) in &self.balances {
            if !plan.accounts.contains(&key.0) {
                return Err(FinancialErrorV1::UnknownAccount);
            }
            if key.1.0 as usize >= plan.currencies.len() {
                return Err(FinancialErrorV1::UnknownCurrency);
            }
            let mut counts = [0_i64; 7];
            for (count, &wide) in counts.iter_mut().zip(fields) {
                *count = i64::try_from(wide).map_err(|_| FinancialErrorV1::Overflow)?;
            }
            let [
                available,
                reserved,
                locked,
                principal,
                interest,
                receivable,
                payable,
            ] = counts;
            balances.insert(
                key,
                NativeBalanceV1 {
                    available,
                    reserved,
                    locked,
                    principal,
                    interest,
                    receivable,
                    payable,
                },
            );
        }
        let mut known: BTreeMap<PositionKeyV1, KnownPosition> = BTreeMap::new();
        for (&key, &position) in &opening.positions {
            known
                .entry(key)
                .or_default()
                .include(definition(plan, key)?, position, 1)?;
        }
        // BTreeMap report-ID order is independent of receipt order. Add both
        // signed endpoints separately so compensation retains small deltas.
        for report in self.delivered.values() {
            for effect in &report.effects.positions {
                let definition = definition(plan, effect.key)?;
                let position = known.entry(effect.key).or_default();
                position.include(definition, effect.before, -1)?;
                position.include(definition, effect.after, 1)?;
            }
        }
        let mut positions = BTreeMap::new();
        for (&key, &wide) in &self.positions {
            let lots = i64::try_from(wide).map_err(|_| FinancialErrorV1::Overflow)?;
            let definition = definition(plan, key)?;
            let q = quantity(definition, lots)?;
            let position = known.remove(&key).ok_or_else(uncertainty)?;
            if position.lots != wide {
                return Err(uncertainty());
            }
            let basis = position.basis.value()?;
            let average_entry = if lots == 0 {
                if basis != 0.0 {
                    return Err(uncertainty());
                }
                0.0
            } else {
                let average = match definition.product {
                    FinancialProductV1::Linear | FinancialProductV1::Premium => basis / q,
                    FinancialProductV1::Inverse => q / basis,
                };
                if !definition.accepts_price(average)
                    || (average == 0.0 && basis != 0.0)
                    || (definition.product == FinancialProductV1::Inverse && average <= 0.0)
                {
                    return Err(uncertainty());
                }
                average
            };
            positions.insert(
                key,
                FinancialPositionV1 {
                    lots,
                    average_entry,
                    realized_native_count: i64::try_from(position.realized)
                        .map_err(|_| FinancialErrorV1::Overflow)?,
                },
            );
        }
        if !known.is_empty() {
            return Err(uncertainty());
        }
        // Custody, debt and claims already reside in the seven balance facts.
        // Empty indexes are valuation-only, never proof of spendable resources.
        Ok(FinancialStateV1 {
            balances,
            positions,
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        })
    }
}

#[cfg(test)]
mod tests {
    use super::super::ReceivedFinancialFactV1;
    use super::*;
    use crate::account::native_currency::{
        FinancialBalanceEffectV1, FinancialEffectsV1, FinancialPositionEffectV1,
        FinancialReservationV1, FinancialTransferClaimV1, NativeCurrencySpecV1, ResourceAmountV1,
    };
    use quantbt_domain::{
        ids::{AccountId, CurrencyId, InstrumentId},
        quantity_contract::{DecimalQuantumV1, PriceDomain, RoundingMode},
    };

    fn key() -> PositionKeyV1 {
        (AccountId(0), InstrumentId(0))
    }
    fn position(lots: i64, average_entry: f64) -> FinancialPositionV1 {
        FinancialPositionV1 {
            lots,
            average_entry,
            realized_native_count: 0,
        }
    }
    fn fixture(product: FinancialProductV1) -> (FinancialPlanV1, FinancialStateV1) {
        let quantum = DecimalQuantumV1::new("0.5".parse().unwrap()).unwrap();
        (
            FinancialPlanV1 {
                accounts: vec![AccountId(0)],
                currencies: vec![NativeCurrencySpecV1 {
                    quantum,
                    rounding: RoundingMode::HalfEven,
                    principal_limit: 0,
                }],
                instruments: vec![FinancialInstrumentV1 {
                    settlement: CurrencyId(0),
                    quantity_quantum: quantum,
                    multiplier: "1".parse().unwrap(),
                    product,
                    price_domain: PriceDomain::Positive,
                }],
                maximum_operations: 32,
            },
            FinancialStateV1 {
                balances: BTreeMap::from([(
                    (AccountId(0), CurrencyId(0)),
                    NativeBalanceV1 {
                        available: 100,
                        reserved: 11,
                        locked: 7,
                        principal: 3,
                        interest: 2,
                        receivable: 5,
                        payable: 13,
                    },
                )]),
                positions: BTreeMap::from([(key(), position(4, 100.0))]),
                reservations: BTreeMap::new(),
                transfer_claims: BTreeMap::new(),
            },
        )
    }
    fn fact(
        id: u64,
        before: FinancialPositionV1,
        after: FinancialPositionV1,
    ) -> ReceivedFinancialFactV1 {
        ReceivedFinancialFactV1 {
            report_id: id,
            economic_at: 1,
            available_at: 1,
            received_at: id as i64 + 10,
            effects: FinancialEffectsV1 {
                balances: Vec::new(),
                positions: vec![FinancialPositionEffectV1 {
                    key: key(),
                    before,
                    after,
                }],
            },
        }
    }
    fn assert_position(state: &FinancialStateV1, lots: i64, average: f64) {
        assert_eq!(state.positions[&key()].lots, lots);
        assert!((state.positions[&key()].average_entry - average).abs() < 1e-10);
    }

    #[test]
    fn opening_linear_inverse_and_premium_preserve_basis_and_all_balance_fields() {
        for product in [
            FinancialProductV1::Linear,
            FinancialProductV1::Inverse,
            FinancialProductV1::Premium,
        ] {
            let (plan, mut opening) = fixture(product);
            for lots in [-4, 4] {
                opening.positions.insert(key(), position(lots, 100.0));
                let view = ReceivedProjectionV1::new(&opening, 0, 32).unwrap();
                assert_eq!(view.valuation_snapshot(&opening, &plan).unwrap(), opening);
            }
        }
    }

    #[test]
    fn flat_quantity_with_unreceived_basis_is_uncertain_until_prefix_arrives() {
        let (plan, mut opening) = fixture(FinancialProductV1::Linear);
        opening.positions.insert(key(), position(2, 100.0));
        let mut view = ReceivedProjectionV1::new(&opening, 0, 32).unwrap();
        // Physical increase 1@100 -> 2@150 is not received. A later reduction
        // 2@150 -> 1@150 arrives first: known qty is zero but basis is not.
        view.deliver(fact(2, position(4, 150.0), position(2, 150.0)), 12)
            .unwrap();
        assert_eq!(view.positions[&key()], 0);
        assert_eq!(view.valuation_snapshot(&opening, &plan), Err(uncertainty()));
        view.deliver(fact(1, position(2, 100.0), position(4, 150.0)), 13)
            .unwrap();
        assert_position(&view.valuation_snapshot(&opening, &plan).unwrap(), 2, 150.0);
    }

    #[test]
    fn valuation_only_indexes_are_empty_without_releasing_balance_custody() {
        let (plan, mut opening) = fixture(FinancialProductV1::Linear);
        let amount = ResourceAmountV1 {
            currency: CurrencyId(0),
            count: 5,
        };
        opening.reservations.insert(
            1,
            FinancialReservationV1 {
                id: 1,
                account: AccountId(0),
                parent_id: 1,
                package_id: 1,
                remaining: vec![amount],
            },
        );
        opening.transfer_claims.insert(
            2,
            FinancialTransferClaimV1 {
                claim_id: 2,
                from: AccountId(0),
                to: AccountId(0),
                amount,
            },
        );
        let view = ReceivedProjectionV1::new(&opening, 0, 32).unwrap();
        let snapshot = view.valuation_snapshot(&opening, &plan).unwrap();
        assert_eq!(snapshot.balances, opening.balances);
        assert_eq!(snapshot.positions, opening.positions);
        assert!(snapshot.reservations.is_empty() && snapshot.transfer_claims.is_empty());
    }

    #[test]
    fn out_of_order_deltas_do_not_import_unreceived_before_positions() {
        for (product, partial_average) in [
            (FinancialProductV1::Linear, 160.0),
            (FinancialProductV1::Inverse, 200.0),
        ] {
            let (plan, mut opening) = fixture(product);
            opening.positions.clear();
            let mut view = ReceivedProjectionV1::new(&opening, 0, 32).unwrap();
            let first = fact(1, position(0, 0.0), position(4, 100.0));
            let second = fact(2, position(4, 100.0), position(6, 120.0));
            view.deliver(second.clone(), 12).unwrap();
            assert_position(
                &view.valuation_snapshot(&opening, &plan).unwrap(),
                2,
                partial_average,
            );
            view.deliver(first.clone(), 13).unwrap();
            let snapshot = view.valuation_snapshot(&opening, &plan).unwrap();
            assert_position(&snapshot, 6, 120.0);
            let mut ordered = ReceivedProjectionV1::new(&opening, 0, 32).unwrap();
            ordered.deliver(first, 11).unwrap();
            ordered.deliver(second, 13).unwrap();
            assert_eq!(
                ordered.valuation_snapshot(&opening, &plan).unwrap(),
                snapshot
            );
        }
    }

    #[test]
    fn late_correction_folds_basis_cash_and_attribution_only_when_received() {
        for product in [FinancialProductV1::Linear, FinancialProductV1::Inverse] {
            let (plan, opening) = fixture(product);
            let mut view = ReceivedProjectionV1::new(&opening, 0, 32).unwrap();
            let mut after = position(4, 125.0);
            after.realized_native_count = -17;
            let mut correction = fact(3, opening.positions[&key()], after);
            let balance_key = (AccountId(0), CurrencyId(0));
            let before = opening.balances[&balance_key];
            let cash = NativeBalanceV1 {
                available: 83,
                ..before
            };
            correction.effects.balances.push(FinancialBalanceEffectV1 {
                key: balance_key,
                before,
                after: cash,
            });
            assert!(view.deliver(correction.clone(), 12).is_err());
            assert_eq!(view.valuation_snapshot(&opening, &plan).unwrap(), opening);
            view.deliver(correction, 13).unwrap();
            let snapshot = view.valuation_snapshot(&opening, &plan).unwrap();
            assert_position(&snapshot, 4, 125.0);
            assert_eq!(snapshot.positions[&key()].realized_native_count, -17);
            assert_eq!(snapshot.balances[&balance_key], cash);
        }
    }

    #[test]
    fn future_unreceived_report_mutations_are_absent() {
        let (plan, opening) = fixture(FinancialProductV1::Linear);
        let mut view = ReceivedProjectionV1::new(&opening, 0, 32).unwrap();
        let snapshot = view.valuation_snapshot(&opening, &plan).unwrap();
        for average in [1.0, 1e200, f64::NAN] {
            let future = fact(99, opening.positions[&key()], position(900, average));
            assert!(view.deliver(future, 12).is_err());
            assert_eq!(view.valuation_snapshot(&opening, &plan).unwrap(), snapshot);
        }
    }

    #[test]
    fn compensation_retains_small_received_basis_between_large_endpoints() {
        for (product, entry) in [
            (FinancialProductV1::Linear, 1e16),
            (FinancialProductV1::Inverse, 1e-16),
        ] {
            let (plan, mut opening) = fixture(product);
            opening.positions.insert(key(), position(2, entry));
            let mut view = ReceivedProjectionV1::new(&opening, 0, 32).unwrap();
            view.deliver(fact(2, position(2, entry), position(0, 0.0)), 12)
                .unwrap();
            view.deliver(fact(1, position(0, 0.0), position(2, 1.0)), 13)
                .unwrap();
            assert_position(&view.valuation_snapshot(&opening, &plan).unwrap(), 2, 1.0);
        }
    }

    #[test]
    fn invalid_or_missing_numerical_state_is_not_sanitized() {
        let (plan, mut opening) = fixture(FinancialProductV1::Inverse);
        for bad in [
            position(1, 0.0),
            position(1, -1.0),
            position(1, f64::NAN),
            position(1, f64::INFINITY),
            position(0, 1.0),
            position(i64::MAX, 1.0),
        ] {
            opening.positions.insert(key(), bad);
            let view = ReceivedProjectionV1::new(&opening, 0, 32).unwrap();
            assert!(view.valuation_snapshot(&opening, &plan).is_err());
        }
        opening.positions.insert(key(), position(0, 0.0));
        let mut view = ReceivedProjectionV1::new(&opening, 0, 32).unwrap();
        assert_position(&view.valuation_snapshot(&opening, &plan).unwrap(), 0, 0.0);
        view.positions.insert(key(), 1);
        assert!(view.valuation_snapshot(&opening, &plan).is_err());
        view.positions.insert(key(), i128::from(i64::MAX) + 1);
        assert_eq!(
            view.valuation_snapshot(&opening, &plan),
            Err(FinancialErrorV1::Overflow)
        );
        view.positions.insert(key(), 0);
        for field in 0..7 {
            let balance = view
                .balances
                .get_mut(&(AccountId(0), CurrencyId(0)))
                .unwrap();
            let saved = balance[field];
            balance[field] = i128::from(i64::MAX) + 1;
            assert_eq!(
                view.valuation_snapshot(&opening, &plan),
                Err(FinancialErrorV1::Overflow)
            );
            view.balances
                .get_mut(&(AccountId(0), CurrencyId(0)))
                .unwrap()[field] = saved;
        }
    }
}
