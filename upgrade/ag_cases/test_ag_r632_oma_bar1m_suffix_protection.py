"""AG632 independent audit: OMA BAR1M suffix protection — modeled partial TP
and residual stop use received balance, private stop cannot alter synchronous
submission capacity, checkpoint restores pending publication, established sale
precedes new protection child at same touch, and stop-limit skips trigger tick!

Source fixture: `test_oma_bar1m_suffix_protection.py`.
Prior rounds: none in r300..r625.

Hypotheses:
  - H1a [new, ENGINE] (4 cases): `feedback in FEEDBACK_POLICIES` x
    `path in ("OHLC", "OLHC")` verifying `cor12` modeled partial profit and
    residual stop custody, exact fills, feedback-aware fill views, and terminal
    balances.
  - H1b [new, ENGINE] (4 cases): `feedback in FEEDBACK_POLICIES` x
    `cutoff in (C3-1, PRE_RECEIPT)` warm & cold checkpoint restore matching whole
    execution facts and `modeled_bar_path_fills_v1()`.
  - H1c [new, ENGINE] (4 cases): `feedback in FEEDBACK_POLICIES` x
    `mode in ("established_sale_priority", "stop_limit_skips_trigger")` verifying
    FIFO priority at touch 106 and stop-limit unfilled when 92 is last eligible.
  - H2 [regression, ENGINE] (2 cases): `feedback in FEEDBACK_POLICIES` checking
    full-fill activation ignores protective levels after partial entry.
  - H3 [new, GUARD] (2 cases): Private stop cannot change synchronous submission
    capacity (`maximum_orders in (3, 9)`) + `_first_diff` negative mutation check.

Seed: 20261632.
Route: Bar1MCloseStreamV1 + endpoint().simulate (native suffix protection).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, commands, fills, reports
from tests.contracts.test_oma_minute_resolution import bundle
from tests.liquidity_q12109.test_public_depth import place
from tests.q12116.test_oma_bar1m_close_stream import CALLER, facts
from tests.q12116.test_oma_bar1m_modeled_suffix import PRE_RECEIPT, RECEIPT, ZERO, TimedActor
from tests.q12116.test_oma_bar1m_multi_close import C4, END
from tests.q12116.test_oma_bar1m_public_close import ASSETS, C3, endpoint
from tests.q12116.test_oma_bar1m_suffix_protection import (
    ARRIVAL,
    ENTRY,
    ProtectionFeedbackActor,
    assert_fill_custody,
    cor12_market,
    cor12_request,
    fill_prices,
    protection_market,
    protection_request,
    run_protection,
)

SEED = 20261632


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
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG632",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": [],
            "raw_row_count": len(rec.get("fills", [])),
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path,expected,cursors,balances_after", (
    ("OHLC", [(1, 95, 10), (-1, 106, 4), (-1, 91, 6)], ((0, 0), (0, 11), (1, 19)),
     ((10, 19_050), (6, 19_474), (0, 20_020))),
    ("OLHC", [(1, 95, 10), (-1, 91, 10)], ((0, 0), (0, 4)), ((10, 19_050), (0, 19_960))),
))
def test_ag632_h1a_partial_profit_and_residual_stop(request, feedback, path, expected, cursors, balances_after):
    req = cor12_request()
    actor = ProtectionFeedbackActor()
    res = endpoint().simulate(financial_request=req, market_inputs=cor12_market(path, volume="21"), strategy=actor, feedback_policy=feedback)
    assert fill_prices(res) == expected
    assert_fill_custody(res, path, cursors)
    assert sum(balances(res)[(0, 0)][:3]) == res.nav == balances_after[-1][1]
    assert balances(res)[(0, 1)] == ZERO
    got = {"fills": [list(x) for x in fill_prices(res)], "nav": int(res.nav)}
    exp = {"fills": [list(x) for x in expected], "nav": int(balances_after[-1][1])}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"feedback": feedback, "path": path},
        "clock": {"modeled_path": path},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "branch_evidence": {"fill_views_count": len(actor.fill_views)},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("cutoff,committed", ((C3 - 1, 0), (PRE_RECEIPT, 3)))
def test_ag632_h1b_checkpoint_restore(request, feedback, cutoff: int, committed: int):
    req = cor12_request()
    mkt = cor12_market(volume="21")
    whole = endpoint().simulate(financial_request=req, market_inputs=mkt, strategy=ProtectionFeedbackActor(), feedback_policy=feedback)
    prepared = prepare_bar1m_close(req, mkt, feedback_policy=feedback)
    warm_actor = ProtectionFeedbackActor()
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        warm.drain(warm_actor)
        assert len(fills(warm.result())) == committed
        caller = json.dumps(warm_actor.prefix, separators=(",", ":")).encode("ascii")
        ckpt = warm.checkpoint(caller_schema=CALLER, caller_state=caller)
    packet = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
    cold, restored = Bar1MCloseStreamV1.restore(prepared, packet, expected_sha256=ckpt.fingerprint, caller_schema=CALLER)
    with cold:
        ca = ProtectionFeedbackActor()
        ca.prefix = [(at, tuple(ids), c, b) for at, ids, c, b in json.loads(restored)]
        cold.append(END, expected_generation=0)
        cold.drain(ca)
        res = cold.result(finalize=True)
    assert facts(res) == facts(whole)
    assert res.native.modeled_bar_path_fills_v1() == whole.native.modeled_bar_path_fills_v1()
    got = {"committed": committed, "fills_count": len(fills(res)), "nav": int(res.nav)}
    exp = {"committed": committed, "fills_count": 3, "nav": int(whole.nav)}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"feedback": feedback, "cutoff": cutoff},
        "clock": {"restore": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"facts_match": True},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("mode", ("established_sale_priority", "stop_limit_skips_trigger"))
def test_ag632_h1c_priority_and_stop_limit_trigger(request, feedback, mode: str):
    if mode == "established_sale_priority":
        req = protection_request()
        req = replace(req, financial=replace(req.financial, opening_balances=((0, 0, (20_000, *ZERO[1:])), (0, 1, (1, *ZERO[1:])))))
        res = endpoint().simulate(financial_request=req, market_inputs=protection_market("OLHC", low="94"), strategy=TimedActor((ARRIVAL, place(30, 0, side=-1, price=106, lots=1).command)), feedback_policy=feedback)
        got = {"order_ids": [int(r["order_id"]) for r in fills(res)], "fills": [list(x) for x in fill_prices(res)]}
        exp = {"order_ids": [ENTRY, 30], "fills": [[1, 95, 1], [-1, 106, 1]]}
    else:
        mkt = protection_market("OHLC", low="90")
        bars = [s.to_dict() for s in mkt.execution_minutes.rows]
        bars[0]["payload"]["close"] = "91"
        mkt = replace(mkt, execution_minutes=bundle("suffix-protection", (bars,), assets=ASSETS))
        res = endpoint().simulate(financial_request=protection_request(stop_limit_distance=3), market_inputs=mkt, strategy=TimedActor(), feedback_policy=feedback)
        got = {"fills": [list(x) for x in fill_prices(res)], "base_total": sum(balances(res)[(0, 1)][:3])}
        exp = {"fills": [[1, 95, 1]], "base_total": 1}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1c",
        "params": {"feedback": feedback, "mode": mode},
        "clock": {"mode": mode},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "branch_evidence": {"ok": True},
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag632_h2_regression_full_fill_activation(request, feedback):
    res, _ = run_protection("OLHC", feedback, low="90", volume="1", activation="full_fill", lots=2)
    camp, = res.summary()["algorithms"]["tasks"]
    got = {"fills": [list(x) for x in fill_prices(res)], "activated": camp["contingent_bracket"]["activated_at"], "cash": sum(balances(res)[(0, 0)][:3])}
    exp = {"fills": [[1, 95, 1]], "activated": None, "cash": 19_905}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"feedback": feedback},
        "clock": {"regression": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"partial_entry_no_activation": True},
    })


@pytest.mark.parametrize("maximum_orders", (3, 9))
def test_ag632_h3_private_stop_capacity_guard_and_mutation(request, maximum_orders: int):
    base = cor12_request()
    req = FinancialExecutionRequestV1(financial=replace(base.financial, order_bundle=replace(base.financial.order_bundle, profile=replace(base.financial.order_bundle.profile, maximum_orders=maximum_orders))))
    obs = []
    for low in ("90", "94"):
        prepared = prepare_bar1m_close(req, cor12_market(low=low), feedback_policy="SEQUENTIAL_FEEDBACK")
        with NativeFinancialStreamSessionV2(prepared.request, feedback_policy="SEQUENTIAL_FEEDBACK") as owner:
            while (view := owner.advance_orders()) is not None:
                if view.received_at != PRE_RECEIPT:
                    owner.submit_orders(())
                    continue
                try:
                    owner.submit_orders((place(30, 0, side=-1, price=105, lots=6).command,))
                    obs.append("staged")
                except ValueError as err:
                    obs.append("rejected" if "MODELED_BAR_PATH_SUFFIX_PUBLIC_SUBMISSION_CAPACITY" in str(err) else str(err))
                break
    exp_state = "rejected" if maximum_orders == 3 else "staged"
    assert obs == [exp_state, exp_state]
    sample = {"state": obs[0]}
    mut = deepcopy(sample)
    mut["state"] = "other"
    assert _first_diff(mut, sample) == "root.state"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"maximum_orders": maximum_orders},
        "clock": {"guard": "submission_capacity"},
        "got": sample,
        "exp": {"state": exp_state},
        "branch_evidence": {"mut_check": "root.state", "both_lows_equal": True},
    })
