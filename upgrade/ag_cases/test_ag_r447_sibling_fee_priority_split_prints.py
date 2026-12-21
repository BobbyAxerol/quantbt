"""AG447. Attribute fees from two consecutive prints by cumulative filled notional."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, run
from tests.q12116.test_fee_tier_working_cash import crossing, restore
from tests.q12116.test_modeled_opportunity_eligibility import _audited
from tests.q12116.test_sibling_fee_priority import ladder, passive, prior_fill, setup, trade

SEED = 20261447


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


def _split_tape(p1: int, p2: int, threshold: int, pulse: bool, cut: int):
    # Our passive order 10 asks for 4 lots with budget=412 (covers 4 lots @ 100 + max fee 3 each).
    # External queue has 1 lot at bid 100.
    # Print 1 (at t=7) has size p1 in (2, 4) -> consumes 1 external + (p1-1) in (1, 3) ours!
    # Print 2 (at t=10) has size p2 in (3, 1) -> consumes remaining (3, 1) ours!
    from dataclasses import replace
    raw = crossing("depth", 3, 1, threshold=threshold, delay=4)
    events = [book_event(1, 1, levels=ladder())]
    seq = 2
    if pulse:
        events.append(book_event(seq, 5, levels=ladder(), previous=seq - 1))
        seq += 1
    events.append(trade(seq, 7, p1))
    seq += 1
    events.append(trade(seq, 10, p2))
    cmd = place(10, 2, price=100, lots=4, post_only=True)
    cmd = replace(cmd, command=replace(cmd.command, demand_unit="quote_fee_inclusive", demand_count=412))
    return setup(raw, events, [cmd], cut)


@pytest.mark.parametrize("p1,p2", [(2, 3), (4, 1)], ids=["small_first_1_3", "large_first_3_1"])
@pytest.mark.parametrize("delta", [-1, 0, 1], ids=["below", "equal", "above"])
@pytest.mark.parametrize("pulse", [False, True], ids=["no_pulse", "dup_snap"])
@pytest.mark.parametrize("mode", ["direct", "restore"])
def test_ag447_h1_split_prints_prefix_threshold_and_restore(
    request, p1: int, p2: int, delta: int, pulse: bool, mode: str
):
    first_fill = p1 - 1  # 1 when p1=2, 3 when p1=4
    second_fill = 4 - first_fill  # 3 when p1=2, 1 when p1=4
    prefix_notional = 100 * first_fill  # 100 or 300
    threshold = prefix_notional + delta

    full = _split_tape(p1, p2, threshold, pulse, cut=20)
    if mode == "direct":
        out = run(full)
    else:
        prefix = _split_tape(p1, p2, threshold, pulse, cut=8)
        out = restore(_audited(prefix, 8), _audited(full, 20))

    # First print always pays base maker fee (3 before threshold crossed);
    # print 2 gets reduced fee 1 iff prefix_notional >= threshold!
    exp_fees = [3, 1 if prefix_notional >= threshold else 3]
    exp_fills = [[10, 100, first_fill], [10, 100, second_fill]]
    exp_fill_times = [7, 10]
    exp_total_fee = sum(exp_fees)
    exp_cash = 1000 - 400 - exp_total_fee

    got = {
        "fills": [list(x) for x in fills(out)],
        "fill_times": [int(r["economic_at"]) for r in reports(out) if r["report_kind"] == 3],
        "report_fees": [int(x) for x in out.native.order_execution.report_fee_counts.tolist()],
        "fee_volume": [int(x) for x in out.native.order_execution.fee_volume_counts.tolist()],
        "cash": [int(x) for x in balances(out)[0, 0][:2]],
        "base": [int(x) for x in balances(out)[0, 1][:2]],
        "nav": int(out.nav),
    }
    exp = {
        "fills": exp_fills,
        "fill_times": exp_fill_times,
        "report_fees": exp_fees,
        "fee_volume": [400],
        "cash": [exp_cash, 0],
        "base": [4, 0],
        "nav": 1000 - exp_total_fee,
    }
    assert _first_diff(got, exp) is None

    _record({
        "round": "AG447", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED,
        "params": {"p1": p1, "p2": p2, "threshold": threshold, "delta": delta, "pulse": pulse, "mode": mode},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("pulse", [False, True])
def test_ag447_h2_reg_cross_symbol_sibling_baseline(request, pulse: bool):
    full = prior_fill(True, 202, 101, 3, pulse, 15)
    out = run(full)
    assert fills(out) == [(11, 101, 1), (10, 100, 2)]
    assert out.native.order_execution.report_fee_counts.tolist() == [3, 1]
    assert out.nav == 995
    _record({
        "round": "AG447", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"pulse": pulse},
    })


@pytest.mark.parametrize("mutation", ["early_tier_on_print1", "missed_tier_on_print2"])
def test_ag447_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"report_fees": [3, 1], "nav": 996}
    bad = deepcopy(exp)
    if mutation == "early_tier_on_print1":
        bad["report_fees"] = [1, 1]
    else:
        bad["report_fees"] = [3, 3]
    assert _first_diff(bad, exp) == "report_fees"
    _record({
        "round": "AG447", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
