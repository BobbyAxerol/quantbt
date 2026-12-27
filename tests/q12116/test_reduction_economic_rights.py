"""Only inventory already owned at the fill can fund a delayed reduction."""

from dataclasses import replace

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.orders_q12108.test_public_recorded_reports import endpoint
from tests.q12116.test_amended_reversal_journal import change, make
from tests.q12116.test_modeled_immediate_match_frontier import _command
from tests.q12116.test_oma_risk_recovery import cancel
from tests.q12116.test_retry_recorded_lineage import resume


def sequence(
    size=7, stop=3, side=1, cross=False, mode="incremental", cut=60, pending=False
):
    f = make(side=side, cross=cross, mode=mode, delta=None, cut=60).financial
    b = replace(
        f.order_bundle,
        instruments=(replace(f.order_bundle.instruments[0], maximum_lots=12),),
    )
    tp = 100 + side * 10
    sl = 100 - side * 10
    cmds = [
        _command(10, 1, 0, side, 10, 100),
        _command(20, 11, 0, -side, 10, tp, reduce_only=True),
    ]
    cmds.append(cancel(21, 20, 22 if pending else 17))
    if stop:
        cmds.append(_command(30, 30, 0, -side, stop, sl, reduce_only=True))

    def trade(i, oid, lots, price, t):
        r = b.recorded_reports[i]
        op = replace(
            r.operation,
            correlation_id=oid,
            economic_at=t,
            available_at=t,
            price=str(price),
            payload=(0, 0, side * lots),
            fees=((0, abs(lots), 710 + i),),
        )
        return replace(
            r,
            order_id=oid,
            order_revision_id=1,
            economic_at=t,
            available_at=t,
            received_at=t + 4,
            operation=op,
            quantity_lots=abs(lots),
            price_ticks=price if mode == "incremental" else None,
        )

    a = trade(0, 10, 10, 100, 5)
    rows = [a, trade(1, 20, -4, tp, 15)]
    if size != 10:
        c = change(a, 110, 100, size, 23, 39, lots=size * side)
        rows.extend((c, replace(c, event_id=861, source_id=862)))
    if stop:
        rows.append(trade(2, 30, -stop, sl, 35))

    def prefix(items):
        return tuple(x for x in items if x.available_at <= cut)

    return FinancialExecutionRequestV1(
        financial=replace(
            f,
            as_of=cut,
            order_bundle=replace(
                b,
                scheduled_commands=prefix(cmds),
                recorded_reports=prefix(rows),
                profile=replace(b.profile, cancel_latency_ns=3),
            ),
        )
    )


def alternate(
    size=7,
    remain=3,
    side=1,
    mode="incremental",
    cross=False,
    cut=60,
    pending=True,
    bump=False,
    bust=False,
):
    req = sequence(size, 0, side, cross, mode, pending=pending)
    f = req.financial
    b = f.order_bundle
    a, p, *rest = b.recorded_reports
    commands = list(b.scheduled_commands)
    if bump:
        commands[0] = _command(10, 1, 0, side, 12, 100)
        commands.insert(1, cancel(11, 10, 6))
    if bust:
        rest.insert(0, change(p, 112, 100 + 10 * side, 0, 21, 28, lots=0))
    if remain:
        commands.append(
            _command(30, 30, 0, -side, remain, 100 - 10 * side, reduce_only=True)
        )
        q = sequence(
            10, remain, side, cross, mode
        ).financial.order_bundle.recorded_reports[-1]
        rest.append(q)

    def prefix(items):
        return tuple(x for x in items if x.available_at <= cut)

    return type(req)(
        financial=replace(
            f,
            as_of=cut,
            order_bundle=replace(
                b,
                scheduled_commands=prefix(commands),
                recorded_reports=prefix([a, p] + rest),
            ),
        )
    )


