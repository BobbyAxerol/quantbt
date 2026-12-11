"""Admission for fill-triggered order-group closure; no financial owner."""
from __future__ import annotations

import math
from numbers import Integral

from .event_chronology_contract import ChronologicalOHLCV1
from .schema import OrderType, TimeInForce

DCA_STATIC_LEGACY = 'static_legacy'
DCA_CANCEL_PENDING_V1 = 'cancel_pending_on_exit_v1'
DCA_ACTUAL_FILL_V1 = 'actual_fill_vwap_v1'
DCA_OWNED_FILL_V2 = 'owned_actual_fill_v2'


def require_explicit_linked_oco_model(commands) -> None:
    """Guard the SDK's implicit V2 model at linked price protection admission."""
    if any(
        order.parent_order_id is not None and order.oco_group_id is not None
        and order.order_type in (OrderType.LIMIT, OrderType.STOP_MARKET, OrderType.STOP_LIMIT)
        for order in commands
    ):
        raise NotImplementedError(
            "EVENT_LINKED_OCO_REQUIRES_EXECUTION_MODEL: select ChronologicalOHLCV1 "
            "or CloseIngressOHLCV1 with verified opening clocks and a declared path. "
            "Explicit event_lifecycle_v2_next_bar_close is available for unordered historical reproduction."
        )


def validate_dca_cycle_spec(spec):
    if spec.cycle_policy not in {DCA_STATIC_LEGACY, DCA_CANCEL_PENDING_V1,DCA_ACTUAL_FILL_V1,DCA_OWNED_FILL_V2}:
        raise ValueError('unsupported DCA cycle_policy')
    if spec.cycle_policy == DCA_STATIC_LEGACY:
        return
    if spec.cycle_policy in {DCA_ACTUAL_FILL_V1,DCA_OWNED_FILL_V2}:
        from .fill_group_policy import ActualFillGroupV1
        ActualFillGroupV1(spec.take_profit_pct,spec.stop_loss_pct)
        if spec.take_profit_price is not None or spec.stop_loss_price is not None:
            raise ValueError('actual_fill_vwap_v1 requires percentage protection without absolute exit prices')
    if spec.cycle_policy==DCA_OWNED_FILL_V2:
        if not isinstance(spec.strategy_id,str) or not spec.strategy_id.strip() or spec.strategy_id=='__account__':
            raise ValueError('owned_actual_fill_v2 requires a nonreserved strategy_id')
    if not isinstance(spec.package_id,str) or not spec.package_id.strip():
        raise ValueError('DCA cycle requires a nonempty package_id')
    if isinstance(spec.safety_order_count,bool) or not isinstance(spec.safety_order_count,Integral):
        raise ValueError('DCA cycle requires an integer safety_order_count')
    if spec.entry_price is None:
        raise ValueError('DCA cycle requires an explicit predeclared reference entry_price')
    if spec.base_notional is not None or spec.safety_notional is not None:
        raise ValueError('DCA cycle requires explicit quantities; notional sizing needs an instrument multiplier contract')
    for name in ('entry_price','base_qty','base_notional','safety_qty','safety_notional',
                 'step_pct','step_scale','volume_scale','take_profit_price','stop_loss_price',
                 'take_profit_pct','stop_loss_pct'):
        value=getattr(spec,name)
        if value is not None and (not math.isfinite(value) or value<=0):
            raise ValueError(f'DCA cycle {name} must be finite and positive')
    if not spec.reduce_only_exits or spec.exit_tif is not TimeInForce.GTC or spec.safety_tif is not TimeInForce.GTC:
        raise ValueError('DCA cycle requires reduce-only exits and GTC safety/exit orders')
    if all(getattr(spec,n) is None for n in ('take_profit_price','stop_loss_price','take_profit_pct','stop_loss_pct')):
        raise ValueError('DCA cycle requires TP or SL protection')
    import pandas as pd
    if spec.exit_timestamp is not None and pd.Timestamp(spec.exit_timestamp)!=pd.Timestamp(spec.entry_timestamp):
        raise ValueError('DCA cycle requires one entry/protection activation boundary')


def require_python_v4(chronology, backend, runtime='legacy_python_loop'):
    if (not isinstance(chronology,ChronologicalOHLCV1) or backend!='python'
            or runtime!='legacy_python_loop'):
        raise ValueError('close_group_on_flat_fill requires explicit Python V4 '
                         "(native_backend='python', ChronologicalOHLCV1, legacy_python_loop)")


def require_chronological_owner(chronology,backend,runtime='legacy_python_loop'):
    if backend!='rust':return require_python_v4(chronology,backend,runtime)
    if not isinstance(chronology,ChronologicalOHLCV1) or runtime!='legacy_python_loop':
        raise ValueError('owned execution requires an explicit chronological full account owner')
    from ..backends._native_event_rust import _require_r1_extension
    from ..backends.native_owned_execution import require_support
    from ..backends.native_event_chronology_wire import validate_chronology_descriptor
    from .close_ingress import CloseIngressOHLCV1
    native=_require_r1_extension();require_support(native)
    if isinstance(chronology,CloseIngressOHLCV1) and not callable(getattr(native.FullReactiveSessionCore,'set_close_ingress_ohlc_v1',None)):
        raise NotImplementedError('close ingress transport requires its versioned native setter')
    descriptor=(native.event_close_ingress_descriptor_v1() if isinstance(chronology,CloseIngressOHLCV1)
        else native.event_chronology_descriptor_v1())
    validate_chronology_descriptor(descriptor,profile=chronology)


def validate_fill_group_commands(commands, chronology, backend, runtime='legacy_python_loop', *, complete_batch=True):
    if isinstance(chronology,ChronologicalOHLCV1) and chronology.fill_capacity is not None:
        if any(c.actual_fill_group is not None for c in commands):
            raise ValueError('actual_fill_vwap_v1 requires full eligible fills; use OwnedProtectionV2 for partial capacity')
    if any(command.close_group_on_flat_fill or command.actual_fill_group is not None
           or command.strategy_id is not None for command in commands):
        require_chronological_owner(chronology,backend,runtime)
    if complete_batch and any(command.actual_fill_group is not None for command in commands):
        from .fill_group_policy import validate_actual_fill_batch
        validate_actual_fill_batch(commands)


def refuse_native_fill_group(commands):
    if any(command.close_group_on_flat_fill or command.actual_fill_group is not None
           or command.strategy_id is not None for command in commands):
        raise ValueError('close_group_on_flat_fill is supported by explicit Python V4 only; '
                         'the native ABI has no fill-triggered group closure capability')
