"""Foreign fees on a corrected fill across two recorded owner changes."""

from dataclasses import replace
from decimal import Decimal, ROUND_CEILING, ROUND_DOWN, ROUND_FLOOR, ROUND_HALF_EVEN

import pytest

from quantbt.core.carry import CarryEvent
from quantbt.core.financial_replay import FinancialOperation, FinancialPrice
from quantbt.core.fx_invalidation import CAPABILITY
from quantbt.core.outcome_source import OutcomeUnavailable
from tests.q12116.test_imported_action_transfer_fx_fees import _currency_scope
from tests.q12116.test_recorded_three_session_restatement import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    Session,
    _balances,
    _restore,
    config,
    segment,
    tape,
    working_successor,
)


def _foreign_tape(
    *,
    cross=True,
    charges=(1, 1),
    previous=(1, 1),
    last=5,
    retry=False,
    rounding="half_even",
    gap=None,
):
    # A one-lot bust and a replacement sale of three at t12. Only the
    # fee revision at t19 is received at t27, before the void at t32.
    whole, plan = tape(cross, sum(charges), 32, retry)
    data = whole.financial
    bundle = data.order_bundle

    def fees(parts):
        return tuple((1, part, 700 + i) for i, part in enumerate(parts))

    def revise(row):
        op = row.operation
        if row.report_id == 102:
            op = replace(op, fees=fees(previous))
        if row.report_id == 105:
            op = replace(op, replacement=replace(op.replacement, fees=fees(charges)))
        return replace(row, operation=op)

    bundle = replace(
        bundle, recorded_reports=tuple(map(revise, bundle.recorded_reports))
    )
    # Convert actual remaining units after both receipts. Debits larger
    # than cash leave a shortfall, never a synthetic sale of a negative lot.
    sweeps = tuple(
        FinancialOperation(
            51 + i,
            51 + i,
            "spot_fill",
            (i, 1, 0, -n),
            33,
            33,
            price=str(last),
            definition_revision=1,
        )
        for i, n in enumerate((100 - sum(charges), 100))
        if n > 0
    )
    data = replace(
        data,
        order_bundle=bundle,
        operations=data.operations + sweeps,
        currencies=(replace(data.currencies[0], rounding=rounding),),
    )
    events = tuple(
        CarryEvent(
            600 + i, "fx", (1, 100), at, at, 602, i, reference=str(x), revision=i
        )
        for i, (at, x) in enumerate(((7, 2.5), (16, 4), (23, last)), 2)
    )
    if gap == "stale":
        events = (replace(events[0], payload=(1, 4)), *events[1:])
    if gap == "invalidated":
        events = (
            CarryEvent(602, "fx_invalidate", (1, 1), 7, 7, 602, 2, revision=2),
            *events[1:],
        )
        whole = replace(
            whole,
            handshake=replace(
                whole.handshake,
                required_capabilities=tuple(
                    sorted(set(whole.handshake.required_capabilities) | {CAPABILITY})
                ),
            ),
        )
    return _currency_scope(
        replace(whole, financial=data),
        0,
        FinancialPrice(2.0, 0, 0, revision=1, maximum_age_ns=100),
        ((100, 0), (100, 0)),
        events,
    ), plan


def _run(whole, plan, cuts):
    start = 0
    seen = []
    outcomes = []
    for at in cuts:
        req = segment(whole, at)
        if start:
            req = working_successor(outcomes[-1], req, start)
        data = req.financial
        ops = tuple(
            x for x in whole.financial.operations if start < x.available_at <= at
        )
        events = data.carry_bundle.events
        fx = data.fx
        for ev in events:
            if ev.available_at <= start:
                fx = (
                    fx[0],
                    FinancialPrice(
                        float(ev.reference),
                        ev.economic_at,
                        ev.available_at,
                        revision=ev.revision,
                        maximum_age_ns=ev.payload[1],
                    ),
                )
        events = tuple(e for e in events if start < e.available_at <= at)
        b = data.order_bundle
        risk = b.initial_risk
        b = replace(b, initial_risk=replace(risk, frame=replace(risk.frame, fx=fx)))
        data = replace(
            data,
            carry_bundle=replace(data.carry_bundle, events=events),
            fx=fx,
            operations=ops,
            order_bundle=b,
        )
        req = replace(req, financial=data)
        opts = (
            config(outcomes[-1], plan)
            if start
            else dict(execution_source="recorded_reports", outcome_plan=plan)
        )
        with Session(req, **opts) as owner:
            while (v := owner.advance_orders()) is not None:
                seen.append(
                    (
                        v.received_at,
                        tuple(v.known_balance_count(0, i, 0) for i in (0, 1)),
                    )
                )
                owner.submit_orders(())
            packet = owner.checkpoint(
                caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES
            )
        with _restore(req, packet, opts) as owner:
            out = owner.result(finalize=True)
        out = out.with_action_fx_basis((req,))
        outcomes.append(out)
        start = at
    return seen, outcomes


