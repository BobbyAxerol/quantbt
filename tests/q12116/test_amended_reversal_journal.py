"""Use native orders and an independently funded replay of the same executed legs."""

from dataclasses import replace
from fractions import Fraction

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_outcome_source import build_financial_outcome_source
from quantbt.core.financial_outcomes import produce_financial_outcomes
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionCommand
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.orders_q12108.test_public_recorded_reports import endpoint, report
from tests.q12116.test_modeled_immediate_match_frontier import _command
from tests.q12116.test_oma_risk_recovery import cancel
from tests.q12116.test_physical_action_receipts import _inputs
from tests.q12116.test_retry_recorded_lineage import resume


def change(r, identity, price, fee, at, receipt, revision=1, prior=None, lots=None):
    op = r.operation
    new = replace(
        op,
        price=str(price),
        available_at=at,
        fees=((0, fee, 700 + identity),),
        revision=revision,
        payload=(*op.payload[:2], lots) if lots is not None else op.payload,
    )
    corr = FinancialOperation(
        1000 + identity,
        op.source_event_id,
        "correction",
        (op.operation_id,),
        op.economic_at,
        at,
        correlation_id=r.order_id,
        definition_revision=1,
        revision=revision,
        replacement=new,
    )
    return replace(
        r,
        report_id=identity,
        report_revision=revision,
        previous_report_id=prior or r.report_id,
        event_id=identity + 300,
        source_id=identity + 400,
        available_at=at,
        received_at=receipt,
        operation=corr,
        price_ticks=price if r.mode == "incremental" else None,
        quantity_lots=abs(lots) if lots is not None else r.quantity_lots,
    )


def make(
    cut=60,
    side=1,
    cross=False,
    mode="incremental",
    target=0,
    again=False,
    close=True,
    when=30,
    receipt=36,
    delta=-3,
    revised_size=None,
):
    f = _inputs(cut, cross=cross)[0].financial
    b = f.order_bundle

    def p(n):
        return 100 + side * n

    cmd = OrderExecutionCommand(
        command_id=11,
        action="amend",
        order_id=10,
        revision_id=2,
        demand_unit="lots",
        demand_count=5,
        price_ticks=p(6),
    )
    scheduled = (
        _command(10, 1, 0, side, 6, 100),
        replace(cancel(11, 10, 7), command=cmd),
        cancel(12, 10, 13),
        _command(20, 16, 0, -side, 5, p(12)),
        _command(30, 24, 0, side, 2, p(8)),
    )

    def trade(i, t, oid, lots, price, revision=1):
        op = FinancialOperation(
            1000 + i,
            1000 + i,
            "position_fill",
            (0, 0, lots * side),
            t,
            t,
            correlation_id=oid,
            price=str(price),
            definition_revision=1,
            fees=((0, abs(lots), 700 + i),),
        )
        r = report(
            i,
            t,
            abs(lots) + int(i == 101 and mode == "cumulative") * 2,
            mode=mode,
            operation=op,
            received=t + 4,
        )
        return replace(
            r,
            order_id=oid,
            order_revision_id=revision,
            price_ticks=price if mode == "incremental" else None,
        )

    rows = [
        trade(100, 5, 10, 2, 100),
        trade(101, 10, 10, 1, p(6), 2),
        trade(102, 19, 20, -5, p(12)),
        trade(103, 27, 30, 2, p(8)),
    ]
    orig = rows[target]
    if not close:
        rows.pop()
        scheduled = scheduled[:-1]
    if delta is not None:
        px = int(orig.operation.price) + side * delta * (-1 if target == 2 else 1)
        corr = change(orig, 110, px, -1, when, receipt, lots=revised_size)
        rows.extend((corr, replace(corr, event_id=1001, source_id=1002)))
        if again:
            rows.append(
                change(
                    orig,
                    111,
                    int(orig.operation.price),
                    abs(orig.operation.payload[2]),
                    39,
                    41,
                    2,
                    110,
                )
            )

    def prefix(values):
        return tuple(r for r in values if r.available_at <= cut)

    b = replace(
        b,
        scheduled_commands=prefix(scheduled),
        profile=replace(
            b.profile,
            report_mode=mode,
            maximum_reports_per_order=32,
            feedback_latency_ns=2,
        ),
        recorded_reports=prefix(rows),
    )
    return FinancialExecutionRequestV1(
        financial=replace(
            f,
            operations=(),
            opening_balances=tuple((i, 0, (10000, 0, 0, 0, 0, 0, 0)) for i in (0, 1)),
            order_bundle=b,
        )
    )


