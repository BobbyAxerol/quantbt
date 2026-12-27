"""Independent lot, fee, reserve and IM reconstruction at revision frontiers."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import fills, place
from .test_definition_queue_transition import rules
from .test_modeled_opportunity_eligibility import _audited
from .test_native_maintenance_price_grid import _simulate
from .test_order_funding_collisions import restart
from .test_physical_action_durable_receipts import _advance
from .test_retry_modeled_settlement import book


def revision(side, total, cut, reducing, payment):
    # Two clips of one at t6/t9, edit in flight t7..12, fixing t10.
    # The t17 opportunity has five lots. The fee is one per executed lot.
    fs = book(side, 1, "cancel" if total == 0 else "amend", cut=40, repeat=False).financial
    b = fs.order_bundle
    first, edit = b.scheduled_commands
    first = replace(first, command=replace(first.command, reduce_only=reducing))
    if total:
        edit = replace(edit, command=replace(edit.command, demand_count=total))
    fixing, bill = fs.carry_bundle.events
    bill = replace(bill, economic_at=payment, available_at=payment)

    def seen(rows):
        return tuple(row for row in rows if row.available_at <= cut)

    return FinancialExecutionRequestV1(financial=replace(
        fs, as_of=cut, risk_request=replace(fs.risk_request, frame=replace(fs.risk_request.frame, as_of=cut)),
        order_bundle=replace(b, scheduled_commands=seen((first, edit)), opportunities=seen(b.opportunities)),
        carry_bundle=replace(fs.carry_bundle, events=seen((fixing, bill))),
        opening_positions=((0, 0, -side * 6, 100., 0),) if reducing else (),
    ))


def verify(out, side, total, cut, reducing, payment):
    original = 5
    accepted = original if cut < 12 else total
    ceiling = 6 if reducing else 7
    done = 2 if cut < 17 else max(2, min(ceiling, accepted))
    # Reserve at the highest eligible execution price. Buys cap at their
    # limit (100), sells at the declared band (10,000). Posted fees use 100.
    fee_cap = (100 if side == 1 else 10000) // 100
    held = max(0, min(accepted, ceiling) - done) * fee_cap
    opening = -6 * side if reducing else 0
    position = opening + side * done
    funding = opening + side * 2 if cut >= payment else 0
    nav = 20000 - done - funding
    row, = orders(out)
    assert row["revision_id"] == (2 if total and cut >= 12 else 1)
    assert row["filled"] == done
    assert row["working"] == (max(0, accepted - done) if cut < 17 else 0)
    assert sum(out.native.order_execution.report_fee_counts.tolist()) == done
    assert balances(out)[0, 1][:2] == (nav - held, held)
    assert out.nav == nav
    unit, = out.native.risk_summary()["actual"]["units"]
    assert unit["initial_margin"] == 20 * abs(position)
    assert dict(unit["position_lots"]).get(0, 0) == position
    if reducing and total > 6 and cut >= 17:
        assert reports(out)[-1]["reason"] == "REDUCE_ONLY_REMAINDER_CANCELED"


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("total", [0, 3, 7])
@pytest.mark.parametrize("reducing", [True, False])
@pytest.mark.parametrize("payment", [11, 12, 13])
@pytest.mark.parametrize("cut", [11, 12, 13, 17, 22])
def test_partial_edit_and_funding_keep_only_executable_fee_reserves(side, total, reducing, payment, cut):
    prefix = revision(side, total, cut, reducing, payment)
    full = revision(side, total, 40, reducing, payment)
    verify(_simulate(prefix), side, total, cut, reducing, payment)
    batch = _simulate(full)
    with NativeFinancialStreamSessionV2(full) as session:
        _advance(session)
        warm = session.result(finalize=True)
    cold = restart(prefix, full)
    verify(cold, side, total, 40, reducing, payment)
    assert reports(cold) == reports(warm) == reports(batch)
    assert balances(cold) == balances(warm) == balances(batch)
    # Ordinals count local dispatches, including stream feedback. Compare
    # exact ordinals across stream runs and all four clocks across routes.
    assert orders(cold) == orders(warm)
    static, = orders(batch)
    streamed, = orders(cold)
    assert streamed == dict(static, terminal_economic_ordinal=streamed["terminal_economic_ordinal"])
    for result in (batch, warm):
        assert result.native.order_execution.order_times.tolist() == cold.native.order_execution.order_times.tolist()
        assert result.native.order_execution.order_times_valid.tolist() == cold.native.order_execution.order_times_valid.tolist()


def migrated(cut, size, price, requested):
    raw = rules(price, size, 12)
    b = raw.order_bundle
    old, new = b.scheduled_commands
    edit = place(12, 4, action="amend", order_id=10, revision_id=2,
                 demand_unit="lots", demand_count=requested, price_ticks=100)

    def seen(rows):
        return tuple(row for row in rows if row.available_at <= cut)

    b = replace(b, scheduled_commands=seen((old, edit, new)), definition_events=seen(b.definition_events),
                liquidity_bundle=replace(b.liquidity_bundle, events=seen(b.liquidity_bundle.events)))
    return _audited(replace(raw, order_bundle=b), cut)


@pytest.mark.parametrize("cut", [3, 4, 5, 7, 8])
@pytest.mark.parametrize("requested", [3, 8])
@pytest.mark.parametrize("price,size,error", [
    (100, 3, None), (101, 3, "PRICE_TICK_GRID"), (100, 1, "QUANTITY_MINIMUM"),
    (100, 2, "NOTIONAL_MINIMUM"), (100, 6, "QUANTITY_MAXIMUM"),
])
def test_definition_change_releases_amended_cash_before_new_epoch(cut, requested, price, size, error):
    prefix = migrated(cut, size, price, requested)
    full = migrated(20, size, price, requested)
    # Two @99 cost 198 plus two. Reserves include two per remaining lot.
    held = ((5 if cut < 4 else requested) - 2) * 102 if cut < 5 else 0
    bought = size if cut >= 8 and not error else 0
    cost = 100 * bought + 2 if bought else 0
    assert balances(_simulate(prefix))[0, 0][:2] == (19800 - cost - held, held)
    result = restart(prefix, full)
    assert reports(result) == reports(_simulate(full))
    assert fills(result) == [(10, 99, 2)] + ([(11, 100, size)] if not error else [])
    assert [r["reason"] for r in reports(result) if r["reason"]] == [
        "DEFINITION_CHANGED_CANCEL_ALL", *([error] if error else [])]
    assert balances(result)[0, 0][:2] == (19800 - (0 if error else size * 100 + 2), 0)
