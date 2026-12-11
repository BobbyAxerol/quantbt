"""Public issue #71A receipt-unit accrual and actual perpetual rehedge."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.arbitrage import HedgePolicy, HedgePolicyKind
from quantbt.core.financial_replay import FinancialInstrument
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.package_execution import PackageExecutionBundle, PackageHedge, PackagePlan, PackageTrade
from quantbt.core.product_lifecycle import ProductRiskRequest
from tests.accounting_q12104.test_oma_fixed_valuation import audited
from tests.q12116.test_oma_joint_funding_risk import _clock, _clock_events, _rows
from tests.q12116.test_physical_action_durable_receipts import _advance

from .receipt_options import factor, order_request, product, receipt_request, risk
from .support import balances, carry, command, opportunity, position, price, run, spot
from .test_receipt_options import fills, positions


REBASE = 20_003
REBASE_RECEIPT = 25
HEDGE = 1
FIRST_RESIZE = 27
RETRY = 33


def receipt_rehedge_case(*, as_of=40, depth=100, retry=0, adjusted=False, fixed_hedge=False):
    fees = (OrderExecutionFee(currency=0, basis="quote_notional", rate="0.001", minimum_count=0),)
    initial_fx = (price(1), price(100), price(100))
    terminal_fx = (price(1), price(100), price(110 if adjusted else 100))
    marks = (price(100),)
    derivative = factor(0, (0., 0., 1.), (1.,))
    package = PackagePlan(package_id=41, profile_revision=1, account=0, starts_at=1,
        deadline_at=36, policy="hedge_after_primary", locus="native", maximum_attempts=8,
        hedge=PackageHedge(node_id=2, factor=derivative, risk_currency=0, target=0.,
                           tolerance=1e-9, exposure_per_lot=.01, maximum_lots=1000),
        nodes=(PackageTrade(node_id=1, command=command(0, 0, 1, 1000)),
               PackageTrade(node_id=2, command=command(1, HEDGE, -1, 1000))))
    if fixed_hedge:
        primary, hedge = package.nodes
        package = replace(package, policy="sequential", hedge=None,
                          nodes=(primary, replace(hedge, after=(primary.node_id,))))
    depth_rows = [opportunity(0, 0, 1, 5, 100, 1000), opportunity(1, HEDGE, -1, 10, 100, 1000)]
    if depth:
        depth_rows.append(opportunity(2, HEDGE, -1, FIRST_RESIZE, 100, depth))
    if retry:
        depth_rows.append(opportunity(3, HEDGE, -1, RETRY, 100, retry))
    sources = () if adjusted else (carry(REBASE, "rebase", (0, 2, 0), 20,
                                         received_at=REBASE_RECEIPT, rate="1.1"),)
    request = order_request((spot(0, 2, 0), position(HEDGE, 0, fees=fees, quantity_quantum="0.01")),
        depth_rows, as_of=as_of, retention="audit", fx=initial_fx, marks=marks,
        instruments=(FinancialInstrument(0, "0.01"),), carry_events=sources,
        product_events=(product(30_000, "risk", at=0, risk=ProductRiskRequest((derivative,))),),
        packages=PackageExecutionBundle(plans=(package,)), final_risk=risk(terminal_fx, marks, at=as_of))
    return replace(request, fx=terminal_fx,
                   opening_balances=((0, 0, (30_000_000, 0, 0, 0, 0, 0, 0)),))


def _delta(result):
    return result.summary()["packages"]["packages"][0]["risk"]["actual_residual"]


def _rebase_trace(result):
    return [row for row in result.native.carry_trace.reshape(-1, 9).tolist() if row[0] == REBASE]


def _fill_fees(result):
    output = result.native.order_execution
    fill_times = {int(ids[0]): int(times[0]) for ids, times, lots in zip(
        output.report_ids.reshape(-1, 6), output.report_times.reshape(-1, 3),
        output.report_fill_delta_lots, strict=True) if lots > 0}
    return [(fill_times[int(identifier)], int(currency), int(count)) for identifier, currency, count in zip(
        output.report_fee_report_ids, output.report_fee_currencies, output.report_fee_counts, strict=True)]


def _assert_rebase_audit(result):
    growth, = [row for row in _rows(result, "account.operations") if row["kind"] == "InventoryTransform"]
    # Native carry operations reserve sixteen journal slots per authored event.
    operation_id = (1 << 62) + REBASE * 16
    assert (growth["operation_id"], growth["source_event_id"], growth["correlation_id"]) == (
        operation_id, operation_id, REBASE)
    assert (growth["economic_at"], growth["available_at"], growth["available_delta"], growth["locked_delta"]) == (
        20, 20, 100, 0)
    posting, = [row for row in _rows(result, "account.cash_postings") if row["operation_id"] == operation_id]
    assert (posting["source_event_id"], posting["account"], posting["currency"], posting["bucket"],
            posting["before_count"], posting["after_count"]) == (operation_id, 0, 2, "Available", 1000, 1100)
    source = _clock_events(result)[growth["correlation_id"]]
    assert (source["at_ns"], source["source_id"], source["source_sequence"]) == (20, REBASE, 0)
    assert _clock(source) == (20, 20, REBASE_RECEIPT)
    return growth, posting, source


@pytest.mark.parametrize("depth,increment,delta,resize_fee", ((100, 100, 0., 1000), (50, 50, .5, 500), (0, 0, 1., 0)))
def test_native_receipt_hedge_reacts_to_committed_units_and_actual_fill_depth(depth, increment, delta, resize_fee):
    before = run(receipt_rehedge_case(as_of=19, depth=depth), family="receipt_debt_hedge")
    pending = run(receipt_rehedge_case(as_of=22, depth=depth), family="receipt_debt_hedge")
    assert fills(before) == fills(pending) == [(5, 0, 1000), (10, HEDGE, -1000)]
    assert positions(pending) == {(0, 0): -1000}
    assert balances(before)[(0, 2)][0] == 1000 and balances(pending)[(0, 2)][0] == 1100
    assert _delta(before) == pytest.approx(0.) and _delta(pending) == pytest.approx(1.)
    assert _rebase_trace(before) == []
    assert _rebase_trace(pending) == [[REBASE, 20, 20, 0, 2, 1000, 100, 0, 0]]

    result = run(receipt_rehedge_case(depth=depth), family="receipt_debt_hedge")
    assert fills(result) == fills(before) + ([(FIRST_RESIZE, HEDGE, -increment)] if increment else [])
    assert positions(result) == {(0, 0): -1000 - increment}
    assert _delta(result) == pytest.approx(delta)
    assert _rebase_trace(result) == _rebase_trace(pending)
    assert result.nav == pytest.approx(3099. - resize_fee * .0001)
    assert sum(balances(result)[(0, 0)][:3]) == 19_990_000 - resize_fee
    assert _fill_fees(result) == [(10, 0, 10_000)] + ([(FIRST_RESIZE, 0, resize_fee)] if resize_fee else [])


def test_adjusted_price_control_and_legacy_freeze_do_not_book_growth_twice():
    rebase = run(receipt_rehedge_case(as_of=22), family="receipt_debt_hedge")
    adjusted = run(receipt_rehedge_case(as_of=22, adjusted=True), family="receipt_debt_hedge")
    assert rebase.nav == pytest.approx(adjusted.nav)
    assert balances(adjusted)[(0, 2)][0] == 1000
    assert _rebase_trace(adjusted) == [] and len(_rebase_trace(rebase)) == 1
    assert fills(adjusted) == fills(rebase)
    assert HedgePolicy(kind=HedgePolicyKind.DELTA_NEUTRAL).freeze_on_entry is True


def test_receipt_migration_rehedges_physical_units_without_using_adjusted_nav_as_inventory():
    raw = run(receipt_rehedge_case(), family="receipt_debt_hedge")
    frozen = run(receipt_rehedge_case(fixed_hedge=True), family="receipt_debt_hedge")
    adjusted = run(receipt_rehedge_case(adjusted=True), family="receipt_debt_hedge")
    entry_fills = [(5, 0, 1000), (10, HEDGE, -1000)]
    assert fills(raw) == entry_fills + [(FIRST_RESIZE, HEDGE, -100)]
    assert fills(frozen) == fills(adjusted) == entry_fills
    assert _rebase_trace(raw) == _rebase_trace(frozen) == [[REBASE, 20, 20, 0, 2, 1000, 100, 0, 0]]
    assert _rebase_trace(adjusted) == []
    assert [(balances(result)[(0, 2)][0], positions(result)[(0, 0)])
            for result in (raw, frozen, adjusted)] == [(1100, -1100), (1100, -1000), (1000, -1000)]
    assert _fill_fees(raw) == [(10, 0, 10_000), (FIRST_RESIZE, 0, 1000)]
    assert _fill_fees(frozen) == _fill_fees(adjusted) == [(10, 0, 10_000)]
    assert (raw.nav, frozen.nav, adjusted.nav) == pytest.approx((3098.9, 3099., 3099.))


def test_partial_receipt_hedge_restores_before_retry_and_keeps_rebase_identity():
    def request(as_of):
        return FinancialExecutionRequestV1(financial=audited(receipt_rehedge_case(as_of=as_of, depth=50, retry=50)))

    initial = request(30)
    with NativeFinancialStreamSessionV2(initial) as owner:
        _advance(owner)
        prefix = owner.result()
        assert fills(prefix)[-1] == (FIRST_RESIZE, HEDGE, -50)
        assert _delta(prefix) == pytest.approx(.5)
        packet = owner.checkpoint(caller_schema="next03.receipt.v1", caller_state=b"partial")
        owner.append(request(40), expected_generation=0)
        _advance(owner)
        warm = owner.result(finalize=True)
    detached, caller = NativeFinancialStreamSessionV2.restore(initial, packet,
        expected_sha256=sha256(packet).hexdigest(), caller_schema="next03.receipt.v1")
    with detached:
        assert caller == b"partial"
        detached.append(request(40), expected_generation=0)
        _advance(detached)
        cold = detached.result(finalize=True)
    public = run(receipt_rehedge_case(depth=50, retry=50), family="receipt_debt_hedge")
    assert _assert_rebase_audit(prefix) == _assert_rebase_audit(warm) == _assert_rebase_audit(cold)
    for result in (warm, cold, public):
        assert fills(result) == fills(prefix) + [(RETRY, HEDGE, -50)]
        assert _rebase_trace(result) == _rebase_trace(prefix)
        assert _fill_fees(result) == [(10, 0, 10_000), (FIRST_RESIZE, 0, 500), (RETRY, 0, 500)]
        assert positions(result) == {(0, 0): -1100}
        assert _delta(result) == pytest.approx(0.)
        assert balances(result) == balances(public)


def test_receipt_debt_and_locked_claims_keep_their_public_authority():
    locked = run(receipt_request("rebase", pilot=True, as_of=43), family="receipt_debt_hedge")
    paid = run(receipt_request("rebase", pilot=True, as_of=50), family="receipt_debt_hedge")
    assert balances(locked)[(0, 2)] == (0, 0, 1100, 0, 0, 0, 0)
    assert balances(paid)[(0, 1)] == (400, 0, 0, 800, 8, 700, 0)
    assert positions(paid) == {(0, 0): -292}
