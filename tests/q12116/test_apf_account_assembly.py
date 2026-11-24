"""Synthetic return-only APF assembly; no execution or fitted research model."""

from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
import inspect
import json
import math
import sys

import numpy as np

from quantbt.diagnostics.apf.baseline import PortfolioBaseline
from quantbt.diagnostics.apf.contribution import _weights, baseline_weights
from quantbt.diagnostics.apf.contracts import RunKey
from quantbt.diagnostics.apf.recipes import APFMandate
from quantbt.diagnostics.apf.service import QuantBTDiagnostics
from quantbt.diagnostics.apf.sources import InMemoryEvidenceSource
from quantbt.walkforward import _score_returns_positions_python

from tests.apf_q12113.fixtures import YEAR, bundle, manifest, plan


RECORDER = None
TRACE = []


def record(name, **typed_values):
    row = deepcopy(dict(name=name, **typed_values))
    TRACE.append(row)
    if RECORDER is not None:
        RECORDER(row)


def _source_contracts():
    sources = {}
    for original in (_score_returns_positions_python, baseline_weights, _weights):
        function = getattr(sys.modules[original.__module__], original.__name__)
        source = inspect.getsource(function)
        sources[original.__name__] = dict(
            module=function.__module__, qualname=function.__qualname__,
            function_id=id(function), source=source,
            source_sha256=sha256(source.encode()).hexdigest(),
        )
    return sources


def _score_and_capital(returns, positions, baseline, keys, mandate):
    score_function = getattr(
        sys.modules[_score_returns_positions_python.__module__],
        _score_returns_positions_python.__name__,
    )
    capital_owner = sys.modules[baseline_weights.__module__]
    base, cash = capital_owner.baseline_weights(baseline, keys, mandate.initial_capital)
    base_bytes = base.tobytes()
    allocated, reason = capital_owner._weights(base, cash, 2, keys, 0.1, mandate)
    return dict(
        score=score_function(returns, positions, 365.0),
        baseline_weights=base.copy(), cash_weight=cash,
        base_bytes_before_insertion=base_bytes, base_bytes_after_insertion=base.tobytes(),
        insertion=allocated, insertion_reason=reason,
    )


def _report(result):
    return dict(
        identity=result.identity, data=result.to_dict(), json=result.to_json(),
        markdown=result.markdown(), public_data=result.to_dict(public=True),
        public_json=result.to_json(public=True),
    )


def _no_fabricated_sleeves(value):
    if isinstance(value, dict):
        for key, item in value.items():
            assert key not in {"sleeve_pnl", "assigned_net_pnl", "components"}
            if key == "attribution":
                assert isinstance(item, str) and item in {"ACCOUNT_ONLY", "UNAVAILABLE"}
            _no_fabricated_sleeves(item)
    elif isinstance(value, list):
        for item in value:
            _no_fabricated_sleeves(item)


