"""Exact passive record types admitted by the callback state codec."""
def registry():
    from ..core.bar_input_stream import BarInputPolicyV1, BarInputAdmissionV1
    from ..core.chronological_cancel_scope import CancelCreatorScopeV1
    from ..core.fill_group_policy import ActualFillGroupV1
    from ..core.orders import OrderAction, OrderActivationPolicy, OrderCommand
    from ..core.owned_protection import OwnedProtectionV2
    from ..core.parent_outcomes import ParentOutcomeFacts
    from ..core.preprocessor import MarketDataSignature
    from ..core.portfolio_conditional import PortfolioTargetV1
    from ..core.reactive import NativeFillEvent, NativeOrderEvent, NativeActiveOrderSnapshot
    from ..core.schema import OrderSide, OrderType, TimeInForce, LiquiditySide
    from ._native_event_rust import _RustNativeProjection, _ScheduledPrimitiveBatch
    from .native_event import _ReactiveOrderState
    classes = (BarInputPolicyV1, BarInputAdmissionV1, CancelCreatorScopeV1, ActualFillGroupV1,
        OrderAction, OrderActivationPolicy, OrderCommand, OwnedProtectionV2, ParentOutcomeFacts,
        PortfolioTargetV1, NativeFillEvent, NativeOrderEvent, NativeActiveOrderSnapshot,
        OrderSide, OrderType, TimeInForce, LiquiditySide, _RustNativeProjection,
        _ScheduledPrimitiveBatch, _ReactiveOrderState, MarketDataSignature)
    return {cls.__name__: cls for cls in classes}