def run(**kw):
    return endpoint().simulate(financial_request=make(**kw))


def static(**kw):
    f = make(**kw).financial
    ops = tuple(
        replace(r.operation, correlation_id=0)
        for r in f.order_bundle.recorded_reports
        if r.event_id != 1001
    )
    f = replace(
        f,
        accounts=(0,),
        opening_balances=f.opening_balances[:1],
        operations=tuple(sorted(ops, key=lambda o: o.available_at)),
        order_bundle=None,
        carry_bundle=None,
    )
    return QuantBTEndpoint.fill_replay(
        accounting_backend="native_currency_v1", report_level="audit"
    ).simulate(financial_request=f)


def expected(target, side, again, close=True, delta=-3):
    prices = [100, 100 + side * 6, 100 + side * 12, 100 + side * 8]
    fees = [2, 1, 5, 2]
    if not again and delta is not None:
        prices[target] += side * delta * (-1 if target == 2 else 1)
        fees[target] = -1
    one, two, flip, cover = prices
    # Signed cashflows for three units closed, then the two opened
    # through zero. The crossing fee follows the exact lot split.
    first = side * (3 * flip - 2 * one - two)
    second = side * 2 * (flip - cover)
    fee1 = fees[0] + fees[1] + Fraction(3 * fees[2], 5)
    fee2 = fees[3] + Fraction(2 * fees[2], 5)
    gross = first + (second if close else 0)
    paid = sum(fees[: 4 if close else 3])
    unrealized = 0 if close else side * 2 * (flip - 100)
    return (first, second), (fee1, fee2), gross, paid, unrealized, flip


