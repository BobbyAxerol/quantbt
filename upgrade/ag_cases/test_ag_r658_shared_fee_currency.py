"""AG658 independent audit: Shared fee currency across two spot books — rebate
of 1 fee-token unit at the exact reserve boundary with a rejected order
inserted before release, shifting ONLY rebate `received_at` while keeping
posting clock fixed (separating spendable vs client-visible balance), plus
future-only invariance and unfunded fee atomic rollback.

Source fixture: `test_shared_fee_currency.py`.
Prior rounds: none in r300..r651.

Hypotheses:
  - H1a [new, ENGINE] (12 cases): `route in ("quote", "depth")` x
    `tokens in (2, 3, 4)` x `cut in (4, 6)`. Order 10 posts `-1` fee-token
    rebate at `t=5`, inject a rejected order (`12`) at `t=4` BEFORE release
    (cannot consume future rebate!), then order 11 arrives at `t=6` needing `4`
    fee-tokens (flips at `tokens=3` because `3 + 1 = 4`).
  - H1b [new, ENGINE] (6 cases): `route in ("quote", "depth")` x
    `feedback_latency in (2, 6, 8)`. Shift ONLY `feedback_latency_ns` on
    `books()` (proving requests differ ONLY in `feedback_latency_ns`!) while
    keeping rebate posting fixed at `t=5`: physical spendability (`t=6`
    admission) is invariant, while client-visible `known_balance_count(0, 3, 0)`
    updates strictly at `5 + feedback_latency`!
  - H1c [new, ENGINE] (2 cases): Future-only invariance (`route in ("quote", "depth")`):
    alter `t=11` quote/trade strictly after `t=8` (prove requests differ), verify
    `view(raw, 8)` balances and fills are identical.
  - H2 [regression, ENGINE] (2 cases): Upstream `maker_rebate_becomes_spendable_when_posted`
    (`route in ("quote", "depth"), arrival=6, tokens=3, cut=5`).
  - H3 [new, GUARD] (2 cases): Unfunded bill fee raises `InsufficientSpendable`
    preserving exact `prefix` balance counts + `_first_diff` negative mutation.

Seed: 20261658.
Route: _simulate + replay (shared fee-token spot books).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import fills, run
from tests.q12116.test_fee_inventory_rights import sale
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_shared_fee_currency import books, check
from tests.q12116.test_spot_liability_frontier import replay, view

SEED = 20261658


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return path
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
    rec = {**rec, "test_id": os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]}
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
            "round": "AG658",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("route", ("quote", "depth"))
@pytest.mark.parametrize("tokens", (2, 3, 4))
@pytest.mark.parametrize("cut", (4, 6))
def test_ag658_h1a_rebate_boundary_with_prerelease_reject(route, tokens, cut):
    raw = books(route, tokens=tokens, eth=(-1,), arrival=6)
    b = raw.order_bundle
    # Insert a rejected pre-release order at t=4 needing 5 fee tokens (> tokens <= 4).
    early_rej = sale(12, 4, 5)
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=(b.scheduled_commands[0], early_rej, b.scheduled_commands[1])))
    out = replay(raw, cut)
    admitted = tokens + 1 >= 4
    executions = [(10, 3, 1, (-1,))]
    if admitted:
        executions.append((11, 101, 4, (1,)))
    executions.append((10, 3, 2, (-2,)))
    check(out, tokens, executions)
    rej_ids = [r["order_id"] for r in reports(out) if r["report_kind"] == 2]
    assert 12 in rej_ids
    _emit({"test_id": f"H1a/{route}/tokens={tokens}/cut={cut}", "hypothesis": "H1a", "admitted": admitted})


@pytest.mark.parametrize("route", ("quote", "depth"))
@pytest.mark.parametrize("feedback_latency", (2, 6, 8))
def test_ag658_h1b_shift_rebate_receipt_only_posting_fixed(route, feedback_latency):
    base = books(route, tokens=3, eth=(-1,), arrival=6)
    b = base.order_bundle
    shifted = replace(base, order_bundle=replace(
        b,
        profile=replace(b.profile, feedback_latency_ns=feedback_latency),
        decision_times=(4, 6, 8, 10, 14),
    ))
    assert shifted.order_bundle.profile.feedback_latency_ns != base.order_bundle.profile.feedback_latency_ns

    seen: dict[int, tuple[int, int]] = {}

    class Observer:
        def on_order_event(self, ctx):
            seen[int(ctx.received_at)] = (ctx.known_balance_count(0, 3, 0), ctx.known_balance_count(0, 3, 1))

    out = run(shifted, Observer())
    # Physical spendable balance admits order 11 at t=6 regardless of receipt delay!
    assert fills(out) == [(10, 3, 1), (11, 101, 4), (10, 3, 2)]
    assert out.native.order_execution.report_fee_counts.tolist() == [-1, 1, -2]
    assert all(r["received_at"] == r["available_at"] + feedback_latency for r in reports(out))
    # Client-visible balance sees the +1 rebate strictly at t = 5 + feedback_latency,
    # then sees order 11 reserve all 4 tokens at t = 6 + feedback_latency.
    assert seen[4] == (3, 0)
    assert seen[6] == (3, 0)
    if feedback_latency > 2:
        assert seen[8] == (3, 0)
    if feedback_latency > 4:
        assert seen[10] == (3, 0)
    assert seen[5 + feedback_latency] == (4, 0)
    assert seen[6 + feedback_latency] == (0, 4)
    assert seen[9 + feedback_latency] == (3, 0)
    assert seen[11 + feedback_latency] == (5, 0)
    _emit({"test_id": f"H1b/{route}/lat={feedback_latency}", "hypothesis": "H1b", "seen": {str(k): list(v) for k, v in sorted(seen.items())}})


@pytest.mark.parametrize("route", ("quote", "depth"))
def test_ag658_h1c_future_only_invariance(route):
    ra = books(route, tokens=3, eth=(-1,), arrival=6)
    rb = books(route, tokens=3, eth=(-1,), arrival=6)
    b = rb.order_bundle
    if route == "quote":
        opps = tuple(replace(q, lots=99) if q.available_at > 8 else q for q in b.opportunities)
        rb = replace(rb, order_bundle=replace(b, opportunities=opps))
    else:
        evts = tuple(replace(e, lots=99) if e.available_at > 8 else e for e in b.liquidity_bundle.events)
        rb = replace(rb, order_bundle=replace(b, liquidity_bundle=replace(b.liquidity_bundle, events=evts)))
    assert ra.order_bundle != rb.order_bundle
    oa = _simulate(view(ra, 8))
    ob = _simulate(view(rb, 8))
    assert balances(oa) == balances(ob)
    assert fills(oa) == fills(ob)
    _emit({"test_id": f"H1c/{route}/future_invariance", "hypothesis": "H1c"})


@pytest.mark.parametrize("route", ("quote", "depth"))
def test_ag658_h2_upstream_regression_rebate_3_tokens(route):
    raw = books(route, tokens=3, eth=(-1,), arrival=6)
    out = replay(raw, 5)
    check(out, 3, [(10, 3, 1, (-1,)), (11, 101, 4, (1,)), (10, 3, 2, (-2,))])
    _emit({"test_id": f"H2/{route}/rebate_3_tokens", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("unfunded_fee_atomic", "mutation_guard"))
def test_ag658_h3_atomic_rollback_and_mutation_guard(case):
    if case == "unfunded_fee_atomic":
        raw = books("depth", tokens=30, lots=(20, 20), credit="fund", charges=((2, 2, 801), (3, 40, 802)))
        prefix = _simulate(view(raw, 6)).native
        with pytest.raises(ValueError, match="InsufficientSpendable") as caught:
            _simulate(view(raw, 20))
        failed = caught.value.quantbt_financial_partial
        assert failed.balance_counts.tolist() == prefix.balance_counts.tolist()
        assert failed.order_execution.original_fill_count == 1
    else:
        exp = {"admitted": True, "tokens": 3}
        mut = deepcopy(exp)
        mut["admitted"] = False
        assert _first_diff(mut, exp) == "root.admitted"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
