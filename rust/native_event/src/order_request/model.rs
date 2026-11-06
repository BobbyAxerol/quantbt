use super::parse::*;
use crate::financial_request::{currency, exact, instrument};
use pyo3::prelude::*;
use quantbt_domain::quantity_contract::DecimalQuantumV1;
use quantbt_engine::{
    account::native_currency::FinancialPlanV1,
    orders::{budget_v1::*, execution_v1::*, lifecycle_v1::ReportModeV1},
};
use std::collections::BTreeSet;

pub(super) fn profile(row: &Bound<'_, PyAny>) -> PyResult<OrderExecutionProfileV1> {
    let maximum_orders = bounded(row, "maximum_orders", 1, 4096)? as usize;
    let maximum_reports_per_order = bounded(row, "maximum_reports_per_order", 1, 4096)? as usize;
    if maximum_orders * maximum_reports_per_order > 1_000_000 {
        return Err(error(
            "maximum_orders * maximum_reports_per_order exceeds 1000000",
        ));
    }
    let report_mode = match text(row, "report_mode")?.as_str() {
        "incremental" => ReportModeV1::Incremental,
        "cumulative" => ReportModeV1::Cumulative,
        _ => return Err(error("unsupported report_mode")),
    };
    Ok(OrderExecutionProfileV1 {
        revision: unsigned(row, "revision")?,
        report_mode,
        maximum_orders,
        maximum_reports_per_order,
        maximum_commands_per_callback: bounded(row, "maximum_commands_per_callback", 1, 256)?
            as usize,
        submit_latency_ns: count(row, "submit_latency_ns", 0)?,
        cancel_latency_ns: count(row, "cancel_latency_ns", 0)?,
        amend_latency_ns: count(row, "amend_latency_ns", 0)?,
        feedback_latency_ns: count(row, "feedback_latency_ns", 0)?,
    })
}

pub(super) fn fees(row: &Bound<'_, PyAny>, name: &str) -> PyResult<Vec<OrderFeeRuleV1>> {
    rows(row, name, 16)?
        .iter()
        .map(|row| {
            let basis = match text(&row, "basis")?.as_str() {
                "quote_notional" => OrderFeeBasisV1::QuoteNotional,
                "base_quantity" => OrderFeeBasisV1::BaseQuantity,
                "native_per_lot" => OrderFeeBasisV1::NativePerLot,
                _ => return Err(error("unsupported fee basis")),
            };
            Ok(OrderFeeRuleV1 {
                currency: small(&row, "currency")?,
                basis,
                rate: exact(&row, "rate")?,
                minimum_count: count(&row, "minimum_count", 0)?,
            })
        })
        .collect()
}

pub(super) fn instruments(
    bundle: &Bound<'_, PyAny>,
    plan: &FinancialPlanV1,
) -> PyResult<Vec<OrderInstrumentBindingV1>> {
    let records = rows(bundle, "instruments", 256)?;
    if records.is_empty() {
        return Err(error("instruments must not be empty"));
    }
    let mut symbols = BTreeSet::new();
    let mut result = Vec::with_capacity(records.len());
    for row in records.iter() {
        let symbol = bounded(&row, "symbol", 0, 255)? as u32;
        if !symbols.insert(symbol) {
            return Err(error("duplicate instrument symbol"));
        }
        result.push(instrument_binding(&row, plan)?);
    }
    Ok(result)
}

pub(super) fn instrument_binding(
    row: &Bound<'_, PyAny>,
    plan: &FinancialPlanV1,
) -> PyResult<OrderInstrumentBindingV1> {
    let symbol = bounded(row, "symbol", 0, 255)? as u32;
    let kind = match text(row, "kind")?.as_str() {
        "spot" => {
            absent(&row, &["instrument"])?;
            OrderInstrumentKindV1::Spot {
                base: currency(signed(&row, "base")?)?,
                quote: currency(signed(&row, "quote")?)?,
            }
        }
        "position" => {
            absent(&row, &["base", "quote"])?;
            OrderInstrumentKindV1::Position {
                instrument: instrument(signed(&row, "instrument")?)?,
            }
        }
        _ => return Err(error("unsupported instrument kind")),
    };
    let binding = OrderInstrumentBindingV1 {
        symbol,
        definition_revision: unsigned(&row, "definition_revision")?,
        kind,
        price_quantum: DecimalQuantumV1::new(exact(&row, "price_quantum")?).map_err(error)?,
        quantity_quantum: DecimalQuantumV1::new(exact(&row, "quantity_quantum")?).map_err(error)?,
        minimum_lots: count(&row, "minimum_lots", 1)?,
        maximum_lots: count(&row, "maximum_lots", 1)?,
        minimum_quote_notional_count: count(&row, "minimum_quote_notional_count", 0)?,
        lower_price_ticks: optional_count(&row, "lower_price_ticks", 1)?,
        upper_price_ticks: optional_count(&row, "upper_price_ticks", 1)?,
        maker_fees: fees(&row, "maker_fees")?,
        taker_fees: fees(&row, "taker_fees")?,
    };
    // Shared validation owns exact spot/base-lattice and position-grid
    // compatibility, native fee currencies and supported product domains.
    quantbt_engine::orders::execution_v1::financial::validate_binding(&binding, plan)
        .map_err(error)?;
    binding
        .quantity_quantum
        .amount(binding.maximum_lots)
        .map_err(error)?;
    for ticks in [binding.lower_price_ticks, binding.upper_price_ticks]
        .into_iter()
        .flatten()
    {
        binding.price_quantum.amount(ticks).map_err(error)?;
    }
    Ok(binding)
}
