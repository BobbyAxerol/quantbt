"""Independent literal currency-flow oracles on actual public-family fills."""
import sys
from dataclasses import asdict, replace
from fractions import Fraction
from hashlib import sha256
from types import SimpleNamespace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import ContractError
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import FinancialCurrency, native_financial_module
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_business import required_order_capabilities
from quantbt.core.order_execution import OrderExecutionFee, OrderExecutionScheduledCommand
from quantbt.core.package_execution import (
    PACKAGE_ATOMIC_NET_OUTPUT_CAPABILITY, SIM_ACCOUNT_ATOMIC_NET_OUTPUT,
    PackagePlan, PackageResource, PackageTrade,
)
from tests.accounting_q12104.test_oma_fixed_valuation import audited
from tests.packages_q12111.test_public_packages import rows, triangle
from tests.q12116.test_physical_action_durable_receipts import _advance
from .support import balances, command, opportunity, price, request, run, spot
from .triangle_venues import TransferPolicy, prefunded


@pytest.mark.parametrize("retention", ("score", "compact", "audit"))
@pytest.mark.parametrize("partial", (False, True))
def test_triangle_net_output_reuses_common_owner_through_arbitrage(retention, partial):
    value = replace(triangle(partial=partial), retention=retention)
    result = run(value, family="triangular")
    actual = balances(result)
    assert actual[(0, 0)][0] == (495_000 if partial else 970_299)
    assert actual.get((0, 2), (0,) * 7)[0] == (2_880_600 if partial else 0)
    assert result.native.order_execution.original_fill_count == 3
    assert result.summary()["family"]["family_binding_status"] == "EXECUTED_ON_SHARED_NATIVE_OWNER"


def test_independent_fraction_reference_preserves_fees_and_first_divergence():
    # This reference has no QuantBT imports or replay; exact three-leg arithmetic.
    b = Fraction(100) * 2 * Fraction(99, 100)
    c = b * 3 * Fraction(99, 100)
    a = c / 6 * Fraction(99, 100)
    assert (b, c, a) == (Fraction("198"), Fraction("588.06"), Fraction("97.0299"))
    result = run(triangle(), family="triangular")
    assert Fraction(balances(result)[(0, 0)][0], 10_000) == a


def atomic_net_output_triangle(*, short_leg=None, independent_at=None, feedback=0):
    value = triangle(feedback=feedback)
    orders = value.order_bundle
    package = orders.package_bundle
    plan = package.plans[0]
    nodes = (
        *plan.nodes[:2],
        replace(plan.nodes[2], command=replace(plan.nodes[2].command, demand_unit="lots")),
    )
    plan = replace(
        plan, policy=SIM_ACCOUNT_ATOMIC_NET_OUTPUT, locus="native", starts_at=10,
        sweep_currency=None, maximum_attempts=1, nodes=nodes,
    )
    lots = [2_000_000, 3_000_000, 3_000_000]
    if short_leg is not None:
        lots[short_leg - 1] = {2: 1_979_999, 3: 980_099}[short_leg]
    opportunities = tuple(
        replace(opportunity, economic_at=5, available_at=5, received_at=5, lots=quantity)
        for opportunity, quantity in zip(orders.opportunities, lots, strict=True)
    )
    scheduled = ()
    if independent_at is not None:
        value = replace(value, opening_balances=((0, 0, (2_000_000, 0, 0, 0, 0, 0, 0)),))
        external = replace(nodes[0].command, command_id=900_000, order_id=900_000,
                           task_id=90, demand_count=1_000_000, tif="fok")
        scheduled = (OrderExecutionScheduledCommand(
            command=external, event_id=90_001, source_id=90_001, source_sequence=0,
            economic_at=independent_at, available_at=independent_at, received_at=independent_at,
        ),)
    return replace(value, order_bundle=replace(
        orders, package_bundle=replace(package, plans=(plan,)),
        opportunities=opportunities, scheduled_commands=scheduled,
    ))


