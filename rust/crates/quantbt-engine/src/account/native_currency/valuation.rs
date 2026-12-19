//! Read-only full-value valuation. Missing/stale prices are not zero, and risk
//! haircuts never mutate the economic ledger or its PnL.
use super::{transaction::FinancialAccountV1, types::*};
use crate::account::finite_sum::FiniteSum;
use quantbt_domain::ids::{AccountId, CurrencyId, InstrumentId};
use std::collections::BTreeMap;

#[derive(Clone, Copy, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FinancialPriceV1 {
    pub value: f64,
    pub economic_at: i64,
    pub available_at: i64,
    pub revision: u64,
    pub maximum_age_ns: i64,
}
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FinancialValuationFrameV1 {
    pub as_of: i64,
    pub reporting_currency: CurrencyId,
    pub fx_to_reporting: Vec<Option<FinancialPriceV1>>,
    pub instrument_marks: Vec<Option<FinancialPriceV1>>,
    pub collateral_haircuts: Vec<f64>,
    pub locked_collateral_eligible: Vec<bool>,
    pub profile_revision: u64,
}
#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum FinancialValuationIssueV1 {
    MissingFx(CurrencyId),
    StaleFx(CurrencyId),
    UnavailableFx(CurrencyId),
    MissingMark(InstrumentId),
    StaleMark(InstrumentId),
    UnavailableMark(InstrumentId),
}
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct NativeExposureV1 {
    pub account: AccountId,
    pub currency: CurrencyId,
    pub owned: f64,
    pub net_actual: f64,
    pub available: f64,
    pub reserved: f64,
    pub locked: f64,
    pub principal: f64,
    pub interest: f64,
    pub receivable: f64,
    pub payable: f64,
}
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct PositionExposureV1 {
    pub key: PositionKeyV1,
    pub quantity: f64,
    pub multiplier_units: f64,
    pub economic_value_native: Option<f64>,
    pub settlement: CurrencyId,
}
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FinancialValuationV1 {
    pub as_of: i64,
    pub reporting_currency: CurrencyId,
    pub nav: Option<f64>,
    pub collateral_adjusted_value: Option<f64>,
    pub accounts: BTreeMap<AccountId, Option<f64>>,
    pub exposures: Vec<NativeExposureV1>,
    pub positions: Vec<PositionExposureV1>,
    pub issues: Vec<FinancialValuationIssueV1>,
}

#[derive(Clone, PartialEq, serde::Serialize, serde::Deserialize)]
struct BalanceValueKey {
    balance: NativeBalanceV1,
    fx: FinancialPriceV1,
    haircut: f64,
    locked: bool,
    profile: u64,
}
#[derive(Clone, PartialEq, serde::Serialize, serde::Deserialize)]
struct PositionValueKey {
    position: FinancialPositionV1,
    mark: FinancialPriceV1,
    fx: FinancialPriceV1,
    profile: u64,
}
#[derive(Clone, Default, serde::Serialize, serde::Deserialize)]
pub struct FinancialValuationCacheV1 {
    balances: BTreeMap<BalanceKeyV1, (BalanceValueKey, (f64, f64))>,
    positions: BTreeMap<PositionKeyV1, (PositionValueKey, f64)>,
    owner: Option<u64>,
    pub cache_hits: u64,
    pub recomputations: u64,
}

impl FinancialValuationCacheV1 {
    pub(crate) fn rebind_checkpoint_owner(&mut self, owner: u64) {
        self.owner = Some(owner);
    }
}

impl FinancialAccountV1 {
    pub fn full_valuation(
        &self,
        frame: &FinancialValuationFrameV1,
    ) -> FinancialResult<FinancialValuationV1> {
        self.value(frame, &mut FinancialValuationCacheV1::default())
    }
    pub fn value(
        &self,
        frame: &FinancialValuationFrameV1,
        cache: &mut FinancialValuationCacheV1,
    ) -> FinancialResult<FinancialValuationV1> {
        self.value_with_ledger_frontier(frame, cache, frame.as_of)
    }

    pub(crate) fn value_on_modeled_bar(
        &self,
        frame: &FinancialValuationFrameV1,
        seal_at: i64,
    ) -> FinancialResult<FinancialValuationV1> {
        if frame.as_of > seal_at {
            return Err(FinancialErrorV1::InvalidInput(
                "modeled valuation after seal",
            ));
        }
        // The agenda installs facts in cursor order. Operations it executes can
        // already carry the close clock while prices still use the cursor clock.
        self.value_with_ledger_frontier(frame, &mut FinancialValuationCacheV1::default(), seal_at)
    }

