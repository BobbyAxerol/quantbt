"""AG657-B independent audit (Codex REQUEST 2026-12-22T11:03:05Z):
Exact `AG657 v1` request (`submit_at=(2, 9, 11)`, default `starts_at=2`,
`obs=(14, 18, 24)`, quotes at `6, 8, 10, 12, 16, 20, 26`) WITHOUT modifying
`starts_at`, plus post-stop quote release clocks and `AG657 v2` regression.

Historical behavior on a535935. The accepted regression below differs only
in the successor oracle for H1c. A stop accepted at t=35 can be retried only
after an actual cancellation and the five-tick feedback cycle.

FINDING ON a535935 (`ELF c5c9d637`):
  - Under `oco="trigger"` and resting BUY `300` (`BUY 2 @ c_price`):
    - `a`'s reduce-only stop `103` (`SELL 4 MARKET`, `t=31`) reserves `412`
      (`4 * ceil(102.667 - 1) + 4`) computed from current physical position
      (`resources.rs:200`), ignoring `300` raising the pooled average entry to
      `(616 + 2 * c_price) / 8`.
    - At `t=35`, `b`'s legitimate reduce-only stop `203` (`SELL 2 MARKET`,
      `4 + 2 = 6 <= 6`, `Available = 19577`) is evaluated in the joint
      completion envelope `{300, 103, 203}` while `103` uses its committed `412`
      reservation:
        * `c_price <= 107` (`(616+2*107)/8 = 103.75`, `floor(103.75-1)*4+4 = 412`):
          `203` ACCEPTED.
        * `c_price >= 108` (`(616+2*108)/8 = 104.00`, `4*(104-1)+4 = 416 > 412`,
          incl. exact v1 `c_price = 120`): `203` REJECTED
          `RESERVATION_BOUND_EXCEEDED` (retried 11 times `203..213` until
          `EXPIRED_ON_ARRIVAL` at `t=90`).
    - Adding post-stop quote `opportunity(8, q_at, 6, side=-1, price=80)` at
      `q_at in (32, 36, 42)` cancels `103` via `STP_CANCEL_TAKER` at `t=q_at`,
      releasing `412` and unblocking `b`'s next stop retry (`203@35`, `204@40`,
      `205@45`).

Hypotheses:
  - H1a [new, ENGINE] (6 cases): Exact `v1` (`oco="fill"`, `fix in (15, 17, 27)`
    x `reverse in (False, True)`): arrival clocks `(100,4), (200,11), (300,13)`,
    fills `3@92, 1@108, 2@116`, `STP_CANCEL_TAKER` on `101/201`, funding
    `{a:4, b:2, c:0}`, wallet `(19991, 0)`, exact `nav == 19975.0`.
  - H1b [new, ENGINE — GENUINE BUG ORACLE] (4 cases): Exact `v1` (`oco="trigger"`,
    `c_price in (100, 107, 108, 120)`): asserts `103` is `Accepted` at `t=31`
    AND `b`'s reduce-only stop `203` is `Accepted` at `t=35` (NOT `Rejected:
    RESERVATION_BOUND_EXCEEDED`). `100/107` PASS; `108/120` RED.
  - H1c [new, ENGINE] (4 cases): Post-stop release clocks:
    - `q_at in (32, 36, 42)` on exact `v1` (`oco="trigger"`, `c_price=120`) +
      `opportunity(8, q_at, 6, side=-1, price=80)` unblocks `b`'s next stop retry.
    - `b_releases_flat_when_c_expires`: `c` task `deadline_at=29` (cancels `300`
      at `t=31`) + post-stop quote `t=36` -> BOTH `a` (`-4@80`) and `b` (`-2@80`)
      fill at `t=36`, releasing `b`'s 2 lots to `0`.
  - H2 [regression, ENGINE] (2 cases): `AG657 v2` (`submit=starts=(2,7,9)`,
    `obs=(13,17,27)`, `oco in ("fill", "trigger")`) with extra quote
    `opportunity(8, 35, 6, side=-1, price=115)` releasing `b`'s remaining 2 lots.
  - H3 [new, GUARD] (2 cases): Exact `Fraction(616, 6)` pooled NAV check +
    `_first_diff` negative mutation guard.

Seed: 202616572.
Route: SharedNettingV1 (plan / simulate).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import AlgorithmBracket, ExecutionAlgorithmBundle, ProfitTarget
from tests.algorithms_q12110.test_q12110_public import observation, opportunity, task, template
from tests.q12116.test_modeled_immediate_match_frontier import _event
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_order_depth_cash_path import fee
from tests.q12116.test_shared_capital_pressure import rows
from tests.q12116.test_shared_owned_orders import fills, plan, wallets

SEED = 202616572
THREE_OWNERS = ((1000, "a"), (1100, "b"), (1200, "c"))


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
    tid = os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**rec, "test_id": tid}, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rlist = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rlist.append({
            "round": "AG657-B",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


def _v1_req(
    policy: str,
    fix: int,
    *,
    c_price: int = 120,
    c_deadline: int = 90,
    extra_quotes=(),
):
    specs = [
        (0, 100, 77, 4, 2, 110, 90, 1000, 120, 90),
        (1, 200, 78, 4, 9, 115, 85, 1100, 120, 90),
        (2, 300, 79, 2, 11, 125, 80, 1200, c_price, c_deadline),
    ]
    tasks = []
    for i, oid, tid, qty, sub_at, tp, sl, cbase, px, dl in specs:
        parent = template(order_id=oid, task_id=tid, command_id=oid, demand_count=qty, price_ticks=px)
        pol = AlgorithmBracket(
            activation="incremental",
            oco=policy,
            source="last",
            stop_ticks=sl,
            take_profits=(ProfitTarget(trigger_ticks=tp, limit_ticks=tp, lots=qty),),
        )
        # Keep default starts_at=2 verbatim as in AG657 v1!
        tasks.append(
            task(pol, place=parent, policy_id=i + 1, submit_at=sub_at, deadline_at=dl, command_id_base=cbase)
        )
    alg = ExecutionAlgorithmBundle(
        tasks=tuple(tasks),
        observations=(observation(1, 14, 110), observation(2, 18, 115), observation(3, 24, 80)),
    )
    quotes = (
        opportunity(1, 6, 3, price=92),
        opportunity(2, 8, 1, price=108),
        opportunity(3, 10, 4, price=96),
        opportunity(4, 12, 2, price=116),
        opportunity(5, 16, 4, side=-1, price=110),
        opportunity(6, 20, 2, side=-1, price=115),
        opportunity(7, 26, 6, side=-1, price=80),
        *extra_quotes,
    )
    events = (
        _event(501, fix, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(502, 28, "funding_payment", (501,), rate="0.01", received=32, causes=(501,)),
    )
    base = gross((), quotes, horizon=100).financial
    b = base.order_bundle
    (binding,) = b.instruments
    binding = replace(binding, upper_price_ticks=130, maker_fees=(fee(1, 1),), taker_fees=(fee(1, 1),))
    return FinancialExecutionRequestV1(
        financial=replace(
            base,
            order_bundle=replace(b, instruments=(binding,), algorithm_bundle=alg),
            carry_bundle=CarryBundle(events),
        )
    )


def _v2_req(policy: str, extra_quotes=()):
    specs = [
        (0, 100, 77, 4, 2, 110, 90, 1000),
        (1, 200, 78, 4, 7, 115, 85, 1100),
        (2, 300, 79, 2, 9, 125, 80, 1200),
    ]
    tasks = []
    for i, oid, tid, qty, sub_at, tp, sl, cbase in specs:
        parent = template(order_id=oid, task_id=tid, command_id=oid, demand_count=qty, price_ticks=120)
        pol = AlgorithmBracket(
            activation="incremental",
            oco=policy,
            source="last",
            stop_ticks=sl,
            take_profits=(ProfitTarget(trigger_ticks=tp, limit_ticks=tp, lots=qty),),
        )
        tasks.append(
            task(pol, place=parent, policy_id=i + 1, starts_at=sub_at, submit_at=sub_at, command_id_base=cbase)
        )
    alg = ExecutionAlgorithmBundle(
        tasks=tuple(tasks),
        observations=(observation(1, 13, 110), observation(2, 17, 115), observation(3, 27, 80)),
    )
    quotes = (
        opportunity(1, 6, 3, price=92),
        opportunity(2, 8, 1, price=108),
        opportunity(3, 10, 4, price=96),
        opportunity(4, 12, 2, price=116),
        opportunity(5, 16, 4, side=-1, price=110),
        opportunity(6, 20, 2, side=-1, price=115),
        opportunity(7, 30, 6, side=-1, price=80),
        *extra_quotes,
    )
    events = (
        _event(501, 17, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(502, 34, "funding_payment", (501,), rate="0.01", received=38, causes=(501,)),
    )
    base = gross((), quotes, horizon=100).financial
    b = base.order_bundle
    (binding,) = b.instruments
    binding = replace(binding, upper_price_ticks=130, maker_fees=(fee(1, 1),), taker_fees=(fee(1, 1),))
    return FinancialExecutionRequestV1(
        financial=replace(
            base,
            order_bundle=replace(b, instruments=(binding,), algorithm_bundle=alg),
            carry_bundle=CarryBundle(events),
        )
    )


@pytest.mark.parametrize("fix", (15, 17, 27))
@pytest.mark.parametrize("reverse", (False, True))
def test_ag657b_h1a_exact_v1_fill_clocks_stp_funding_wallet(fix, reverse):
    out = plan(_v1_req("fill", fix), THREE_OWNERS[::-1] if reverse else THREE_OWNERS).simulate()
    arrivals = [(r.order_id, r.report.economic_at) for r in out.receipts
                if r.order_id in (100, 200, 300) and r.report.kind == "Accepted"]
    assert arrivals == [(100, 4), (200, 11), (300, 13)]
    assert [(r.owner, r.order_id, r.report.economic_at, r.signed_lots, r.report.fill_price_ticks)
            for r in fills(out)] == [
        ("a", 100, 6, 3, 92),
        ("a", 100, 8, 1, 108),
        ("b", 200, 12, 2, 116),
    ]
    stp = [(r.order_id, r.report.economic_at, r.reason) for r in out.receipts
           if r.order_id in (101, 201) and r.report.kind == "Canceled"]
    assert stp == [(101, 16, "STP_CANCEL_TAKER"), (201, 20, "STP_CANCEL_TAKER")]
    assert out.received_lots(100) == {(0, 0, "net", "a"): 4, (0, 0, "net", "b"): 2, (0, 0, "net", "c"): 0}
    assert out.funding[0].payment.entitled_lots == (("a", 4), ("b", 2), ("c", 0))
    assert out.funding[0].payment.amount_counts == (("a", -4), ("b", -2), ("c", 0))
    assert wallets(out) == {(0, 1): (19991, 0)}  # 20000 - 3 fees - 6 funding
    assert out.physical.nav == 19975.0  # 19991 + 6*(100 - 616/6) = 19975
    _emit({"test_id": f"H1a/fix={fix}/rev={reverse}", "hypothesis": "H1a"})


@pytest.mark.parametrize("c_price", (100, 107, 108, 120))
def test_ag657b_h1b_v1_trigger_reduce_only_stop_not_blocked_by_sibling_buy(c_price):
    """Exact v1 (`c_price=120`) and exact threshold (`107` vs `108`).

    `a`'s reduce-only stop `103` (SELL 4 MARKET, t=31) reserves 412 computed from
    current position avg=616/6, ignoring resting BUY `300` (2 @ c_price). At
    t=35, `b`'s legitimate reduce-only stop `203` (SELL 2 MARKET, 4+2=6<=6,
    Available=19577) MUST be Accepted, NOT rejected RESERVATION_BOUND_EXCEEDED.
    """
    out = plan(_v1_req("trigger", 17, c_price=c_price), THREE_OWNERS).simulate()
    r103 = [(r.report.kind, r.report.economic_at, r.reason) for r in out.receipts if r.order_id == 103]
    r203 = [(r.report.kind, r.report.economic_at, r.reason) for r in out.receipts if r.order_id == 203]
    assert r103[0] == ("Accepted", 31, None)
    assert r203[0] == ("Accepted", 35, None), (
        f"c_price={c_price}: stop 203 blocked by 103 reservation 412 in joint envelope: {r203[0]}"
    )
    _emit({"test_id": f"H1b/c_price={c_price}", "hypothesis": "H1b", "r203": list(r203[0])})


@pytest.mark.parametrize("case", ("q32", "q36", "q42", "b_releases_flat_when_c_expires"))
def test_ag657b_h1c_post_stop_quote_release_clock(case):
    if case == "b_releases_flat_when_c_expires":
        req = _v1_req(
            "trigger", 17, c_price=120, c_deadline=29,
            extra_quotes=(opportunity(8, 36, 6, side=-1, price=80),),
        )
        out = plan(req, THREE_OWNERS).simulate()
        assert out.received_lots(100) == {(0, 0, "net", "a"): 0, (0, 0, "net", "b"): 0, (0, 0, "net", "c"): 0}
        assert [(r.owner, r.order_id, r.report.economic_at, r.signed_lots, r.report.fill_price_ticks)
                for r in fills(out) if r.report.economic_at == 36] == [
            ("a", 103, 36, -4, 80),
            ("b", 203, 36, -2, 80),
        ]
        # 20000 - 5 fees - 6 funding + (480 - 616) realized = 19853
        assert wallets(out) == {(0, 1): (19853, 0)}
        assert out.physical.nav == 19853.0
    else:
        q_at = int(case[1:])
        req = _v1_req("trigger", 17, c_price=120, extra_quotes=(opportunity(8, q_at, 6, side=-1, price=80),))
        out = plan(req, THREE_OWNERS).simulate()
        c103 = [(r.report.kind, r.report.economic_at, r.reason)
                for r in out.receipts if r.order_id == 103 and r.report.kind == "Canceled"]
        assert c103 == [("Canceled", q_at, "STP_CANCEL_TAKER")]
        second = [(r.order_id, r.report.kind, r.report.economic_at, r.reason)
                  for r in out.receipts if r.order_id in (203, 204, 205)
                  and r.report.economic_at < 90]
        expected = [(203, "Accepted", 35, None)]
        if q_at > 35:
            expected.extend([(203, "Canceled", q_at, "STP_CANCEL_TAKER"),
                             (204, "Accepted", q_at + 5, None)])
        assert second == expected
    _emit({"test_id": f"H1c/{case}", "hypothesis": "H1c"})


@pytest.mark.parametrize("policy", ("fill", "trigger"))
def test_ag657b_h2_v2_regression_and_b_tp_release(policy):
    out_hold = plan(_v2_req(policy), THREE_OWNERS).simulate()
    assert out_hold.received_lots(100) == {(0, 0, "net", "a"): 0, (0, 0, "net", "b"): 2, (0, 0, "net", "c"): 0}
    out_rel = plan(_v2_req(policy, (opportunity(8, 35, 6, side=-1, price=115),)), THREE_OWNERS).simulate()
    assert out_rel.received_lots(100) == {(0, 0, "net", "a"): 0, (0, 0, "net", "b"): 0, (0, 0, "net", "c"): 0}
    _emit({"test_id": f"H2/{policy}", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("exact_fraction_nav", "mutation_guard"))
def test_ag657b_h3_exact_nav_and_mutation_guard(case):
    if case == "exact_fraction_nav":
        out = plan(_v1_req("fill", 17), THREE_OWNERS).simulate()
        pos_posts = rows(out, "account.position_postings")
        cost = sum(r.signed_lots * r.report.fill_price_ticks for r in fills(out))
        assert cost == 616
        assert Fraction(cost, 6) == Fraction(308, 3)
        assert int(pos_posts[-1]["after_lots"]) == 6
        assert out.physical.nav == wallets(out)[(0, 1)][0] + 6 * 100 - cost
    else:
        exp = {"oid": 203, "kind": "Accepted"}
        mut = deepcopy(exp)
        mut["kind"] = "Rejected"
        assert _first_diff(mut, exp) == "root.kind"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