def test_atomic_triangle_uses_actual_net_receipts_and_one_economic_boundary():
    value = atomic_net_output_triangle(feedback=7)
    opening = tuple((0, currency, (5000, 0, 0, 0, 0, 0, 0)) for currency in (1, 2))
    result = run(replace(value, opening_balances=(*value.opening_balances, *opening)),
                 family="triangular")
    actual = balances(result)
    # A100 x 2 x .99 = B198; B198 x 3 x .99 = C588.06.
    # C588.06 / 6 = A98.01 gross and A97.0299 after the last physical A fee.
    assert [actual[(0, currency)][0] for currency in range(3)] == [970_299, 5000, 5000]
    execution = result.native.order_execution
    assert execution.original_fill_count == 3
    order_fills = rows(execution, "order_quantities")
    assert [row["actual_fill_lots"] for row in order_fills] == [1_000_000, 1_980_000, 980_100]
    assert sorted(row["count"] for row in rows(execution, "report_fee_counts")) == [
        9801, 20_000, 59_400,
    ]
    commits = result.summary()["packages"]["atomic_commits"]
    assert [(row["actual_units"], row["economic_at"]) for row in commits] == [(1, 10)]


@pytest.mark.parametrize("short_leg", (2, 3))
def test_atomic_triangle_later_shortfall_leaks_no_ledger_reports_or_depth(short_leg):
    value = atomic_net_output_triangle(short_leg=short_leg)
    result = run(value, family="triangular")
    execution = result.native.order_execution
    assert (execution.command_count, execution.order_count, execution.report_count,
            execution.original_fill_count) == (0, 0, 0, 0)
    assert balances(result) == {(0, 0): (1_000_000, 0, 0, 0, 0, 0, 0)}
    assert result.summary()["packages"]["atomic_commits"] == []
    assert "ATOMIC_REJECTED" in execution.packages.trace_kinds
    assert "ATOMIC_INSUFFICIENT_MATCHED_PORTION" in execution.packages.trace_reasons
    # A later independent FOK expects the original leg-one depth to be present.
    # Its economic result must equal the same fill run before the attempted batch.
    earlier = run(atomic_net_output_triangle(short_leg=short_leg, independent_at=6),
                  family="triangular")
    later = run(atomic_net_output_triangle(short_leg=short_leg, independent_at=20),
                family="triangular")
    for result in (earlier, later):
        assert result.native.order_execution.original_fill_count == 1
        assert result.summary()["packages"]["atomic_commits"] == []
        assert balances(result)[(0, 0)][0] == 1_000_000
        assert balances(result)[(0, 1)][0] == 1_980_000


def test_atomic_triangle_policy_rejects_unbound_dependencies():
    orders = atomic_net_output_triangle().order_bundle
    assert PACKAGE_ATOMIC_NET_OUTPUT_CAPABILITY in required_order_capabilities(orders)
    assert PACKAGE_ATOMIC_NET_OUTPUT_CAPABILITY not in required_order_capabilities(
        triangle().order_bundle
    )
    plan = orders.package_bundle.plans[0]
    with pytest.raises(ValueError, match="previous leg"):
        replace(plan, nodes=(*plan.nodes[:2], replace(plan.nodes[2], after=(1,),
            resource=replace(plan.nodes[2].resource, from_node=1))))
    with pytest.raises(ValueError, match="one native attempt"):
        replace(plan, maximum_attempts=2)


