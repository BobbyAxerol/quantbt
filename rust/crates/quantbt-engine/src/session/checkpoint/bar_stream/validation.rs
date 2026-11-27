//! Structural and immutable-prefix validation, without a validation account.
use super::*;
use crate::session::input_stream::identity::{
    BarImmutableConfigurationV1, configuration_identity, input_identity, input_limits,
    market_prefix,
};
use crate::session::{
    ChronologicalPreparationV1,
    input_stream::{BarInputStateV1, BarInputStreamV1, BarStreamWorkV1},
};

pub(super) fn pristine_root(
    target: &FullSession,
    root: &BarInputStreamV1,
) -> Result<(), RuntimeFailureV1> {
    target.validate_bar_input_stream_v1(root).map_err(invalid)?;
    let status = target.runtime_status();
    if root.state.generation != 0
        || root.state.finalized
        || root.state.committed_through.is_some()
        || root.state.current_input_identity != root.state.root_input_identity
        || root.state.range != root.state.root_range
        || root.state.cumulative_work != BarStreamWorkV1::default()
        || root.state.inherited_work.is_some()
        || root.state.physical_suffix_work != BarStreamWorkV1::default()
        || root.state.parent_packet_sha256.is_some()
        || !status.ready
        || target.last_bar.is_some()
        || target.interactive_work.is_some()
        || target.execution_work.is_some()
        || target.orders_len() != 0
        || target.positions.iter().any(|v| *v != 0.0)
        || target.equity.to_bits() != target.initial_capital.to_bits()
        || target.parent_outcome_record_count() != 0
        || target.parent_outcome_alias_count() != 0
        || target
            .order_ambiguity
            .as_ref()
            .is_some_and(|v| !v.is_empty())
    {
        return Err(invalid("restore requires the pristine known original root"));
    }
    Ok(())
}

fn add(a: BarStreamWorkV1, b: BarStreamWorkV1) -> BarStreamWorkV1 {
    let sum = |x: Option<u64>, y: Option<u64>| x.zip(y).and_then(|(a, b)| a.checked_add(b));
    BarStreamWorkV1 {
        committed_bars: sum(a.committed_bars, b.committed_bars),
        scored_bars: sum(a.scored_bars, b.scored_bars),
        original_nonzero_fills: sum(a.original_nonzero_fills, b.original_nonzero_fills),
        committed_batch_submitted_commands: sum(
            a.committed_batch_submitted_commands,
            b.committed_batch_submitted_commands,
        ),
    }
}
fn work(state: &BarInputStateV1, bars: usize) -> Result<(), RuntimeFailureV1> {
    let committed = state.committed_through.map_or(Some(0), |v| {
        v.checked_add(1).and_then(|n| u64::try_from(n).ok())
    });
    let scored = state
        .committed_through
        .map_or(Some(0), |v| u64::try_from(v).ok());
    let totals = state.cumulative_work;
    if totals.committed_bars != committed
        || totals.scored_bars != scored
        || state.committed_through.is_some_and(|bar| bar >= bars)
        || state.finalized && state.committed_through != bars.checked_sub(1)
    {
        return Err(invalid("committed bar/work/finalization frontier differs"));
    }
    match state.inherited_work {
        None if state.parent_packet_sha256.is_none() && state.physical_suffix_work == totals => (),
        Some(inherited)
            if state.parent_packet_sha256.is_some()
                && add(inherited, state.physical_suffix_work) == totals =>
        {
            ()
        }
        _ => return Err(invalid("inherited/cumulative/physical suffix work differs")),
    }
    Ok(())
}
fn admission(state: &BarInputStateV1, market: &FullMarketData) -> Result<(), RuntimeFailureV1> {
    if state.owner == 0 {
        return Err(invalid("zero live owner identity"));
    }
    match (state.generation, &state.last_receipt) {
        (0, None)
            if state.range == state.root_range
                && market.n_bars == state.root_source_bars
                && state.current_input_identity == state.root_input_identity =>
        {
            Ok(())
        }
        (generation, Some(row))
            if generation > 0
                && row.generation == generation
                && row.range == state.range
                && row.previous_range.0 == state.range.0
                && row.previous_range.1 >= state.root_range.1
                && row.previous_range.1 <= state.range.1
                && row.admitted_bars_added == state.range.1 - row.previous_range.1
                && row.source_bars_added <= market.n_bars - state.root_source_bars
                && (row.source_bars_added > 0 || row.admitted_bars_added > 0)
                && row.input_identity == state.current_input_identity
                && row
                    .committed_through
                    .is_none_or(|bar| state.committed_through.is_some_and(|at| bar <= at)) =>
        {
            Ok(())
        }
        _ => Err(invalid("native input admission receipt differs")),
    }
}

pub(super) fn packet(
    target: &FullSession,
    root: &BarInputStreamV1,
    packet: &Packet,
    owner_schema: &str,
    caller_schema: &str,
) -> Result<(), RuntimeFailureV1> {
    inspect(packet)?;
    let data = &packet.data;
    let state = &packet.stream;
    let market = &packet.market;
    if packet.owner_schema != owner_schema
        || data.caller.schema() != caller_schema
        || state.root_identity != root.state.root_identity
        || state.immutable_identity != root.state.immutable_identity
        || state.root_input_identity != root.state.root_input_identity
        || state.root_range != root.state.root_range
        || state.root_source_bars != root.state.root_source_bars
        || state.policy != root.state.policy
        || state.range.0 != root.state.range.0
        || state.range.1 < root.state.range.1
        || !market_prefix(&root.market, market)
    {
        return Err(invalid(
            "original known root/configuration/schema/prefix differs",
        ));
    }
    let chronology = data.state.stream_chronology().unwrap();
    let calendar = chronology.stream_profile_arc();
    let preparation = ChronologicalPreparationV1::new(
        Arc::clone(market),
        state.range.0,
        state.range.1,
        (*calendar).clone(),
        target.chronological_minimum_notionals().unwrap().to_vec(),
        target.slippage,
    )
    .map_err(invalid)?;
    target
        .chronology
        .as_ref()
        .unwrap()
        .prepare_stream_profile(&preparation)
        .map_err(invalid)?;
    let capacity = data
        .owned_execution
        .as_ref()
        .and_then(|v| v.stream_capacity_arc());
    match (&target.owned_execution, &data.owned_execution) {
        (Some(before), Some(_)) => {
            before
                .prepare_stream_extension(state.range.1 - state.range.0, capacity)
                .map_err(invalid)?;
        }
        (None, None) => (),
        _ => return Err(invalid("native capacity/owner presence differs")),
    }
    Ok(())
}
mod observation;
pub(super) fn inspect(packet: &Packet) -> Result<(), RuntimeFailureV1> {
    observation::validate(packet)
}
