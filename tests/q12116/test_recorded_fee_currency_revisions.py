"""Reprice a recorded fill twice without spending a future fee refund."""

from dataclasses import replace
from decimal import Decimal, ROUND_HALF_EVEN
from itertools import permutations

import pytest

from quantbt.core.carry import CarryEvent
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialOperation,
    FinancialPrice,
)
from quantbt.core.risk import CollateralSchedule, CollateralTier
from tests.q12116.test_recorded_three_session_fx import _foreign_tape, _run, _balances
from tests.q12116.test_recorded_three_session_restatement import _rows


def _another_wallet(req, last):
    """Wallet 2 opens at 3, fixes at 1.5, and sells at 6 after all revisions."""
    data = req.financial
    bundle = data.order_bundle
    risk = bundle.initial_risk
    fx = (*data.fx, FinancialPrice(3.0, 0, 0, revision=1, maximum_age_ns=100))
    collateral = CollateralSchedule(2, (CollateralTier(None, 1.0),))
    risk = replace(
        risk,
        frame=replace(risk.frame, fx=fx),
        profiles=tuple(
            replace(p, collateral=(*p.collateral, collateral)) for p in risk.profiles
        ),
    )
    openings = tuple(
        sorted(
            (*data.opening_balances, *((a, 2, (40, 0, 0, 0, 0, 0, 0)) for a in (0, 1)))
        )
    )
    added = tuple(
        CarryEvent(
            710 + i, "fx", (2, 100), at, at, 710, i, reference=str(x), revision=i
        )
        for i, (at, x) in enumerate(((10, 1.5), (17, 4), (25, 6)), 2)
    )
    events = tuple(
        sorted((*data.carry_bundle.events, *added), key=lambda e: e.available_at)
    )
    sells = tuple(
        FinancialOperation(
            61 + a,
            61 + a,
            "spot_fill",
            (a, 2, 0, -units),
            34,
            34,
            price="6",
            definition_revision=1,
        )
        for a, units in enumerate((40 - (last[1] if last[0] == 2 else 0), 40))
    )
    return replace(
        req,
        financial=replace(
            data,
            order_bundle=replace(bundle, initial_risk=risk),
            opening_balances=openings,
            currencies=(*data.currencies, FinancialCurrency("1")),
            fx=fx,
            operations=(*data.operations, *sells),
            carry_bundle=replace(data.carry_bundle, events=events),
        ),
    )


def _chain(first=(0, 3), last=(1, -2), times=(18, 30, 26), retry=False, cross=True):
    whole, plan = _foreign_tape(charges=(last[1],) if last[0] == 1 else (), cross=cross)
    d = whole.financial
    b = d.order_bundle
    rows = list(b.recorded_reports)
    rows[2] = replace(rows[2], received_at=times[0])
    r = rows.pop()

    def change(row, i, at, charge, received):
        currency, count = charge
        op = row.operation
        new = replace(
            op.replacement,
            revision=i,
            available_at=at,
            fees=((currency, count, 700),) if count else (),
        )
        change = replace(
            op, operation_id=24 + i, revision=i, available_at=at, replacement=new
        )
        return replace(
            row,
            event_id=305 + i,
            source_id=305 + i,
            report_id=104 + i,
            previous_report_id=102 if i == 1 else 105,
            report_revision=i,
            available_at=at,
            received_at=received,
            operation=change,
        )

    one = change(r, 1, 19, first, times[1])
    two = change(one, 2, 24, last, times[2])
    rows.extend((one, two))
    if retry:
        rows.extend(
            replace(row, event_id=880 + i, source_id=880 + i)
            for i, row in enumerate((one, two))
        )
    result = replace(
        whole,
        financial=replace(d, order_bundle=replace(b, recorded_reports=tuple(rows))),
    )
    if 2 in (first[0], last[0]):
        result = _another_wallet(result, last)
    return result, plan


def _fee(charge, wallet):
    return charge[1] if charge[0] == wallet else 0


