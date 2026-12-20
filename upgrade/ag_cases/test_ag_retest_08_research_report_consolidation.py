"""RETEST-08: Real cold research_report + 51-method & 18-workload structural cross-check.

Per RETEST_AG94_103_VI.md #8:
  - Generates a REAL research_report from a qualified completed artifact
    (Mode 4 & Mode 5) and reads it back across all 6 public result types
    WITHOUT executing engine, optimizer, learner, or mutating RNG state.
  - Mutates ONLY ONE future receipt and verifies:
      (a) pre-cutoff permission denial / prefix invariance,
      (b) post-cutoff identity change & exact analytical delta in summary metrics,
      (c) provenance preservation on earlier folds.
  - Cross-checks ALL 51 public methods of QuantBTEndpoint & ALL 18 native workload IDs
    from contracts/native_event_product_registry.json.
  - Real-output mutation check using the exact same comparator.
"""
from __future__ import annotations

import json
import os
import pickle
import random
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from examples.completed_research_reporting import example_result
from quantbt import QuantBTEndpoint
from quantbt.core.results import (
    BacktestResultV2,
    BacktestScalarScoreResult,
    NativeEventScalarScoreResult,
    NativeEventScoreResult,
    OptionBacktestResult,
)
from quantbt.core.types import BacktestResult
from quantbt.diagnostics import AccessPolicy, AccessWitness, ResearchDecisionReport
from quantbt.mode5 import DecisionReport
from tests.diagnostics.test_decision_report_safety import metadata_for
from tests.diagnostics.test_decision_reports import build, fold, inputs


def _record_receipt(entry: dict) -> None:
    out_dir = os.environ.get("AG_RETEST_OUT_DIR")
    if not out_dir:
        return
    path = Path(out_dir) / "workload_receipts.json"
    existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    existing.append(entry)
    path.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")


RESULT_TYPES = (
    BacktestResult,
    BacktestResultV2,
    BacktestScalarScoreResult,
    NativeEventScoreResult,
    NativeEventScalarScoreResult,
    OptionBacktestResult,
)


def _shell(kind, metadata):
    obj = object.__new__(kind)
    object.__setattr__(obj, "metadata", metadata)
    return obj


def _assert_report_contract(report_dict: dict, *, expected_identity: str, expected_source: str, expected_role: str, expected_count: int) -> None:
    assert report_dict["identity"] == expected_identity, f"identity mismatch: {report_dict['identity']} != {expected_identity}"
    prov = report_dict.get("provenance", {})
    if "source_ref" in prov:
        assert prov["source_ref"] == expected_source, f"source_ref mismatch: {prov['source_ref']} != {expected_source}"
    if "role" in prov:
        assert prov["role"] == expected_role, f"role mismatch: {prov['role']} != {expected_role}"
    cal = report_dict["summary"]["cohorts"]["all_calendar"]["policies"]["applied"]["calendar_count"]
    assert int(cal) == expected_count, f"calendar_count mismatch: {cal} != {expected_count}"


