"""Complete declared Python callback projection; native remains financial owner."""
import math
import numpy as np

from ..core.bar_input_stream import BarInputPolicyV1, BarInputAdmissionV1
from ..core.controller_graph import encode_graph, decode_graph
from .native_bar_checkpoint_types import registry
from .native_bar_controller import _PATHS, configuration_identity

SCHEMA = "quantbt.native_event.callback_state.v1"
_CONFIG = set("""symbols symbols_tuple constraints contract_sizes leverages fee_rates initial_capital
 maintenance_ratio slippage use_funding event_contract retain_terminal_orders score_requirements scalar_score
 retain_fill_ledger retain_event_ledger emit_context_fills emit_context_events emit_context_active_orders
 emit_context_positions emit_context_margin compact_score_state liquidation_execution native_order_ambiguity_capture_limit
 _full_contract _batch_chronology_capable _owned_capable _native_owned_configured _command_ingress_capable
 _parent_outcomes_capable _r2_capable _prepared_market_core_capable _fok_replace_capable
 _bar_input_configuration_identity _bar_input_uses_native_window""".split())
_REBUILT = set("""_module _core _bar_input_controller _chronology_projection _owned_projection strategy_inventory
 size_helper _command_buffer _full_command_buffer idx result_idx market_arrays opens_arr volumes_arr chronology
 window prepared_market_core online_score _chronology_last_payload _chronology_last_ingress_witness
 _chronology_execution_fingerprint owned_protection_groups actual_fill_groups closed_order_groups
 _capacity_total _chronology_prices _executed_outcome_policy_identity _executed_outcome_market_identity
 _executed_outcome_scope_identity _executed_outcome_rule_binding _executed_outcome_prepare_ns""".split())
_STATE = set("""_projection _id_to_code _id_values _commands_by_id scheduled _scheduled_primitive
 _writer_order_handles fills events fills_by_bar events_by_bar _active_snapshot_cache empty_fills empty_events
 empty_active_orders processed_bar generation closed poisoned reset_count execution_counters orders
 _chronology_source_commands _chronology_dropped_commands _chronology_command_outcomes _chronology_liquidation
 _chronology_last_batch _chronology_last_batch_input _chronology_last_cancel_scope _capacity_closeout expired_count
 _ambiguity_last_committed_output _requested_quantity_supported _executed_outcome_reason
 _executed_outcome_capture _executed_outcome_last_payload _executed_outcome_currency""".split()) | set(_PATHS)
_CHRONOLOGY = set("""capacity_policy calendar_ns native_cursor public_cursor sources system_ids creators states
 anonymous sequence commands cancel_scope raw_active defer_compaction""".split())


def need(ok, message):
    if not ok: raise ValueError("callback state: " + message)


def _score_capture(score):
    if score is None: return None
    data = {key: getattr(score, key) for key in score.__slots__}
    for name, count in (("peak", "bar_count"), ("daily_peak", "daily_points")):
        if data[name] == -np.inf:
            need(data[count] == 0, "empty score peak with observed samples")
            data[name] = None
    return data


def score_restore(data):
    if data is None: return None
    from .native_event import _OnlineScoreState
    need(type(data) is dict and set(data) == set(_OnlineScoreState.__slots__), "exact score fields")
    from .native_bar_score_state import validate_score_data
    validate_score_data(data)
    score = _OnlineScoreState.__new__(_OnlineScoreState)
    for key, value in data.items(): setattr(score, key, value)
    for name, count in (("peak", "bar_count"), ("daily_peak", "daily_points")):
        if getattr(score, name) is None:
            need(getattr(score, count) == 0, "missing observed score peak")
            setattr(score, name, -np.inf)
    return score


