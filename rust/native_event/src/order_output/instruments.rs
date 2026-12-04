//! Binding metadata only: exact decimals are coefficient * 10^(-scale), without
//! price/fee arithmetic. Coefficients outside i64 have false validity, never a
//! wrapped or floating substitute. Keys u32/4 distinguish Spot from Position;
//! limits i64/5, quantum coefficients i64/2 and scales u32/2 share schema order.
//! Fee-rule rows join by symbol and carry role/basis u8/2, native currency u32/1,
//! rate coefficient/minimum i64/2 with masks, and rate scale u32/1.

use super::{ArraySchema, codes, narrow, optional, schema};
use quantbt_engine::orders::{budget_v1::OrderFeeRuleV1, execution_v1::*};

const KEYS: &[&str] = &["symbol", "base", "quote", "instrument"];
const COUNTS: &[&str] = &[
    "minimum_lots",
    "maximum_lots",
    "minimum_quote_notional_count",
    "lower_price_ticks",
    "upper_price_ticks",
];
const QUANTA: &[&str] = &["price_quantum", "quantity_quantum"];
const FEE_COUNTS: &[&str] = &["rate_coefficient", "minimum_count"];

#[derive(Default)]
pub(super) struct InstrumentColumns {
    pub revisions: Vec<u64>,
    pub keys: Vec<u32>,
    pub keys_valid: Vec<bool>,
    pub kinds: Vec<u8>,
    pub counts: Vec<i64>,
    pub counts_valid: Vec<bool>,
    pub quantum_coefficients: Vec<i64>,
    pub quantum_valid: Vec<bool>,
    pub quantum_scales: Vec<u32>,
    pub quantum_exact: Vec<String>,
    pub fee_symbols: Vec<u32>,
    pub fee_currencies: Vec<u32>,
    pub fee_codes: Vec<u8>,
    pub fee_counts: Vec<i64>,
    pub fee_counts_valid: Vec<bool>,
    pub fee_rate_scales: Vec<u32>,
    pub fee_rate_exact: Vec<String>,
}

impl InstrumentColumns {
    pub fn adapt(rows: &[OrderInstrumentBindingV1]) -> Self {
        let mut result = Self::default();
        for row in rows {
            result.revisions.push(row.definition_revision);
            let (kind, base, quote, instrument) = match row.kind {
                OrderInstrumentKindV1::Spot { base, quote } => {
                    (0, Some(u32::from(base.0)), Some(u32::from(quote.0)), None)
                }
                OrderInstrumentKindV1::Position { instrument } => {
                    (1, None, None, Some(instrument.0))
                }
            };
            for key in [Some(row.symbol), base, quote, instrument] {
                optional(&mut result.keys, &mut result.keys_valid, key);
            }
            result.kinds.push(kind);
            for count in [
                Some(row.minimum_lots),
                Some(row.maximum_lots),
                Some(row.minimum_quote_notional_count),
                row.lower_price_ticks,
                row.upper_price_ticks,
            ] {
                optional(&mut result.counts, &mut result.counts_valid, count);
            }
            for quantum in [row.price_quantum, row.quantity_quantum] {
                let step = quantum.step();
                result.quantum_exact.push(step.to_string());
                narrow(
                    &mut result.quantum_coefficients,
                    &mut result.quantum_valid,
                    step.coefficient(),
                );
                result.quantum_scales.push(step.scale());
            }
            result.push_fees(row.symbol, OrderLiquidityRoleV1::Maker, &row.maker_fees);
            result.push_fees(row.symbol, OrderLiquidityRoleV1::Taker, &row.taker_fees);
        }
        result
    }

    fn push_fees(&mut self, symbol: u32, role: OrderLiquidityRoleV1, fees: &[OrderFeeRuleV1]) {
        for fee in fees {
            self.fee_rate_exact.push(fee.rate.to_string());
            self.fee_symbols.push(symbol);
            self.fee_currencies.push(fee.currency);
            self.fee_codes
                .extend([codes::role(role), codes::fee_basis(fee.basis)]);
            narrow(
                &mut self.fee_counts,
                &mut self.fee_counts_valid,
                fee.rate.coefficient(),
            );
            self.fee_counts.push(fee.minimum_count);
            self.fee_counts_valid.push(true);
            self.fee_rate_scales.push(fee.rate.scale());
        }
    }
}

pub(super) fn schemas() -> Vec<ArraySchema> {
    vec![
        schema("instrument_revisions", "uint64", &["definition_revision"]),
        schema("instrument_keys", "uint32", KEYS),
        schema("instrument_keys_valid", "bool", KEYS),
        schema("instrument_kinds", "uint8", &["instrument_kind"]),
        schema("instrument_counts", "int64", COUNTS),
        schema("instrument_counts_valid", "bool", COUNTS),
        schema("instrument_quantum_coefficients", "int64", QUANTA),
        schema("instrument_quantum_valid", "bool", QUANTA),
        schema("instrument_quantum_scales", "uint32", QUANTA),
        schema("instrument_fee_symbols", "uint32", &["symbol"]),
        schema("instrument_fee_currencies", "uint32", &["currency"]),
        schema(
            "instrument_fee_codes",
            "uint8",
            &["liquidity_role", "fee_basis"],
        ),
        schema("instrument_fee_counts", "int64", FEE_COUNTS),
        schema("instrument_fee_counts_valid", "bool", FEE_COUNTS),
        schema("instrument_fee_rate_scales", "uint32", &["rate_scale"]),
    ]
}