def _oracle(parts, rounding):
    raw = sum(map(Decimal, parts), Decimal(0)) * Decimal("2.5")
    if rounding == "exact":
        assert raw == raw.to_integral_value()
        return int(raw)
    rule = {
        "floor": ROUND_FLOOR,
        "ceiling": ROUND_CEILING,
        "toward_zero": ROUND_DOWN,
        "half_even": ROUND_HALF_EVEN,
    }[rounding]
    return int(raw.to_integral_value(rounding=rule))


def _check(result, charges, last=5, rounding="half_even"):
    group = result.closed_outcomes()["closed_action"]
    assert group["status"] == "available", group.get("reason")
    metrics = {m["metric_id"].split(".")[-1]: m["value"] for m in group["metrics"]}
    rows = {a["action_id"]: a for a in group["source"]["actions"]}
    alpha, beta = rows["alpha"], rows["beta"]
    units = sum(charges)
    cash = Decimal(98) + Decimal(100 - units) * last
    peer = Decimal(105) + Decimal(100) * last
    assert _balances(result) == {
        (0, 0): (cash, 0, 0, 0),
        (0, 1): (0, 0, 0, 0),
        (1, 0): (peer, 0, 0, 0),
        (1, 1): (0, 0, 0, 0),
    }
    assert alpha["native_fee_counts"] == {0: 1, 1: units}
    assert beta["native_fee_counts"] == {0: 3, 1: 0}
    assert [a["completion"]["terminal_at_ns"] for a in (alpha, beta)] == [39, 39]
    assert [a["reporting_net_count"] for a in (alpha, beta)] == [cash - 300, peer - 300]
    assert metrics["net_pnl"] == cash + peer - 600
    assert metrics["allocated_fee"] == 4 + _oracle(charges, rounding)
    fixings = [
        row for row in group["source"]["fx_basis"]["fixings"] if "FEE" in row["kind"]
    ]
    assert fixings
    for row in fixings:
        assert (
            row["operation_id"],
            row["currency"],
            row["quote_event_id"],
            row["fixing_at_ns"],
        ) == (23, 1, 602, 12)
        if "native_count" in row:
            assert row["reporting_count"] == _oracle((row["native_count"],), rounding)
    return fixings


@pytest.mark.parametrize(
    "rounding", ["half_even", "floor", "ceiling", "toward_zero", "exact"]
)
@pytest.mark.parametrize("parts", [(1, 1), (-1, -1)])
def test_split_fees_convert_once_per_fill_and_currency(rounding, parts):
    _, outcomes = _run(*_foreign_tape(charges=parts, rounding=rounding), [42])
    fixings = _check(outcomes[-1], parts, rounding=rounding)
    assert [r["native_count"] for r in fixings if r["kind"] == "CURRENT_FEE"] == [
        sum(parts)
    ]


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize(
    "cut,parts", [(10, (1, 1)), (18, ()), (18, (-1, -1)), (18, (2, -2)), (18, (1, 2))]
)
def test_restatement_has_one_fx_root_across_two_imports(cross, cut, parts):
    seen, results = _run(
        *_foreign_tape(cross=cross, charges=parts, retry=True), [6, cut, 42]
    )
    fixings = _check(results[-1], parts)
    old = [r for r in fixings if r["kind"] == "SUPERSEDED_DETACHED_FEE"]
    assert [r["reporting_count"] for r in old] == ([5] if cut == 18 else [])
    # Original notification t18, revision t27, conversion receipt t39.
    assert {t for t, _ in seen} >= {18, 27, 32, 39}
    for t, (_, foreign) in seen:
        assert foreign == (
            100 if t < 18 else 98 if t < 27 else 100 - sum(parts) if t < 39 else 0
        )
    assert _balances(results[1])[0, 1][0] == (98 if cut == 18 else 100)


