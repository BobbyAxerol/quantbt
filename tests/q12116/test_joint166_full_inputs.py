"""Cold source-generator and exact typed request census, never execution."""
from dataclasses import replace
from pathlib import Path
import sys

import pandas as pd
import pytest

from examples._q121_carry_inputs import CarryFacts
from tools.q121_runtime.joint166_facts import JointFacts
from tools.q121_runtime.joint166_full_inputs import census, original_generator, forbidden_endpoint
from tools.q121_runtime.joint166_inputs import make_case
from tools.q121_runtime.controller_controls import request_sha256

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT/".maturin/q121-16-6/attempt-001"
DAY, HOUR = 86_400_000_000_000, 3_600_000_000_000
OPENING, CLOSING = 1641168000000000000, 1641772800000000000


def facts():
    rows = tuple((at, "100.00", "100.00") for at in range(OPENING-30*DAY, CLOSING+DAY, HOUR))
    funding = tuple((at, "0.0001") for at in range(OPENING-30*DAY, CLOSING+DAY, 8*HOUR))
    return JointFacts(CarryFacts(rows, rows, funding, "a"*64),
        tuple((at, "100.00", "101.00", "99.00", "100.00") for at,_,_ in rows),
        (BASE/"packet-b-fx-f1-01/reference-pack.json").read_bytes(),
        (BASE/"packet-b-native-schedules-02/schedules.json").read_bytes(), "b"*64, "c"*64)


def signal(frame, params, index):
    return pd.DataFrame(dict(entry_signal=1., entry_size=1., stop_value=.03,
        take_profit_value=.06, exit_long=False, exit_short=False), index=index)


@pytest.mark.parametrize("name", ("P0", "Pcash5", "Pnew5", "Pcash10", "Pnew10"))
def test_census_covers_every_event_and_keeps_exact_request_identity(name):
    inputs = make_case(facts(), name, opening_at_ns=OPENING, closing_at_ns=CLOSING, generate=signal)
    result = census(inputs)
    assert result["request_identity"]["sha256"] == request_sha256(inputs.request)
    assert sum(result["source_event_census"].values()) == len(inputs.request.financial.carry_bundle.events)
    assert result["observation_plan"]["capture_events"] is True
    assert result["observation_plan"]["grid_points"] == 7
    assert result["observation_plan"]["maximum_snapshots"] == 200000
    assert result["observation_plan"]["maximum_cells"] == 2000000
    if name.startswith("Pnew"):
        assert result["controller"]["opening_bars"] == 167
        assert result["controller"]["completed_ranges"] == 166
        assert result["controller"]["audit_rows_upper"] == 1167
    else:
        assert result["controller"] is None


def test_census_keeps_component_validation_instead_of_hashing_an_invalid_request():
    inputs = make_case(facts(), "P0", opening_at_ns=OPENING, closing_at_ns=CLOSING, generate=signal)
    # A typed replacement is rejected at ingress, not normalized for the census.
    with pytest.raises(ValueError):
        invalid = replace(inputs.request.financial, as_of=OPENING-1)
        request = replace(inputs.request, financial=invalid)
        census(replace(inputs, request=request))


def test_original_generator_is_loaded_without_constructing_a_public_endpoint():
    generate = original_generator(ROOT)
    assert generate.__module__ == "examples.q121_public_ta"
    assert generate.__globals__["QuantBTEndpoint"] is forbidden_endpoint
    index = pd.date_range("2021-12-01", periods=300, freq="h", tz="UTC")
    frame = pd.DataFrame(dict(open=100., high=101., low=99., close=100.), index=index)
    intents = generate(frame, dict(channel_bars=24, stop_atr_mult=1.), index[-48:])
    assert intents.index.equals(index[-48:]) and not intents.entry_signal.any()
    assert intents.stop_value.gt(0).all() and not intents.exit_long.any() and not intents.exit_short.any()
    assert not any(name.startswith("_quantbt_native") for name in sys.modules)


def test_cold_facade_placeholder_fails_closed():
    with pytest.raises(RuntimeError, match="ENDPOINT_EXECUTION_FORBIDDEN"):
        forbidden_endpoint()


def test_generator_origin_cannot_be_replaced_by_another_module(monkeypatch):
    original_generator(ROOT)
    from examples import q121_public_ta as original
    monkeypatch.setattr(original, "__file__", "/tmp/not-the-original-alpha.py")
    with pytest.raises(ValueError, match="source/import metadata"):
        original_generator(ROOT)


@pytest.mark.parametrize("name", ("quantbt.endpoint", "quantbt.core.engine", "quantbt.backends.financial_order_adapter",
                                  "quantbt.optimization.engine", "quantbt.backtester"))
def test_source_import_guard_denies_execution_modules_without_constructing_them(name):
    from tools.q121_runtime.joint166_source_boundary import SourceExecutionBoundary
    boundary = SourceExecutionBoundary()
    with pytest.raises(RuntimeError, match="EXECUTION_IMPORT_DENIED"):
        boundary.find_spec(name)
    assert boundary.denied == [name]


def test_source_guard_checks_loaded_modules_and_allows_data_only_contracts():
    from types import SimpleNamespace
    from tools.q121_runtime.joint166_source_boundary import SourceExecutionBoundary
    boundary = SourceExecutionBoundary()
    assert boundary.find_spec("quantbt.core.financial_replay") is None
    boundary.verify_loaded({"quantbt.backends":SimpleNamespace(),
                            "quantbt.core.financial_replay":SimpleNamespace(__file__="data-only.py")})
    with pytest.raises(ValueError, match="execution module loaded"):
        boundary.verify_loaded({"quantbt.endpoint":SimpleNamespace(__file__="actual-endpoint.py")})
