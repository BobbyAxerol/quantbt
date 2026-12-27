"""Match on venue arrival and independently reconstruct the post-fill wallet."""

from dataclasses import replace
import pytest

from tests.algorithms_q12110.test_q12110_public import reports, observation
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request
from .test_depth_definition_epoch import _audited
from .test_fee_inventory_rights import charged
from .test_gap_risk_and_trailing_restart import trailing
from .test_modeled_immediate_match_frontier import _quote, _command
from .test_native_maintenance_price_grid import _simulate
from .test_oma_ordinary_margin import gross
from .test_order_funding_collisions import restart, trial
from .test_reserve_release_priority import wallet


def trades(out):
    return [
        (r["economic_at"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in reports(out)
        if r["fill_delta_lots"]
    ]


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("arrival", [8, 9, 10, 11, 12, 13])
def test_untriggered_trail_and_real_competitor(side, arrival):
    def scenario(cut):
        req = trailing(side, 2, False, cut)
        book = req.financial.order_bundle
        cmd = _command(50, arrival - 2, 0, -side, 1, 100, tif="ioc", reduce_only=True)
        book = replace(
            book, scheduled_commands=(cmd,) if cmd.available_at <= cut else ()
        )
        return replace(req, financial=replace(req.financial, order_bundle=book))

    full = scenario(100)
    gain = {9: 15, 12: 14}.get(arrival, 0)
    expected = [(4, 5, 100)]
    if gain:
        expected.append((arrival, 1, 100 + side * gain))
    for out in (_simulate(full), restart(scenario(arrival - 1), full)):
        assert trades(out) == expected
        assert out.nav == 20000 + gain


def exits(cut, side, fix, split, clip):
    request = trial(cut, fix=fix, partial=clip)
    data = request.financial
    book = data.order_bundle
    prices = (100, 100 + side * 4, 100 + side)
    tape = list(
        zip((4, 8, 12), (side, -side, -side), (5, clip, 5 - clip), prices, strict=True)
    )
    quotes = tuple(
        _quote(i, t, d, n, px) for i, (t, d, n, px) in enumerate(tape, 11) if t <= cut
    )
    if split:
        commands = tuple(
            _command(i, t - 2, 0, d, n, px, tif="ioc", reduce_only=t > 4)
            for i, (t, d, n, px) in enumerate(tape, 10)
            if t - 2 <= cut
        )
        data = replace(
            gross(commands, quotes, horizon=cut).financial,
            carry_bundle=data.carry_bundle,
        )
    else:
        alg = book.algorithm_bundle
        (task,) = alg.tasks
        task = replace(task, template=replace(task.template, side=side))
        obs = tuple(
            observation(i, t, 100 + side * x)
            for i, (t, x) in enumerate(((5, 0), (6, 10), (7, 5), (11, 1)), 1)
            if t <= cut
        )
        book = replace(
            book,
            opportunities=quotes,
            algorithm_bundle=replace(alg, tasks=(task,), observations=obs),
        )
        data = replace(data, order_bundle=book)
    return replace(request, financial=data)


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("clip", [1, 2, 4])
@pytest.mark.parametrize("fix", [8, 9])
def test_split_ioc_matches_trail_through_funding(side, clip, fix):
    bill = -side * (5 - clip * int(fix > 8))
    for split in (True, False):
        full = exits(100, side, fix, split, clip)
        cold = restart(exits(9, side, fix, split, clip), full)
        for out in (_simulate(full), cold):
            assert trades(out) == [
                (4, 5, 100),
                (8, clip, 100 + side * 4),
                (12, 5 - clip, 100 + side),
            ]
            (payment,) = out.financial_audit_page("carry.funding_payments", 0)["rows"]
            assert payment["amount"] == bill
            assert out.nav == 20000 + 4 * clip + 5 - clip + bill


@pytest.mark.parametrize("action,held", [("cancel", 0), ("shrink", 2), ("reject", 4)])
@pytest.mark.parametrize("extra", [0, 1])
@pytest.mark.parametrize("depth", [3, 9])
@pytest.mark.parametrize("tif", ["ioc", "fok"])
def test_sale_against_released_inventory_before_ack(action, held, extra, depth, tif):
    holder = place(10, 2, lots=4, side=-1, price=102, post_only=True)
    edit = (
        place(13, 5, action="cancel", order_id=10)
        if action == "cancel"
        else place(
            13,
            5,
            action="amend",
            order_id=10,
            revision_id=2,
            demand_unit="lots",
            demand_count=2 if action == "shrink" else 25,
            price_ticks=102,
        )
    )
    free = 8 - held
    demand = free + extra
    take = place(15, 8, lots=demand, side=-1, price=99, tif=tif)
    book = book_event(1, 1, levels=((1, 99, depth), (-1, 101, 1), (-1, 102, 1)))
    data = charged(
        request([book], [holder, edit, take], feedback_latency=5), 1, 0, opening=8
    )
    bundle = data.order_bundle
    profile = replace(bundle.profile, cancel_latency_ns=2, amend_latency_ns=2)
    data = replace(data, order_bundle=replace(bundle, profile=profile))
    sold = 0 if extra or (tif == "fok" and depth < demand) else min(demand, depth)
    full = _audited(data, 20)
    for out in (_simulate(full), restart(_audited(data, 7), full)):
        assert list(fills(out)) == ([(15, 99, sold)] if sold else [])
        assert tuple(wallet(out, 0, 1)) == (free - sold, held)
        assert out.nav == 20800 - sold
