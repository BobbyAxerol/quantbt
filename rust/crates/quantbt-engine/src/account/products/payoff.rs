//! Shared existing product payoff and native rounding; no correction-side formula.
use super::*;
use crate::account::native_currency::*;
use quantbt_domain::quantity_contract::ExactDecimalV1;

pub(super) fn settlement_count(
    d: &FinancialInstrumentV1,
    p: &ProductProfileV1,
    pos: FinancialPositionV1,
    fixing: ExactDecimalV1,
    close: bool,
    spec: &NativeCurrencySpecV1,
) -> FinancialResult<i64> {
    let quantity = decimal_float(d.quantity_quantum.amount(pos.lots)?)?;
    let m = decimal_float(d.multiplier)?;
    let price = decimal_float(fixing)?;
    let value_per_unit = if close && p.kind.option() {
        let strike = decimal_float(p.strike)?;
        let intrinsic = if p.kind.call() {
            (price - strike).max(0.0)
        } else {
            (strike - price).max(0.0)
        };
        let payoff = if p.kind.inverse_option() {
            intrinsic / price
        } else {
            intrinsic
        };
        if d.product == FinancialProductV1::Premium {
            payoff
        } else {
            payoff - pos.average_entry
        }
    } else if d.product == FinancialProductV1::Inverse {
        1.0 / pos.average_entry - 1.0 / price
    } else {
        price - pos.average_entry
    };
    let count = if pos.lots == 0 {
        0
    } else {
        book_float(spec, quantity * m * value_per_unit)?
    };
    Ok(count)
}