def exercise() -> dict:
    TRACE.clear()
    account_meta = manifest(run="synthetic-shared-account", evidence_role="IS")
    account_meta["scope"] = dict(
        scope_id="synthetic-shared-account", kind="ACCOUNT",
        members=["synthetic-sleeve-a", "synthetic-sleeve-b"], attribution="ACCOUNT_ONLY",
    )
    account = bundle((1000.0, 1100.0, 1045.0), times=(0, YEAR // 2, YEAR), meta=account_meta)
    sleeve_meta = deepcopy(account_meta)
    sleeve_meta["key"]["run_id"] = "synthetic-unreconciled-sleeve"
    sleeve_meta["scope"] = dict(
        scope_id="synthetic-unreconciled-sleeve", kind="SLEEVE", members=[],
        attribution="UNAVAILABLE",
    )
    sleeve = bundle((1000.0, 1100.0, 1045.0), times=(0, YEAR // 2, YEAR), meta=sleeve_meta)
    return_plan = plan(allowed_roles=("IS",))
    keys = tuple(RunKey(**manifest(run=name)["key"]) for name in (
        "synthetic-incumbent-100", "synthetic-incumbent-200", "synthetic-candidate",
    ))
    baseline = PortfolioBaseline.from_dict(dict(
        schema="quantbt.apf_baseline.v1", baseline_id="synthetic-paid-capital",
        revision="1", available_at_ns=0, scope_id="synthetic-shared-account",
        capital_source_digest=sha256(b"SYNTHETIC_CAPITAL_100_200_CASH_700").hexdigest(),
        constituents=[dict(run_key=asdict(key), alpha_family_id=key.run_id,
                           allocated_capital=capital)
                      for key, capital in zip(keys[:2], (100.0, 200.0))],
    ))
    mandate = APFMandate(
        candidate_role="return_enhancer", funding_rule="proportional", initial_capital=1000.0,
        sizes=(0.0, 0.1), cash_return_per_period=0.0, allocator_cost_per_period=0.0,
        materiality=0.0, dd_noninferiority=0.0, es_noninferiority=0.0,
        reserve_floor=0.1, candidate_cap=0.2,
    )
    returns = np.array([0.125, -0.125, 0.25, 0.0], dtype=np.float64)
    positions = np.array([[1.0], [1.0], [-1.0], [0.0]], dtype=np.float64)
    service = QuantBTDiagnostics(InMemoryEvidenceSource((account, sleeve)))

    def inputs():
        return dict(
            sources=_source_contracts(), returns=returns.copy(), positions=positions.copy(),
            returns_bytes=returns.tobytes(), positions_bytes=positions.tobytes(),
            account_payload=account.record.payload, account_identity=account.identity,
            sleeve_payload=sleeve.record.payload, sleeve_identity=sleeve.identity,
            baseline_payload=baseline.record.payload, baseline_identity=baseline.record.identity,
            mandate=asdict(mandate), mandate_identity=mandate.identity,
            plan=asdict(return_plan), plan_identity=return_plan.identity,
            keys=tuple(asdict(key) for key in keys),
        )

    before_inputs = inputs()
    record("before-inputs", **before_inputs)
    before = _score_and_capital(returns, positions, baseline, keys, mandate)
    record("before-score-capital", **before)
    record("account-prepare-input", run=asdict(account.manifest.key),
           evidence=account.record.data, plan=asdict(return_plan), work=dict(service.work))
    account_result = service.prepare_returns(runs=(account.manifest.key,), plan=return_plan)
    account_report = _report(account_result)
    record("account-report", **account_report, work=dict(service.work))
    record("sleeve-prepare-input", run=asdict(sleeve.manifest.key),
           evidence=sleeve.record.data, plan=asdict(return_plan), work=dict(service.work))
    sleeve_result = service.prepare_returns(runs=(sleeve.manifest.key,), plan=return_plan)
    sleeve_report = _report(sleeve_result)
    record("unreconciled-sleeve-report", **sleeve_report, work=dict(service.work))
    after = _score_and_capital(returns, positions, baseline, keys, mandate)
    after_inputs = inputs()
    record("after-score-capital", **after)
    record("after-inputs", **after_inputs)

    positive = account_report["data"]
    assert positive["schema"] == "quantbt.apf_result.v1"
    assert positive["status"] == "QUALIFIED_LEVEL_R" and len(positive["series"]) == 1
    series = positive["series"][0]
    assert series["manifest"]["scope"] == account_meta["scope"]
    panel = series["panel"]
    assert panel["schema"] == "quantbt.canonical_return_panel.v1"
    assert panel["status"] == "SUPPORTED_RETURN"
    assert panel["qualified_intervals"] == panel["observed_intervals"] == 2
    assert len(panel["rows"]) == 3 and panel["rows"][0]["simple_net_return"] is None
    np.testing.assert_allclose(
        [row["simple_net_return"] for row in panel["rows"][1:]], [0.1, -0.05],
        rtol=0.0, atol=1e-15,
    )
    np.testing.assert_allclose(panel["metrics"]["total_return"]["value"], 45.0 / 1000.0,
                               rtol=0.0, atol=1e-15)
    assert [row["net_pnl"] for row in panel["rows"][1:]] == [100.0, -55.0]
    assert panel["metrics"]["closed_trade_profit_factor"]["value"] is None
    assert panel["metrics"]["closed_action_win_rate"]["value"] is None
    assert "analysis" not in positive and "joint_replay" not in positive
    assert "synthetic-shared-account" in account_report["markdown"]
    assert "SUPPORTED_RETURN" in account_report["markdown"]
    assert all(member not in account_report["markdown"] for member in account_meta["scope"]["members"])
    assert len(account_report["public_data"]["panels"]) == 1
    assert account_report["public_data"]["panels"][0]["metrics"] == panel["metrics"]

    negative = sleeve_report["data"]
    assert negative["status"] == "PARTIAL_EVIDENCE" and len(negative["series"]) == 1
    blocked = negative["series"][0]["panel"]
    assert blocked["status"] == "BLOCKED" and blocked["qualified_intervals"] == 0
    assert "ATTRIBUTION_UNAVAILABLE" in blocked["reasons"]
    assert blocked["metrics"]["total_return"]["value"] is None
    assert all(row["simple_net_return"] is None for row in blocked["rows"])
    assert [row["native_equity"] for row in blocked["rows"]] == [1000.0, 1100.0, 1045.0]
    assert "ATTRIBUTION_UNAVAILABLE" in sleeve_report["markdown"]
    assert "UNAVAILABLE" in sleeve_report["markdown"]
    assert len(sleeve_report["public_data"]["panels"]) == 1
    assert "ATTRIBUTION_UNAVAILABLE" in sleeve_report["public_data"]["panels"][0]["reasons"]
    for report in (account_report, sleeve_report):
        assert json.loads(report["json"]) == report["data"]
        assert json.loads(report["public_json"]) == report["public_data"]
        _no_fabricated_sleeves(report["data"])
        _no_fabricated_sleeves(report["public_data"])

    expected_score = (1.0 / 16.0, math.sqrt(5.0 / 192.0), math.sqrt(219.0) / 2.0, 3.0, 3.0)
    for calculated in (before, after):
        np.testing.assert_allclose(calculated["score"], expected_score, rtol=0.0, atol=1e-14)
        np.testing.assert_array_equal(calculated["baseline_weights"], [0.1, 0.2, 0.0])
        assert calculated["cash_weight"] == 0.7
        assert calculated["base_bytes_before_insertion"] == calculated["base_bytes_after_insertion"]
        assert calculated["insertion_reason"] is None
        weights, cash, control, control_cash = calculated["insertion"]
        np.testing.assert_allclose(weights, [0.09, 0.18, 0.1], rtol=0.0, atol=1e-15)
        np.testing.assert_allclose(control, [0.09, 0.18, 0.0], rtol=0.0, atol=1e-15)
        np.testing.assert_allclose([cash, control_cash], [0.63, 0.73], rtol=0.0, atol=1e-15)
        np.testing.assert_allclose([sum(weights) + cash, sum(control) + control_cash],
                                   [1.0, 1.0], rtol=0.0, atol=1e-15)
    for name in ("returns", "positions"):
        np.testing.assert_array_equal(before_inputs[name], after_inputs[name])
    assert {k: v for k, v in before_inputs.items() if k not in {"returns", "positions"}} == {
        k: v for k, v in after_inputs.items() if k not in {"returns", "positions"}
    }
    np.testing.assert_array_equal(before["score"], after["score"])
    np.testing.assert_array_equal(before["baseline_weights"], after["baseline_weights"])
    assert before["cash_weight"] == after["cash_weight"]
    for original, current in zip(before["insertion"], after["insertion"]):
        np.testing.assert_array_equal(original, current)
    assert service.work["normalizations"] == 2 and service.work["financial_replays"] == 0

    proof = dict(
        scope="SYNTHETIC_ACCOUNT_ASSEMBLY_AND_FIXED_ALGEBRA_NOT_FINANCIAL_OR_OOS_EVIDENCE",
        before_inputs=before_inputs, before_score_capital=before,
        account_report=account_report, unreconciled_sleeve_report=sleeve_report,
        after_inputs=after_inputs, after_score_capital=after, expected_score=expected_score,
        work=dict(service.work),
        limits=("No inferred sleeve PnL, fills, venue calibration or independent OOS claim.",
                "Current function nonmutation only; historical source authentication is separate.",
                "Fixed capital algebra is not an allocator fit or realized attribution."),
    )
    record("assembly-proof", **proof)
    return proof


def test_current_account_only_and_score_capital_assembly():
    exercise()