def check(out, target, side, again, close=True, delta=-3):
    _, _, gross, fee, upl, basis = expected(target, side, again, close, delta)
    assert balances(out)[0, 0][:2] == (10000 + gross - fee, 0)
    assert balances(out)[1, 0][:2] == (10000, 0)
    assert out.nav == 20000 + gross - fee + upl
    (row,) = out.financial_audit_page("account.terminal_positions", 0)["rows"]
    assert (row["lots"], row["average_entry"], row["realized_native_count"]) == (
        0 if close else -side * 2,
        0 if close else basis,
        gross,
    )
    orders = out.native.order_execution
    assert orders.original_fill_count == 3 + int(close)
    assert orders.correction_count == int(delta is not None) + int(again)
    assert sum(orders.report_fee_counts.tolist()) == fee
    cash = 10000
    for post in out.financial_audit_page("account.cash_postings", 0)["rows"]:
        assert post["account"] == 0
        if post["bucket"] == "Available":
            assert post["before_count"] == cash
            cash = post["after_count"]
    assert cash == 10000 + gross - fee


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("target", [0, 1, 2, 3])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("again,delta", [(False, -3), (False, 0), (True, -3)])
def test_episode_fees_follow_actual_lots_across_zero(side, target, mode, again, delta):
    params = dict(target=target, side=side, mode=mode, again=again, delta=delta)
    out = run(**params)
    check(out, target, side, again, delta=delta)
    other = static(**params)
    assert other.nav == out.nav - 10000
    gross, fees, *_ = expected(target, side, again, delta=delta)
    source = build_financial_outcome_source(other)
    ledger = produce_financial_outcomes(other, source).ledger
    assert len(ledger.records) == 2
    for trade, g, cost in zip(ledger.records, gross, fees, strict=True):
        assert trade.gross_pnl == g
        assert trade.allocated_fee == pytest.approx(float(cost))
        assert trade.net_pnl == pytest.approx(float(g - cost))
    metrics = other.closed_outcomes()
    assert metrics["status"] == "available"
    values = {r["metric_id"].split(".")[-1]: r["value"] for r in metrics["metrics"]}
    assert values["closed_count"] == 2 and values["net_pnl"] == pytest.approx(
        other.nav - 10000
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("target", [0, 1, 2])
@pytest.mark.parametrize("cross", [True, False])
@pytest.mark.parametrize("cut", [5, 7, 10, 13, 19, 22, 30, 39, 42, 48])
def test_late_refund_then_chargeback_never_reopens_a_canceled_entry(
    side, target, cross, cut
):
    def tape(at=60):
        return make(
            at,
            side=side,
            cross=cross,
            mode="cumulative",
            target=target,
            again=True,
            receipt=48,
        )

    restored = resume(tape(cut), tape())
    whole = endpoint().simulate(financial_request=tape())
    check(restored, target, side, True)
    assert reports(restored) == reports(whole)
    first, second = reports(restored)[-2:]
    for row in (first, second):
        assert (row["command_id"], row["revision_id"]) == [(10, 1), (11, 2), (20, 1)][
            target
        ]
        assert row["working_count"] == row["fill_delta_lots"] == 0
    assert (first["received_at"], second["received_at"]) == (48, 41)


@pytest.mark.parametrize("target", [0, 1, 2])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("when", [20, 26, 30])
def test_open_opposite_inventory_retains_revised_basis(side, target, mode, when):
    out = run(target=target, side=side, mode=mode, close=False, when=when)
    check(out, target, side, False, close=False)


@pytest.mark.parametrize("target", [0, 1, 2, 3])
@pytest.mark.parametrize("side", [-1, 1])
def test_correction_against_the_wrong_limit_leaves_prior_cash_and_pnl_untouched(
    target, side
):
    prior = run(target=target, side=side, delta=None)
    with pytest.raises(ValueError, match="price violates accepted order limit") as err:
        run(target=target, side=side, delta=1)
    partial = err.value.quantbt_financial_partial
    assert partial.balance_counts.tolist() == prior.native.balance_counts.tolist()
    assert partial.order_execution.correction_count == 0
    assert partial.order_execution.report_fee_counts.tolist() == [2, 1, 5, 2]


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("target", [0, 1, 2, 3])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("received", [36, 48])
def test_known_cash_and_detail_gaps_on_out_of_order_correction_receipts(
    side, target, mode, received
):
    req = make(side=side, mode=mode, target=target, again=True, receipt=received)
    f = req.financial
    b = replace(f.order_bundle, decision_times=(14, 21, 32, 37, 44, 49, 58))
    seen = {}

    class Observer:
        def on_order_event(self, ctx):
            at = ctx.received_at
            if at not in b.decision_times:
                return
            view = ctx.observations
            ids = view.received_report_ids.reshape(-1, 6)[:, 0].tolist()
            mask = view.received_report_quantities_valid.reshape(-1, 5)
            seen[at] = (
                ctx.known_balance_count(0, 0, 0),
                ctx.known_position_count(0, 0),
            )
            if at >= 32:
                assert (10 in ids) == (at >= received)
                assert (11 in ids) == (at >= 41)
                if 11 in ids:
                    assert mask[ids.index(11)].tolist() == [at >= received] * 5

    out = endpoint(mode="strategy").simulate(
        financial_request=replace(req, financial=replace(f, order_bundle=b)),
        strategy=Observer(),
    )
    assert seen[14] == seen[21] == (9997, 3 * side)
    for at in (32, 37, 44, 49, 58):
        gain = (9, 5, 21, 9)[target]
        # Received money is a sum of deltas. A later report never
        # unlocks an unseen detail or discloses the full account.
        assert seen[at] == (10028 + gain * (int(at >= received) - int(at >= 41)), 0)
    assert out.nav == 20028


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize(
    "quantity,gross,basis,closed",
    [
        (0, 0, 104.4, 0),
        (1, 13, 105, 0),
        (2, 26, 106, 0),
        (3, 39, 108, 1),
        (4, 46, 108, 2),
        (5, 53, 0, 2),
    ],
)
def test_historical_size_change_can_remove_the_reversal_and_reassign_episodes(
    side, quantity, gross, basis, closed
):
    # Entry 2@100 + 1@106, sell n@115 on correction, buy 2@108.
    # A busted sale keeps its explicitly reported one-unit rebate.
    params = dict(side=side, target=2, revised_size=-side * quantity)
    out = run(**params)
    replay = static(**params)
    remaining = 5 - quantity
    price = 100 + side * (basis - 100) if remaining else 0
    oracle_cash = 10000 + gross - 4
    assert balances(out)[0, 0][:2] == (oracle_cash, 0)
    (row,) = out.financial_audit_page("account.terminal_positions", 0)["rows"]
    assert row["realized_native_count"] == gross
    assert row["lots"] == side * remaining
    assert row["average_entry"] == pytest.approx(price)
    assert out.nav == pytest.approx(
        10000 + oracle_cash + side * remaining * (100 - price)
    )
    assert replay.nav == pytest.approx(out.nav - 10000)
    metrics = replay.closed_outcomes()
    assert metrics["status"] == "available"
    values = {r["metric_id"].split(".")[-1]: r["value"] for r in metrics["metrics"]}
    assert values["closed_count"] == closed
