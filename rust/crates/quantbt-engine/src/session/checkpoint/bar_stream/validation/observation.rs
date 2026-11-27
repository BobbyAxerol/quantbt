//! Bounded original-packet inspection, never original-root admission authority.
use super::*;
use crate::session::input_stream::identity::root_identity;

pub(super) fn validate(packet: &Packet) -> Result<(), RuntimeFailureV1> {
    let data = &packet.data;
    let state = &packet.stream;
    let market = &packet.market;
    if packet.financial_state_schema != DURABLE_SESSION_SCHEMA_V3
        || !metadata_valid(&packet.owner_schema, &packet.owner_metadata)
        || data.range != state.range
        || data.committed_bar != state.committed_through
        || state.range.0 >= state.range.1
        || state.range.1 > market.n_bars
        || state.root_source_bars == 0
        || state.root_source_bars > market.n_bars
        || state.root_range.0 >= state.root_range.1
        || state.root_range.1 > state.root_source_bars
        || state.root_range.0 != state.range.0
        || state.root_range.1 > state.range.1
        || root_identity(
            state.immutable_identity,
            state.root_input_identity,
            state.policy,
        )
        .map_err(invalid)?
            != state.root_identity
    {
        return Err(invalid("packet schema, range or root declaration differs"));
    }
    CallerStateV1::new(
        data.caller.schema().to_owned(),
        data.caller.bytes().to_vec(),
    )
    .map_err(invalid)?;
    let bars = state.range.1 - state.range.0;
    data.state
        .validate_committed_shape(market.n_symbols, bars, data.committed_bar)
        .map_err(invalid)?;
    let chronology = data
        .state
        .stream_chronology()
        .ok_or_else(|| invalid("missing source chronology"))?;
    let declared = data
        .chronology_identity
        .as_ref()
        .ok_or_else(|| invalid("missing source chronology identity"))?;
    let actual = chronology.identity();
    if actual.stream_configuration_bytes().map_err(invalid)?
        != declared.stream_configuration_bytes().map_err(invalid)?
        || actual.stream_profile_arc() != declared.stream_profile_arc()
        || data.state.stream_clock_configuration() != data.clock_config
    {
        return Err(invalid(
            "committed chronology/clock and declared identity differ",
        ));
    }
    let calendar = chronology.stream_profile_arc();
    let preparation = ChronologicalPreparationV1::new(
        Arc::clone(market),
        state.range.0,
        state.range.1,
        (*calendar).clone(),
        chronology.stream_minimum_notionals().to_vec(),
        data.account.2,
    )
    .map_err(invalid)?;
    input_limits(state.policy, &preparation, data.account.3).map_err(invalid)?;
    if let Some(journal) = &data.executed_outcomes {
        journal
            .validate_checkpoint_shape(market.n_symbols)
            .map_err(invalid)?;
    }
    let capacity = data
        .owned_execution
        .as_ref()
        .and_then(|v| v.stream_capacity_arc());
    if let Some(owned) = &data.owned_execution {
        owned.validate_checkpoint_shape().map_err(invalid)?;
        if owned.stream_shape() != (bars, market.n_symbols) {
            return Err(invalid("native owner input dimensions differ"));
        }
    }
    if let Some((config, records)) = &data.order_ambiguity {
        if config.1 != 0
            || config.2 != bars
            || config.0 == 0
            || records.len() > config.0
            || records.iter().enumerate().any(|(i, row)| {
                row.sequence != i as u64 || row.first_bar.is_some_and(|bar| bar >= bars)
            })
        {
            return Err(invalid("native order audit window/records differ"));
        }
    }
    let config = BarImmutableConfigurationV1 {
        contract_sizes: &data.contract_sizes,
        leverages: &data.leverages,
        fee_rates: &data.fee_rates,
        account: data.account,
        execution: data.execution,
        metric: data.metric,
        output_mask: data.output_mask,
        clock: data.clock_config,
        chronology: chronology.stream_configuration_bytes().map_err(invalid)?,
        owned: data
            .owned_execution
            .as_ref()
            .map(|v| v.stream_configuration_bytes())
            .transpose()
            .map_err(invalid)?,
        outcome_limit: data.executed_outcomes.as_ref().map(|v| v.capture_limit()),
        order_audit: data.order_ambiguity.as_ref().map(|(v, _)| (v.0, v.1)),
        parent_configuration: data.parent_outcomes.checkpoint_configuration(),
    };
    if configuration_identity(&config).map_err(invalid)? != state.immutable_identity
        || input_identity(market, state.range, &calendar, capacity.as_deref())
            != state.current_input_identity
    {
        return Err(invalid(
            "native configuration or complete admitted input identity differs",
        ));
    }
    work(state, bars)?;
    admission(state, market)
}
