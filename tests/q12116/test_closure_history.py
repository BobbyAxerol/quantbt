"""Reconcile flat owner histories with signed postings and funding corrections."""

from dataclasses import replace
import pytest
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from .test_physical_action_durable_receipts import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    _advance,
    _restore,
)
from .test_physical_action_funding_completion import _funding_request, _scoped
from .test_physical_action_receipts import _actions, _run
from .test_shared_netting import (
    request,
    market,
    run,
    _opportunity,
    _qualified_request,
    book_rows,
    fill_rows,
    NettedTargetBatchV1,
)


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("cut", [23, 24, 26])
@pytest.mark.parametrize(
    "original,revised,paid,final",
    [("0.01", "-0.02", -1, 2), ("0.02", "0", -2, 0), ("-0.01", "-0.02", 1, 2)],
)
def test_post_flat_correction_is_only_a_delta(
    cross, cut, original, revised, paid, final
):
    params = dict(cross=cross, rate=original, revised_rate=revised)
    root, plan = _funding_request(cut, **params)
    full, _ = _funding_request(35, **params)
    direct = _run(full, plan)
    with NativeFinancialStreamSessionV2(
        root, execution_source="recorded_reports", outcome_plan=plan
    ) as owner:
        _advance(owner)
        packet = owner.checkpoint(
            caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES
        )
    with _restore(root, plan, packet) as owner:
        owner.append(full, expected_generation=0)
        _advance(owner)
        restored = owner.result(finalize=True)
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 0
    as_of_32 = _run(*_funding_request(32, **params))
    assert _scoped(as_of_32, 31, 32) == (1, -8, 3, 0.0)
    for result in (direct, restored):
        (payment,) = book_rows(result, "carry.funding_payments")
        assert (payment["amount"], payment["revision"]) == (final, 1)
        operations = book_rows(result, "account.operations")
        assert [op["count"] for op in operations if op.get("channel") == "Funding"] == [
            paid,
            final - paid,
        ]
        assert _actions(result)["alpha"]["completion"]["terminal_at_ns"] == 33
        assert _scoped(result, 33, 35) == (1, 8 + final, 2, 1.0)
        assert _scoped(result, 24, 35) == (2, final, 5, 0.5)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("lots", [1, 3, 6])
def test_owner_transfers_realize_only_external_round_trip(reverse, lots):
    tick_scale = 10_000
    source = request().financial
    bundle = source.order_bundle
    sell = replace(
        _opportunity(3, at=29, symbol=0, side=-1, price=103 * tick_scale, lots=7),
        maximum_age_ns=2,
    )
    req = _qualified_request(
        replace(
            source,
            order_bundle=replace(bundle, opportunities=(*bundle.opportunities, sell)),
        )
    )

    def batch(t, price, a, b):
        targets = (("A", a), ("B", b))
        return NettedTargetBatchV1(
            decision_at=t,
            reference_received_at=t - 1,
            expires_at=t + 7,
            reference_ticks=price * tick_scale,
            limit_ticks=price * tick_scale,
            targets=targets[::-1] if reverse else targets,
        )

    pair = (
        market(
            0,
            batch(3, 100, 7, 0),
            batch(12, 110, 0, 7),
            batch(17, 95, lots, 7 - lots),
            batch(28, 103, 0, 0),
        ),
        market(1, batch(3, 100, 0, 0)),
    )
    actor, result = run(req, pair[::-1] if reverse else pair)
    assert len(fill_rows(result)) == 2
    assert [
        (row.seller, row.buyer, row.lots, row.price_ticks)
        for row in actor.internal_transfers[0]
    ] == [("A", "B", 7, 110 * tick_scale), ("B", "A", lots, 95 * tick_scale)]
    a, b = [actor.accounts[0][key] for key in ("A", "B")]
    assert a.lots == b.lots == 0
    assert a.trade_value_tick_lots == (70 + 8 * lots) * tick_scale
    assert b.trade_value_tick_lots == (-49 - 8 * lots) * tick_scale
    assert a.quote_fee_counts + b.quote_fee_counts == 4
    assert result.nav == 20017
    actor.financial_attribution(result)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("maker_on_open", [True, False])
def test_rebates_in_two_settlement_wallets_survive_flatten_and_reconnect(
    reverse, maker_on_open
):
    from .test_shared_owned_orders import double, plan, wallets, fills
    from .test_same_tick_feedback import reconcile
    from .test_modeled_immediate_match_frontier import _command, _quote

    req = double()
    f = req.financial
    book = f.order_bundle
    # Avoid pending orders with an undetermined fee role on another instrument.
    a, b = book.scheduled_commands
    b = replace(b, economic_at=7, available_at=7, received_at=7)
    bindings = []
    for binding in book.instruments:
        (fee,) = binding.taker_fees
        rebate = replace(fee, basis="native_per_lot", rate="-1", minimum_count=0)
        bindings.append(replace(binding, maker_fees=(rebate,)))
    first = _command(30, 23, 0, -1, 2, 110, reduce_only=True)
    second = _command(40, 29, 0, 1, 3, 90, reduce_only=True)
    second = replace(second, command=replace(second.command, symbol=1))
    quotes = (
        book.opportunities[0],
        replace(book.opportunities[1], economic_at=10, available_at=10, received_at=10),
        _quote(3, 27, -1, 2, 110),
        replace(_quote(4, 32, 1, 3, 90), symbol=1),
    )
    quotes = tuple(
        replace(q, role="maker" if (i < 2) == maker_on_open else "taker")
        for i, q in enumerate(quotes)
    )
    book = replace(
        book,
        instruments=tuple(bindings),
        scheduled_commands=(a, b, first, second),
        opportunities=quotes,
    )
    owners = ((10, "a"), (20, "b"), (30, "a"), (40, "b"))
    out = reconcile(
        plan(
            replace(req, financial=replace(f, order_bundle=book)),
            owners[::-1] if reverse else owners,
        )
    )
    from tests.algorithms_q12110.test_q12110_public import reports

    if len(fills(out)) != 4:
        pytest.fail(
            str([(r["command_id"], r.get("reason")) for r in reports(out.physical)])
        )
    assert sorted((r.owner, r.settlement, r.report.fees) for r in fills(out)) == [
        ("a", 1, ((1, -2),)),
        ("a", 1, ((1, 1),)),
        ("b", 0, ((0, -3),)),
        ("b", 0, ((0, 2),)),
    ]
    assert not any(out.received_lots(60).values())
    assert wallets(out) == {
        (0, 0): (1000 + 30 + 3 + 3 - 2, 0),
        (0, 1): (20000 + 20 - 2 + 2 - 1, 0),
    }
    assert out.physical.nav == 1034 + 2 * 20019
