"""Ledger-anchored manual limits and pro-rata, side-aware mandatory closeouts."""

from dataclasses import replace
from hashlib import sha256
import pytest
from quantbt.alpha_portfolio import SharedNettingV1
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_hedge import JOINT_HEDGE_CAPABILITY
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionFee
from quantbt.core.risk import MarginParameters
from tests.risk_q12107.test_joint_portfolio_margin import pooled, scenario, order_root
from .test_hedge_pool_roster import root, TRADER, LONG, SHORT, CLOSE, positions, cash
from .test_modeled_immediate_match_frontier import _command, _quote
from .test_oma_ordinary_margin import gross
from .test_oma_risk_recovery import cancel
from .test_physical_action_durable_receipts import _advance
from .test_shared_owned_orders import plan, fills, wallets


def envelope(*, funding=False, horizon=40, liquidation=False):
    body = root(funding=funding, horizon=horizon, liquidation=liquidation).financial
    book = body.order_bundle

    def stress(risk):
        rows = []
        for i, values in enumerate([(95, 65), (95, 45)], 1):
            prices = tuple(replace(p, value=float(v)) for p, v in zip(body.marks, values, strict=True))
            rows.append(
                replace(scenario(i), frame=replace(risk.frame, marks=prices), collateral_factors=(1.0, 1.0))
            )
        return replace(
            risk,
            profiles=tuple(pooled(replace(p, margin=MarginParameters(1.5, 1.0))) for p in risk.profiles),
            scenarios=tuple(rows),
        )

    return FinancialExecutionRequestV1(
        financial=replace(
            body,
            order_bundle=replace(book, initial_risk=stress(book.initial_risk)),
            risk_request=stress(body.risk_request),
        )
    )


OWNERS = ((101, "a"), (102, "b"), (LONG, "c"), (SHORT, "d"))


def pool_summary(out):
    (row,) = out.physical.native.risk_summary()["actual"]["margin_pools"]
    return row


@pytest.mark.parametrize("funding", [True, False])
def test_joint_two_fx_wallets_scenario_offsets_by_physical_side(funding):
    req = envelope(funding=funding)
    assert JOINT_HEDGE_CAPABILITY in req.handshake.required_capabilities
    out = plan(req, OWNERS).simulate()
    assert positions(out.physical) == [
        (0, 0, "long", 10),
        (0, 0, "short", -6),
        (7, 1, "long", 4),
        (7, 1, "short", -2),
    ]
    assert cash(out.physical) == {(0, 0): 98800 if funding else 99800, (TRADER, 1): 29900 if funding else 29800}
    row = pool_summary(out)
    # Actual exposure 4 and 2 in quote units, FX 1 and 2. Opposite shocks offset.
    nav = 1734 - 8 * funding
    assert row["nav"] == nav and row["gross_exposure"] == 2340
    assert [s["nav"] for s in row["scenarios"]] == [nav, nav - 80]
    assert (row["initial_margin"], row["maintenance_margin"]) == (120, 80)
    assert [f.payment.amount_counts for f in out.funding] == ([(("a", -1000),), (("d", 100),)] if funding else [])


def test_joint_stress_maintenance_partial_only_on_selected_book():
    out = plan(envelope(liquidation=True), OWNERS + ((CLOSE, "c"),)).simulate()
    (forced,) = [r for r in fills(out) if r.forced]
    assert (forced.owner, forced.position_side, forced.signed_lots, forced.physical_realized_count) == (
        "c",
        "long",
        -1,
        -1000,
    )
    assert cash(out.physical) == {(0, 0): 6800, (7, 1): 2700}
    assert positions(out.physical)[-2:] == [(7, 1, "long", 3), (7, 1, "short", -2)]
    assert pool_summary(out)["nav"] == 2


def test_joint_risk_restore_with_two_unpaid_fixings_and_four_live_sides():
    prefix = envelope(funding=True, horizon=20)
    value = plan(envelope(funding=True), OWNERS)
    schema = "test.joint.shared.v1"
    with NativeFinancialStreamSessionV2(prefix) as runner:
        _advance(runner)
        packet = runner.checkpoint(caller_schema=schema, caller_state=value.identity.encode())
    owner, saved = NativeFinancialStreamSessionV2.restore(
        prefix, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=schema
    )
    with owner:
        owner.append(value.financial_request, expected_generation=0)
        _advance(owner)
        actual = value.reconcile(owner.result(finalize=True), expected_plan_identity=saved.decode())
    expected = value.simulate()
    assert actual.funding == expected.funding and actual.receipts == expected.receipts
    assert wallets(actual) == wallets(expected) and pool_summary(actual) == pool_summary(expected)


def test_changed_terminal_scenario_is_rejected_before_trade():
    req = envelope().financial
    risk = req.risk_request
    shock = risk.scenarios[1]
    adapted = replace(shock, collateral_factors=(1.0, 0.7))
    with pytest.raises(ValueError, match="scenario grid"):
        FinancialExecutionRequestV1(
            financial=replace(req, risk_request=replace(risk, scenarios=(risk.scenarios[0], adapted)))
        )