def _check_money(results, first, last):
    """Sum each fee revision's committed postings, separately from client knowledge."""
    wallets = range(3 if 2 in (first[0], last[0]) else 2)
    postings = [x for out in results for x in _rows(out, "account.cash_postings")]
    for oid, prev, new, at in [(25, (1, 2), first, 19), (26, first, last, 24)]:
        moved = [x for x in postings if x["operation_id"] == oid]
        assert all(
            x["account"] == 0 and x["available_at"] == at and x["economic_at"] == 12
            for x in moved
        )
        for w in wallets:
            delta = sum(
                x["after_count"] - x["before_count"]
                for x in moved
                if x["currency"] == w and x["bucket"] == "Available"
            )
            assert delta == _fee(prev, w) - _fee(new, w)
    final = results[-1]
    balances = _balances(final)
    opening = Decimal(300)
    cash = Decimal(98) - _fee(last, 0) + 5 * (100 - _fee(last, 1))
    peer = Decimal(605)
    if 2 in wallets:
        opening += 120
        cash += 6 * (40 - _fee(last, 2))
        peer += 240
    assert balances[0, 0] == (cash, 0, 0, 0)
    assert balances[1, 0] == (peer, 0, 0, 0)
    assert all(balances[a, w] == (0, 0, 0, 0) for a in (0, 1) for w in wallets if w)
    group = final.closed_outcomes()["closed_action"]
    assert group["status"] == "available", group.get("reason")
    metrics = {m["metric_id"].split(".")[-1]: m["value"] for m in group["metrics"]}
    rows = {row["action_id"]: row for row in group["source"]["actions"]}
    assert rows["alpha"]["native_fee_counts"] == {
        w: _fee(last, w) + int(w == 0) for w in wallets
    }
    assert rows["alpha"]["reporting_net_count"] == cash - opening
    assert rows["beta"]["reporting_net_count"] == peer - opening
    assert metrics["net_pnl"] == cash + peer - 2 * opening
    rates = (Decimal(1), Decimal("2.5"), Decimal("1.5"))

    def convert(w, n):
        return int((rates[w] * n).to_integral_value(rounding=ROUND_HALF_EVEN))

    assert metrics["allocated_fee"] == 4 + convert(*last)
    # Only revisions crossing a handoff require a separate reversal. Inside
    # one ledger lifetime the final vintage replaces all previous versions.
    prior = {1: [], 3: [first], 4: [(1, 2), first]}[len(results)]
    expected = {
        "CURRENT_FEE": [*prior, last],
        "SUPERSEDED_DETACHED_FEE": prior,
    }
    actual = {key: [] for key in expected}
    for item in group["source"]["fx_basis"]["fixings"]:
        if "FEE" in item["kind"]:
            w = item["currency"]
            assert (
                item["operation_id"],
                item["fixing_at_ns"],
                item["quote_event_id"],
            ) == (23, 12, {1: 602, 2: 712}[w])
            if "native_count" in item:
                assert item["reporting_count"] == convert(w, item["native_count"])
                assert item["account"] == 0
                actual[item["kind"]].append((w, item["native_count"]))
    for kind, charges in expected.items():
        assert sorted(actual[kind]) == sorted((w, n) for w, n in charges if w and n)
    return group


@pytest.mark.parametrize(
    "first,last",
    [
        ((0, 3), (1, -2)),
        ((1, 4), (0, 3)),
        ((2, 3), (1, -1)),
        ((0, 3), (2, 5)),
        ((2, -3), (2, 0)),
        ((2, 3), (2, -3)),
        ((1, 0), (2, -2)),
    ],
)
@pytest.mark.parametrize("cuts", [(42,), (6, 18, 21, 42)])
def test_fee_chain_reverses_exact_prior_vintage(first, last, cuts):
    seen, outs = _run(*_chain(first, last, retry=len(cuts) > 1), cuts)
    _check_money(outs, first, last)
    if len(outs) > 1:
        for snapshot, charge in zip(outs[1:3], [(1, 2), first], strict=True):
            balances = _balances(snapshot)
            assert balances[0, 0][0] == 98 - _fee(charge, 0)
            assert balances[0, 1][0] == 100 - _fee(charge, 1)
            if (0, 2) in balances:
                assert balances[0, 2][0] == 40 - _fee(charge, 2)


