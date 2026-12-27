"""AG525. Separate rounded-zero funding, nonzero fees and missing discharge evidence."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path
import pickle

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_action_fx import FX_PREFIX_KEY
from quantbt.core.financial_action_receipts import RECEIPT_HISTORY_KEY
from tests.q12116.test_imported_action_funding_completion import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    _actions,
    _advance,
    _as_legacy,
    _first_owner,
    _owners,
    _restore,
    _run,
    _scoped,
)

SEED = 20261525


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(a, b, path="root"):
    if type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__} ({a!r} vs {b!r})"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}: missing"
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("payment_fee", [0, 1, 2])
def test_ag525_h1a_zero_bill_with_nonzero_fee_completion(
    request, cross: bool, payment_fee: int
):
    first, _, final, plan = _owners(cross, rate="0.004", payment_fee=payment_fee)
    prior = _run(first, plan)
    res = _run(final, plan).with_action_history(prior)
    exp_at = 24 if payment_fee == 0 else 30
    exp_net = -payment_fee
    exp_fee = 5 + payment_fee
    got_terms = [int(a["completion"]["terminal_at_ns"]) for a in _actions(res).values()]
    assert got_terms == [exp_at, 49]
    got_at = list(_scoped(res, exp_at, 50))
    got_after = list(_scoped(res, exp_at + 1, 50))
    assert got_at == [2, exp_net, exp_fee, 0.5]
    assert got_after == [1, -8, 3, 0.0]
    _record(
        {
            "round": "AG525",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"cross": cross, "rate": "0.004", "payment_fee": payment_fee},
            "clock": {"terminal_at_ns": exp_at, "second_terminal": 49},
            "currency": "minor_units_int",
            "got": {"terminal_at_ns": got_terms, "scoped_at": got_at, "scoped_after": got_after},
            "exp": {"terminal_at_ns": [exp_at, 49], "scoped_at": [2, exp_net, exp_fee, 0.5]},
        }
    )


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("rate", ["0.004", "0.01"])
def test_ag525_h1b_legacy_pickle_restore_and_mutation(
    request, cross: bool, rate: str
):
    first, second, final, plan = _owners(cross, rate=rate, payment_fee=0)
    prior = _first_owner(first, plan).with_action_fx_basis((first,))
    if rate == "0.004":
        sealed = _as_legacy(prior.action_prefix_for_import(), prior)
        exp_at, exp_net = 24, 0
    else:
        sealed = prior.action_prefix_for_import()
        exp_at, exp_net = 30, -1
    cfg = dict(execution_source="recorded_reports", outcome_plan=plan, imported_action_prefix=sealed)
    with NativeFinancialStreamSessionV2(second, **cfg) as owner:
        _advance(owner)
        saved = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    sealed_id = sealed.identity
    cfg["imported_action_prefix"] = pickle.loads(pickle.dumps(sealed, protocol=5))
    with _restore(second, saved, cfg) as owner:
        owner.append(final, expected_generation=0)
        assert _advance(owner) == [49]
        res = owner.result(finalize=True)
    assert cfg["imported_action_prefix"].identity == sealed_id
    assert res.metadata[RECEIPT_HISTORY_KEY].identity == sealed.receipts.identity
    got_terms = [int(a["completion"]["terminal_at_ns"]) for a in _actions(res).values()]
    assert got_terms == [exp_at, 49]
    got_scoped = list(_scoped(res, exp_at, 50))
    assert got_scoped == [2, exp_net, 5, 0.5]
    mutated = deepcopy(got_scoped)
    mutated[1] += 1
    diff = _first_diff(mutated, got_scoped)
    assert diff
    _record(
        {
            "round": "AG525",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"cross": cross, "rate": rate},
            "clock": {"terminal_at_ns": exp_at},
            "currency": "minor_units_int",
            "got": {"terminal_at_ns": got_terms, "scoped": got_scoped, "mutation_diff": diff},
            "exp": {"terminal_at_ns": [exp_at, 49], "scoped": [2, exp_net, 5, 0.5]},
        }
    )


@pytest.mark.parametrize("rate,exp_at,exp_net", [("0.004", 24, 0), ("0.01", 30, -1)])
def test_ag525_h2_regression_zero_vs_nonzero_bill(request, rate: str, exp_at: int, exp_net: int):
    first, _, final, plan = _owners(True, rate=rate, payment_fee=0)
    prior = _run(first, plan)
    res = _run(final, plan).with_action_history(prior)
    got = list(_scoped(res, exp_at, 50))
    assert got == [2, exp_net, 5, 0.5]
    _record(
        {
            "round": "AG525",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"rate": rate},
            "clock": {"terminal_at_ns": exp_at},
            "currency": "minor_units_int",
            "got": {"scoped": got},
            "exp": {"scoped": [2, exp_net, 5, 0.5]},
        }
    )


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
def test_ag525_h3_guard_missing_witness_vs_real_zero(request, cross: bool):
    first, _, final, plan = _owners(cross, rate="0.004", payment_fee=0)
    prior = _first_owner(first, plan).with_action_fx_basis((first,))
    prefix = _as_legacy(prior.action_prefix_for_import(), prior)
    with NativeFinancialStreamSessionV2(
        final, execution_source="recorded_reports", outcome_plan=plan, imported_action_prefix=prefix
    ) as owner:
        _advance(owner)
        view = owner.result(finalize=True)
    # With FX_PREFIX_KEY intact: status is "available" and real net_pnl == 0!
    ok_group = view.closed_outcomes(start_ns=24, end_ns=50)["closed_action"]
    assert ok_group["status"] == "available"
    # Dropping FX_PREFIX_KEY: status MUST be "unavailable" (NOT silently 0)!
    meta = dict(view.metadata)
    del meta[FX_PREFIX_KEY]
    missing = replace(view, metadata=meta)
    bad_group = missing.closed_outcomes(start_ns=24, end_ns=50)["closed_action"]
    assert bad_group["status"] == "unavailable"
    assert "original funding discharge clock" in bad_group["reason"]
    assert bad_group["metrics"] == []
    _record(
        {
            "round": "AG525",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"cross": cross},
            "clock": {},
            "currency": "minor_units_int",
            "got": {"with_key_status": ok_group["status"], "missing_key_status": bad_group["status"], "reason": bad_group["reason"]},
            "exp": {"with_key_status": "available", "missing_key_status": "unavailable"},
        }
    )