def split_plan(request, command_owners, split, pooled=(), sole=()):
    return SharedNettingV1.from_orders(
        financial_request=request,
        command_owners=command_owners,
        opening_splits=split,
        pooled_maintenance=pooled,
        opening_owners=sole,
    )


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("total", [2, 4, 5, 6])
def test_manual_amended_total_after_partial_keeps_other_alpha_intact(side, total):
    first = _command(10, 1, 0, -side, 4, 100, reduce_only=True)
    change = replace(
        cancel(30, 10, 7),
        command=OrderExecutionCommand(
            command_id=30,
            action="amend",
            order_id=10,
            revision_id=2,
            demand_unit="lots",
            demand_count=total,
            price_ticks=100,
        ),
    )
    second = _command(20, 15, 0, -side, 3, 100, reduce_only=True)
    req = gross(
        (first, change, second),
        (_quote(1, 6, -side, 1, 100), _quote(2, 13, -side, 9, 100), _quote(3, 20, -side, 9, 100)),
        opening_lots=8 * side,
    )
    roster = ((10, "a"), (30, "a"), (20, "b"))
    split = ((0, 0, "a", 5 * side), (0, 0, "b", 3 * side))
    if total > 5:
        with pytest.raises(ValueError, match="opening lots"):
            split_plan(req, roster, split)
        return
    out = split_plan(req, roster, split).simulate()
    assert out.received_lots(8) == {(0, 0, "net", "a"): 5 * side, (0, 0, "net", "b"): 3 * side}
    assert out.received_lots(9) == {(0, 0, "net", "a"): 4 * side, (0, 0, "net", "b"): 3 * side}
    assert out.received_lots(60) == {(0, 0, "net", "a"): (5 - total) * side, (0, 0, "net", "b"): 0}
    assert [p.signed_lots for f in fills(out) for p in f.portions] == [-side, -side * (total - 1), -side * 3]


def shared_stress(manual=0, fee=0):
    base = order_root().financial
    book = base.order_bundle
    charges = (OrderExecutionFee(currency=1, basis="quote_notional", rate="0", minimum_count=fee),) if fee else ()
    book = replace(
        book, instruments=tuple(replace(i, maker_fees=charges, taker_fees=charges) for i in book.instruments)
    )
    if manual:
        book = replace(
            book,
            scheduled_commands=(_command(70, 9, 0, -1, manual, 100, reduce_only=True),),
            opportunities=(*book.opportunities, _quote(9, 10, -1, 4, 100)),
        )
    return FinancialExecutionRequestV1(financial=replace(base, order_bundle=book))


@pytest.mark.parametrize("reverse", [True, False])
@pytest.mark.parametrize("manual", [0, 1, 2, 3])
def test_pooled_mandate_never_reads_future_manual_size_or_owner_permutation(reverse, manual):
    split = ((0, 0, "a", 6), (0, 0, "b", 4))
    owners = ((70, "a"),) if manual else ()
    args = (shared_stress(manual), owners, split[::-1] if reverse else split, (50,), ((1, 1, "c"),))
    if manual > 2:
        with pytest.raises(ValueError, match="overcommit"):
            split_plan(*args)
        return
    out = split_plan(*args).simulate()
    (forced,) = [r for r in fills(out) if r.forced]
    assert forced.owner is None
    assert [(p.owner, p.signed_lots) for p in forced.portions] == [("a", -2), ("b", -2)]
    assert out.received_lots(8) == {(0, 0, "net", "a"): 4, (0, 0, "net", "b"): 2, (1, 1, "net", "c"): -6}
    assert out.received_lots(30)[0, 0, "net", "a"] == 4 - manual


@pytest.mark.parametrize("fee", [1, 3, 7])
def test_mandate_odd_cash_split_matches_single_physical_posting(fee):
    out = split_plan(
        shared_stress(fee=fee), (), ((0, 0, "a", 6), (0, 0, "b", 4)), (50,), ((1, 1, "c"),)
    ).simulate()
    (close,) = fills(out)
    assert [p.fees for p in close.portions] == [((1, fee // 2),), ((1, fee - fee // 2),)]
    assert wallets(out)[0, 1] == (50 - fee, 0)


def test_overlapping_manual_rights_and_offsetting_opening_splits_are_rejected():
    req = gross(tuple(_command(i, i, 0, -1, 3, 100, reduce_only=True) for i in (1, 2)), opening_lots=8)
    for split in [
        ((0, 0, "a", 5), (0, 0, "b", 3)),
        ((0, 0, "a", 10), (0, 0, "b", -2)),
        ((0, 0, "a", 8), (0, 0, "a", 2)),
    ]:
        with pytest.raises(ValueError):
            split_plan(req, ((1, "a"), (2, "a")), split)


def test_signed_integer_conservation_under_exhaustive_small_partitions():
    from itertools import product

    from quantbt.alpha_portfolio._reduction_rights import forced_lots, portions

    for size in range(2, 5):
        for opening in product(range(1, 5), repeat=size):
            for sign in (-1, 1):
                held = {str(i): sign * n for i, n in enumerate(opening)}
                for quantity in range(1, sum(opening) + 1):
                    lots = -sign * quantity
                    split = forced_lots(lots, held)
                    assert split == forced_lots(lots, dict(reversed(held.items())))
                    assert split == forced_lots(lots, {**held, "future": 0})
                    assert sum(n for _, n in split) == lots
                    assert all(0 < -sign * n <= abs(held[alpha]) for alpha, n in split)
                    values = portions(lots, split, sign * 7, ((0, 1), (1, -3)))
                    assert sum(v.physical_realized_count for v in values) == sign * 7
                    assert [sum(dict(v.fees)[c] for v in values) for c in (0, 1)] == [1, -3]


def test_joint_margin_handshake_cannot_be_downgraded():
    request = envelope()
    old = tuple(c for c in request.handshake.required_capabilities if c != JOINT_HEDGE_CAPABILITY)
    with pytest.raises(ValueError, match="MISSING_REQUIRED_CAPABILITY"):
        replace(request, handshake=replace(request.handshake, required_capabilities=old))