@pytest.mark.parametrize("times", list(permutations((25, 27, 30))))
def test_receipts_are_signed_deltas_even_before_predecessor(times):
    first, last = (2, 3), (1, -2)
    seen, results = _run(*_chain(first, last, times=times, cross=False), [6, 21, 42])
    _check_money(results, first, last)
    original, amend, revise = times
    assert set(times) <= {t for t, _ in seen}
    for t, (_, one, two) in seen:
        if t < 39:
            assert one == 100 - 2 * (t >= original) + 2 * (t >= amend) + 2 * (
                t >= revise
            )
            assert two == 40 - 3 * (t >= amend) + 3 * (t >= revise)
        if t >= 40:
            assert one == two == 0


@pytest.mark.parametrize(
    "fault,reason",
    [
        ("spent", "financial identity/clock"),
        ("source", "lineage differs"),
        ("target", "targets differ"),
        ("retry currency", "DuplicateConflict"),
        ("revision", "lineage differs"),
    ],
)
@pytest.mark.parametrize("cuts", [(42,), (6, 21, 42)])
def test_second_revision_cannot_rebind_or_conflict(fault, reason, cuts):
    whole, plan = _chain()
    d = whole.financial
    b = d.order_bundle
    *prefix, report = b.recorded_reports
    op = report.operation
    if fault == "spent":
        op = replace(op, operation_id=25)
    elif fault == "source":
        op = replace(op, source_event_id=25)
    elif fault == "target":
        op = replace(op, payload=(25,))
    elif fault == "revision":
        op = replace(op, revision=1)
    else:
        prefix.append(report)
        report = replace(report, event_id=888, source_id=888)
        op = replace(op, replacement=replace(op.replacement, fees=((0, -2, 700),)))
    reports = (*prefix, replace(report, operation=op))
    bad = replace(
        whole, financial=replace(d, order_bundle=replace(b, recorded_reports=reports))
    )
    with pytest.raises(ValueError, match=reason):
        _run(bad, plan, cuts)


@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("order", [11, 12])
@pytest.mark.parametrize("sale_at", [14, 18])
@pytest.mark.parametrize("to_base", [False, True])
@pytest.mark.parametrize("cost", [2, 3])
def test_fee_currency_change_cannot_spend_peer_hold(
    mode, order, sale_at, to_base, cost
):
    from tests.q12116.test_spot_cross_market_revision_rights import (
        pair,
        simulate,
        wallet,
    )

    qty = 4 if order == 11 else 3
    raw = pair(10, second=10, mode=mode, sales=[(sale_at, order, qty, 1, 1)])
    bundle = raw.order_bundle
    rows = []
    for report in bundle.recorded_reports:
        if report.report_id == (103 if to_base else 101):
            op = report.operation
            corrected = replace(op.replacement, fees=((1, cost, 700),))
            report = replace(report, operation=replace(op, replacement=corrected))
        rows.append(report)
    raw = replace(raw, order_bundle=replace(bundle, recorded_reports=tuple(rows)))
    # Seven base units already held by two sellers and one paid on sale.
    # A third unit charged on the purchase makes the sale impossible,
    # including a revision that would invalidate an earlier sale.
    if cost > 2 and (to_base or sale_at < 16):
        retroactive = to_base and sale_at < 16
        reason = (
            "invalidate an owned spot reduce-only"
            if retroactive
            else "exceeds owned base"
        )
        with pytest.raises(ValueError, match=reason) as err:
            simulate(raw)
        account = err.value.quantbt_financial_partial
        assert account.order_execution.original_fill_count == 1 + retroactive
        assert account.order_execution.correction_count == (1 if sale_at < 16 else 2)
        return
    out = simulate(raw)
    base_fee = cost if to_base else 0
    quote_fee = 0 if to_base else 10
    assert wallet(out.native) == [
        (0, 2000 - 960 - quote_fee + (104 * qty if order == 11 else 0), 0),
        (1, 10 - 7 - 1 - base_fee, 7 - qty),
        (2, 50 + (120 * qty if order == 12 else 0), 0),
    ]