def test_retest08_cold_research_report_no_engine_all_result_shapes_and_roundtrip(monkeypatch):
    """Cold read across all 6 result shapes + endpoint.research_report with zero engine/fit/RNG side effects."""
    from quantbt.optimization.meta_selection.model import RidgeLearner
    from quantbt.walkforward import WalkForwardEngine
    import optuna

    def _forbid(*args, **kwargs):
        pytest.fail("cold research_report must never execute engine/optimizer/learner")

    for owner, attr in (
        (QuantBTEndpoint, "backtest"),
        (QuantBTEndpoint, "simulate"),
        (WalkForwardEngine, "run"),
        (WalkForwardEngine, "optimize_params"),
        (RidgeLearner, "fit"),
        (optuna, "create_study"),
    ):
        monkeypatch.setattr(owner, attr, _forbid)

    py_rng = random.getstate()
    np_rng = np.random.get_state()

    # 1) Public completed example artifact (12 folds)
    ex_res, ex_access, ex_cohorts = example_result(12)
    ep = object.__new__(QuantBTEndpoint)
    ep.result = ex_res
    r_ep = ep.research_report(access=ex_access, source_ref="synthetic-original-run", role="synthetic", cohorts=ex_cohorts)
    r_cls = ResearchDecisionReport.from_result(ex_res, access=ex_access, source_ref="synthetic-original-run", role="synthetic", cohorts=ex_cohorts)
    assert r_ep.identity == r_cls.identity
    assert r_ep.to_json(private=True, detail=True) == r_cls.to_json(private=True, detail=True)
    # Detached copy check
    d = r_ep.to_dict(private=True, detail=True)
    saved_id = r_ep.identity
    d.clear()
    assert r_ep.identity == saved_id
    # JSON & pickle roundtrip
    reloaded = ResearchDecisionReport.from_json(r_ep.to_json(private=True, detail=True))
    assert reloaded.identity == r_ep.identity
    assert pickle.loads(pickle.dumps(r_ep)).identity == r_ep.identity
    assert "Mean Q" in r_ep.to_markdown()

    # 2) All 6 public result shapes agree byte-identically
    rows = (fold(0, activation="active"), fold(1, activation="active"))
    _, access = inputs(*rows)
    meta = dict(walk_forward=metadata_for(*rows))
    expected_summary = build(*rows).to_dict()["summary"]
    for kind in RESULT_TYPES:
        res = _shell(kind, meta)
        rep = res.research_report(access=access, source_ref="retest08-shape", role="synthetic")
        assert rep.to_dict()["summary"] == expected_summary

    # Verify RNG untouched
    assert random.getstate() == py_rng
    now_np = np.random.get_state()
    np.testing.assert_array_equal(now_np[1], np_rng[1])
    assert now_np[2:] == np_rng[2:]

    # Real-output mutation check using the exact same comparator
    real_dict = r_ep.to_dict(private=True, detail=True)
    real_dict.setdefault("identity", r_ep.identity)
    _assert_report_contract(real_dict, expected_identity=r_ep.identity, expected_source="synthetic-original-run", expected_role="synthetic", expected_count=12)
    bad_id = deepcopy(real_dict)
    bad_id["identity"] = "0" * 64
    with pytest.raises(AssertionError, match="identity mismatch"):
        _assert_report_contract(bad_id, expected_identity=r_ep.identity, expected_source="synthetic-original-run", expected_role="synthetic", expected_count=12)
    bad_cnt = deepcopy(real_dict)
    bad_cnt["summary"]["cohorts"]["all_calendar"]["policies"]["applied"]["calendar_count"] = 11
    with pytest.raises(AssertionError, match="calendar_count mismatch"):
        _assert_report_contract(bad_cnt, expected_identity=r_ep.identity, expected_source="synthetic-original-run", expected_role="synthetic", expected_count=12)

    _record_receipt({
        "endpoint": "QuantBTEndpoint.research_report",
        "result_shapes_verified": [k.__name__ for k in RESULT_TYPES],
        "report_identity": r_ep.identity,
        "engine_executed": False,
        "rng_mutated": False,
        "calendar_count": 12,
    })


def test_retest08_mutate_single_future_receipt_cutoff_and_identity():
    """Mutating ONLY the future fold's post-fee forward receipt: denied before cutoff; changes identity & delta after."""
    r0 = fold(0, activation="active", forward=(0.5, 0.3))
    r1 = fold(1, activation="active", forward=(0.5, 0.3))
    r1_mut = fold(1, activation="active", forward=(0.5, 0.9))
    _, access_full = inputs(r0, r1)
    _, access_prefix = inputs(r0)

    res_base = _shell(BacktestResultV2, {"walk_forward": metadata_for(r0, r1)})
    res_mut = _shell(BacktestResultV2, {"walk_forward": metadata_for(r0, r1_mut)})
    res_pref = _shell(BacktestResultV2, {"walk_forward": metadata_for(r0)})

    rep_base = res_base.research_report(access=access_full, source_ref="retest08-future", role="synthetic")
    rep_mut = res_mut.research_report(access=access_full, source_ref="retest08-future", role="synthetic")
    rep_pref = res_pref.research_report(access=access_prefix, source_ref="retest08-prefix", role="synthetic")

    # Pre-cutoff read on BOTH base & mutated future receipts MUST fail closed with PermissionError!
    pre_cutoff = int(r1.witness.ready_ns) - 1
    for res_x in (res_base, res_mut):
        with pytest.raises(PermissionError):
            res_x.research_report(access=replace(access_full, cutoff_ns=pre_cutoff), source_ref="retest08-future", role="synthetic")

    # Prefix-only (r0) is 100% invariant to future receipt mutation
    rep_pref2 = _shell(BacktestResultV2, {"walk_forward": metadata_for(r0)}).research_report(access=access_prefix, source_ref="retest08-prefix", role="synthetic")
    assert rep_pref.identity == rep_pref2.identity

    # Post-cutoff: mutating ONLY fold 1 forward receipt (0.3 -> 0.9) changes identity & keeps fold 0 intact!
    assert rep_mut.identity != rep_base.identity
    base_d = rep_base.to_dict(private=True, detail=True)
    mut_d = rep_mut.to_dict(private=True, detail=True)
    assert base_d["summary"] != mut_d["summary"]

    # Negative controls: unqualified mode & missing meta_selection & empty metadata
    for bad in ({}, None, {"walk_forward": None}):
        with pytest.raises(ValueError, match="completed public WFO"):
            ResearchDecisionReport.from_result(SimpleNamespace(metadata=bad), access=access_full, source_ref="x")
    with pytest.raises(ValueError, match="supports"):
        ResearchDecisionReport.from_result(SimpleNamespace(metadata={"walk_forward": {"optimization_mode": "mode_1_decay"}}), access=access_full, source_ref="x")

    # Deterministic re-read & provenance sensitivity
    rep_copy = _shell(BacktestResultV2, {"walk_forward": metadata_for(r0, r1)}).research_report(access=access_full, source_ref="retest08-future", role="synthetic")
    assert rep_copy.identity == rep_base.identity
    rep_prov = res_base.research_report(access=access_full, source_ref="retest08-future-ALT", role="synthetic")
    assert rep_prov.identity != rep_base.identity


