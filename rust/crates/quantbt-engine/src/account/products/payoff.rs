//! Shared existing product payoff and native rounding; no correction-side formula.
use super::*;
use crate::account::native_currency::*;
use quantbt_domain::quantity_contract::ExactDecimalV1;

pub(super) fn settlement_count(
    d: &FinancialInstrumentV1,
    p: &ProductProfileV1,
    lots: i64,
    basis: Option<&CostBasisV1>,
    fixing: ExactDecimalV1,
    close: bool,
    spec: &NativeCurrencySpecV1,
) -> FinancialResult<i64> {
    let (false, Some(basis)) = (lots == 0, basis) else {
        return Ok(0);
    };
    let price = Fraction::decimal(fixing);
    if !(close && p.kind.option()) {
        return basis.realized_count(d, spec, spec.rounding, lots, &price);
    }
    let strike = Fraction::decimal(p.strike);
    let intrinsic = if p.kind.call() {
        price.minus(&strike)
    } else {
        strike.minus(&price)
    }
    .or_zero();
    let payoff = if p.kind.inverse_option() {
        intrinsic.times(&price.inverted()?)
    } else {
        intrinsic
    };
    if d.product == FinancialProductV1::Premium {
        cash_count(d, spec, spec.rounding, lots, &payoff)
    } else {
        basis.gain_count(d, spec, lots, &payoff)
    }
}
