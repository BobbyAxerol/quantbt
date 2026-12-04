"""Pure source-prep tests for the original --noconftest lane and hosted Core.

No QuantBT/native imports, constructors, simulator, or optimizer. Hosted Core may
read exact reviewed Git source blobs outside the sealed source-only lane.
"""
import ast
import builtins
import importlib.util
import json
from pathlib import Path

import pytest

from tools.q121_runtime import sourceprep_pexec as prep


def test_exact_independent_arithmetic_and_completion(tmp_path, monkeypatch):
    spec = prep.build_spec()
    trace = prep.expected_trace(spec)
    if trace["status"] == "HOLD":
        from tests.metrics.source_guard import committed_blob

        assert trace["reason"] == "SOURCE_PROOF_CHANGED_REVIEW_REQUIRED"
        assert trace["source"] in dict(prep._PINS)
        assert trace["runtime_status"] == "NOT_RUN"
        assert trace["native_admission"] == "NOT_AUTHORIZED"
        assert not {"fills", "cash_count", "nav_count", "parent_completion"}.intersection(trace)
        commit = "d6ed2fb149040ab91621f459974ff308b81eb88a"
        for relative, digest in prep._PINS:
            dest = tmp_path / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(committed_blob(commit, relative, digest))
        monkeypatch.setattr(prep, "ROOT", tmp_path)
        trace = prep.expected_trace(spec)
    assert trace["status"] == "EXPECTED_SOURCE_ONLY"
    assert [(row["economic_at"], row["lots"], row["price_ticks"])
            for row in trace["fills"]] == [(2, 2, 100), (7, 2, 100), (12, 1, 111)]
    assert [row["book_event_id"] for row in trace["fills"]] == [1, 1, 2]
    assert [row["quote_count"] for row in trace["fills"]] == [200, 200, 111]
    assert trace["quote_spent_count"] == 2*100 + 2*100 + 111 == 511
    assert trace["cash_count"] == 20000 - 511 == 19489
    assert trace["base_count"] == 2 + 2 + 1 == 5
    assert trace["nav_count"] == 19489 + 5*100 == 19989
    assert trace["nav_count"] - trace["opening_nav_count"] == -11
    assert trace["balance_rows"] == [[0, 0, [19489, 0, 0, 0, 0, 0, 0]],
                                     [0, 1, [5, 0, 0, 0, 0, 0, 0]]]
    assert (trace["command_count"], trace["fill_count"], trace["rejected_count"],
            trace["cancel_count"], trace["fee_count"]) == (3, 3, 0, 0, 0)
    parent = trace["parent_completion"]
    assert parent["status"] == "Complete" and parent["reason"] == "KNOWN_TARGET_FILLED"
    assert parent["completed_at_ns"] == 12
    assert parent["filled_count"] == parent["target_count"] == parent["actual_fill_lots"] == 5
    assert all(parent[key] == 0 for key in ("working_count", "pending_count",
                                           "unreleased_count", "terminal_unfilled_count"))


def test_full_existing_request_and_transport_binding():
    spec = prep.build_spec()
    assert prep.validate_spec(spec) is None
    assert spec["constructor_bindings"]["request"] == "quantbt.core.financial_replay.FinancialReplayRequest"
    assert spec["constructor_bindings"]["request.order_bundle.algorithm_bundle.tasks[].policy"].endswith("AlgorithmSlicing")
    assert spec["schema_bindings"] == dict(financial_replay=1, order_execution=1,
                                           liquidity_execution=1, order_algorithms=1)
    assert spec["future_transport"]["status"] == "REQUIRES_SEPARATE_NATIVE_ADMISSION"
    assert spec["request"]["retention"] == "audit"
    orders = spec["request"]["order_bundle"]
    assert len(orders["algorithm_bundle"]["tasks"]) == 1
    assert orders["scheduled_commands"] == orders["opportunities"] == []
    assert orders["instruments"][0]["maker_fees"] == orders["instruments"][0]["taker_fees"] == []
    assert [event["kind"] for event in orders["liquidity_bundle"]["events"]] == ["snapshot"]*3
    assert (spec["runtime_status"], spec["test_status"], spec["native_admission"]) == (
        "NOT_RUN", "NOT_RUN", "NOT_AUTHORIZED")


def _replace(spec, path, value):
    target = spec
    for part in path[:-1]:
        target = target[part]
    target[path[-1]] = value


TASK = ("request", "order_bundle", "algorithm_bundle", "tasks", 0)
INSTRUMENT = ("request", "order_bundle", "instruments", 0)


