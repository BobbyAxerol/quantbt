"""Fresh-owner callback restoration; never replay or mutate a live owner."""
import hashlib
from dataclasses import replace
import numpy as np

from ..core.bar_controller_checkpoint import pack_controller_checkpoint, unpack_controller_checkpoint
from ..core.candle_capacity import CandleFillCapacityV1
from ..core.close_ingress import CloseIngressOHLCV1
from ..core.event_chronology_contract import (
    ChronologicalOHLCV1, FOK_REPLACE_CAPABILITY, requires_fok_replace_capability,
)
from ..preparation.models import PreparedMarket
from .native_bar_controller import require_controller, configuration_identity, _prepare, _publish, _verify_columns
from .native_bar_controller_state import capture, decode, score_restore, need


def _join_restored_paths(owner, inputs):
    """Keep the shared prepared view bound to the installed retention buffers."""
    return replace(inputs, paths={name:getattr(owner,name) for name in inputs.paths})


def export_checkpoint(owner, caller_schema, caller_state):
    controller = require_controller(owner)
    controller.status(owner)
    need(type(caller_schema) is str and bool(caller_schema) and type(caller_state) is bytes, "explicit caller schema/bytes")
    from .native_bar_controller_history import validate_history
    validate_history(owner)
    if getattr(owner, "_executed_outcome_capture", False):
        from .native_event_outcomes import validate_capture_binding
        validate_capture_binding(owner)
    # Graph/resource/type errors precede any native checkpoint publication.
    projection = capture(owner)
    native = bytes(owner._core.bar_input_checkpoint_v1(caller_schema, caller_state))
    view = owner._module.inspect_bar_input_checkpoint_v1(native, hashlib.sha256(native).digest())
    _match_inspection(decode(projection), view)
    return pack_controller_checkpoint(native, projection)


def _match_inspection(state, view):
    need(view['driver_scalar_fields_valid'] is True, "native driver scalars unavailable/invalid")
    owner = state['owner']; projection = owner['_projection']
    start, end = view['market_range']
    need(state.get('source_window_start', 0) == start, "native/controller window origin")
    at = start - 1 if view['committed_through'] is None else start + view['committed_through']
    need(owner['processed_bar'] == at, "native/controller source frontier")
    need(projection.equity == view['equity'] and tuple(projection.positions) == tuple(view['positions']), "native/controller actual account")
    need(projection.fill_count == view['cumulative_work']['original_nonzero_fills'], "native/controller original fill count")
    for key in ('liquidated', 'liquidation_bar', 'liquidation_reason'):
        observed = view[key]
        if key == 'liquidation_bar' and observed >= 0:
            observed += start
        need(getattr(projection, key) == observed, "native/controller liquidation state")
    for key in ('equity_path','pos_path','fee_path','turnover_path','funding_path','initial_margin_path',
                'maintenance_margin_path','rejected_bar','canceled_bar'):
        path = owner[key]
        need(path is None or len(path) == end - start, "complete admitted retention extent")
    receipts = state['receipts']
    need(len(receipts) == view['generation'], "complete append receipt history")
    for generation, row in enumerate(receipts, 1):
        need(row.generation == generation, "append receipt generation continuity")
        if generation > 1:
            need(row.previous_range == receipts[generation-2].market_range, "append receipt range continuity")


def _restored_inputs(owner, columns, policy, signature):
    n, s = columns['source_bars'], columns['source_symbols']
    start, end = columns['market_range']
    need(s == len(owner.symbols) and start == owner.window.start and end >= owner.window.end,
         "restored input shape")
    shape = (n,s)
    market = PreparedMarket(np.asarray(columns['timestamps_ns']), tuple(owner.symbols),
        *[np.asarray(columns[key]).reshape(shape) for key in ('opens','highs','lows','closes','volumes','funding')],
        np.asarray(columns['funding_mask']), signature)
    capacity = columns['capacity']
    original = owner.chronology
    if capacity is not None:
        need(original.fill_capacity is not None, "restored capacity contract")
        local = tuple(tuple(map(float,row)) for row in np.asarray(capacity).reshape((end-start,s)))
        root = original.fill_capacity.quantities
        capacity = CandleFillCapacityV1(root[:start] + local + root[end:n])
    clock = original.opening_ns[:start] + tuple(map(int,columns['opening_ns'])) + original.opening_ns[end:n]
    profile = (CloseIngressOHLCV1 if columns['contract_code'] == 5 else ChronologicalOHLCV1)(
        clock, columns['path'], fill_capacity=capacity)
    return _prepare(owner, market, profile, policy, end=end)


def _install_projection(owner, state, native_payload):
    for key, value in state['owner'].items(): setattr(owner,key,value)
    projection = owner._chronology_projection
    for key, value in state['chronology'].items(): setattr(projection,key,value)
    owner.online_score = score_restore(state['score'])
    # Storage content is scratch and may contain uninitialized values. Preserve
    # capacity/counters, then let the existing compiler populate submitted rows.
    for field,width in (('command_buffer',8),('full_command_buffer',16)):
        buffer = getattr(owner,'_'+field); data = state[field]; capacity = data['capacity']
        buffer.codes = np.empty((capacity,width),dtype=np.int64)
        buffer.values = np.empty((capacity,3),dtype=np.float64)
        buffer.expiry = np.empty(capacity,dtype=np.int64)
        for key in ('growth_count','commands_compiled'):
            if key in data:setattr(buffer,key,data[key])
    owner._chronology_last_payload = native_payload