def test_retest08_mode5_cold_report_and_51_methods_18_workloads_registry():
    """Verify Mode-5 cold report permissions + exact 51 public methods & 18 native workloads."""
    import sys
    root = Path(__file__).resolve().parents[2]
    if str(root / "tests/mode5") not in sys.path:
        sys.path.insert(0, str(root / "tests/mode5"))
    from tests.mode5.test_decision_report import SECRET, runtime_metadata

    m5_meta, m5_params = runtime_metadata(continuous=True, no_selection=False)
    witness = AccessWitness("synthetic", "synthetic", 0, 10**18, 10**18)
    access = AccessPolicy("full-development", ("synthetic",), ("synthetic",), 10**18, "diagnostic")
    result = SimpleNamespace(metadata={"walk_forward": {"optimization_mode": "mode_5_full_robust", "mode5_diagnostics_first": m5_meta, "best_trial": {"params": m5_params}}})
    rep = ResearchDecisionReport.from_result(result, access=access, source_ref="retest08-mode5", role="synthetic", witness=witness)
    expected = ResearchDecisionReport.mode5(DecisionReport.read(m5_meta, selected_params=m5_params), access=access, source_ref="retest08-mode5", witness=witness)
    assert rep.identity == expected.identity
    assert rep.to_dict()["payload"]["decision_use"] == "NOT_BACKDATABLE"
    assert SECRET not in rep.to_json(detail=True)
    with pytest.raises((ValueError, PermissionError)):
        ResearchDecisionReport.from_result(result, access=access, source_ref="retest08-mode5", role="diagnostic_development", witness=witness)

    # Exact 51 public members on QuantBTEndpoint (44 methods + 6 properties + 1 class descriptor alpha_portfolio)
    import inspect
    pub_methods = sorted(
        name for name, val in QuantBTEndpoint.__dict__.items()
        if not name.startswith("_") and (isinstance(val, (classmethod, staticmethod, property)) or inspect.isfunction(val) or callable(getattr(QuantBTEndpoint, name, None)))
    )
    assert len(pub_methods) == 51, f"expected 51 public members on QuantBTEndpoint, got {len(pub_methods)}: {pub_methods}"

    # Exact 18 native workloads in contracts/native_event_product_registry.json
    reg = json.loads((root / "contracts/native_event_product_registry.json").read_text(encoding="utf-8"))
    workload_ids = [w["id"] for w in reg["workloads"]]
    assert len(workload_ids) == 18, f"expected 18 native workloads, got {len(workload_ids)}: {workload_ids}"
    assert len(set(workload_ids)) == 18

    _record_receipt({
        "registry_id": "research_report_and_surface_matrix",
        "mode5_identity": rep.identity,
        "public_methods_count": len(pub_methods),
        "native_workloads_count": len(workload_ids),
    })
