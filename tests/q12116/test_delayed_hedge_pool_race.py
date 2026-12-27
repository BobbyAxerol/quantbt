"""A shared gross deficit authorizes one delayed hedge reduction at a time."""

from dataclasses import replace
from decimal import Decimal as D

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_hedge import hedge_order_sides, maintenance_by_side
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_maintenance import maintenance_check
from tests.algorithms_q12110.test_q12110_public import fills, reports

from .test_hedge_cross_pool import _pool
from .test_hedge_order_lifecycle import run_hedge
from .test_hedge_pool_roster import cash, positions, root
from .test_modeled_immediate_match_frontier import _event, _quote
from .test_oma_joint_funding_risk import _rows
from .test_order_funding_collisions import restart

CAP = "financial_cross_pool_hedge_maintenance_latency_v1"
COMMITTED = "financial_stream_committed_risk_report_v1"


def race(
    *,
    first=0,
    side="long",
    depth=1,
    improvement=0,
    reverse=False,
    dual=False,
    fx=2,
    funding=False,
    retry_quote=True,
    tie=(1, 2),
    horizon=40,
):
    second = 7 - first
    base = root(two_settlements=dual, funding=funding).financial
    book = base.order_bundle
    # Shift the second trader's submissions so the opening trades still
    # execute on the original quotes at 13 and 17 despite submit latency 2.
    commands = tuple(
        replace(
            c,
            economic_at=c.economic_at - 1,
            available_at=c.available_at - 1,
            received_at=c.received_at - 1,
        )
        if c.command.account == 7
        else c
        for c in book.scheduled_commands
    )
    symbols = {0: 0, 7: int(dual)}
    marks = (60, 20) if dual else (60,)
    side_sign = -1 if side == "long" else 1

    def price(a):
        return marks[symbols[a]] - side_sign * improvement

    mandates = [
        (301, 0, 22, tie[0] if first == 0 else tie[1]),
        (302, 7, 22, tie[0] if first == 7 else tie[1]),
        (303, second, 23, 0),
        (304, second, 25, 0),
    ]
    setup = []
    for index, account in enumerate((0, 7)):
        entry = 101 if account == 0 else 201
        bindings = (
            (entry, "long"),
            (entry + 1, "short"),
            *((oid, side) for oid, a, _, _ in mandates if a == account),
        )
        setup.append(
            hedge_order_sides(
                account=account,
                symbol=symbols[account],
                started_at=0,
                binding_index=index,
                sides=bindings,
            )
        )
    events = list(base.carry_bundle.events[2:])
    events += [
        _event(551 + i, 21, "mark", (i, 100), reference=str(mark))
        for i, mark in enumerate(marks)
    ]
    if dual and fx != 2:
        events.append(_event(557, 23, "fx", (1, 100), reference=str(fx), received=29))
    checks = []
    for order, owner, at, step in mandates:
        check = maintenance_check(
            event_id=1000 + order,
            source_id=2000 + order,
            source_sequence=0,
            at=at,
            account=owner,
            symbol=symbols[owner],
            order_id=order,
            task_id=order,
            command_id=order,
            maximum_lots=2,
            limit_ticks=price(owner),
            causes=(551 + symbols[owner],),
        )
        checks.append(replace(maintenance_by_side(check, side), microstep=step))
    events.extend(reversed(checks) if reverse else checks)
    quotes = list(book.opportunities)
    if depth:
        quotes.append(
            replace(
                _quote(31, 24, side_sign, depth, price(first)),
                symbol=symbols[first],
                maximum_age_ns=4,
            )
        )
    if retry_quote:
        quotes.append(
            replace(_quote(32, 27, side_sign, 1, price(second)), symbol=symbols[second])
        )
    orders = replace(
        book,
        profile=replace(book.profile, submit_latency_ns=2, feedback_latency_ns=4),
        scheduled_commands=commands,
        opportunities=tuple(q for q in quotes if q.available_at <= horizon),
    )
    balances = (
        (0, 0, (9000, 0, 0, 0, 0, 0, 0)),
        (7, int(dual), (4900 if dual else 8400, 0, 0, 0, 0, 0, 0)),
    )
    risk = replace(
        base.risk_request, frame=replace(base.risk_request.frame, as_of=horizon)
    )
    body = replace(
        base,
        as_of=horizon,
        opening_balances=balances,
        risk_request=risk,
        order_bundle=orders,
        carry_bundle=CarryBundle(
            tuple(setup) + tuple(e for e in events if e.available_at <= horizon)
        ),
    )
    req = FinancialExecutionRequestV1(financial=body)
    return replace(
        req,
        handshake=replace(
            req.handshake,
            required_capabilities=(*req.handshake.required_capabilities, COMMITTED),
        ),
    )


