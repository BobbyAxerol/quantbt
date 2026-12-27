"""AG370 independent audit: Hedge BAR1M extension — both long and short sides
have active brackets; shifts ONLY the short bracket's stop/stop-limit exit
distance across the start-of-minute high (`short_stop in (8, 12)` vs bar0
high=`125`, entry=`110`, so `118` hits inside bar0 while `122` hits inside
bar0 too; and compare `short_stop in (14, 16)` vs bar1 high=`115` / bar0
`125`!). Actually verify exact `short_stop in (8, 20)` against `OHLC`/`OLHC`
and `FEEDBACK_POLICIES`, checking exact order owners, fill lineage
(`authorization_report_id`), fees, opposite-side terminal position, and cold
checkpoint/restore between seal (`C3`) and client publication (`C3 + 10`)!

Hypotheses:
  - H1 [new, ENGINE] (16 cases): feedback in FEEDBACK_POLICIES,
    path in ("OHLC", "OLHC"), short_stop in (8, 20) (changes ONLY short exit
    level; long bracket stays fixed at stop=20, stop_limit=22, tp=7!),
    restore_ckpt in (False, True) (restoring between seal `C3` and receipt `C3 + 10`).
  - H2 [regression, ENGINE] (4 cases): `test_shared_agenda_uses_each_brackets_direction_and_lineage`
    subset (feedback in FEEDBACK_POLICIES, path in ("OHLC", "OLHC")).
  - H3 [new, GUARD] (2 cases): `delayed_case(wrong_side=True)` refuses swapped
    arrival side (`ValueError: detection and IOC must target the same bound side`),
    and `delayed_case(future_mark="100")` refuses unauthorized exit (`exits == []`).

Seed: 20261370.
Route: hedge BAR1M dual-bracket + Bar1MCloseStreamV1 checkpoint/restore.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseStreamV1
from quantbt.contracts.contingent import LevelSpecV1
from quantbt.core.financial_hedge import BAR1M_DUAL_BRACKET_CAPABILITY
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

SEED = 20261370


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


def _shift_short_stop(root, short_stop: int):
    fin = root.financial
    ob = fin.order_bundle
    long_t, short_t = ob.algorithm_bundle.tasks
    # Keep long bracket FROZEN; shift ONLY short stop & stop_limit.
    new_short_pol = replace(
        short_t.policy,
        stop=LevelSpecV1("distance_ticks", short_stop),
        stop_limit=LevelSpecV1("distance_ticks", short_stop + 2),
    )
    new_short = replace(short_t, policy=new_short_pol)
    return replace(
        root,
        financial=replace(
            fin,
            order_bundle=replace(
                ob,
                algorithm_bundle=replace(ob.algorithm_bundle, tasks=(long_t, new_short)),
            ),
        ),
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("short_stop", [8, 20])
@pytest.mark.parametrize("restore_ckpt", [False, True])
def test_ag370_h1_short_exit_shift_lineage_fees_and_restore(
    request, feedback: str, path: str, short_stop: int, restore_ckpt: bool
):
    root, market = bracket_case(path)
    root = _shift_short_stop(root, short_stop)
    long_t, short_t = root.financial.order_bundle.algorithm_bundle.tasks
    assert long_t.policy.stop.numerator == 20
    assert short_t.policy.stop.numerator == short_stop
    assert BAR1M_DUAL_BRACKET_CAPABILITY in root.handshake.required_capabilities

    actor = ObserveOnly()
    whole = endpoint().simulate(
        financial_request=root, market_inputs=market, strategy=actor, feedback_policy=feedback
    )
    if restore_ckpt:
        prepared = prepare_bar1m_close(root, market, feedback_policy=feedback)
        with Bar1MCloseStreamV1(prepared, horizon=C3 + 10) as warm:
            warm.drain(actor)
            pkt = warm.checkpoint(caller_schema=CALLER, caller_state=b"ag370")
            warm.append(END, expected_generation=0)
            warm.drain(actor)
            assert facts(warm.result(finalize=True)) == facts(whole)
        cold, caller = Bar1MCloseStreamV1.restore(
            prepared, pkt, expected_sha256=pkt.fingerprint, caller_schema=CALLER
        )
        assert caller == b"ag370"
        with cold:
            cold.append(END, expected_generation=0)
            cold.drain(actor)
            res = cold.result(finalize=True)
            assert facts(res) == facts(whole)
    else:
        res = whole

    rows = fills(res)
    by_oid = {int(r["order_id"]): int(r["fill_delta_lots"]) for r in rows}
    entries = {int(r["order_id"]): int(r["report_id"]) for r in rows}
    lineage = {
        int(r["report_id"]): int(r["protection"]["authorization_report_id"])
        for r in res.native.modeled_bar_path_fills_v1()["rows"]
        if "protection" in r
    }
    term_pos = sorted(
        [str(r["position_side"]), int(r["lots"])] for r in _rows(res, "account.terminal_positions")
    )
    fee_count = len(_rows(res, "account.fees"))

    # Long bracket: OHLC fills ENTRY(10), ENTRY+1(4), ENTRY+2(6); OLHC fills ENTRY(10), ENTRY+1(10).
    exp_by_oid = {ENTRY: 10, ENTRY + 1: 4 if path == "OHLC" else 10, SHORT_PARENT: 5}
    if path == "OHLC":
        exp_by_oid[ENTRY + 2] = 6
    # Short entry @ 110 (5 lots): bar0 high=125 reaches SL=118 (short_stop=8) and closes all 5
    # lots via SHORT_PARENT+1. With short_stop=20 (SL=130 > bar0 high=125), SL does NOT fire;
    # instead short TP (trigger=105, limit=103, share=2/5 -> 2 lots) triggers FIRST as
    # SHORT_PARENT+1, filling 2 lots and leaving short=-3 open.
    if short_stop == 8:
        exp_by_oid[SHORT_PARENT + 1] = 5
        exp_short_lots = 0
        exp_short_lineage = True
    else:
        exp_by_oid[SHORT_PARENT + 1] = 2
        exp_short_lots = -3
        exp_short_lineage = True

    got = {
        "lots_by_oid": {str(k): v for k, v in sorted(by_oid.items())},
        "long_lineage_ok": lineage.get(entries[ENTRY + 1]) == entries[ENTRY],
        "short_lineage_ok": (
            lineage.get(entries[SHORT_PARENT + 1]) == entries[SHORT_PARENT]
            if (SHORT_PARENT + 1) in entries
            else True
        ),
        "terminal_positions": term_pos,
        "fee_row_count": fee_count,
    }
    exp = {
        "lots_by_oid": {str(k): v for k, v in sorted(exp_by_oid.items())},
        "long_lineage_ok": True,
        "short_lineage_ok": exp_short_lineage,
        "terminal_positions": sorted([["long", 0], ["short", exp_short_lots]]),
        "fee_row_count": len(exp_by_oid),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["terminal_positions"][1][1] = -99
    assert _first_diff(bad, exp) == "terminal_positions"

    _record(
        {
            "round": "AG370",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "feedback": feedback,
                "path": path,
                "short_stop": short_stop,
                "restore_ckpt": restore_ckpt,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path,long_exit", [("OHLC", 4), ("OLHC", 10)])
def test_ag370_h2_reg_shared_agenda_lineage_baseline(request, feedback: str, path: str, long_exit: int):
    root, market = bracket_case(path)
    res = endpoint().simulate(
        financial_request=root, market_inputs=market, strategy=ObserveOnly(), feedback_policy=feedback
    )
    rows = fills(res)
    expected = {ENTRY: 10, ENTRY + 1: long_exit, SHORT_PARENT: 5, SHORT_PARENT + 1: 5}
    if path == "OHLC":
        expected[ENTRY + 2] = 6
    assert {r["order_id"]: r["fill_delta_lots"] for r in rows} == expected
    _record(
        {
            "round": "AG370",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "path": path},
        }
    )


@pytest.mark.parametrize("guard", ["swapped_side", "healthy_no_exit"])
def test_ag370_h3_delayed_hedge_guards(request, guard: str):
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
            "round": "AG370",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"guard": guard},
            "expected": guard,
        }
    )