@pytest.mark.parametrize("path,value", [
    (TASK + ("policy", "child_count"), 3),
    (TASK + ("policy", "child_count"), 0),
    (TASK + ("policy", "minimum_child_count"), 2),
    (TASK + ("template", "demand_count"), 6),
    (TASK + ("template", "demand_count"), True),
    (TASK + ("template", "demand_count"), 5.0),
    (TASK + ("template", "demand_unit"), "quote_notional"),
    (TASK + ("policy", "cadence_ns"), 10),
    (TASK + ("policy", "twap"), False),
    (TASK + ("policy", "random_seed"), 7),
    (TASK + ("submit_at",), 3),
    (TASK + ("deadline_at",), 11),
    (TASK + ("locus",), "native"),
    (INSTRUMENT + ("lower_price_ticks",), 101),
    (INSTRUMENT + ("upper_price_ticks",), 110),
    (INSTRUMENT + ("maximum_lots",), 1),
    (INSTRUMENT + ("taker_fees",), [dict(currency=0, basis="quote_notional", rate="0.01", minimum_count=0)]),
    (("request", "opening_balances", 0, 2, 0), 500),
    (("request", "fx", 1, "value"), 111.0),
    (("request", "as_of"), 11),
    (("request", "retention"), "score"),
    (("request", "order_bundle", "profile", "submit_latency_ns"), 1),
    (("request", "order_bundle", "profile", "feedback_latency_ns"), 1),
    (("request", "order_bundle", "liquidity_bundle", "events", 1, "received_at"), 15),
    (("requested_outputs",), ["nav"]),
    (("future_transport", "endpoint_kwargs", "backend"), "python"),
    (("future_transport", "endpoint_kwargs", "input_mode"), "strategy"),
    (("future_transport", "endpoint"), "unsupported.route"),
    (("native_admission",), "AUTHORIZED"),
    (("source_proof", "release_fill_facts", 2, 2), 105),
])
def test_mutations_fail_closed(path, value):
    spec = prep.build_spec()
    _replace(spec, path, value)
    with pytest.raises(ValueError, match="unsupported mutation"):
        prep.validate_spec(spec)
    with pytest.raises(ValueError):
        prep.expected_trace(spec)


@pytest.mark.parametrize("bad", [None, [], {1: "bad"}, {"x": ()}, {"x": object()},
                                 {"x": float("nan")}, {"x": float("inf")}])
def test_non_json_or_wrong_root_is_rejected(bad):
    with pytest.raises(ValueError):
        prep.validate_spec(bad)


def test_unknown_and_missing_fields_fail_closed():
    spec = prep.build_spec()
    spec["optimizer"] = {}
    with pytest.raises(ValueError):
        prep.validate_spec(spec)
    spec = prep.build_spec()
    del spec["requested_outputs"]
    with pytest.raises(ValueError):
        prep.validate_spec(spec)


def test_source_unavailable_holds_without_guessed_outputs(tmp_path, monkeypatch):
    monkeypatch.setattr(prep, "ROOT", tmp_path)
    trace = prep.expected_trace(prep.build_spec())
    assert trace["status"] == "HOLD"
    assert trace["reason"] == "SCHEDULING_SOURCE_UNAVAILABLE"
    assert not {"fills", "cash_count", "nav_count", "parent_completion"}.intersection(trace)


def test_source_drift_holds_without_guessed_outputs(monkeypatch):
    monkeypatch.setattr(Path, "read_bytes", lambda self: b"changed source")
    trace = prep.expected_trace(prep.build_spec())
    assert trace["status"] == "HOLD"
    assert trace["reason"] == "SOURCE_PROOF_CHANGED_REVIEW_REQUIRED"
    assert "fills" not in trace and "nav_count" not in trace


def test_json_determinism_and_detached_mutation():
    first, second = prep.build_spec(), prep.build_spec()
    canonical = lambda value: json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    assert canonical(first) == canonical(second)
    assert json.loads(canonical(first)) == first
    first["request"]["order_bundle"]["algorithm_bundle"]["tasks"][0]["policy"]["child_count"] = 99
    assert canonical(second) == canonical(prep.build_spec())
    trace = prep.expected_trace(second)
    assert canonical(trace) == canonical(prep.expected_trace(second))
    assert json.loads(canonical(trace)) == trace


def test_no_production_imports_or_runtime_calls_even_when_imported(monkeypatch):
    original = builtins.__import__

    def guarded(name, *args, **kwargs):
        if name.split(".")[0] in {"quantbt", "_quantbt_native", "numpy"}:
            raise AssertionError("production/native import forbidden")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)
    source_path = Path(prep.__file__)
    tree = ast.parse(source_path.read_text())
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.add(node.module)
        elif isinstance(node, ast.Call):
            assert not (isinstance(node.func, ast.Name) and node.func.id in {"eval", "exec", "__import__"})
            assert not (isinstance(node.func, ast.Attribute) and node.func.attr in {
                "simulate", "optimize", "run_financial_replay", "run_financial_account_v1", "event_driven"})
    assert imports <= {"__future__", "hashlib", "json", "math", "pathlib"}
    binding = importlib.util.spec_from_file_location("sourceprep_pexec_isolated", source_path)
    module = importlib.util.module_from_spec(binding)
    binding.loader.exec_module(module)
    module.validate_spec(module.build_spec())
    assert module.expected_trace(module.build_spec())["runtime_status"] == "NOT_RUN"
