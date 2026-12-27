"""A partially executed GTC must pay for each fill and retain only its own lots."""

from dataclasses import replace

import pytest
from tests.algorithms_q12110.test_q12110_public import reports
from tests.liquidity_q12109.test_public_depth import book_event

from .test_delayed_hedge_pool_race import check_restore
from .test_hedge_pool_close_rights import pair, run_hedge
from .test_hedge_pool_gtc_ladder import edit_order
from .test_hedge_pool_manual_frontier import with_committed_marks
from .test_oma_joint_funding_risk import _rows
from .test_hedge_cross_pool import _pool


def transition(
    *,
    maker=25,
    wallet=17000,
    horizon=40,
    held=2,
    edit=None,
    effect=24,
    at=24,
    printed=2,
    depth=2,
):
    req = pair(levels=((1, 1),), held=held, transfer=82, bill=-4, horizon=horizon)
    book = req.financial.order_bundle
    cmds = [
        c
        for c in book.scheduled_commands
        if c.command.command_id not in (481, 401, 602)
    ]
    if horizon >= 20:
        src = pair(levels=((1, 1),), held=held, horizon=40)
        order = next(
            c
            for c in src.financial.order_bundle.scheduled_commands
            if c.command.command_id == 481
        )
        cmds.append(replace(order, economic_at=20, available_at=20, received_at=20))
    if edit and effect - 2 <= horizon:
        total = {
            "cancel": None,
            "shrink": held - 1,
            "increase": held + 1,
            "reprice": held,
        }[edit]
        cmds.append(
            edit_order(551, effect - 2, 481, total, 62 if edit == "reprice" else None)
        )
    (inst,) = book.instruments
    inst = replace(inst, maker_fees=(replace(inst.maker_fees[0], minimum_count=maker),))
    events = list(book.liquidity_bundle.events[:4])
    events.extend(
        [
            book_event(5, 22, levels=((1, 61, 1),)),
            book_event(6, 23, levels=((-1, 61, 1), (1, 60, 1)), previous=5),
        ]
    )

    def trade(i):
        return book_event(
            i,
            at,
            kind="trade",
            trade_id=991,
            aggressor_side=1,
            price_ticks=61,
            lots=printed,
            previous=i - 1,
        )

    def snap(i):
        return book_event(i, 24, levels=((1, 62, depth),), previous=i - 1)

    events.extend([trade(7), snap(8)] if at <= 24 else [snap(7), trade(8)])
    # Exact cents after four opening fees and the debit at 23. Pool cash stays 246.
    balances = tuple(
        (owner, 0, (amount, 0, 0, 0, 0, 0, 0))
        for owner, amount in ((0, 24800 - wallet), (7, wallet + 600))
    )
    return with_committed_marks(
        req,
        opening_balances=balances,
        order_bundle=replace(
            book,
            instruments=(inst,),
            scheduled_commands=tuple(cmds),
            liquidity_bundle=replace(
                book.liquidity_bundle,
                events=tuple(e for e in events if e.available_at <= horizon),
            ),
        ),
    )


def balances(out):
    return {
        r["account"]: (r["available"], r["reserved"])
        for r in _rows(out, "account.terminal_balances")
    }


def reconcile(cut, expected, *, maker=25, wallet=17000, **kwargs):
    def build(at):
        return transition(horizon=at, maker=maker, wallet=wallet, **kwargs)

    # Each tuple specifies the execution, never the value read back from the ledger.
    fills = [(481, 22, 1, 61, 1), *expected]
    full = build(40)
    out = run_hedge(full)
    rows = reports(out)
    assert [
        (
            r["order_id"],
            r["economic_at"],
            r["fill_delta_lots"],
            r["fill_price_ticks"],
            r["liquidity_role"],
            r["received_at"],
        )
        for r in rows
        if r["order_id"] >= 300 and r["fill_delta_lots"]
    ] == [(*fill, fill[1] + 4) for fill in fills]
    fees = [100 if role else maker for _, _, _, _, role in fills]
    assert [r["count"] for r in _rows(out, "account.fees")] == [100] * 4 + fees
    assert list(out.native.order_execution.report_fee_counts) == [100] * 4 + fees
    lots = sum(n for _, _, n, _, _ in fills)
    realized = sum(n * (price - 100) * 100 for _, _, n, price, _ in fills)
    assert balances(out) == {
        0: (24600 - wallet, 0),
        7: (wallet + realized - sum(fees), 0),
    }
    assert [
        (r["lots"], r["realized_native_count"])
        for r in _rows(out, "account.terminal_positions")
        if r["account"] == 7
    ] == [(4 - lots, realized), (-2, 0)]
    nav = (600 + realized + 4000 * lots - sum(fees)) / 100
    gross = 60 * (22 - lots)
    assert [
        _pool(out)[k]
        for k in (
            "nav",
            "gross_exposure",
            "initial_margin",
            "maintenance_margin",
            "maintenance_shortfall",
        )
    ] == pytest.approx([nav, gross, gross / 20, gross / 100, max(0, gross / 100 - nav)])
    book = out.native.order_execution.liquidity
    assert book.queue_counters[2] == sum(n for _, _, n, _, role in fills if not role)
    assert dict(zip(book.counter_names, book.counters, strict=True))[
        "lots_consumed"
    ] == 22 + sum(n for _, _, n, _, role in fills if role)
    check_restore(out, full, build(cut))
    return rows


