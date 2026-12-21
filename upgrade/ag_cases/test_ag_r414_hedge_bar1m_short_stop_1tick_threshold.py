"""AG414. Sorted child quantities and fee counts. Ordered execution needs a separate check."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseStreamV1
from quantbt.contracts.contingent import LevelSpecV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.q12116.test_hedge_bar1m import C3, END, ENTRY, _rows, endpoint, facts, fills, simulate
from tests.q12116.test_hedge_bar1m_extension import (
    CALLER,
    LATER,
    SHORT_PARENT,
    ObserveOnly,
    bracket_case,
    delayed_case,
)

SEED = 20261414


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


def _shift_short_stop_fixed_limit(root, short_stop: int, stop_limit: int = 18):
    fin = root.financial
    ob = fin.order_bundle
    long_t, short_t = ob.algorithm_bundle.tasks
    new_short = replace(
        short_t,
        policy=replace(
            short_t.policy,
            stop=LevelSpecV1("distance_ticks", short_stop),
            stop_limit=LevelSpecV1("distance_ticks", stop_limit),
        ),
    )
    return replace(
        root,
        financial=replace(
            fin, order_bundle=replace(ob, algorithm_bundle=replace(ob.algorithm_bundle, tasks=(long_t, new_short)))
        ),
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("short_stop", [14, 15, 16])
def test_ag414_h1_short_stop_one_tick_across_high_125(
    request, feedback: str, path: str, short_stop: int
):
    root, market = bracket_case(path)
    root = _shift_short_stop_fixed_limit(root, short_stop, 18)
    actor = ObserveOnly()
    whole = endpoint().simulate(financial_request=root, market_inputs=market, strategy=actor, feedback_policy=feedback)
    prepared = prepare_bar1m_close(root, market, feedback_policy=feedback)
    with Bar1MCloseStreamV1(prepared, horizon=C3 + 10) as warm:
        warm.drain(actor)
        pkt = warm.checkpoint(caller_schema=CALLER, caller_state=b"ag414")
    cold, caller = Bar1MCloseStreamV1.restore(prepared, pkt, expected_sha256=pkt.fingerprint, caller_schema=CALLER)
    assert caller == b"ag414"
    with cold:
        cold.append(END, expected_generation=0)
        cold.drain(actor)
        res = cold.result(finalize=True)
        restore_ok = facts(res) == facts(whole)

    rows = fills(res)
    # Ordered fill trace (NEVER collapse into dict keyed by order_id!).
    ordered_fills = sorted(
        [int(r["order_id"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in rows
    )
    entries = {int(r["order_id"]): int(r["report_id"]) for r in rows}
    lineage = {
        int(r["report_id"]): int(r["protection"]["authorization_report_id"])
        for r in res.native.modeled_bar_path_fills_v1()["rows"] if "protection" in r
    }
    long_children_ok = lineage.get(entries[ENTRY + 1]) == entries[ENTRY] and (
        lineage.get(entries[ENTRY + 2]) == entries[ENTRY] if path == "OHLC" else True
    )
    short_child_ok = lineage.get(entries[SHORT_PARENT + 1]) == entries[SHORT_PARENT]
    term_pos = sorted([str(r["position_side"]), int(r["lots"])] for r in _rows(res, "account.terminal_positions"))
    fee_counts = [int(r["count"]) for r in _rows(res, "account.fees")]
    posting_delta = sum(
        int(p["after_count"]) - int(p["before_count"])
        for p in _rows(res, "account.cash_postings")
        if int(p["currency"]) == 1
    )
    (bal_row,) = [r for r in _rows(res, "account.terminal_balances") if int(r["currency"]) == 1]

    # Independent expected fill lots (per-order, sorted):
    exp_lots_list = [[ENTRY, 10], [ENTRY + 1, 4 if path == "OHLC" else 10], [SHORT_PARENT, 5]]
    if path == "OHLC":
        exp_lots_list.append([ENTRY + 2, 6])
    if short_stop <= 15:
        exp_lots_list.append([SHORT_PARENT + 1, 5])
        exp_short_lots = 0
    else:
        exp_lots_list.append([SHORT_PARENT + 1, 2])
        exp_short_lots = -3

    got = {
        "fill_oid_lots": sorted([[oid, q] for oid, q, _ in ordered_fills]),
        "fill_count": len(rows),
        "long_lineage_ok": long_children_ok,
        "short_lineage_ok": short_child_ok,
        "terminal_positions": term_pos,
        "fee_counts": fee_counts,
        "cash_reconciles_postings": (1000 + posting_delta) == int(bal_row["available"]),
        "restore_ok": restore_ok,
    }
    exp = {
        "fill_oid_lots": sorted(exp_lots_list),
        "fill_count": len(exp_lots_list),
        "long_lineage_ok": True,
        "short_lineage_ok": True,
        "terminal_positions": sorted([["long", 0], ["short", exp_short_lots]]),
        "fee_counts": [2] * len(exp_lots_list),
        "cash_reconciles_postings": True,
        "restore_ok": True,
    }
    assert _first_diff(got, exp) is None

    # Negative mutation: alter ONE fee value while keeping row count unchanged!
    bad = deepcopy(got)
    bad["fee_counts"][0] += 1
    assert len(bad["fee_counts"]) == len(exp["fee_counts"])
    assert _first_diff(bad, exp) == "fee_counts"

    _record(
        {
            "round": "AG414",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "path": path, "short_stop": short_stop, "fixed_stop_limit": 18},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag414_h2_reg_dual_bracket_ohlc_baseline(request, feedback: str):
    root, market = bracket_case("OHLC")
    res = endpoint().simulate(financial_request=root, market_inputs=market, strategy=ObserveOnly(), feedback_policy=feedback)
    assert {r["order_id"]: r["fill_delta_lots"] for r in fills(res)} == {ENTRY: 10, ENTRY + 1: 4, ENTRY + 2: 6, SHORT_PARENT: 5, SHORT_PARENT + 1: 5}
    _record(
        {
            "round": "AG414",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback},
        }
    )


@pytest.mark.parametrize("guard", ["swapped_side", "healthy_no_exit"])
def test_ag414_h3_delayed_hedge_guards(request, guard: str):
    if guard == "swapped_side":
        req, market = delayed_case(wrong_side=True)
        with pytest.raises(ValueError, match="detection and IOC must target the same bound side"):
            prepare_bar1m_close(req, market, feedback_policy=FEEDBACK_POLICIES[0])
    else:
        req, market = delayed_case(future_mark="100")
        res, _ = simulate(req, market, FEEDBACK_POLICIES[0])
        assert [r for r in fills(res) if r["order_id"] == LATER] == []
    _record(
        {
            "round": "AG414",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"guard": guard},
            "expected": guard,
        }
    )