def capture(owner):
    controller = owner._bar_input_controller
    controller.status(owner)
    unknown = set(vars(owner)) - _CONFIG - _REBUILT - _STATE
    need(not unknown, "undeclared owner fields: " + repr(sorted(unknown)))
    projection = owner._chronology_projection
    need(set(vars(projection)) == _CHRONOLOGY | {"owner"}, "undeclared chronology fields")
    owned = owner._owned_projection
    need(owned is not None, "native owned namespace required")
    state = dict(schema=SCHEMA, configuration=configuration_identity(owner), policy=controller.policy,
        root_identity=controller.root_identity, receipts=controller.receipts,
        market_signature=owner.market_arrays.signature,
        owner={key: value for key, value in vars(owner).items() if key in _STATE},
        chronology={key: getattr(projection, key) for key in _CHRONOLOGY},
        owners=dict(owned.owners), owned_targets=dict(owned.target_facts),
        parent_packets=getattr(controller, 'parent_packets', ()), score=_score_capture(owner.online_score),
        full_command_buffer=dict(growth_count=owner._full_command_buffer.growth_count,
                                 commands_compiled=owner._full_command_buffer.commands_compiled,
                                 capacity=len(owner._full_command_buffer.codes)),
        command_buffer=dict(capacity=len(owner._command_buffer.codes)))
    if getattr(owner, "_bar_input_uses_native_window", False):
        state["source_window_start"] = owner.window.start
    validate(state)
    return encode_graph(state, registry())


def decode(data):
    state = decode_graph(data, registry())
    validate(state)
    return state


def _count(value, minimum=0):
    need(type(value) is int and minimum <= value < (1 << 64), "exact counter")
    return value


