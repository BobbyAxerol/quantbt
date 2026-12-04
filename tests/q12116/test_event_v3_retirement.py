"""Fresh V3 runs fail closed. Archived clocks and V4 stay usable."""

from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from quantbt import AccountConfig, BacktestEngineV2, ChronologicalOHLCV1, NativeEventConfig, QuantBTEndpoint
from quantbt.core.event_contracts import (
    EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE,
    EVENT_LIFECYCLE_V3_NEXT_OPEN,
    get_event_clock_contract,
)
from quantbt.core.execution_contract import ExecutionContract
from quantbt.planning.resolve import resolve_execution_plan


V3 = EVENT_LIFECYCLE_V3_NEXT_OPEN
V2 = EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE
V4_GUIDANCE = r"EVENT_V3_RETIRED:.+event_driven_chronological.+opening_ns"


@pytest.mark.parametrize("contract", [
    V3, " EVENT_V3 ", "lifecycle_v3", "3", 3, np.int64(3),
    get_event_clock_contract(V3), ExecutionContract.event_lifecycle_v3_next_open(),
    replace(get_event_clock_contract(V2), contract_code=3),
])
def test_retired_contract_errors_at_public_and_backend_ingress(contract):
    with pytest.raises(ValueError, match=V4_GUIDANCE):
        QuantBTEndpoint.event_driven(input_mode="orders", backend="auto", execution_contract=contract)
    with pytest.raises(ValueError, match=V4_GUIDANCE):
        NativeEventConfig(account=AccountConfig(initial_capital=100), execution_contract=contract)


@pytest.mark.parametrize("method", [QuantBTEndpoint.native_event_strategy, QuantBTEndpoint.orders])
def test_old_factory_routes_fail_closed(method):
    with pytest.raises(ValueError, match=V4_GUIDANCE):
        method(execution_contract=V3)


@pytest.mark.parametrize("version", ["v3", "event_v3", "lifecycle_v3", V3, 3])
def test_compatibility_version_cannot_fall_back_to_v2(version):
    with pytest.raises(ValueError, match=V4_GUIDANCE):
        QuantBTEndpoint.orders(event_engine_version=version)
    with pytest.raises(ValueError, match=V4_GUIDANCE):
        BacktestEngineV2(backend="native_event", event_engine_version=version, auto_run=False)
    with pytest.raises(ValueError, match=V4_GUIDANCE):
        QuantBTEndpoint.event_driven(input_mode="strategy", event_engine_version=version)


def test_old_endpoint_config_and_plan_refuse_before_execution(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("retired V3 reached work planning or market execution")

    with pytest.raises(ValueError, match=V4_GUIDANCE):
        resolve_execution_plan(SimpleNamespace(execution_contract_id=V3), rust_capability_loader=unexpected)
    with pytest.raises(ValueError, match=V4_GUIDANCE):
        QuantBTEndpoint.prepare_execution_plan(market=None, instruments=None, timing_contract=V3)

    from quantbt.preparation.native_execution import NativeExecutionPreparationCache

    with pytest.raises(ValueError, match=V4_GUIDANCE):
        NativeExecutionPreparationCache.prepare_template(
            None, None, contract_sizes=None, leverages=None, fee_rates=None,
            initial_capital=100, maintenance_ratio=.05, slippage_rate=0,
            use_funding=False, event_contract_code=3,
        )

    endpoint = QuantBTEndpoint.event_driven(input_mode="orders", backend="python")
    monkeypatch.setattr(type(endpoint), "_run_orders", unexpected, raising=False)
    # Legacy serialized configs can predate __post_init__ validation.
    object.__setattr__(endpoint.config, "execution_contract", get_event_clock_contract(V3))
    with pytest.raises(ValueError, match=V4_GUIDANCE):
        QuantBTEndpoint(endpoint.config)
    with pytest.raises(ValueError, match=V4_GUIDANCE):
        endpoint.simulate()


def test_legacy_clock_readback_and_v4_factory():
    historical = get_event_clock_contract(3)
    assert historical.to_metadata()["contract_id"] == V3
    default = QuantBTEndpoint.event_driven(input_mode="orders", backend="python")
    assert get_event_clock_contract(default.config.execution_contract or V2).contract_id == V2
    corrected = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1((0, 10), "OLHC"), input_mode="orders", backend="python",
    )
    clock = get_event_clock_contract(corrected.config.execution_contract)
    assert clock.contract_code == 4
    assert corrected.config.execution_contract.path == "OLHC"