def backfill(
    when=22,
    extra=4,
    side=1,
    mode="incremental",
    cross=False,
    size=3,
    cut=60,
    reverse=False,
):
    req = sequence(size, 0, side, cross, mode)
    f = req.financial
    b = f.order_bundle
    a, p, c, dup = b.recorded_reports
    # TP of 4 occurred at 15, was published at 34. Additional entry filled at 22.
    p = replace(
        p,
        available_at=34,
        received_at=37,
        operation=replace(p.operation, available_at=34),
    )
    x = replace(
        a,
        event_id=700,
        source_id=701,
        report_id=123,
        order_id=40,
        economic_at=when,
        available_at=when,
        received_at=when + 2,
        quantity_lots=extra,
        operation=replace(
            a.operation,
            operation_id=1700,
            source_event_id=1701,
            correlation_id=40,
            payload=(0, 0, side * extra),
            economic_at=when,
            available_at=when,
            fees=((0, extra, 717),),
        ),
    )
    if reverse:
        c = replace(
            c,
            available_at=36,
            operation=replace(
                c.operation,
                available_at=36,
                replacement=replace(c.operation.replacement, available_at=36),
            ),
        )
        dup = replace(c, event_id=861, source_id=862)
    new = _command(40, when - 1, 0, side, extra, 100)

    def prefix(items):
        return tuple(
            sorted(
                (q for q in items if q.available_at <= cut),
                key=lambda q: q.available_at,
            )
        )

    return type(req)(
        financial=replace(
            f,
            as_of=cut,
            order_bundle=replace(
                b,
                scheduled_commands=prefix((*b.scheduled_commands, new)),
                recorded_reports=prefix((a, p, c, dup, x)),
            ),
        )
    )


def position(out):
    return out.financial_audit_page("account.terminal_positions", 0)["rows"][0]["lots"]


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("pending", [False, True])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize(
    "size,remain,bump,bust",
    [
        (7, 3, False, False),
        (4, 0, False, False),
        (12, 8, True, False),
        (7, 7, False, True),
        (0, 0, False, True),
    ],
)
def test_replacement_exit_after_tp_cancel(
    side, pending, mode, size, remain, bump, bust
):
    full = alternate(size, remain, side, mode, pending=pending, bump=bump, bust=bust)
    out = endpoint().simulate(financial_request=full)
    tp = 0 if bust else 4
    fees = size + tp + remain
    assert out.nav == 20000 + 10 * (tp - remain) - fees
    assert balances(out)[0, 0][:2] == (out.nav - 10000, 0)
    assert position(out) == 0
    assert out.native.order_execution.correction_count == 1 + int(bust)
    assert sum(out.native.order_execution.report_fee_counts.tolist()) == fees


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("cut", [15, 22, 23, 25, 35, 39])
def test_correction_in_cancel_window_survives_reconnect(side, cross, cut):
    def req(at=60):
        return alternate(side=side, cross=cross, cut=at)

    out = resume(req(cut), req())
    assert reports(out) == reports(endpoint().simulate(financial_request=req()))
    assert position(out) == 0
    assert balances(out)[0, 0][:2] == (9996, 0)
    assert out.nav == 19996


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize(
    "size,stop,match",
    [
        (0, 0, "invalidate an owned"),
        (3, 0, "invalidate an owned"),
        (7, 4, "exceeds the current owned position"),
    ],
)
def test_over_exit_is_atomic(side, cross, size, stop, match):
    with pytest.raises(ValueError, match=match) as exc:
        endpoint().simulate(financial_request=sequence(size, stop, side, cross))
    failed = exc.value.quantbt_financial_partial
    assert failed.order_execution.correction_count == int(size == 7)
    assert sum(failed.order_execution.report_fee_counts.tolist()) == (
        11 if size == 7 else 14
    )
    assert failed.financial_audit_page_v1("account.terminal_positions", 0, 16, 4096)[
        "rows"
    ][0]["lots"] == side * (3 if size == 7 else 6)


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("when", [14, 16, 22, 25])
def test_later_entry_cannot_authorize_earlier_take_profit(side, mode, reverse, when):
    params = dict(when=when, side=side, mode=mode, reverse=reverse)
    req = backfill(**params)
    if when < 15:
        out = endpoint().simulate(financial_request=req)
        assert position(out) == side * 3
        assert out.nav == 20029
        return
    before = endpoint().simulate(
        financial_request=backfill(**params, cut=35 if reverse else 33)
    )
    with pytest.raises(ValueError, match="economic inventory") as exc:
        endpoint().simulate(financial_request=req)
    partial = exc.value.quantbt_financial_partial
    assert partial.order_execution.correction_count == int(not reverse)
    assert partial.balance_counts.tolist() == before.native.balance_counts.tolist()
    for table in (
        "account.terminal_positions",
        "account.cash_postings",
        "account.operations",
    ):
        assert (
            partial.financial_audit_page_v1(table, 0, 32, 4096)["rows"]
            == before.financial_audit_page(table, 0)["rows"]
        )


@pytest.mark.parametrize("cut", [19, 23, 33, 34, 36])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("when", [14, 16])
def test_backfill_reconnect_uses_economic_inventory(cut, reverse, when):
    def req(at=60):
        return backfill(when, reverse=reverse, cut=at, cross=True)

    if when == 16:
        with pytest.raises(ValueError, match="economic inventory"):
            resume(req(cut), req())
    else:
        out = resume(req(cut), req())
        assert position(out) == 3 and out.nav == 20029