def test_atomic_triangle_refuses_old_native_at_boundary(monkeypatch):
    value = atomic_net_output_triangle()
    envelope = FinancialExecutionRequestV1(financial=value)
    capabilities = envelope.handshake.required_capabilities
    assert PACKAGE_ATOMIC_NET_OUTPUT_CAPABILITY in capabilities
    old_boundary = replace(envelope.handshake, required_capabilities=tuple(
        capability for capability in capabilities if capability != PACKAGE_ATOMIC_NET_OUTPUT_CAPABILITY
    ))
    old = SimpleNamespace(q121_boundary_descriptor=lambda: asdict(old_boundary))
    monkeypatch.setitem(sys.modules, "_quantbt_native", old)
    for request in (value, envelope):
        with pytest.raises(ContractError, match=PACKAGE_ATOMIC_NET_OUTPUT_CAPABILITY):
            native_financial_module(request)
    with pytest.raises(ContractError, match=PACKAGE_ATOMIC_NET_OUTPUT_CAPABILITY):
        run(value, family="triangular")


@pytest.mark.parametrize("short_leg,expected_fills,cash", ((None, 3, 970_299), (3, 0, 1_000_000)))
def test_atomic_triangle_restore_preserves_committed_or_rejected_package(short_leg, expected_fills, cash):
    value = replace(atomic_net_output_triangle(short_leg=short_leg, feedback=7),
                    carry_bundle=CarryBundle(()))
    root = FinancialExecutionRequestV1(financial=audited(replace(value, as_of=10)))
    full = FinancialExecutionRequestV1(financial=audited(value))

    def continue_replay(owner):
        owner.append(full, expected_generation=0)
        _advance(owner)
        return owner.result(finalize=True)

    with NativeFinancialStreamSessionV2(root) as stream:
        _advance(stream)
        prefix = stream.result()
        assert prefix.native.order_execution.original_fill_count == expected_fills
        packet = stream.checkpoint(caller_schema="next.atomic.net.v1", caller_state=b"attempt")
        warm = continue_replay(stream)
    restored, caller = NativeFinancialStreamSessionV2.restore(
        root, packet, expected_sha256=sha256(packet).hexdigest(),
        caller_schema="next.atomic.net.v1",
    )
    with restored:
        assert caller == b"attempt"
        cold = continue_replay(restored)
    for result in (warm, cold):
        assert result.native.order_execution.original_fill_count == expected_fills
        assert balances(result) == balances(prefix)
        assert balances(result)[(0, 0)][0] == cash
        assert len(result.summary()["packages"]["atomic_commits"]) == (short_leg is None)


@pytest.mark.parametrize("retention", ("score", "compact", "audit"))
def test_prefunded_venue_books_do_not_duplicate_cash_or_fee(retention):
    result = run(prefunded(retention=retention), family="cross_exchange", partitions={0:"venue-A", 1:"venue-B"})
    actual = balances(result)
    assert actual[(0, 0)][0] == 79_800
    assert actual[(0, 1)][0] == 200
    assert actual[(1, 0)][0] == 20_196
    assert actual[(1, 1)][0] == 0
    assert result.nav == pytest.approx(1199.96, abs=1e-10)
    assert result.native.order_execution.original_fill_count == 2


def test_primary_fill_cannot_prefund_the_other_venue_instantly():
    result = run(prefunded(funded=False), family="cross_exchange", partitions={0:"venue-A", 1:"venue-B"})
    assert result.native.order_execution.original_fill_count == 1
    assert balances(result)[(0, 1)][0] == 200
    assert balances(result).get((1, 1), (0,) * 7)[0] == 0
    assert result.nav == pytest.approx(998.0, abs=1e-10)


def test_transfer_requires_actual_finality_and_received_full_balance():
    strategy = TransferPolicy()
    result = run(prefunded(transfer=True), strategy=strategy, family="cross_exchange",
                 partitions={0:"venue-A", 1:"venue-B"})
    assert (25, 100) in strategy.decisions and (30, 200) in strategy.decisions
    assert strategy.submitted_at == 30  # Receipt itself is an eligible callback.
    assert result.native.order_execution.original_fill_count == 2
    assert balances(result)[(0, 0)][0] == 80_000
    assert balances(result)[(1, 0)][0] == 20_400
    assert result.nav == pytest.approx(1004.0, abs=1e-10)


