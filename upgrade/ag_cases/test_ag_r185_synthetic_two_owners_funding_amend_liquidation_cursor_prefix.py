"""AG185 independent audit: Pooled 3-owner hedge account combining funding,
partial GTC amend, maintenance liquidation, and cold checkpoint/restore across cuts.

Uses inline pool_request built on tests.q12116.test_hedge_funding_liquidation
and tests.q12116.test_hedge_cross_pool (both present in ag-audit-79-85).

Pre-recorded numeric hypotheses (pinned a535935, ELF c5c9d637):
- H1: Funding + pooled maintenance liquidation across owners {0, 7(200), 8(300)}:
  exact carry.funding_payments (-1000*sign, +600*sign), account.cash_postings order
  (normal vs reverse), fills, fees, per-owner (available, reserved), hedge_positions,
  nav, shortfall; tight wallet (11299, at=15) raises ValueError('InsufficientSpendable')
  with failed_operation=(603 if sign>0 else 604) and exact partial balances.
- H2: Partial GTC amend (402 revising 401 across delay in (0, 1, 2)) competing with
  pooled maintenance liquidation (301) for depth & cash: exact fills, report_kind/reason
  (9 vs 2/ORDER_ALREADY_TERMINAL), fees, per-owner wallets, hedge_positions, nav.
- H3: Cold NativeFinancialStreamSessionV2 checkpoint/restore across cuts (13, 14, 15, 17)
  preserves exact prefix balances and yields direct == warm == cold across reports,
  account.cash_postings, account.position_postings, and account.fees.
"""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_hedge import funding_entitlement_by_side
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.q12116.test_hedge_cross_pool import pooled
from tests.q12116.test_hedge_funding_liquidation import _maintenance_case
from tests.q12116.test_hedge_order_lifecycle import hedge_positions, run_hedge
from tests.q12116.test_modeled_immediate_match_frontier import _command, _event, _quote
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_physical_action_partial_cancel import _order_state
from tests.q12116.test_seeded_owner_priority import amend


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _pool_request(depth, donors, *, trader=10_000, mark=60, horizon=40, feedback=0):
    req = _maintenance_case(
        "long",
        -1,
        65,
        mark,
        horizon=horizon,
        feedback=feedback,
        commands=(_command(401, 13, 0, -1, 1, 65, tif="gtc", reduce_only=True),),
        sides=((401, "long"),),
    )
    f = pooled(req.financial, donor=donors[0])
    owners = {0: trader, **dict(enumerate(donors, 7))}

    def risk(template):
        return replace(
            template,
            profiles=tuple(replace(template.profiles[0], account=k) for k in owners),
        )

    orders = f.order_bundle
    return FinancialExecutionRequestV1(
        financial=replace(
            f,
            accounts=tuple(owners),
            opening_balances=tuple(
                (k, 0, (v, 0, 0, 0, 0, 0, 0)) for k, v in owners.items()
            ),
            order_bundle=replace(
                orders,
                initial_risk=risk(orders.initial_risk),
                opportunities=tuple(
                    replace(q, lots=depth) if q.economic_at == 14 else q
                    for q in orders.opportunities
                ),
            ),
            risk_request=risk(f.risk_request),
        )
    )


def _funding_case(at, rate, wallet=10900, cut=40, depth=5, reverse=False):
    req = _pool_request(depth, (200, 300), trader=wallet, mark=55, horizon=cut, feedback=3)
    f = req.financial
    fixings = [
        funding_entitlement_by_side(
            _event(i, 11, "funding_entitlement", (0, 0, 99), reference="100"), side
        )
        for i, side in ((601, "long"), (602, "short"))
    ]
    bills = [
        replace(
            _event(i + 2, at, "funding_payment", (i,), rate=rate, received=20, causes=(i,)),
            source_id=1000603,
            source_sequence=602 - i if reverse else i - 601,
        )
        for i in (601, 602)
    ]
    events = f.carry_bundle.events + tuple(e for e in fixings + bills if e.available_at <= cut)
    return replace(req, financial=replace(f, carry_bundle=replace(f.carry_bundle, events=events)))