    fn value_with_ledger_frontier(
        &self,
        frame: &FinancialValuationFrameV1,
        cache: &mut FinancialValuationCacheV1,
        ledger_through: i64,
    ) -> FinancialResult<FinancialValuationV1> {
        let n = self.plan.currencies.len();
        if self.last_available_at.is_some_and(|ts| ts > ledger_through) {
            return Err(FinancialErrorV1::InvalidInput(
                "valuation before committed knowledge frontier",
            ));
        }
        if frame.fx_to_reporting.len() != n
            || frame.collateral_haircuts.len() != n
            || frame.locked_collateral_eligible.len() != n
            || frame.instrument_marks.len() != self.plan.instruments.len()
            || frame.reporting_currency.0 as usize >= n
            || frame
                .collateral_haircuts
                .iter()
                .any(|v| !v.is_finite() || !(0.0..=1.0).contains(v))
        {
            return Err(FinancialErrorV1::InvalidInput(
                "valuation dimensions/profile",
            ));
        }
        for price in frame
            .fx_to_reporting
            .iter()
            .chain(frame.instrument_marks.iter())
            .flatten()
        {
            if !price.value.is_finite() || price.maximum_age_ns < 0 {
                return Err(FinancialErrorV1::InvalidInput("valuation price"));
            }
        }
        if frame
            .fx_to_reporting
            .iter()
            .flatten()
            .any(|p| p.value <= 0.0)
            || frame.fx_to_reporting[frame.reporting_currency.0 as usize]
                .is_some_and(|p| p.value != 1.0)
        {
            return Err(FinancialErrorV1::InvalidInput("FX numeraire"));
        }
        if cache.owner != Some(self.owner) {
            cache.balances.clear();
            cache.positions.clear();
            cache.owner = Some(self.owner);
        }
        let mut issues = Vec::new();
        let mut accounts: BTreeMap<_, _> = self
            .plan
            .accounts
            .iter()
            .map(|id| (*id, Some(FiniteSum::default())))
            .collect();
        let mut collateral = FiniteSum::default();
        let mut exposures = Vec::new();
        let mut positions = Vec::new();
        for (&key, &balance) in &self.state.balances {
            let spec = &self.plan.currencies[key.1.0 as usize];
            let net = native_float(spec, balance.net()?)?;
            let owned = native_float(spec, balance.owned()?)?;
            exposures.push(NativeExposureV1 {
                account: key.0,
                currency: key.1,
                owned,
                net_actual: net,
                available: native_float(spec, balance.available)?,
                reserved: native_float(spec, balance.reserved)?,
                locked: native_float(spec, balance.locked)?,
                principal: native_float(spec, balance.principal)?,
                interest: native_float(spec, balance.interest)?,
                receivable: native_float(spec, balance.receivable)?,
                payable: native_float(spec, balance.payable)?,
            });
            if balance.fields().iter().all(|v| *v == 0) {
                continue;
            }
            let currency = key.1;
            let Some(fx) = eligible(
                frame.fx_to_reporting[currency.0 as usize],
                frame.as_of,
                FinancialValuationIssueV1::MissingFx(currency),
                FinancialValuationIssueV1::StaleFx(currency),
                FinancialValuationIssueV1::UnavailableFx(currency),
                &mut issues,
            ) else {
                accounts.insert(key.0, None);
                continue;
            };
            let haircut = frame.collateral_haircuts[currency.0 as usize];
            let locked = frame.locked_collateral_eligible[currency.0 as usize];
            let fingerprint = BalanceValueKey {
                balance,
                fx,
                haircut,
                locked,
                profile: frame.profile_revision,
            };
            let amounts = if let Some((_, values)) = cache
                .balances
                .get(&key)
                .filter(|(old, _)| *old == fingerprint)
            {
                cache.cache_hits += 1;
                *values
            } else {
                // Haircuts apply to positive custody only. Never offset an
                // overdraft against held assets before discounting them.
                let positive = native_float(
                    spec,
                    add(balance.available.max(0), balance.reserved.max(0))?,
                )? + if locked {
                    native_float(spec, balance.locked.max(0))?
                } else {
                    0.0
                };
                let negative = native_float(spec, balance.available.min(0))?
                    + native_float(spec, balance.reserved.min(0))?
                    + native_float(spec, balance.locked.min(0))?;
                let liabilities = native_float(spec, balance.principal)?
                    + native_float(spec, balance.interest)?
                    + native_float(spec, balance.payable)?;
                let risk = (positive * haircut + negative - liabilities) * fx.value;
                let values = (net * fx.value, risk);
                cache.balances.insert(key, (fingerprint, values));
                cache.recomputations += 1;
                values
            };
            add_account(&mut accounts, key.0, amounts.0)?;
            collateral.add(amounts.1)?;
        }
        for (&key, &position) in &self.state.positions {
            if position.lots == 0 {
                continue;
            }
            let (_, instrument, _) = split_position_key_v1(key)?;
            let definition = &self.plan.instruments[instrument.0 as usize];
            let quantity = decimal_float(definition.quantity_quantum.amount(position.lots)?)?;
            let multiplier = decimal_float(definition.multiplier)?;
            let mark = eligible(
                frame.instrument_marks[instrument.0 as usize],
                frame.as_of,
                FinancialValuationIssueV1::MissingMark(instrument),
                FinancialValuationIssueV1::StaleMark(instrument),
                FinancialValuationIssueV1::UnavailableMark(instrument),
                &mut issues,
            );
            let currency = definition.settlement;
            let fx = eligible(
                frame.fx_to_reporting[currency.0 as usize],
                frame.as_of,
                FinancialValuationIssueV1::MissingFx(currency),
                FinancialValuationIssueV1::StaleFx(currency),
                FinancialValuationIssueV1::UnavailableFx(currency),
                &mut issues,
            );
            let native = mark.map(|mark| {
                quantity
                    * multiplier
                    * match definition.product {
                        FinancialProductV1::Linear => mark.value - position.average_entry,
                        FinancialProductV1::Premium => mark.value,
                        FinancialProductV1::Inverse => {
                            1.0 / position.average_entry - 1.0 / mark.value
                        }
                    }
            });
            positions.push(PositionExposureV1 {
                key,
                quantity,
                multiplier_units: quantity * multiplier,
                economic_value_native: native,
                settlement: currency,
            });
            let (Some(mark), Some(fx)) = (mark, fx) else {
                accounts.insert(key.0, None);
                continue;
            };
            let valid = definition.accepts_price(mark.value);
            if !valid {
                return Err(FinancialErrorV1::InvalidInput("mark domain"));
            }
            let fingerprint = PositionValueKey {
                position,
                mark,
                fx,
                profile: frame.profile_revision,
            };
            let value = if let Some((_, value)) = cache
                .positions
                .get(&key)
                .filter(|(old, _)| *old == fingerprint)
            {
                cache.cache_hits += 1;
                *value
            } else {
                let value = native.ok_or(FinancialErrorV1::Overflow)? * fx.value;
                cache.positions.insert(key, (fingerprint, value));
                cache.recomputations += 1;
                value
            };
            add_account(&mut accounts, key.0, value)?;
            collateral.add(value)?;
        }
        let nav = if accounts.values().all(Option::is_some) {
            let mut total = FiniteSum::default();
            for value in accounts.values().copied().flatten() {
                total.merge(value)?;
            }
            Some(total.value()?)
        } else {
            None
        };
        let collateral = collateral.value()?;
        let accounts = accounts
            .into_iter()
            .map(|(id, value)| Ok((id, value.map(FiniteSum::value).transpose()?)))
            .collect::<FinancialResult<_>>()?;
        Ok(FinancialValuationV1 {
            as_of: frame.as_of,
            reporting_currency: frame.reporting_currency,
            nav,
            collateral_adjusted_value: nav.map(|_| collateral),
            accounts,
            exposures,
            positions,
            issues,
        })
    }
}

fn eligible(
    price: Option<FinancialPriceV1>,
    now: i64,
    missing: FinancialValuationIssueV1,
    stale: FinancialValuationIssueV1,
    unavailable: FinancialValuationIssueV1,
    issues: &mut Vec<FinancialValuationIssueV1>,
) -> Option<FinancialPriceV1> {
    let Some(price) = price else {
        issues.push(missing);
        return None;
    };
    if price.available_at > now || price.economic_at > now {
        issues.push(unavailable);
        return None;
    }
    if i128::from(now) - i128::from(price.economic_at) > i128::from(price.maximum_age_ns) {
        issues.push(stale);
        return None;
    }
    Some(price)
}
fn add_account(
    accounts: &mut BTreeMap<AccountId, Option<FiniteSum>>,
    account: AccountId,
    value: f64,
) -> FinancialResult<()> {
    if !value.is_finite() {
        return Err(FinancialErrorV1::Overflow);
    }
    if let Some(Some(total)) = accounts.get_mut(&account) {
        total.add(value)?;
    }
    Ok(())
}
