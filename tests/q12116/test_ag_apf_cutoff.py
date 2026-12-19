"""AG85. Prove availability at each witness and receipt frontier."""

from __future__ import annotations

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_audit import (
    FinancialAuditedReplayRequestV2,
    FinancialAuditPlanV1,
)
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import (
    OrderExecutionBundle,
    OrderExecutionCommand,
    OrderExecutionFee,
    OrderExecutionInstrument,
    OrderExecutionOpportunity,
    OrderExecutionProfile,
    OrderExecutionScheduledCommand,
)
from quantbt.diagnostics.apf import (
    capture_financial_execution,
)
from quantbt.diagnostics.apf.execution_adapters import financial_execution_evidence
from tests.apf_q12114.test_bridge import bindings as apf_bindings


def _audit_plan():
    return FinancialAuditPlanV1(
        opening_at=0,
        maximum_operations=64,
        maximum_cash_postings=256,
        maximum_position_postings=128,
        maximum_state_cells=256,
        maximum_auxiliary_rows=1024,
    )


def _spot_order_request(*, as_of, feedback_latency):
    cmd = OrderExecutionCommand(
        command_id=10,
        order_id=10,
        task_id=10,
        revision_id=1,
        action="place",
        account=0,
        symbol=0,
        side=1,
        style="limit",
        price_ticks=100,
        tif="gtc",
        demand_unit="lots",
        demand_count=2,
        post_only=False,
        reduce_only=False,
    )
    sched = (
        OrderExecutionScheduledCommand(
            command=cmd,
            event_id=201,
            source_id=201,
            source_sequence=0,
            economic_at=2,
            available_at=2,
            received_at=2,
        ),
    )
    opp = OrderExecutionOpportunity(
        event_id=301,
        source_id=301,
        source_sequence=0,
        economic_at=5,
        available_at=5,
        received_at=5,
        liquidity_id=301,
        symbol=0,
        side=1,
        price_ticks=100,
        lots=2,
        role="taker",
        maximum_age_ns=0,
    )
    fee = OrderExecutionFee(currency=0, basis="native_per_lot", rate="0", minimum_count=1)
    inst = OrderExecutionInstrument(
        symbol=0,
        definition_revision=1,
        kind="spot",
        base=1,
        quote=0,
        price_quantum="1",
        quantity_quantum="1",
        minimum_lots=1,
        maximum_lots=10,
        minimum_quote_notional_count=0,
        lower_price_ticks=1,
        upper_price_ticks=1000,
        maker_fees=(fee,),
        taker_fees=(fee,),
    )
    profile = OrderExecutionProfile(
        revision=1,
        maximum_orders=8,
        maximum_reports_per_order=16,
        maximum_commands_per_callback=4,
        submit_latency_ns=0,
        cancel_latency_ns=0,
        amend_latency_ns=0,
        feedback_latency_ns=feedback_latency,
    )
    fx = (FinancialPrice(1.0, 0, 0, maximum_age_ns=100), FinancialPrice(110.0, 0, 0, maximum_age_ns=100))
    raw = FinancialReplayRequest(
        accounts=(0,),
        currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
        operations=(),
        opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),),
        as_of=as_of,
        reporting_currency=0,
        fx=fx,
        order_bundle=OrderExecutionBundle(
            profile=profile,
            instruments=(inst,),
            opportunities=(opp,),
            scheduled_commands=sched,
        ),
        carry_bundle=CarryBundle(()),
        retention="audit",
        admission="model_proposal",
    )
    return FinancialExecutionRequestV1(
        financial=FinancialAuditedReplayRequestV2.from_financial(raw, audit_plan=_audit_plan()),
    )


def test_unpriceable_remains_unknown():
    req = FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,),
            currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
            operations=(),
            opening_balances=((0, 1, (5, 0, 0, 0, 0, 0, 0)),),
            as_of=10,
            reporting_currency=0,
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100), None),
            retention="audit",
        ),
        audit_plan=_audit_plan(),
    )
    ep = QuantBTEndpoint.fill_replay(
        accounting_backend="native_currency_v1",
        report_level="audit",
    )
    witness = capture_financial_execution(ep, req)
    assert witness.result.nav is None
    evidence = financial_execution_evidence(
        witness,
        bindings=apf_bindings(),
        mode="recorded_fill_accounting",
        source_revisions=[
            dict(
                source_id="ag85-f01",
                revision="1",
                kind="fill",
                depends_on=[],
                independent=True,
            )
        ],
        artifact_refs=["ag85-f01-unpriceable"],
        currency_names=("0", "1"),
    )
    assert evidence.record.data["events"][-1]["nav"] is None
    assert evidence.record.data["reconciliation"] == "UNKNOWN"


@pytest.mark.parametrize(
    "cut,expected",
    [(10, []), (12, ["Accepted"]), (14, ["Accepted"]), (15, ["Accepted", "Filled"])],
)
def test_no_future_receipt_in_one_way_evidence(cut, expected):
    req = _spot_order_request(as_of=cut, feedback_latency=10)
    ep = QuantBTEndpoint.event_driven(
        input_mode="orders",
        backend="rust",
        profile="audit",
        accounting_backend="native_currency_v1",
    )
    witness = capture_financial_execution(ep, req)
    evidence = financial_execution_evidence(
        witness,
        bindings=apf_bindings(),
        mode="observed_intent_execution",
        source_revisions=[
            dict(
                source_id="ag85-f02",
                revision="1",
                kind="fill",
                depends_on=[],
                independent=True,
            )
        ],
        artifact_refs=["ag85-f02-one-way"],
        currency_names=("0", "1"),
    )

    events = evidence.record.data["events"]
    assert [x["decision"] for x in events[:-1]] == expected
    assert all(x["available_at_ns"] <= cut for x in events)
    assert events[-1]["nav"] == witness.result.nav


@pytest.mark.parametrize("kind", ["fx", "mark"])
@pytest.mark.parametrize("economic,available", [(15, 15), (1, 15)])
def test_only_known_price_witnesses(kind, economic, available):
    def prices(value):
        px = FinancialPrice(value, economic, available, maximum_age_ns=100)
        req = FinancialReplayRequest(
            accounts=(0,),
            currencies=(FinancialCurrency("1"),) * 2,
            operations=(),
            opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),),
            instruments=(FinancialInstrument(0, "1"),),
            as_of=20,
            reporting_currency=0,
            fx=(
                FinancialPrice(1.0, 0, 0, maximum_age_ns=100),
                px if kind == "fx" else None,
            ),
            marks=(px if kind == "mark" else None,),
            retention="audit",
            observation_plan=FinancialObservationPlan(
                opening_at=0, grid_times=(5, 14, 15, 20), capture_events=True
            ),
        )
        out = QuantBTEndpoint.fill_replay(
            accounting_backend="native_currency_v1", report_level="audit"
        ).simulate(
            financial_request=FinancialAuditedReplayRequestV2.from_financial(req, audit_plan=_audit_plan())
        )
        b = out.observation_history.buffers
        for i, t in enumerate(b["clocks"][:, 0]):
            start, end = b["price_offsets"][i : i + 2]
            assert b["price_values"][start:end].tolist() == ([1.0] if t < 15 else [1.0, value])
            assert (b["price_clocks"][start:end, :2] <= t).all()
            assert b["nav"][i] == 1000

    prices(100.0)
    prices(999.0)
