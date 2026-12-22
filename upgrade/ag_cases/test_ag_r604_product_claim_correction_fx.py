"""AG604. product claim correction fx."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_stream_binding import FinancialInputClockV2

from tests.q12116.test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance, _restore
from tests.q12116.test_physical_action_imported_receipts import _first_owner
from tests.q12116.test_physical_action_receipts import _actions, _metrics, _run
from tests.q12116.test_physical_imported_root_restore import _restore as _restore_import
from tests.q12116.test_physical_late_product_restatement import _balances
from tests.q12116.test_product_claim_correction_batch import claims
from tests.q12116.test_product_claim_correction_fx import (
    _converted_owner,
    assert_claims_and_funding,
    assert_foreign_outcomes,
    foreign_claim_batch,
)

SEED = 20261604


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return f"{path}(type:{type(a).__name__}!={type(b).__name__})"
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec: dict) -> None:
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=False) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG604",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": [],
            "exits": [],
            "raw_row_count": 0,
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("cross", (False, True))
@pytest.mark.parametrize("hedged", (False, True))
def test_ag604_h1a_foreign_claims_restore_before_after(request, cross: bool, hedged: bool):
    root, plan = foreign_claim_batch(19, cross=cross, hedged=hedged)
    corrected, _ = foreign_claim_batch(20, cross=cross, hedged=hedged)
    final, _ = foreign_claim_batch(cross=cross, hedged=hedged)
    with NativeFinancialStreamSessionV2(root, execution_source="recorded_reports", outcome_plan=plan) as owner:
        _advance(owner)
        first = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, first) as owner:
        owner.append(corrected, expected_generation=0)
        _advance(owner)
        second = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, plan, second) as owner:
        clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (50, 51))
        owner.append(final, financial_clocks=clocks, expected_generation=1)
        _advance(owner)
        result = owner.result(finalize=True).with_action_fx_basis((root, corrected, final))
    assert_claims_and_funding(result, hedged=hedged)
    assert_foreign_outcomes(result, horizon=37, hedged=hedged)
    m = _metrics(result)
    got = {
        "bal": {f"{k[0]}_{k[1]}": [int(x) for x in v] for k, v in _balances(result).items()},
        "net_pnl": int(m["net_pnl"]),
        "claims": {str(k): [int(x) for x in v] for k, v in claims(result).items()},
    }
    beta_pnl = -109 if hedged else -93
    exp = {
        "bal": {"0_0": [1371, 0, 0, 0], "0_1": [0, 0, 0, 0], "1_0": [1091 if hedged else 1107, 0, 0, 0], "1_1": [0, 0, 0, 0]},
        "net_pnl": 171 + beta_pnl,
        "claims": {"2002": [0, 0, 1], "2003": [-10 if hedged else 10, 0, 1]},
    }
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["net_pnl"] += 1
    assert _first_diff(mut, exp) == "root.net_pnl"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"cross": cross, "hedged": hedged},
        "clock": {"horizons": [19, 20, 37]},
        "got": got,
        "exp": exp,
        "branch_evidence": {"mut_check": "root.net_pnl"},
    })


@pytest.mark.parametrize("cross", (False, True))
def test_ag604_h1b_action0_horizon_33_vs_37_invariance(request, cross: bool):
    r33, plan = foreign_claim_batch(33, cross=cross)
    r37, _ = foreign_claim_batch(37, cross=cross)
    assert r33 != r37
    o33 = _run(r33, plan).with_action_fx_basis(r33)
    o37 = _run(r37, plan).with_action_fx_basis(r37)
    a33 = tuple(_actions(o33).values())[0]
    a37 = tuple(_actions(o37).values())[0]
    g33 = {"net": int(a33["reporting_net_count"]), "fee": int(a33["fx_basis_counts"]["fee_count"]), "fund": int(a33["fx_basis_counts"]["funding_count"])}
    g37 = {"net": int(a37["reporting_net_count"]), "fee": int(a37["fx_basis_counts"]["fee_count"]), "fund": int(a37["fx_basis_counts"]["funding_count"])}
    assert _first_diff(g33, g37) is None
    mut = deepcopy(g33)
    mut["net"] += 1
    assert _first_diff(mut, g37) == "root.net"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"cross": cross},
        "clock": {"horizons": [33, 37]},
        "got": g33,
        "exp": g37,
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.net"},
    })


@pytest.mark.parametrize("cross", (False, True))
def test_ag604_h2_regression_imported_claim_carry(request, cross: bool):
    delay = 8
    prior_req, plan = foreign_claim_batch(32, cross=cross, conversion_delay=delay)
    prior = _first_owner(prior_req, plan).with_action_fx_basis((prior_req,))
    complete_req, _ = foreign_claim_batch(45, cross=cross, conversion_delay=delay)
    root, terminal = (_converted_owner(prior, complete_req, horizon=h) for h in (32, 45))
    cfg = dict(execution_source="recorded_reports", outcome_plan=plan, imported_action_prefix=prior.action_prefix_for_import())
    with NativeFinancialStreamSessionV2(root, **cfg) as owner:
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore_import(root, packet, cfg) as owner:
        clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (50, 51))
        owner.append(terminal, financial_clocks=clocks, expected_generation=0)
        _advance(owner)
        result = owner.result(finalize=True).with_action_fx_basis((root, terminal))
    scoped = result.closed_outcomes(start_ns=43, end_ns=45)["closed_action"]
    values = {row["metric_id"].rsplit(".", 1)[-1]: row["value"] for row in scoped["metrics"]}
    got = {"net_pnl": int(values["net_pnl"]), "scope_open": int(scoped["source"]["scope_opening_available_count"])}
    exp = {"net_pnl": -93, "scope_open": 2478}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"cross": cross},
        "clock": {"regression": "imported_claim_carry_delay8"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("cross", (False, True))
def test_ag604_h3_raw_without_fx_basis_unavailable_guard(request, cross: bool):
    req, plan = foreign_claim_batch(33, cross=cross)
    raw_res = _run(req, plan)
    st = str(raw_res.closed_outcomes()["closed_action"]["status"])
    assert st == "unavailable"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"cross": cross},
        "clock": {"guard": "missing_action_fx_basis"},
        "got": {"status": st},
        "exp": {"status": "unavailable"},
        "branch_evidence": {"guard": "missing_action_fx_basis"},
    })