def test_future_transfer_credit_mutation_cannot_change_prefix_account():
    first = prefunded(transfer=True, as_of=25)
    events = first.carry_bundle.events
    changed = replace(first, carry_bundle=replace(first.carry_bundle,
        events=events[:-1] + (replace(events[-1], payload=(2001, 1)),)))
    a, b = TransferPolicy(), TransferPolicy()
    x = run(first, strategy=a, family="cross_exchange", partitions={0:"venue-A", 1:"venue-B"})
    y = run(changed, strategy=b, family="cross_exchange", partitions={0:"venue-A", 1:"venue-B"})
    assert a.decisions == b.decisions and balances(x) == balances(y)
    assert x.native.order_execution.original_fill_count == y.native.order_execution.original_fill_count == 1


def test_four_currency_cycle_posts_four_actual_net_outputs_with_rounding_dust():
    bindings = tuple(spot(i, base, quote, quantity_quantum="0.0001",
        fees=(OrderExecutionFee(currency=quote if i < 3 else base,
            basis="quote_notional" if i < 3 else "base_quantity", rate="0.01", minimum_count=0),))
        for i, (base, quote) in enumerate(((0, 1), (1, 2), (2, 3), (0, 3))))
    nodes = tuple(PackageTrade(node_id=i + 1, command=command(i, i, -1 if i < 3 else 1,
        1_000_000 if i == 0 else 90_000_000, price=p,
        unit="quote_notional" if i == 3 else "lots"), after=() if i == 0 else (i,),
        resource=None if i == 0 else PackageResource(from_node=i, account=0,
            currency=i, maximum_count=90_000_000)) for i, p in enumerate((2, 3, 4, 24)))
    plan = PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=2,
        deadline_at=90, policy="sequential", nodes=nodes, sweep_currency=0)
    value = request((plan,), bindings,
        tuple(opportunity(i, i, -1 if i < 3 else 1, 5 + i * 10, p, 90_000_000)
              for i, p in enumerate((2, 3, 4, 24))), currencies=4,
        cash=1_000_000, fx=(price(1), price(.5), price(1/6), price(1/24)))
    value = replace(value, currencies=(FinancialCurrency("0.0001"),) * 4)
    result = run(value)
    assert result.native.order_execution.original_fill_count == 4
    assert balances(result)[(0, 0)][0] == 960_596
    assert all(balances(result).get((0, i), (0,) * 7)[0] == 0 for i in (1, 2, 3))
    assert result.nav == pytest.approx(96.0596, abs=1e-10)


@pytest.mark.parametrize("fee_currency,basis,opening_a,opening_c,expected_b", (
    (0, "base_quantity", 110, 0, 200),
    (1, "quote_notional", 100, 0, 180),
    (2, "native_per_lot", 100, 10, 200),
))
def test_input_output_and_third_asset_fees_use_physical_currency(
        fee_currency, basis, opening_a, opening_c, expected_b):
    fee = OrderExecutionFee(currency=fee_currency, basis=basis, rate="0.1", minimum_count=0)
    plan = PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=2,
        deadline_at=90, policy="sequential", nodes=(PackageTrade(node_id=1,
            command=command(0, 0, -1, 1, price=2)),))
    value = request((plan,), (spot(0, 0, 1, quantity_quantum="1", fees=(fee,)),),
        (opportunity(0, 0, -1, 5, 2, 1),), opening_balances=(
            (0, 0, (opening_a, 0, 0, 0, 0, 0, 0)), (0, 2, (opening_c, 0, 0, 0, 0, 0, 0))))
    result = run(value)
    assert result.native.order_execution.original_fill_count == 1
    assert balances(result)[(0, 0)][0] == 0
    assert balances(result)[(0, 1)][0] == expected_b
    assert balances(result).get((0, 2), (0,) * 7)[0] == 0