def _check_funding_book(result, wallet, at, sign, reverse, depth):
    bills = {603: -1000 * sign, 604: 600 * sign}
    order = [604, 603] if reverse else [603, 604]
    assert [(r["payment_id"], r["amount"]) for r in _rows(result, "carry.funding_payments")] == sorted(bills.items())
    ops = {
        r["operation_id"]: r["correlation_id"]
        for r in _rows(result, "account.operations")
        if r["kind"] == "SettledCashflow" and r["channel"] == "Funding"
    }
    posts = [
        (ops[r["operation_id"]], r["economic_at"], r["after_count"] - r["before_count"])
        for r in _rows(result, "account.cash_postings")
        if r["operation_id"] in ops
    ]
    assert posts == [(i, at, bills[i]) for i in order]

    spendable = wallet - 3800 + (sum(bills.values()) if at <= 14 else 0)
    pool_equity = spendable + 500 - 9 * 4500 + 6 * 5500
    mm = (9 + 6) * 55
    lots = min(depth - 1, 4, (spendable - 100) // 3500) if pool_equity < mm else 0
    expected = [(401, 1, 65)] + ([(301, lots, 65)] if lots else [])
    assert [(r["order_id"], r["fill_delta_lots"], r["fill_price_ticks"]) for r in fills(result) if r["economic_at"] == 14] == expected
    fees = [100] * (3 + bool(lots))
    assert [r["count"] for r in _rows(result, "account.fees")] == fees
    cash = wallet + sum(bills.values()) - 3500 * (lots + 1) - sum(fees)
    assert {r["account"]: (r["available"], r["reserved"]) for r in _rows(result, "account.terminal_balances")} == {
        0: (cash, 0),
        7: (200, 0),
        8: (300, 0),
    }
    assert hedge_positions(result) == {"long": (9 - lots, 100.0, -3500 * (1 + lots)), "short": (-6, 110.0, 0)}
    nav = cash + 500 - (9 - lots) * 4500 + 6 * 5500
    (pool,) = result.native.risk_summary()["actual"]["margin_pools"]
    assert pool["nav"] == pytest.approx(nav / 100)
    assert pool["maintenance_shortfall"] == pytest.approx(max(0, (15 - lots) * 55 - nav) / 100)


def _amend_case(delay, *, wallet=11000, depth=4, cut=40, feedback=3):
    req = _pool_request(depth, (200, 300), trader=wallet, mark=50, horizon=cut, feedback=feedback)
    f = req.financial
    o = f.order_bundle
    standing = _command(401, 11, 0, -1, 2, 65, reduce_only=True)
    edit = amend(402, 401, 13, 2, 66)
    cmds = o.scheduled_commands[:2] + (standing,) + ((edit,) if cut >= 13 else ())
    quotes = o.opportunities[:2] + (_quote(60, 12, -1, 1, 65),) + o.opportunities[2:]
    if cut >= 18:
        quotes += (_quote(62, 18, -1, 1, 66),)
    profile = replace(o.profile, cancel_latency_ns=delay, amend_latency_ns=delay)
    o = replace(o, profile=profile, scheduled_commands=cmds, opportunities=quotes)
    return replace(req, financial=replace(f, order_bundle=o))


def _check_amend_book(result, delay, wallet, depth, feedback=3):
    amended = delay <= 1
    late = delay > 1
    available = wallet - 200 - 3600 - (3500 if amended else 0) - (3600 if late else 0)
    ioc = min(4, depth - int(late), max(0, (available - 100) // 3500))
    expected = [(12, 401, 1, 1, 65)]
    if late:
        expected.append((14, 401, 1, 1, 65))
    if ioc:
        expected.append((14, 301, 0, ioc, 65))
    if amended:
        expected.append((18, 401, 2, 1, 66))
    assert [
        (r["economic_at"], r["order_id"], r["revision_id"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in fills(result)
        if r["order_id"] in (401, 301)
    ] == expected
    (update,) = [r for r in reports(result) if r["command_id"] == 402 and r["report_kind"] != 3]
    assert (update["economic_at"], update["filled_count"], update["terminal_unfilled_count"]) == (13 + delay, 1 + late, 0)
    assert (update["report_kind"], update["reason"]) == ((2, "ORDER_ALREADY_TERMINAL") if late else (9, None))
    assert all(r["received_at"] == r["economic_at"] + feedback for r in reports(result))
    assert _order_state(result, 401) == (1 + late + amended, 0, "Terminal", "None")
    fees = [100] * (2 + len(expected))
    assert [r["count"] for r in _rows(result, "account.fees")] == fees
    realized = sum(lots * (price - 100) * 100 for _, _, _, lots, price in expected)
    remaining = 10 - sum(r[3] for r in expected)
    assert hedge_positions(result) == {"long": (remaining, 100.0, realized), "short": (-6, 110.0, 0)}
    free = wallet + realized - sum(fees)
    assert {r["account"]: (r["available"], r["reserved"]) for r in _rows(result, "account.terminal_balances")} == {
        0: (free, 0),
        7: (200, 0),
        8: (300, 0),
    }
    nav = free + 500 - remaining * 5000 + 6 * 6000
    (pool,) = result.native.risk_summary()["actual"]["margin_pools"]
    assert pool["nav"] == pytest.approx(nav / 100)


@pytest.mark.parametrize("at", [13, 14, 15])
@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("reverse", [False, True])
def test_ag185_h1_pooled_funding_and_liquidation_owners(at, sign, reverse):
    wallet = 11300 if at == 15 else 10900
    case = _funding_case(at, "0.01" if sign == 1 else "-0.01", wallet, reverse=reverse)
    debit_first = reverse == (sign < 0)
    if at == 15 and debit_first:
        with pytest.raises(ValueError, match="InsufficientSpendable") as caught:
            run_hedge(case)
        assert caught.value.failed_operation == (603 if sign > 0 else 604)
        partial = caught.value.quantbt_financial_partial
        assert partial.status == "INCOMPLETE"
        assert partial.position_lots.tolist() == [7, -6]
    else:
        res = run_hedge(case)
        _check_funding_book(res, wallet, at, sign, reverse, 5)
    if at == 15 and sign == 1 and not reverse:
        tight = _funding_case(15, "0.01", 11299, reverse=False)
        with pytest.raises(ValueError, match="InsufficientSpendable") as caught:
            run_hedge(tight)
        assert caught.value.failed_operation == 603
        partial = caught.value.quantbt_financial_partial
        assert partial.status == "INCOMPLETE"
        assert partial.position_lots.tolist() == [7, -6]
    _record({
        "round": "AG185",
        "case": f"h1_funding_{at}_{sign}_{reverse}",
        "wallet": wallet,
    })


@pytest.mark.parametrize("delay", [0, 1, 2])
def test_ag185_h2_partial_gtc_amend_and_maintenance_liquidation(delay):
    res = run_hedge(_amend_case(delay))
    _check_amend_book(res, delay, 11000, 4)
    # Negative check on real output
    with pytest.raises(AssertionError):
        assert _order_state(res, 401)[0] == 99
    _record({
        "round": "AG185",
        "case": f"h2_amend_delay_{delay}",
        "fills": len(fills(res)),
    })


@pytest.mark.parametrize("mode,cut", [("funding", 13), ("funding", 14), ("funding", 15), ("amend", 13), ("amend", 14), ("amend", 17)])
def test_ag185_h3_cold_restore_across_cuts(mode, cut):
    schema = f"ag185.{mode}.v1"
    state = f"{mode}-{cut}".encode()
    if mode == "funding":
        full = _funding_case(15, "0.01", 11300, reverse=True)
        prefix = _funding_case(15, "0.01", 11300, cut, reverse=True)
    else:
        full = _amend_case(1)
        prefix = _amend_case(1, cut=cut)

    with NativeFinancialStreamSessionV2(full) as uninterrupted:
        trace = _advance(uninterrupted)
        direct = uninterrupted.result(finalize=True)

    def resume(owner):
        owner.append(full, expected_generation=0)
        assert before + _advance(owner) == trace
        return owner.result(finalize=True)

    with NativeFinancialStreamSessionV2(prefix) as owner:
        before = _advance(owner)
        assert before == [t for t in trace if t <= cut]
        snap = {r["account"]: (r["available"], r["reserved"]) for r in _rows(owner.result(), "account.terminal_balances")}
        assert snap[7] == (200, 0) and snap[8] == (300, 0)
        if mode == "funding":
            assert snap[0] == {13: (7500, 3600), 14: (400, 0), 15: (0, 0)}[cut]
        else:
            assert snap[0] == {13: (3600, 3600), 14: (100, 3500), 17: (100, 3500)}[cut]
        packet = owner.checkpoint(caller_schema=schema, caller_state=state)
        warm = resume(owner)

    restored, caller = NativeFinancialStreamSessionV2.restore(
        prefix, packet, caller_schema=schema, expected_sha256=sha256(packet).hexdigest()
    )
    with restored:
        assert caller == state
        cold = resume(restored)

    assert reports(direct) == reports(warm) == reports(cold)
    for page in ("account.cash_postings", "account.position_postings", "account.fees"):
        assert _rows(direct, page) == _rows(warm, page) == _rows(cold, page)
    if mode == "funding":
        _check_funding_book(cold, 11300, 15, 1, True, 5)
    else:
        _check_amend_book(cold, 1, 11000, 4)
    _record({
        "round": "AG185",
        "case": f"h3_cold_restore_{mode}_{cut}",
        "snap_owner0": list(snap[0]),
    })