def _native_projection_check(owner, state, inspection):
    from .native_step_access import step_access
    if inspection['committed_through'] is None:
        return None
    base = owner._core.chronological_snapshot_v1()
    read, _ = step_access(base['base'])
    projection = owner._projection
    for key in ('equity','initial_margin','maintenance_margin','total_fee','total_turnover','total_funding',
                'liquidated','liquidation_bar','liquidation_reason'):
        observed = read(key)
        if key == 'liquidation_bar' and observed >= 0:
            observed += owner.window.start
        need(getattr(projection,key) == observed, "restored native/controller readout " + key)
    chronology = base['chronology']
    need(chronology['semantic_event_end'] == state['chronology']['native_cursor'], "restored semantic cursor")
    need(read('fill_end') == projection.fill_count, "restored native fill frontier")
    views = owner._core.chronological_order_views_v1(True)
    journal = owner._core.chronological_order_journal_v1()
    need(tuple(views['active_orders']) == tuple(state['chronology']['raw_active']), "restored actual active-order columns")
    for row in views['active_orders']:
        code = row[0]; order = state['chronology']['states'].get(code)
        need(order is not None and order.symbol_col == row[1]
             and order.command.side.sign == row[2]
             and (order.working_qty,order.working_price,order.working_trigger) == row[4:7],
             "restored active order/controller identity/amounts")
    # No consume()/process_bar(): restored facts must not become new fills/events.
    return base, views, journal


def restore_checkpoint(cls, packet, expected_sha256, caller_schema, root_inputs):
    native, projection = unpack_controller_checkpoint(packet, expected_sha256)
    state = decode(projection)
    need(type(caller_schema) is str and bool(caller_schema), "explicit caller schema")
    capture = state['owner'].get('_executed_outcome_capture', False)
    need(root_inputs.get('native_order_ambiguity_capture_limit') is None, "stream ambiguity provenance unsupported")
    need(root_inputs.get('capture_executed_outcomes', False) is capture,
         "known root outcome capture differs")
    if capture:
        need(root_inputs.get('executed_outcome_currency') == state['owner']['_executed_outcome_currency'],
             "known root outcome currency differs")
    # Pure global native inspection is available before a financial owner exists.
    from ._native_event_rust import _require_r1_extension
    module = _require_r1_extension()
    digest = hashlib.sha256(native).digest()
    inspection = module.inspect_bar_input_checkpoint_v1(native,digest)
    need(inspection['caller_schema'] == caller_schema, "caller schema differs")
    _match_inspection(state,inspection)
    owner = cls(**root_inputs)
    try:
        if not owner._fok_replace_capable:
            need(not any(requires_fok_replace_capability(rows) for rows in state["owner"]["scheduled"].values()),
                 f"queued FOK replacement requires {FOK_REPLACE_CAPABILITY}")
        need(configuration_identity(owner) == state['configuration'], "known root economics/retention differs")
        need((state['score'] is not None) == owner.scalar_score, "root score-retention contract differs")
        if owner._bar_input_controller is None:
            owner.begin_bar_inputs(state['policy'])
        controller = require_controller(owner)
        need(controller.policy == state['policy'], "original bar input policy differs")
        need(controller.root_identity == state['root_identity'], "known original root differs")
        need(state['chronology']['capacity_policy'] is owner._chronology_projection.capacity_policy,
             "known liquidation policy differs")
        caller = bytes(owner._core.restore_bar_input_checkpoint_v1(native,digest,caller_schema))
        need(caller == inspection['caller_state'], "restored explicit caller bytes differ")
        inputs = _restored_inputs(owner,owner._core.bar_input_columns_v1(),state['policy'],state['market_signature'])
        _verify_columns(owner,inputs,state['policy'])
        market = inputs.market
        prepared = owner._module.FullPreparedMarketCore(market.timestamps_ns,market.opens,market.highs,
            market.lows,market.closes,market.volumes,market.funding_rates,market.funding_event_mask)
        _publish(owner,inputs,prepared)
        if capture:
            from .native_event_outcomes import rebind_capture_inputs
            rebind_capture_inputs(owner)
        _install_projection(owner,state,None)
        calendar = tuple(map(int,owner.result_idx.asi8)) if owner._chronology_projection.capacity_policy else None
        need(owner._chronology_projection.calendar_ns == calendar, "restored capacity calendar differs")
        owner._chronology_last_payload = _native_projection_check(owner,state,inspection)
        controller.inputs = _join_restored_paths(owner,inputs); controller.receipts = state['receipts']
        controller.restored_parent_sha256 = expected_sha256.hex()
        controller.parent_packets = (*state['parent_packets'],expected_sha256.hex())
        status = controller.status(owner)
        need(status.inherited_work is not None and status.inherited_work == status.cumulative_work,
             "fresh restored owner inherited work")
        owner._owned_projection.owners = state['owners']
        owner._owned_projection.target_facts = state['owned_targets']
        if inspection['committed_through'] is not None:
            owner._owned_projection.prefetch(); owner._owned_projection.consume()
        from .native_bar_controller_history import validate_history
        validate_history(owner)
        owner.execution_counters['callback_restore_publications'] = owner.execution_counters.get('callback_restore_publications',0) + 1
        return owner, caller
    except BaseException as error:
        owner.poisoned = True
        error.quantbt_partial_owner = owner
        error.quantbt_restoration_candidate_returned = False
        raise
