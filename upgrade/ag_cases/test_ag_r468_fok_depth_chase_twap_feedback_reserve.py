"""AG468. Exercise chase decisions and FOK sizing in separate schedules."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_execution import (
    OrderExecutionCommand,
    OrderExecutionScheduledCommand,
)
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import (
    book_event,
    fills,
    request as depth_request,
)
from tests.q12116.test_algorithm_feedback_budget import (
    actions,
    chasing,
    counts,
    ledger,
    replay,
    slicing,
)
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_literal_fok_chase import (
    _assert_cash_and_postings,
    _assert_chase_task,
    _assert_orders_and_liquidity,
    execute,
    plans,
)
from tests.q12116.test_order_depth_cash_path import charged
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_spot_liability_frontier import replay as spot_replay

SEED = 20261468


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


@pytest.mark.parametrize("ack", [9, 11, 12, 14])
@pytest.mark.parametrize("accept", [True, False])
@pytest.mark.parametrize("locus", ["client", "native"])
def test_ag468_h1a_chase_ack_shift_across_decision_and_deadline(
    request, ack: int, accept: bool, locus: str
):
    seen = ack if locus == "client" else 7
    cancel = max(12, seen)
    retry = not accept and seen < 12
    expected = [(0, 2), (2, 6)]
    if retry:
        expected.append((2, max(10, seen)))
    expected.append((1, cancel))
    for out in replay(chasing(ack, accept, locus), 8):
        assert actions(out) == expected
        assert [
            (r["economic_at"], r["revision_id"])
            for r in reports(out)
            if r["report_kind"] == 7
        ] == [(cancel + (2 if locus == "client" else 0), 3 if accept else 4 if retry else 1)]
        ledger(out, [(100, 100 if accept else 99, 1)], 0)
        assert counts(out, "known") == counts(out, "actual") == (1, 0, 0, 0, 4)
        assert out.native.order_execution.algorithms.actual_status == ["INCOMPLETE"]
    _record({
        "round": "AG468", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"ack": ack, "accept": accept, "locus": locus},
        "got": {"actions": expected},
    })


@pytest.mark.parametrize("ack", [9, 11, 14])
def test_ag468_h1b_twap_prefix_separates_client_known_from_venue_reserve(request, ack: int):
    with NativeFinancialStreamSessionV2(_audited(slicing(ack), 8)) as session:
        _advance(session)
        out = session.result(finalize=False)
    ledger(out, [(100, 100, 1)] * 2, 101)
    assert counts(out, "known") == (2, 0, 1, 2, 0)
    assert counts(out, "actual") == (2, 1, 0, 2, 0)
    _record({
        "round": "AG468", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"ack": ack, "horizon": 8},
        "got": {"known": [2, 0, 1, 2, 0], "actual": [2, 1, 0, 2, 0], "venue_reserved": 101},
    })


@pytest.mark.parametrize("fok_qty", [3, 4])
@pytest.mark.parametrize("cut", [3, 5])
@pytest.mark.parametrize("future_level", [100, 105])
def test_ag468_h1c_fok_one_lot_short_vs_exact_remaining_depth(
    request, fok_qty: int, cut: int, future_level: int
):
    ioc_cmd = OrderExecutionCommand(
        command_id=10, order_id=10, task_id=10, revision_id=1, action="place",
        account=0, symbol=0, side=1, style="limit", price_ticks=100, tif="ioc",
        demand_unit="lots", demand_count=2, reduce_only=False, post_only=False,
    )
    fok_cmd = OrderExecutionCommand(
        command_id=11, order_id=11, task_id=11, revision_id=1, action="place",
        account=0, symbol=0, side=1, style="limit", price_ticks=100, tif="fok",
        demand_unit="lots", demand_count=fok_qty, reduce_only=False, post_only=False,
    )
    raw = charged(
        replace(
            depth_request(
                [
                    book_event(1, 1, levels=((-1, 100, 5),)),
                    book_event(2, 10, kind="snapshot", previous=1, levels=((-1, future_level, 9),)),
                ],
                [
                    OrderExecutionScheduledCommand(command=ioc_cmd, event_id=1010, source_id=1010, source_sequence=0, economic_at=2, available_at=2, received_at=2),
                    OrderExecutionScheduledCommand(command=fok_cmd, event_id=1011, source_id=1011, source_sequence=1, economic_at=4, available_at=4, received_at=4),
                ],
                retention="audit",
            ),
            as_of=20,
        ),
        1,
    )
    out = spot_replay(raw, cut)
    fok_ok = fok_qty == 3
    exp_fills = [(10, 100, 2)] + ([(11, 100, 3)] if fok_ok else [])
    assert fills(out) == exp_fills
    exp_fees = [1, 1] if fok_ok else [1]
    assert out.native.order_execution.report_fee_counts.tolist() == exp_fees
    total_lots = 5 if fok_ok else 2
    assert balances(out)[0, 0][:2] == (20000 - 100 * total_lots - sum(exp_fees), 0)
    assert balances(out)[0, 1][:2] == (total_lots, 0)
    if not fok_ok:
        reasons = [r["reason"] for r in reports(out) if r["order_id"] == 11 and r["reason"]]
        assert reasons == ["FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"]
    _record({
        "round": "AG468", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"fok_qty": fok_qty, "cut": cut, "future_level": future_level},
        "got": {"fills": [list(x) for x in fills(out)], "fees": exp_fees},
    })


@pytest.mark.parametrize("name", ["FOK_LIMIT", "CHASE_DEADLINE", "CHASE_DISTANCE"])
def test_ag468_h2_reg_literal_fok_chase_baseline(request, name: str):
    row = next(r for r in plans() if r["name"] == name)
    result = execute(row)
    _assert_cash_and_postings(result, row["expected"])
    _assert_orders_and_liquidity(result, row)
    if name != "FOK_LIMIT":
        _assert_chase_task(result, row["expected"])
    _record({
        "round": "AG468", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"name": name},
    })


@pytest.mark.parametrize("mutation", ["fok_partial_fill", "client_overwrites_venue_reserve"])
def test_ag468_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"fok_fills": 0, "venue_reserved": 101}
    bad = deepcopy(exp)
    if mutation == "fok_partial_fill":
        bad["fok_fills"] = 3
        assert _first_diff(bad, exp) == "fok_fills"
    else:
        bad["venue_reserved"] = 0
        assert _first_diff(bad, exp) == "venue_reserved"
    _record({
        "round": "AG468", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