@pytest.mark.parametrize("parts", [(2,), (1, 1), (-1, 3)])
def test_future_quote_only_changes_the_later_actual_conversion(parts):
    early = []
    for rate in [5, 9]:
        seen, results = _run(*_foreign_tape(charges=parts, last=rate), [42])
        fixings = _check(results[-1], parts, last=rate)
        early.append(
            (
                [r for r in seen if r[0] < 39],
                [
                    (r["fixing_at_ns"], r["quote_revision"], r["reporting_count"])
                    for r in fixings
                    if r["kind"] == "CURRENT_FEE"
                ],
            )
        )
    assert early[0] == early[1]
    assert early[0][1] == [(12, 2, 5)]


@pytest.mark.parametrize("gap", ["invalidated", "stale"])
def test_later_quote_cannot_rescue_rejected_order(gap):
    with pytest.raises(
        ValueError, match="recorded execution refers to a rejected order"
    ):
        _run(*_foreign_tape(gap=gap), [42])


def test_exact_still_refuses_fractional_total():
    with pytest.raises(OutcomeUnavailable, match="off-grid"):
        _run(*_foreign_tape(charges=(1, 2), rounding="exact"), [42])


def test_residual_cash_before_conversion_does_not_complete_either_action():
    seen, results = _run(*_foreign_tape(charges=(-1, -1)), [6, 18, 35])
    assert seen[-1] == (32, (98, 102))
    group = results[-1].closed_outcomes()["closed_action"]
    assert group["status"] == "available"
    assert [r["reporting_net_count"] for r in group["source"]["actions"]] == [
        None,
        None,
    ]


def test_actual_fee_shortfall_is_visible_without_an_implicit_conversion():
    seen, results = _run(*_foreign_tape(charges=(101,)), [6, 18, 32])
    out = results[-1]
    assert seen[-1] == (32, (98, -1))
    assert _balances(out)[0, 1][0] == -1
    rows = out.financial_audit_page("account.discrepancies", 0)["rows"]
    assert any(
        r["kind"] == "CurrencyShortfall" and r["currency"] == 1 and r["account"] == 0
        for r in rows
    )


def test_same_owner_same_rate_keeps_distinct_fills_and_currencies():
    # At t12 and t16 each fill pays one foreign unit at 2.5. Round twice
    # to 2, even though pooling the two roots would yield 5. At t16 the
    # separate reporting-currency fee must survive alongside that debit.
    whole, plan = _foreign_tape(charges=(1,))
    d = whole.financial
    b = d.order_bundle
    reports = tuple(
        replace(
            r, operation=replace(r.operation, fees=(*r.operation.fees, (1, 1, 702)))
        )
        if r.report_id == 103
        else r
        for r in b.recorded_reports
    )
    events = tuple(
        replace(e, economic_at=17, available_at=17) if e.event_id == 603 else e
        for e in d.carry_bundle.events
    )
    ops = tuple(
        replace(o, payload=(0, 1, 0, -98)) if o.operation_id == 51 else o
        for o in d.operations
    )
    request = replace(
        whole,
        financial=replace(
            d,
            order_bundle=replace(b, recorded_reports=reports),
            carry_bundle=replace(d.carry_bundle, events=events),
            operations=ops,
        ),
    )
    _, results = _run(request, plan, [42])
    out = results[-1]
    group = out.closed_outcomes()["closed_action"]
    assert group["status"] == "available"
    fees = [
        f for f in group["source"]["fx_basis"]["fixings"] if f["kind"] == "CURRENT_FEE"
    ]
    assert sorted((f["operation_id"], f["reporting_count"]) for f in fees) == [
        (23, 2),
        (24, 2),
    ]
    assert _balances(out)[0, 0][0] == 588
    assert group["source"]["actions"][0]["native_fee_counts"] == {0: 1, 1: 2}
    assert (
        next(
            m["value"]
            for m in group["metrics"]
            if m["metric_id"].endswith(".allocated_fee")
        )
        == 8
    )
