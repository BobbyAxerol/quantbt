"""Current close-clock fixture for contract-independent W3 assertions."""

from quantbt import ExecutionConfig, QuantBTEndpoint
from quantbt.core.event_contracts import EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE


def reactive_reset_endpoint(data):
    return QuantBTEndpoint.native_event_strategy(
        initial_capital=20_000.0,
        leverage=3.0,
        maintenance_ratio=0.005,
        fee_rate=0.0004,
        use_funding=True,
        funding_rate=data["funding_rate"],
        report_level="audit",
        native_backend="rust",
        reactive_kernel_mode="single_pass",
        reactive_runtime="numeric_every_bar_v1",
        execution_contract=EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE,
        execution=ExecutionConfig(slippage_bps=1.0),
    )