def validate(state):
    from ._native_event_rust import _RustNativeProjection, _ScheduledPrimitiveBatch
    from ..core.orders import OrderCommand
    need(type(state) is dict and set(state) - {"source_window_start"} == {"schema", "configuration", "policy", "root_identity", "receipts",
        "owner", "chronology", "owners", "owned_targets", "parent_packets", "market_signature", "score", "full_command_buffer", "command_buffer"}
        and state["schema"] == SCHEMA, "exact state envelope")
    for name in ("configuration", "root_identity"):
        value = state[name]
        need(type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value), "identity SHA256")
    need(type(state["policy"]) is BarInputPolicyV1, "typed input policy")
    need(type(state["receipts"]) is tuple and all(type(r) is BarInputAdmissionV1 for r in state["receipts"]), "typed input receipts")
    o, p = state["owner"], state["chronology"]
    need(type(o) is dict and set(o) <= _STATE and type(p) is dict and set(p) == _CHRONOLOGY, "declared controller fields")
    optional = {'_chronology_last_cancel_scope','_requested_quantity_supported',
                '_executed_outcome_capture','_executed_outcome_last_payload','_executed_outcome_currency'}
    mandatory = _STATE - optional
    need(mandatory <= set(o), "complete required controller fields")
    need(o["closed"] is False and o["poisoned"] is False, "live checkpoint owner required")
    capture = o.get('_executed_outcome_capture', False)
    currency = o.get('_executed_outcome_currency')
    need(type(capture) is bool and o.get('_executed_outcome_last_payload') is None
         and ((type(currency) is str and bool(currency.strip())) if capture else currency is None),
         "exact stream outcome capture/currency state")
    start = _count(state.get("source_window_start", 0))
    at = o["processed_bar"]
    need(type(at) is int and at >= start - 1, "exact processed frontier")
    local_at = _count(at - start + 1) - 1
    for name in ("generation", "reset_count"): _count(o[name])
    projection = o["_projection"]
    need(type(projection) is _RustNativeProjection and type(projection.positions) is np.ndarray
         and projection.positions.dtype == np.float64 and projection.positions.ndim == 1, "account projection type/units")
    need(np.isfinite(projection.positions).all(), "finite positions")
    for name in ("equity", "initial_margin", "maintenance_margin", "total_fee", "total_funding", "total_turnover"):
        number = getattr(projection, name)
        need(type(number) is float and math.isfinite(number), "finite account readout")
        need(name in ("equity", "total_funding") or number >= 0., "nonnegative margin/fee/turnover")
    for name in ("fill_count", "event_count", "rejected_count", "canceled_count"): _count(getattr(projection, name))
    need(type(projection.liquidated) is bool and type(projection.liquidation_bar) is int
         and type(projection.liquidation_reason) is int, "liquidation readout types")
    for name in ("native_cursor", "public_cursor", "sequence"): _count(p[name])
    need(projection.event_count == p["public_cursor"], "public event cursor")
    ids = o["_id_values"]
    need(type(ids) is list and all(v is None or type(v) is str for v in ids), "ordered command namespace")
    need(type(o["_id_to_code"]) is dict and all(type(v) is int for v in o["_id_to_code"].values())
         and o["_id_to_code"] == {v: i for i, v in enumerate(ids) if v is not None}
         and len({v for v in ids if v is not None}) == sum(v is not None for v in ids), "exact public ID namespace")
    sources = p["sources"]
    need(type(sources) is dict, "command source namespace")
    for source, command in sources.items():
        need(type(source) is int and 0 <= source < p["sequence"] and type(command) is OrderCommand, "source command identity")
    for key in ("creators", "states", "system_ids"):
        need(type(p[key]) is dict and all(type(code) is int and code >= 0 for code in p[key]), "native order namespace")
    for code, order in p["states"].items():
        need(order.command_index in sources or code in p["system_ids"], "order source is missing")
        creator = p["creators"].get(code)
        changed = any(actual is order.command and original is creator for actual, original in o.get("_chronology_source_commands", ()))
        need(creator is not None and (order.command is creator or changed), "order creator alias identity")
    for key in ("scheduled", "_scheduled_primitive"):
        need(type(o[key]) is dict, "scheduled command calendar")
        for bar, rows in o[key].items():
            need(type(bar) is int and bar > at and type(rows) is list, "future scheduled commands")
            cls = OrderCommand if key == "scheduled" else _ScheduledPrimitiveBatch
            need(all(type(item) is cls for item in rows), "scheduled command types")
    for name in _PATHS:
        value = o[name]
        if value is None: continue
        dtype = np.int64 if name in ('rejected_bar', 'canceled_bar') else np.float64
        need(type(value) is np.ndarray and value.ndim == (2 if name == "pos_path" else 1)
             and value.dtype == dtype and value.flags.writeable
             and np.isfinite(value).all() and len(value) > local_at
             and not np.any(value[local_at+1:]), "finite complete retained path")
        if name == "pos_path": need(value.shape[1] == projection.positions.size, "position path width")
        if local_at >= 0 and name in ("equity_path", "pos_path", "initial_margin_path", "maintenance_margin_path"):
            expected = dict(equity_path=projection.equity, pos_path=projection.positions,
                initial_margin_path=projection.initial_margin, maintenance_margin_path=projection.maintenance_margin)[name]
            need(np.array_equal(value[local_at], expected), "last path/account projection differs")
    owners = state["owners"]
    need(type(owners) is dict and owners.get("__account__") == 0 and all(type(k) is str and type(v) is int for k, v in owners.items())
         and set(owners.values()) == set(range(len(owners))), "native owner namespace")
    need(type(state['owned_targets']) is dict, "target resolution namespace")
    need(type(state['parent_packets']) is tuple and all(type(v) is str and len(v)==64
         and all(c in '0123456789abcdef' for c in v) for v in state['parent_packets']), "outer parent packet chain")
    for key in ("command_buffer", "full_command_buffer"):
        data = state[key]
        expected = {"capacity"} if key == "command_buffer" else {"growth_count", "commands_compiled", "capacity"}
        need(type(data) is dict and set(data) == expected, "compiler counters")
        for value in data.values(): _count(value)
        need(data["capacity"] <= 16384, "bounded compiler capacity")
    score_restore(state["score"])