def check_restore(out, full, prefix):
    cold = restart(prefix, full)
    assert reports(cold) == reports(out)
    assert _pool(cold) == _pool(out)
    for page in (
        "cash_postings",
        "position_postings",
        "terminal_balances",
        "terminal_positions",
        "fees",
    ):
        assert _rows(cold, "account." + page) == _rows(out, "account." + page)


def assert_book(out, executed, *, dual=False, funding=False, fx=2):
    # Native cents, independent of engine reports. Reconstruct both legs
    # and mark each wallet in the reporting currency after settlement.
    funds = {0: 8800 - 1000 * funding, 7: (4700 if dual else 8200) + 100 * funding}
    lots = {0: [10, -6], 7: [4, -2]}
    realized = {0: [0, 0], 7: [0, 0]}
    actual = [
        (
            r["order_id"],
            r["economic_at"],
            r["received_at"],
            r["side"],
            r["fill_delta_lots"],
            r["fill_price_ticks"],
        )
        for r in fills(out)
        if r["order_id"] >= 301
    ]
    assert actual == [
        (oid, t, t + 4, sign, n, px) for oid, t, a, sign, n, px in executed
    ]
    for _, _, a, sign, n, px in executed:
        leg = int(sign == 1)
        entry = (50 if dual and a == 7 else 100) + 10 * leg
        change = (entry - px) * sign * n * 100
        realized[a][leg] += change
        funds[a] += change - 100
        lots[a][leg] += sign * n
    assert cash(out) == {(0, 0): funds[0], (7, int(dual)): funds[7]}
    assert all(r["reserved"] == 0 for r in _rows(out, "account.terminal_balances"))
    assert positions(out) == [
        (a, int(dual and a == 7), side, lots[a][leg])
        for a in (0, 7)
        for leg, side in enumerate(("long", "short"))
    ]
    assert [
        r["realized_native_count"] for r in _rows(out, "account.terminal_positions")
    ] == realized[0] + realized[7]
    assert [r["count"] for r in _rows(out, "account.fees")] == [100] * (
        4 + len(executed)
    )
    nav = gross = D(0)
    for a, (long, short) in lots.items():
        mark, entry, rate = (20, 50, D(str(fx))) if a == 7 and dual else (60, 100, D(1))
        nav += (
            D(funds[a]) / 100 + long * (mark - entry) + short * (mark - entry - 10)
        ) * rate
        gross += (long - short) * mark * rate
    view = _pool(out)
    mm = gross / 100
    assert [
        view[k]
        for k in (
            "nav",
            "gross_exposure",
            "initial_margin",
            "maintenance_margin",
            "maintenance_shortfall",
        )
    ] == pytest.approx(list(map(float, (nav, gross, 5 * mm, mm, max(D(0), mm - nav)))))


@pytest.mark.parametrize("first", [0, 7])
@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "depth,improvement,refresh",
    [
        (0, 1, True),
        (1, 0, True),
        (1, 1, True),
        (1, 5, True),
        (2, 0, False),
        (3, 1, False),
    ],
)
@pytest.mark.parametrize("cut", [21, 22, 23, 24, 25, 27, 28])
def test_pool_lock_releases_on_terminal_and_rechecks_before_retry(
    first, side, reverse, depth, improvement, refresh, cut
):
    args = dict(
        first=first,
        side=side,
        reverse=reverse,
        depth=depth,
        improvement=improvement,
        retry_quote=refresh,
    )
    full = race(**args)
    out = run_hedge(full)
    assert CAP in full.handshake.required_capabilities
    winner = 301 if first == 0 else 302
    sign = -1 if side == "long" else 1
    count = min(depth, 2)
    # At mark one lot releases only 0.60 of MM, less than the fee.
    if count == 1 and not improvement:
        count = 0
        assert (
            out.native.order_execution.report_reasons.count(
                "order risk worsens pooled maintenance deficit"
            )
            == 2
        )
    expected = (
        [(winner, 24, first, sign, count, 60 - sign * improvement)] if count else []
    )
    # Pool starts at NAV 10 vs MM 13.2. A one-lot improvement of 5
    # credits 4 net of fees. A retry can spend only residual or fresh depth.
    recovered = 10 + count * improvement - int(count > 0) >= D("0.60") * (22 - count)
    if not recovered and improvement and (refresh or depth > count):
        expected.append((304, 27, 7 - first, sign, 1, 60 - sign * improvement))
    assert_book(out, expected)
    issued = {r["order_id"] for r in reports(out) if r["order_id"] >= 301}
    assert issued == ({winner} if recovered else {winner, 304})
    check_restore(out, full, race(**args, horizon=cut))


