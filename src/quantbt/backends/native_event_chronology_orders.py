"""Detached native working-order/command views, never a financial evaluator."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from .native_event_chronology_wire import _float, _integer, _need, I64_MAX, I64_MIN
from ..core.event_contracts import (
    COMMAND_ACTION_REPLACE,
    REJECT_EXPIRED_REPLACEMENT, REJECT_FOK_INSUFFICIENT_QUANTITY,
)
from ..core.generated_chronology_contracts import CHRONOLOGY_BUNDLE_FINGERPRINT
from ..core.orders import OrderAction

ORDER_VIEWS_SCHEMA = "quantbt.native_event.chronology_order_views.v1"
ORDER_VIEWS_FIELDS = frozenset(("schema", "bundle_fingerprint", "bar_index",
                               "active_orders", "command_dispositions"))


def require_command_ingress_support(native,*,required):
    descriptor=getattr(native,'event_command_ingress_descriptor_v1',None)
    if descriptor is None and not required:return False
    expected=dict(schema='quantbt.native_event.command_ingress_descriptor.v1',
        witness_schema='quantbt.native_event.command_ingress.v1',authority='FullSession',legacy_wires_unchanged=True)
    value=descriptor() if callable(descriptor) else None
    core=getattr(native,'FullReactiveSessionCore',None)
    if (type(value) is not dict or set(value)!=set(expected)
            or any(type(value[k]) is not type(v) or value[k]!=v for k,v in expected.items())
            or not callable(getattr(core,'command_ingress_witness_v1',None))):
        error=NotImplementedError('native close ingress requires its committed input witness; rebuild/install current native wheel')
        error.quantbt_preflight_refusal_v1=dict(native_owner_started=False,contract='command_ingress_v1')
        raise error
    return True


def decode_command_ingress_v1(payload,*,step,profile,command_count):
    """Bind native completion to this exact committed step and submitted input."""
    from .native_event_chronology_wire import wire_binding
    fields={'schema','bar_index','contract_id','bundle_fingerprint','submitted_command_count','ingress_completed'}
    contract,_,bundle=wire_binding(profile);base=step.base_values()
    _need(type(payload) is dict and set(payload)==fields,'exact committed ingress witness fields')
    _need(payload['schema']=='quantbt.native_event.command_ingress.v1' and payload['contract_id']==contract
          and payload['bundle_fingerprint']==bundle,'exact committed ingress witness binding')
    _need(_integer(payload['bar_index'])==step.bar_index
          and _integer(payload['submitted_command_count'])==command_count,'committed ingress bar/input count')
    complete=payload['ingress_completed'];_need(type(complete) is bool,'exact native input completion flag')
    _need(complete or command_count==0 or base['liquidated'],'unprocessed nonempty input requires actual liquidation')
    return complete


def validate_native_scopes(commands, *, native=None, native_loader=None, owner_started=False):
    """Reject filters absent from the native primitive ABI, never drop them."""
    if any(getattr(command,'portfolio_target',None) is not None for command in commands):
        if native is None and native_loader is not None:native=native_loader()
        from ..contracts.requested_quantity import require_support
        require_support(native)
    if any(command.action is OrderAction.AMEND and command.qty is not None for command in commands):
        if native is None and native_loader is not None:native=native_loader()
        from ..contracts.requested_quantity import require_amend_support
        require_amend_support(native,owner_started=owner_started)
    for command in commands:
        if command.action is OrderAction.CANCEL_ALL and (
            command.tag is not None or command.tag_prefix is not None
            or any(key in command.metadata for key in ("campaign_id", "cycle_id", "level_id"))
        ):
            if native is None and native_loader is not None:
                native = native_loader()
            if native is not None:
                from .native_chronological_cancel_scope import require_scope_support
                require_scope_support(native)
                return True
            raise NotImplementedError(
                "chronological Rust CANCEL_ALL tag/metadata scopes are not represented by the native command ABI")


@dataclass(frozen=True, slots=True)
class ChronologyOrderViewsV1:
    bar_index: int
    active_orders: tuple | None
    command_dispositions: tuple | None


def decode_chronological_order_views_v1(payload, *, bar_index, n_symbols,
                                       legacy_event_count, retain_active=True,
                                       capture_commands=True, command_count=None,
                                       unprocessed_due_liquidation=False,profile=None,owned_policy=False,
                                       ingress_completed=None,capacity_policy=False):
    """Check a cold getter against the admitted step without guessing outcomes.

    ``unprocessed_due_liquidation`` must come from the verified native step's
    committed ingress witness (legacy fallback: opening/prior liquidation),
    not an exception or missing capture.
    """
    _integer(bar_index); _integer(n_symbols, 1); _integer(legacy_event_count)
    _need(type(retain_active) is bool and type(capture_commands) is bool
          and type(unprocessed_due_liquidation) is bool, "explicit order-view retention")
    if command_count is not None:
        _integer(command_count)
    _need(isinstance(payload, Mapping) and set(payload) == ORDER_VIEWS_FIELDS,
          "exact order-view fields")
    _need(payload["schema"] == ORDER_VIEWS_SCHEMA, "order-view version")
    from .native_event_chronology_wire import wire_binding
    _need(type(owned_policy) is bool,'explicit owned codec binding')
    _need(type(capacity_policy) is bool and (not capacity_policy or owned_policy),'explicit V2 capacity codec binding')
    _need(payload["bundle_fingerprint"] == wire_binding(profile)[2], "order-view bundle")
    _need(_integer(payload["bar_index"]) == bar_index, "committed order-view bar")
    active, dispositions = payload["active_orders"], payload["command_dispositions"]
    _need((active is not None) == retain_active, "active-order retention identity")
    _need((dispositions is not None) == capture_commands, "command-capture retention identity")
    cells = 5
    if active is not None:
        _need(isinstance(active, tuple), "typed active-order tuple")
        seen = set()
        for row in active:
            _need(isinstance(row, tuple) and len(row) == 14, "active-order row14")
            cells += 15
            _need(cells <= 100_000, "order-view cell budget")
            identity = _integer(row[0])
            _need(identity not in seen, "unique active order identity")
            seen.add(identity)
            _integer(row[1], 0, n_symbols - 1)
            _need(type(row[2]) is int and row[2] in {-1, 1}, "active-order side")
            kind = _integer(row[3], 0, 3)
            _need(_float(row[4]) > 0.0, "positive active quantity")
            price, trigger = _float(row[5], minimum=0.0), _float(row[6], minimum=0.0)
            _need(kind not in {1, 3} or price > 0.0, "positive limit price")
            _need(kind not in {2, 3} or trigger > 0.0, "positive trigger price")
            _integer(row[7], 0, 3); _integer(row[8], 0, I64_MAX)
            for value in row[9:12]: _integer(value, -1)
            _integer(row[12], 0, 2); _integer(row[13], 0, 1)
    if dispositions is not None:
        _need(isinstance(dispositions, tuple), "typed command-disposition tuple")
        if command_count is not None:
            if ingress_completed is not None:
                _need(type(ingress_completed) is bool,'exact committed input completion')
                _need(ingress_completed or not command_count or unprocessed_due_liquidation,'nonempty preempted input authority')
                _need(len(dispositions)==(command_count if ingress_completed else 0),'complete native ingress dispositions')
            else:
                _need(len(dispositions) == command_count
                      or (not dispositions and unprocessed_due_liquidation), "complete command dispositions")
        spans = []
        previous_ingress_end = 0
        max_reject = 14 if capacity_policy else 13 if owned_policy else 8
        for local_index, row in enumerate(dispositions):
            _need(isinstance(row, tuple) and len(row) == 10, "command-disposition row10")
            cells += 11
            _need(cells <= 100_000, "order-view cell budget")
            _need(_integer(row[0]) == local_index, "stable local command row")
            _integer(row[1], -1); action = _integer(row[2], I64_MIN)
            _integer(row[3], -1); _integer(row[4], -1)
            _need(type(row[5]) is bool, "exact accepted boolean")
            reason = _integer(row[6])
            _need(reason <= max_reject or (action == COMMAND_ACTION_REPLACE and reason in (
                      REJECT_FOK_INSUFFICIENT_QUANTITY, REJECT_EXPIRED_REPLACEMENT,
                  )),
                  "valid command rejection code")
            _need((row[5] and reason == 0) or (not row[5] and reason > 0), "command acceptance/reason")
            _need(0 <= action <= 4 or (not row[5] and reason == 6), "unsupported action must be rejected explicitly")
            _integer(row[7])
            first, end = _integer(row[8]), _integer(row[9])
            _need(first < end <= legacy_event_count,
                  "command spans within committed legacy events")
            if action != COMMAND_ACTION_REPLACE:
                _need(previous_ingress_end <= first, "stable ingress command spans")
                previous_ingress_end = end
            spans.append((first, end))
        previous_end = 0
        for first, end in sorted(spans):
            _need(previous_end <= first, "non-overlapping command spans")
            previous_end = end
    return ChronologyOrderViewsV1(bar_index, active, dispositions)