@pytest.mark.parametrize("cut", [21, 22, 23, 24, 25, 26, 28, 29])
@pytest.mark.parametrize("maker", [25, 75, 100])
@pytest.mark.parametrize(
    "held,at,printed,depth",
    [
        (2, 24, 1, 2),
        (2, 24, 2, 2),
        (2, 25, 3, 2),
        (2, 24, 2, 1),
        (3, 24, 2, 2),
        (3, 24, 3, 2),
        (3, 25, 5, 2),
    ],
)
def test_one_print_budget_after_external_ahead(cut, maker, held, at, printed, depth):
    # The external ask at 61 ranks before the residual 481. The 62 bid is
    # separate taker depth. The mandate can never consume lots held by 481.
    passive = min(held - 1, printed - 1)
    expected = [(302, 24, min(depth, 4 - held), 62, 1)]
    if passive:
        expected.insert(int(at > 24), (481, at, passive, 61, 0))
    reconcile(
        cut, expected, maker=maker, held=held, at=at, printed=printed, depth=depth
    )


@pytest.mark.parametrize("cut", [22, 23, 24, 26, 28, 29])
@pytest.mark.parametrize("edit", ["cancel", "shrink", "increase", "reprice"])
@pytest.mark.parametrize("effect", [23, 24, 25])
def test_print_at_revision_boundary(cut, edit, effect):
    held = 3 if edit == "shrink" else 2
    # The command for effect 23 was sent at 21 while place was pending.
    # A revision effective at 25 cannot change the print at 24.
    if effect == 24 and edit == "increase":
        expected = [(481, 24, 2, 62, 1)]
    elif effect == 24 and edit == "reprice":
        expected = [(481, 24, 1, 62, 1), (302, 24, 1, 62, 1)]
    else:
        expected = [(302, 24, 4 - held, 62, 1)]
        if edit != "cancel" or effect != 24:
            expected.insert(0, (481, 24, 1, 61, 0))
    rows = reconcile(cut, expected, edit=edit, effect=effect, held=held)
    if effect == 23:
        assert any(r["reason"] == "ORDER_ACTION_ALREADY_PENDING" for r in rows)
    if effect == 24 and edit == "increase":
        assert any(
            r["order_id"] == 302 and r["reason"] == "MAINTENANCE_MANDATE_CHANGED"
            for r in rows
        )


@pytest.mark.parametrize("cut", [22, 23, 24, 25, 28, 29])
@pytest.mark.parametrize("maker", [25, 75, 100])
@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_last_cent_while_maker_waits(cut, maker, delta):
    # The partial costs 40. The resting lot needs 39 plus a maker fee.
    # The IOC at 24 needs 77 before the maker execution at 25.
    wallet = 4000 + 3900 + maker + 7700 + delta
    expected = [(481, 25, 1, 61, 0)]
    if delta >= 0:
        expected.insert(0, (302, 24, 2, 62, 1))
    rows = reconcile(cut, expected, at=25, maker=maker, wallet=wallet)
    if delta < 0:
        assert any(
            r["order_id"] == 302 and r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"
            for r in rows
        )
    prefix = run_hedge(transition(horizon=cut, at=25, wallet=wallet, maker=maker))
    locked = (3900 + maker) if cut < 25 else 0
    cash = (
        wallet
        - 4000
        + 400 * (cut < 23)
        - 7700 * (cut >= 24 and delta >= 0)
        - (3900 + maker) * (cut >= 25)
    )
    assert balances(prefix)[7] == (cash - locked, locked)


@pytest.mark.parametrize("cut", [22, 23, 24, 25, 28, 29])
@pytest.mark.parametrize(
    "at,maker", [(24, 101), (24, 125), (25, 125), (25, 159), (25, 160), (25, 161)]
)
def test_maker_premium_does_not_bypass_deficit_policy(cut, at, maker):
    # With the IOC still pending, a repriced SELL must not erode
    # collateral. After it terminates, a reduction saves 60 cents MM
    # and improves the execution price by 100 cents relative to mark.
    expected = [(302, 24, 2, 62, 1)]
    if at == 25 and maker <= 160:
        expected.append((481, 25, 1, 61, 0))
    rows = reconcile(cut, expected, at=at, maker=maker)
    if len(expected) == 1:
        reason = (
            "pending SELL risk repricing requires deficit-free baselines"
            if at == 24
            else "order risk worsens pooled maintenance deficit"
        )
        assert any(r["order_id"] == 481 and r["reason"] == reason for r in rows)