@pytest.mark.parametrize("funding", [False, True])
@pytest.mark.parametrize("fx", [1, 2, 3, 6])
@pytest.mark.parametrize("first", [0, 7])
@pytest.mark.parametrize("cut", [22, 23, 24, 26, 28])
def test_pool_revalues_wallets_before_arrival_and_retains_actual_funding(
    first, fx, funding, cut
):
    args = dict(first=first, fx=fx, dual=True, funding=funding, improvement=1)
    full = race(**args)
    out = run_hedge(full)
    # t22 NAV 2 without funding, -6 with funding. Revalue FX at t23.
    nav = -12 - 10 * funding + (7 + funding) * fx
    mm = D("9.6") + D("1.2") * fx
    denied = nav >= mm
    expected = (
        []
        if denied
        else [
            (301 if first == 0 else 302, 24, first, -1, 1, 61 if first == 0 else 21),
            (304, 27, 7 - first, -1, 1, 21 if first == 0 else 61),
        ]
    )
    assert_book(out, expected, dual=True, funding=funding, fx=fx)
    assert (
        "MAINTENANCE_MANDATE_CHANGED" in out.native.order_execution.report_reasons
    ) == denied
    if funding:
        assert sorted(r["amount"] for r in _rows(out, "carry.funding_payments")) == [
            -1000,
            100,
        ]
    check_restore(out, full, race(**args, horizon=cut))


@pytest.mark.parametrize("tie", [(0, 0), (1, 1), (0, 2)])
def test_pool_refuses_ambiguous_priority(tie):
    with pytest.raises((ValueError, ContractError), match="frontier|priority"):
        run_hedge(race(tie=tie))


def test_pool_latency_requires_compatible_reader():
    from _quantbt_native import _quantbt_native as native

    req = race()
    stripped = replace(
        req.handshake,
        required_capabilities=tuple(
            c for c in req.handshake.required_capabilities if c != CAP
        ),
    )
    with pytest.raises(ContractError, match=f"MISSING_REQUIRED_CAPABILITY.*{CAP}"):
        replace(req, handshake=stripped)
    object.__setattr__(req, "handshake", stripped)
    with pytest.raises(ValueError, match=f"MISSING_REQUIRED_CAPABILITY.*{CAP}"):
        native.NativeFeedbackSessionCore.from_financial_request(req)


@pytest.mark.parametrize("cut", [22, 24, 25, 27, 28])
def test_rival_cannot_lend_wallet_or_lose_depth_on_owner_rejection(cut):
    def request(at):
        req = race(improvement=1, retry_quote=False, horizon=at)
        balances = ((0, 0, (3200, 0, 0, 0, 0, 0, 0)), (7, 0, (14200, 0, 0, 0, 0, 0, 0)))
        return replace(req, financial=replace(req.financial, opening_balances=balances))

    full = request(40)
    out = run_hedge(full)
    assert "INSUFFICIENT_NATIVE_CURRENCY" in out.native.order_execution.report_reasons
    assert [
        (r["order_id"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in fills(out)
        if r["order_id"] >= 301
    ] == [(304, 1, 61)]
    assert cash(out) == {(0, 0): 3000, (7, 0): 10000}
    assert _pool(out)["nav"] == pytest.approx(10)
    check_restore(out, full, request(cut))


@pytest.mark.parametrize("reader", ["core", "native"])
def test_empty_hedge_registration_does_not_turn_collateral_into_a_trader(
    reader, monkeypatch
):
    from _quantbt_native import _quantbt_native as native
    from .test_delayed_physical_maintenance import delayed
    from .test_hedge_cross_pool import pooled

    req = delayed("short")
    base = pooled(req.financial, donor=100)
    empty = hedge_order_sides(account=7, symbol=0, started_at=0, binding_index=1)
    events = base.carry_bundle.events
    body = replace(base, carry_bundle=CarryBundle((events[0], empty, *events[1:])))
    if reader == "core":
        with pytest.raises(ContractError, match="delayed hedge IOC"):
            replace(req, financial=body, handshake=None)
    else:
        # Simulate a client bypassing envelope construction.
        from quantbt.core import financial_hedge

        valid = race()
        capabilities = financial_hedge.required_capabilities(valid.financial)
        monkeypatch.setattr(
            financial_hedge, "required_capabilities", lambda _: capabilities
        )
        object.__setattr__(req, "financial", body)
        peer = valid.handshake
        object.__setattr__(
            req,
            "handshake",
            replace(
                peer,
                required_capabilities=tuple(
                    c for c in peer.required_capabilities if c != COMMITTED
                ),
            ),
        )
        with pytest.raises(ValueError, match="permitted latency"):
            native.NativeFeedbackSessionCore.from_financial_request(req)
