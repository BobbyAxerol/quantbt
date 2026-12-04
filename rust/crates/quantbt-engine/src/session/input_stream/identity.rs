//! Streaming input digests and small immutable configuration fingerprints.
use super::*;
use crate::{
    checkpoint_codec as codec,
    session::{ChronologicalPreparationV1, FullSession},
};

fn floats(hash: &mut codec::Sha256, values: &[f64]) {
    hash.update(&(values.len() as u64).to_le_bytes());
    for value in values {
        hash.update(&value.to_bits().to_le_bytes());
    }
}
pub(in crate::session) fn input_identity(
    market: &FullMarketData,
    range: (usize, usize),
    calendar: &ChronologicalOHLCV1,
    capacity: Option<&[f64]>,
) -> [u8; 32] {
    let mut hash = codec::Sha256::new();
    hash.update(b"quantbt.bar_input_stream.inputs.v1");
    for value in [market.n_bars, market.n_symbols, range.0, range.1] {
        hash.update(&(value as u64).to_le_bytes());
    }
    hash.update(&(market.timestamps_ns.len() as u64).to_le_bytes());
    for value in &market.timestamps_ns {
        hash.update(&value.to_le_bytes());
    }
    for values in [
        &market.opens,
        &market.highs,
        &market.lows,
        &market.closes,
        &market.volumes,
        &market.funding,
    ] {
        floats(&mut hash, values);
    }
    hash.update(&(market.funding_mask.len() as u64).to_le_bytes());
    for value in &market.funding_mask {
        hash.update(&[u8::from(*value)]);
    }
    hash.update(&(calendar.opening_ns().len() as u64).to_le_bytes());
    for value in calendar.opening_ns() {
        hash.update(&value.to_le_bytes());
    }
    if let Some(values) = capacity {
        hash.update(&[1]);
        floats(&mut hash, values);
    } else {
        hash.update(&[0]);
    }
    hash.finish()
}

#[derive(Serialize)]
pub(in crate::session) struct BarImmutableConfigurationV1<'a> {
    pub contract_sizes: &'a [f64],
    pub leverages: &'a [f64],
    pub fee_rates: &'a [f64],
    pub account: (f64, f64, f64, bool, i64),
    pub execution: crate::ExecutionModelPlanV1,
    pub metric: crate::MetricContractV2,
    pub output_mask: u8,
    pub clock: Option<crate::session::causal_clock::ClockConfigV1>,
    pub chronology: Vec<u8>,
    pub owned: Option<Vec<u8>>,
    pub outcome_limit: Option<usize>,
    pub order_audit: Option<(usize, usize)>,
    pub parent_configuration: (usize, bool),
}
pub(in crate::session) fn configuration_identity(
    config: &BarImmutableConfigurationV1<'_>,
) -> Result<[u8; 32], String> {
    codec::encode(config)
        .map(|v| codec::digest(&v))
        .map_err(|e| e.to_string())
}
pub(in crate::session) fn immutable_identity(owner: &FullSession) -> Result<[u8; 32], String> {
    let chronology = owner
        .chronology
        .as_ref()
        .ok_or("bar stream requires declared chronological inputs")?;
    let owned = owner
        .owned_execution
        .as_ref()
        .map(|v| v.stream_configuration_bytes())
        .transpose()?;
    let config = BarImmutableConfigurationV1 {
        contract_sizes: &owner.contract_sizes,
        leverages: &owner.leverages,
        fee_rates: &owner.fee_rates,
        account: (
            owner.initial_capital,
            owner.maintenance_ratio,
            owner.slippage,
            owner.use_funding,
            owner.event_contract_code,
        ),
        execution: owner.execution_model,
        metric: owner.metric_contract,
        output_mask: owner.output_mask,
        clock: owner.causal_clock.as_ref().map(|v| v.config()),
        chronology: chronology.stream_configuration_bytes()?,
        owned,
        outcome_limit: owner.executed_outcomes.as_ref().map(|v| v.capture_limit()),
        order_audit: owner
            .order_ambiguity
            .as_ref()
            .map(|v| v.stream_configuration()),
        parent_configuration: owner.parent_outcomes.checkpoint_configuration(),
    };
    configuration_identity(&config)
}

pub(in crate::session) fn root_identity(
    config: [u8; 32],
    input: [u8; 32],
    policy: BarInputPolicyV1,
) -> Result<[u8; 32], String> {
    codec::encode(&(BAR_INPUT_STREAM_SCHEMA_V1, config, input, policy))
        .map(|v| codec::digest(&v))
        .map_err(|e| e.to_string())
}
pub(super) fn same_floats(a: &[f64], b: &[f64]) -> bool {
    a.len() == b.len() && a.iter().zip(b).all(|(x, y)| x.to_bits() == y.to_bits())
}
pub(in crate::session) fn market_prefix(old: &FullMarketData, new: &FullMarketData) -> bool {
    old.n_symbols == new.n_symbols
        && old.n_bars <= new.n_bars
        && new.timestamps_ns.get(..old.timestamps_ns.len()) == Some(&*old.timestamps_ns)
        && new.funding_mask.get(..old.funding_mask.len()) == Some(&*old.funding_mask)
        && [
            &old.opens,
            &old.highs,
            &old.lows,
            &old.closes,
            &old.volumes,
            &old.funding,
        ]
        .iter()
        .zip([
            &new.opens,
            &new.highs,
            &new.lows,
            &new.closes,
            &new.volumes,
            &new.funding,
        ])
        .all(|(a, b)| {
            b.get(..a.len())
                .is_some_and(|prefix| same_floats(a, prefix))
        })
}
pub(in crate::session) fn input_limits(
    policy: BarInputPolicyV1,
    preparation: &ChronologicalPreparationV1,
    use_funding: bool,
) -> Result<(), String> {
    policy.validate()?;
    let market = preparation.market();
    let (start, end) = preparation.market_range();
    if end - start > policy.maximum_bars
        || market
            .n_bars
            .checked_mul(market.n_symbols)
            .is_none_or(|cells| cells > policy.maximum_market_cells)
    {
        return Err("bar stream input exceeds declared bar/cell bounds".into());
    }
    if use_funding {
        for bar in start + 1..end {
            if market.funding_mask[bar]
                && market.funding[bar * market.n_symbols..(bar + 1) * market.n_symbols]
                    .iter()
                    .any(|v| !v.is_finite())
            {
                return Err("bar stream has a nonfinite effective funding input".into());
            }
        }
    }
    Ok(())
}
