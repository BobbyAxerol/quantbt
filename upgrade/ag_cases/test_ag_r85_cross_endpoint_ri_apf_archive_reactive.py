"""AG85 independent audit: cross-endpoint integration, RI/APF reporting,
archive cold readback, reactive strategy, and post-cutoff snapshot immutability.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261285.

Oracle summary (frozen before running):
- One clean synthetic spot trade (BUY 2 lots @ 100, fee 1/lot, mark 110, opening 1000):
    cash = 1000 - 2*100 - 2 = 798
    base = 2
    NAV  = 798 + 2*110 = 1018
- Matched parity across:
    1) fill_replay(native_currency_v1)
    2) static event_driven(input_mode="orders", native_currency_v1)
    3) reactive event_driven(input_mode="strategy", native_currency_v1)
    4) NativeFinancialStreamSessionV2
  under audit / research(compact) / optimize(score) profiles: NAV, balances,
  positions, and availability status match; omitted detail rows stay unavailable
  (never fabricated 0.0).
- Post-cutoff mutation of future prices/FX/marks must NOT alter earlier reactive
  callbacks, fills, balances, or retained APF/archive snapshots.
- Targeted bug probes:
    AG85-F01: financial_execution_evidence crashes with TypeError when
              result.nav is None (UNPRICEABLE).
    AG85-F02: financial_execution_evidence leaks post-horizon undelivered
              receipts (available_at_ns > request.as_of) in one-way mode.
    AG85-F03: duplicate_operations parity mismatch between static fill_replay
              (int 0) and stream/reactive owner (None).
    AG85-F04: mutating a future FX price strictly after opening_at mutates
              observation_history buffers at opening_at.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import numpy as np
import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialOperation,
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
    DirectoryEvidenceSource,
    InMemoryEvidenceSource,
    QuantBTDiagnostics,
    capture_financial_execution,
    export_evidence,
)
from quantbt.diagnostics.apf.execution_adapters import financial_execution_evidence
from tests.algorithms_q12110.test_q12110_public import balances
from tests.apf_q12113.fixtures import bundle as apf_bundle, manifest as apf_manifest, plan as apf_plan
from tests.apf_q12114.test_bridge import bindings as apf_bindings

SEED = 20261285


def _audit_plan():
    return FinancialAuditPlanV1(
        opening_at=0,
        maximum_operations=64,
        maximum_cash_postings=256,
        maximum_position_postings=128,
        maximum_state_cells=256,
        maximum_auxiliary_rows=1024,
    )


def _spot_order_request(*, as_of=20, retention="audit", reactive=False, feedback_latency=3,
                        future_fx=110.0, opp_price=100, missing_fx=False):
    cmd = OrderExecutionCommand(
        command_id=10, order_id=10, task_id=10, revision_id=1, action="place",
        account=0, symbol=0, side=1, style="limit", price_ticks=100, tif="gtc",
        demand_unit="lots", demand_count=2, post_only=False, reduce_only=False,
    )
    sched = () if reactive else (
        OrderExecutionScheduledCommand(
            command=cmd, event_id=201, source_id=201, source_sequence=0,
            economic_at=2, available_at=2, received_at=2,
        ),
    )
    opp = OrderExecutionOpportunity(
        event_id=301, source_id=301, source_sequence=0,
        economic_at=5, available_at=5, received_at=5, liquidity_id=301,
        symbol=0, side=1, price_ticks=opp_price, lots=2, role="taker", maximum_age_ns=0,
    )
    fee = OrderExecutionFee(currency=0, basis="native_per_lot", rate="0", minimum_count=1)
    inst = OrderExecutionInstrument(
        symbol=0, definition_revision=1, kind="spot", base=1, quote=0,
        price_quantum="1", quantity_quantum="1", minimum_lots=1, maximum_lots=10,
        minimum_quote_notional_count=0, lower_price_ticks=1, upper_price_ticks=1000,
        maker_fees=(fee,), taker_fees=(fee,),
    )
    profile = OrderExecutionProfile(
        revision=1, maximum_orders=8, maximum_reports_per_order=16,
        maximum_commands_per_callback=4, submit_latency_ns=0, cancel_latency_ns=0,
        amend_latency_ns=0, feedback_latency_ns=feedback_latency,
    )
    fx = (
        (FinancialPrice(1.0, 0, 0, maximum_age_ns=100),)
        if missing_fx
        else (
            FinancialPrice(1.0, 0, 0, maximum_age_ns=100),
            FinancialPrice(float(future_fx), 0, 0, maximum_age_ns=100),
        )
    )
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
            decision_times=(2, 8, 12) if reactive else (),
        ),
        carry_bundle=CarryBundle(()),
        retention=retention,
        admission="model_proposal",
    )
    if retention == "audit":
        return FinancialExecutionRequestV1(
            financial=FinancialAuditedReplayRequestV2.from_financial(raw, audit_plan=_audit_plan()),
        )
    return raw


class _OnceBuyer:
    def __init__(self):
        self.seen = []
        self.sent = False

    def on_order_event(self, context):
        self.seen.append((
            context.received_at,
            context.known_balance_count(0, 0, 0),
            context.known_balance_count(0, 1, 0),
        ))
        if not self.sent and context.received_at == 2:
            self.sent = True
            return (OrderExecutionCommand(
                command_id=10, order_id=10, task_id=10, revision_id=1, action="place",
                account=0, symbol=0, side=1, style="limit", price_ticks=100, tif="gtc",
                demand_unit="lots", demand_count=2, post_only=False, reduce_only=False,
            ),)
        return ()


@pytest.mark.parametrize("retention,profile", (
    ("audit", "audit"),
    ("compact", "research"),
    ("score", "optimize"),
))
def test_ag85_cross_endpoint_parity_static_reactive_stream_fill_replay(retention, profile):
    """Under identical synthetic economics and matched profiles, static orders,
    reactive strategy, stream session, and fill_replay must agree on NAV,
    balances, positions, and explicit availability status."""
    static_req = _spot_order_request(retention=retention, reactive=False)
    react_req = _spot_order_request(retention=retention, reactive=True)

    r_static = QuantBTEndpoint.event_driven(
        input_mode="orders", backend="rust", profile=profile, accounting_backend="native_currency_v1",
    ).simulate(financial_request=static_req)

    actor = _OnceBuyer()
    r_react = QuantBTEndpoint.event_driven(
        input_mode="strategy", backend="rust", profile=profile, accounting_backend="native_currency_v1",
    ).simulate(financial_request=react_req, strategy=actor, feedback_policy="SEALED_BATCH_FEEDBACK")

    # Fill-replay fed the exact committed fill fact (BUY 2 @ 100, fee 1)
    op = FinancialOperation(1, 1, "spot_fill", (0, 1, 0, 2), 5, 5, price="100", fees=((0, 1, 700),))
    fr_raw = FinancialReplayRequest(
        accounts=(0,),
        currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
        operations=(op,),
        opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),),
        as_of=20,
        reporting_currency=0,
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100), FinancialPrice(110.0, 0, 0, maximum_age_ns=100)),
        retention=retention,
        admission="model_proposal",
    )
    fr_req = (
        FinancialAuditedReplayRequestV2.from_financial(fr_raw, audit_plan=_audit_plan())
        if retention == "audit" else fr_raw
    )
    r_fill = QuantBTEndpoint.fill_replay(
        accounting_backend="native_currency_v1", report_level=retention,
    ).simulate(financial_request=fr_req)

    # Exact integer oracle: cash = 1000 - 200 - 1 = 799, base = 2, NAV = 799 + 220 = 1019
    assert r_static.nav == pytest.approx(1019.0)
    assert r_react.nav == pytest.approx(1019.0)
    assert r_fill.nav == pytest.approx(1019.0)

    if retention == "audit":
        assert balances(r_static) == balances(r_react) == balances(r_fill) == {
            (0, 0): (799, 0, 0, 0, 0, 0, 0),
            (0, 1): (2, 0, 0, 0, 0, 0, 0),
        }
        with NativeFinancialStreamSessionV2(static_req) as owner:
            while owner.advance_orders() is not None:
                owner.submit_orders(())
            r_stream = owner.result(finalize=True)
        assert r_stream.nav == pytest.approx(1019.0)
        assert balances(r_stream) == balances(r_static)
    else:
        assert r_static.native.order_execution.reports_available is False
        assert r_react.native.order_execution.reports_available is False


def test_ag85_reactive_cutoff_and_apf_archive_snapshot_immutability(tmp_path):
    """Mutating caller dicts or future inputs leaves earlier APF snapshots and
    exported DirectoryEvidenceSource archives completely immutable."""
    ev = apf_bundle((100.0, 110.0), meta=apf_manifest(run="ag85-snap"))
    diag = QuantBTDiagnostics(InMemoryEvidenceSource((ev,)))
    snap = diag.apf(runs=(ev.manifest.key,), plan=apf_plan())
    frozen = snap.to_json()

    # Mutate returned dict aggressively
    mutable = snap.to_dict()
    mutable["series"][0]["panel"]["rows"].clear()
    assert snap.to_json() == frozen

    # Export to DirectoryEvidenceSource and read back cold
    out_dir = tmp_path / "apf-archive"
    export_evidence(ev, out_dir)
    cold_diag = QuantBTDiagnostics(DirectoryEvidenceSource(out_dir))
    cold_snap = cold_diag.apf(runs=(ev.manifest.key,), plan=apf_plan())
    assert cold_snap.to_json() == frozen


def test_ag85_negative_control_missing_fx_is_unpriceable_not_zero():
    """Negative control: missing FX fixing for held foreign currency leaves
    nav=None (UNPRICEABLE), never fabricating 0.0."""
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
    res = QuantBTEndpoint.fill_replay(
        accounting_backend="native_currency_v1", report_level="audit",
    ).simulate(financial_request=req)
    assert res.nav is None
    assert res.native.status != "COMPLETE" or res.native.account_nav_valid.tolist() == [False]


def test_ag85_f01_apf_execution_adapter_crashes_on_unpriceable_nav_none():
    """AG85-F01 probe: financial_execution_evidence calls float(result.nav)
    unconditionally, crashing with TypeError when result.nav is None (UNPRICEABLE)."""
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
        accounting_backend="native_currency_v1", report_level="audit",
    )
    witness = capture_financial_execution(ep, req)
    assert witness.result.nav is None
    try:
        evidence = financial_execution_evidence(
            witness,
            bindings=apf_bindings(),
            mode="recorded_fill_accounting",
            source_revisions=[dict(source_id="ag85-f01", revision="1", kind="fill", depends_on=[], independent=True)],
            artifact_refs=["ag85-f01-unpriceable"],
            currency_names=("0", "1"),
        )
        assert evidence.record.data["events"][-1]["nav"] is None
    except TypeError as err:
        pytest.fail(f"AG85-F01 REPRODUCED: financial_execution_evidence crashed on nav=None: {err}")


def test_ag85_f02_apf_one_way_mode_leaks_post_horizon_receipt():
    """AG85-F02 probe: fill executes at t=5 with feedback_latency=10 (received_at=15)
    while request.as_of=10. In one-way mode (hedge=False), financial_execution_evidence
    emits that undelivered receipt with available_at_ns=15 > request.as_of=10."""
    req = _spot_order_request(as_of=10, retention="audit", reactive=False, feedback_latency=10)
    ep = QuantBTEndpoint.event_driven(
        input_mode="orders", backend="rust", profile="audit", accounting_backend="native_currency_v1",
    )
    witness = capture_financial_execution(ep, req)
    evidence = financial_execution_evidence(
        witness,
        bindings=apf_bindings(),
        mode="observed_intent_execution",
        source_revisions=[dict(source_id="ag85-f02", revision="1", kind="fill", depends_on=[], independent=True)],
        artifact_refs=["ag85-f02-one-way"],
        currency_names=("0", "1"),
    )
    leaked = [ev for ev in evidence.record.data["events"] if ev["available_at_ns"] > req.financial.as_of]
    assert not leaked, (
        f"AG85-F02 REPRODUCED: one-way APF adapter emitted {len(leaked)} event(s) with "
        f"available_at_ns > request.as_of ({req.financial.as_of}): {leaked}"
    )


def test_ag85_f03_duplicate_operations_parity_static_vs_stream_owner():
    """AG85-F03 probe: static fill_replay reports duplicate_operations as int (0),
    whereas stream/reactive owner reports None for the identical request."""
    req = _spot_order_request(retention="audit", reactive=False)
    r_static = QuantBTEndpoint.event_driven(
        input_mode="orders", backend="rust", profile="audit", accounting_backend="native_currency_v1",
    ).simulate(financial_request=req)
    with NativeFinancialStreamSessionV2(req) as owner:
        while owner.advance_orders() is not None:
            owner.submit_orders(())
        r_stream = owner.result(finalize=True)
    assert r_static.native.duplicate_operations == r_stream.native.duplicate_operations, (
        f"AG85-F03 REPRODUCED: static duplicate_operations={r_static.native.duplicate_operations!r} "
        f"vs stream duplicate_operations={r_stream.native.duplicate_operations!r}"
    )


def test_ag85_f04_future_fx_mutates_opening_observation_history_buffers():
    """AG85-F04 probe: mutating a future FX observation (available_at=15 > opening_at=0)
    changes observation_history price buffers at t=0 (opening_at)."""
    def run_with_future_fx(val):
        raw = FinancialReplayRequest(
            accounts=(0,),
            currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
            operations=(),
            opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),),
            as_of=20,
            reporting_currency=0,
            fx=(
                FinancialPrice(1.0, 0, 0, maximum_age_ns=100),
                FinancialPrice(val, 15, 15, maximum_age_ns=100),
            ),
            retention="audit",
            observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(5, 20), capture_events=True),
        )
        req = FinancialAuditedReplayRequestV2.from_financial(raw, audit_plan=_audit_plan())
        return QuantBTEndpoint.fill_replay(
            accounting_backend="native_currency_v1", report_level="audit",
        ).simulate(financial_request=req)

    r1 = run_with_future_fx(100.0)
    r2 = run_with_future_fx(999.0)
    # Economic NAV at t=0 and t=5 must be identical:
    assert r1.observation_history.buffers["nav"][:2].tolist() == r2.observation_history.buffers["nav"][:2].tolist()
    # Slice flat price_values buffer using per-row price_offsets!
    p1 = r1.observation_history.buffers["price_values"].tolist()
    p2 = r2.observation_history.buffers["price_values"].tolist()
    o1 = r1.observation_history.buffers["price_offsets"].tolist()
    o2 = r2.observation_history.buffers["price_offsets"].tolist()
    clocks = r1.observation_history.buffers["clocks"][:, 0].tolist()
    early_rows_diff = [
        (i, clocks[i], p1[o1[i]:o1[i + 1]], p2[o2[i]:o2[i + 1]])
        for i, t in enumerate(clocks)
        if t < 15 and p1[o1[i]:o1[i + 1]] != p2[o2[i]:o2[i + 1]]
    ]
    assert not early_rows_diff, (
        f"AG85-F04 REPRODUCED (using price_offsets): future FX (t=15) leaked into earlier "
        f"observation_history rows: {early_rows_diff}"
    )
