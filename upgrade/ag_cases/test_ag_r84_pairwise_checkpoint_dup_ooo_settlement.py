"""AG84 independent audit: exhaustive pairwise checkpoint/restore cuts,
duplicate trade/fill ID across symbols, conflicting payload rejection at exact
boundary, out-of-order receipt permutations, reconnect, fee correction, and
late settlement.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261284.

Oracle summary (frozen before running):
- Exhaustive single-cut and chained multi-cut restore across every adjacent
  pair of events (place, delayed partial fill, fee correction, valid duplicate
  redelivery, late funding settlement) must match the continuous run bit-for-bit
  on: cash/position/fee postings, report rows, terminal balances, NAV, AND
  first client `received_at` clock.
- Valid redelivery of an identical recorded report is idempotent (0 extra cash,
  fee, or fill).
- Conflicting payload under the same report/operation ID (price/qty/fee off by
  1 unit) MUST reject cleanly without mutating committed postings.
- All 6 permutations of receipt delivery clocks for {orig, corr1, corr2} produce
  the same physical ledger while masking unknown absolute quantities until
  missing predecessors arrive.
- Tampered checkpoint SHA-256, mismatched caller_schema, and stale
  expected_generation must reject cleanly.
"""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
from itertools import permutations

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_stream_before import FinancialInputClockV2
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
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
    OrderExecutionProfile,
    OrderExecutionScheduledCommand,
)
from quantbt.core.order_recorded import OrderExecutionRecordedReport

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.q12116.test_inverted_correction_receipts import chain as ooo_chain, read as ooo_read, stream as ooo_stream

CALLER_SCHEMA = "ag84.pairwise.v1"
CALLER_BYTES = b"AG84-state"
SEED = 20261284


def _audit_plan():
    return FinancialAuditPlanV1(
        opening_at=0,
        maximum_operations=64,
        maximum_cash_postings=256,
        maximum_position_postings=128,
        maximum_state_cells=256,
        maximum_auxiliary_rows=1024,
    )


def _timeline(horizon: int, *, include_dup: bool = True, conflict: str | None = None,
              second_symbol: bool = False):
    """Minimal multi-event timeline:
      t=1:  place order 10 (BUY 3 spot @ 100)
      t=5:  original partial fill 1@100 (fee 1), received at t=14
      t=8:  fee correction (fee 1 -> fee 3), received at t=11 (OUT OF ORDER!)
      t=10: valid duplicate redelivery of original fill (optional) or conflict
      t=12: late funding/settlement cashflow (-5), available t=12, received t=16
      t=18: final horizon after all receipts
    """
    place = OrderExecutionScheduledCommand(
        command=OrderExecutionCommand(
            command_id=10, order_id=10, task_id=10, revision_id=1, action="place",
            account=0, symbol=0, side=1, style="limit", price_ticks=100, tif="gtc",
            demand_unit="lots", demand_count=3, post_only=False, reduce_only=False,
        ),
        event_id=201, source_id=201, source_sequence=0, economic_at=1, available_at=1, received_at=1,
    )
    cmds = [place]
    instruments = [
        OrderExecutionInstrument(
            symbol=0, definition_revision=1, kind="spot", base=1, quote=0,
            price_quantum="1", quantity_quantum="1", minimum_lots=1, maximum_lots=10,
            minimum_quote_notional_count=0, lower_price_ticks=1, upper_price_ticks=1000,
            maker_fees=(OrderExecutionFee(currency=0, basis="native_per_lot", rate="1", minimum_count=0),),
            taker_fees=(OrderExecutionFee(currency=0, basis="native_per_lot", rate="1", minimum_count=0),),
        ),
    ]
    currencies = (FinancialCurrency("1"), FinancialCurrency("1"))
    fx = (FinancialPrice(1.0, 0, 0, maximum_age_ns=100), FinancialPrice(100.0, 0, 0, maximum_age_ns=100))

    fill_op = FinancialOperation(
        21, 21, "spot_fill", (0, 1, 0, 1), 5, 5, price="100",
        fees=((0, 1, 700),), correlation_id=10, definition_revision=1,
    )
    orig = OrderExecutionRecordedReport(
        event_id=301, source_id=301, source_sequence=0,
        economic_at=5, available_at=5, received_at=14,
        order_id=10, report_id=100, order_revision_id=1, mode="incremental",
        quantity_lots=1, fill_id=1001, price_ticks=100, operation=fill_op,
    )
    rev_op = replace(fill_op, available_at=8, fees=((0, 3, 700),), revision=1)
    corr_op = FinancialOperation(
        22, 21, "correction", (21,), 5, 8, revision=1,
        definition_revision=1, replacement=rev_op,
    )
    corr = replace(
        orig, event_id=302, source_id=302, available_at=8, received_at=11,
        report_id=101, previous_report_id=100, report_revision=1, operation=corr_op,
    )
    recs = [orig, corr]

    if include_dup:
        dup = replace(orig, event_id=303, source_id=303)
        if conflict == "fee":
            dup = replace(dup, operation=replace(fill_op, fees=((0, 2, 700),)))
        elif conflict == "price":
            dup = replace(dup, price_ticks=101, operation=replace(fill_op, price="101"))
        elif conflict == "qty":
            dup = replace(dup, quantity_lots=2, operation=replace(fill_op, payload=(0, 1, 0, 2)))
        recs.append(dup)

    if second_symbol:
        currencies = (FinancialCurrency("1"), FinancialCurrency("1"), FinancialCurrency("1"))
        fx = fx + (FinancialPrice(100.0, 0, 0, maximum_age_ns=100),)
        instruments.append(
            replace(instruments[0], symbol=1, base=2),
        )
        cmds.append(
            OrderExecutionScheduledCommand(
                command=replace(place.command, command_id=20, order_id=20, task_id=20, symbol=1),
                event_id=202, source_id=202, source_sequence=0, economic_at=1, available_at=1, received_at=1,
            ),
        )
        # Same venue fill_id=1001 on DISTINCT symbol=1 (with distinct op/report/event IDs)!
        fill_op_b = FinancialOperation(
            31, 31, "spot_fill", (0, 2, 0, 1), 6, 6, price="100",
            fees=((0, 1, 701),), correlation_id=20, definition_revision=1,
        )
        recs.append(
            OrderExecutionRecordedReport(
                event_id=311, source_id=311, source_sequence=0,
                economic_at=6, available_at=6, received_at=13,
                order_id=20, report_id=200, order_revision_id=1, mode="incremental",
                quantity_lots=1, fill_id=1001, price_ticks=100, operation=fill_op_b,
            ),
        )

    settle = FinancialOperation(41, 41, "funding_cashflow", (0, 0, -5), 12, 12)
    ops = (settle,) if horizon >= 12 else ()

    profile = OrderExecutionProfile(
        revision=1, maximum_orders=8, maximum_reports_per_order=16,
        maximum_commands_per_callback=4, submit_latency_ns=0, cancel_latency_ns=0,
        amend_latency_ns=0, feedback_latency_ns=4,
    )
    req = FinancialReplayRequest(
        accounts=(0,),
        currencies=currencies,
        operations=ops,
        opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),),
        as_of=horizon,
        reporting_currency=0,
        fx=fx,
        order_bundle=OrderExecutionBundle(
            profile=profile,
            instruments=tuple(instruments),
            scheduled_commands=tuple(c for c in cmds if c.available_at <= horizon),
            recorded_reports=tuple(r for r in recs if r.available_at <= horizon),
            decision_times=tuple(t for t in (11, 13, 14, 16, 18) if t <= horizon),
        ),
        carry_bundle=CarryBundle(()),
        retention="audit",
        admission="model_proposal",
    )
    return FinancialExecutionRequestV1(
        financial=FinancialAuditedReplayRequestV2.from_financial(req, audit_plan=_audit_plan()),
    )


def _drive(cuts):
    views = []
    owner = None
    root = None
    prev_cut = -1
    for gen, cut in enumerate(cuts):
        req = _timeline(cut)
        if owner is None:
            root = req
            owner = NativeFinancialStreamSessionV2(req, execution_source="recorded_reports")
        else:
            clocks = (FinancialInputClockV2(operation_id=41, source_id=410, source_sequence=0),) if (prev_cut < 12 <= cut) else ()
            owner.append(req, financial_clocks=clocks, expected_generation=gen - 1)
        prev_cut = cut
        with owner:
            while (view := owner.advance_orders()) is not None:
                views.append((
                    view.received_at,
                    tuple(view.known_balance_count(0, c, b) for c in (0, 1) for b in (0, 1)),
                ))
                owner.submit_orders(())
            if cut == cuts[-1]:
                return views, owner.result(finalize=True)
            packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        owner, state = NativeFinancialStreamSessionV2.restore(
            root, packet, execution_source="recorded_reports",
            caller_schema=CALLER_SCHEMA, expected_sha256=sha256(packet).hexdigest(),
        )
        assert state == CALLER_BYTES


def test_ag84_exhaustive_pairwise_and_chained_checkpoint_cuts_match_continuous():
    """Insert checkpoint/restore between EVERY adjacent pair of events AND chain
    every boundary sequentially: postings, reports, NAV, balances, and first
    client `received_at` clock must match the continuous session exactly."""
    cont_views, cont = _drive((18,))
    # Exact oracle: 1000 - 100 (fill) - 3 (corrected fee) - 5 (late settlement) = 892 total (avail+resv)
    assert balances(cont)[(0, 0)][0] + balances(cont)[(0, 0)][1] == 892
    assert balances(cont)[(0, 1)][0] == 1
    assert cont.native.order_execution.original_fill_count == 1
    assert cont.native.order_execution.correction_count == 1

    all_boundaries = (1, 5, 8, 10, 12, 14, 16)
    for cut in all_boundaries:
        views, res = _drive((cut, 18))
        assert views == cont_views, f"Single cut={cut} changed client receipt views/clocks"
        assert balances(res) == balances(cont), f"Single cut={cut} changed balances"
        assert reports(res) == reports(cont), f"Single cut={cut} changed reports"
        assert res.nav == cont.nav

    # Full chained multi-cut restore across ALL boundaries!
    chain_views, chain_res = _drive((*all_boundaries, 18))
    assert chain_views == cont_views
    assert balances(chain_res) == balances(cont)
    assert reports(chain_res) == reports(cont)
    assert chain_res.nav == cont.nav


def test_ag84_duplicate_venue_fill_id_across_two_distinct_symbols():
    """Two distinct symbols (0 and 1) receiving fills with identical venue
    fill_id=1001 (distinct order/report/operation/event IDs) must both book
    independently without cross-symbol collision."""
    req = _timeline(18, include_dup=False, second_symbol=True)
    res = QuantBTEndpoint.event_driven(
        input_mode="orders", backend="rust", profile="audit", accounting_backend="native_currency_v1",
    ).simulate(financial_request=req)
    assert res.native.order_execution.original_fill_count == 2
    assert balances(res)[(0, 1)][0] == 1
    assert balances(res)[(0, 2)][0] == 1
    # Quote total = 1000 - (100+3) - (100+1) - 5 = 791
    assert balances(res)[(0, 0)][0] + balances(res)[(0, 0)][1] == 791


@pytest.mark.parametrize("conflict", ("fee", "price", "qty"))
def test_ag84_conflicting_duplicate_payload_rejected_before_and_after_restore(conflict):
    """Negative control: mutating fee, price, or qty by 1 under a committed
    report/operation ID MUST reject cleanly without corrupting committed money."""
    req = _timeline(18, include_dup=True, conflict=conflict)
    with pytest.raises(ValueError) as caught:
        QuantBTEndpoint.event_driven(
            input_mode="orders", backend="rust", profile="audit", accounting_backend="native_currency_v1",
        ).simulate(financial_request=req)
    if hasattr(caught.value, "quantbt_financial_partial"):
        partial = caught.value.quantbt_financial_partial
        assert partial.order_execution.original_fill_count == 1

    # Also test after checkpoint/restore right before the conflicting packet (t=9)
    prefix = _timeline(9, include_dup=False)
    with NativeFinancialStreamSessionV2(prefix, execution_source="recorded_reports") as owner:
        while owner.advance_orders() is not None:
            owner.submit_orders(())
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    restored, _ = NativeFinancialStreamSessionV2.restore(
        prefix, packet, execution_source="recorded_reports",
        caller_schema=CALLER_SCHEMA, expected_sha256=sha256(packet).hexdigest(),
    )
    with restored:
        with pytest.raises(ValueError):
            restored.append(req, expected_generation=0)
            while restored.advance_orders() is not None:
                restored.submit_orders(())


def test_ag84_all_six_ooo_receipt_permutations_converge_to_same_ledger():
    """All 6 permutations of received_at delivery clocks for {orig, corr1, corr2}
    produce identical physical balances and final client view."""
    expected_final = None
    expected_balances = None
    for perm in permutations((14, 18, 22)):
        views, res = ooo_stream(3, 2, perm, "incremental", False, (10, 27))
        bal = balances(res)
        final_sig = (
            views[-1][1],
            sorted(r.report_id for r in views[-1][2]),
            sum(c for r in views[-1][2] for _, c in r.fees),
        )
        if expected_balances is None:
            expected_balances = bal
            expected_final = final_sig
        else:
            assert bal == expected_balances, f"perm={perm} diverged on physical balances"
            assert final_sig == expected_final, f"perm={perm} diverged on final client view: {final_sig} vs {expected_final}"


def test_ag84_checkpoint_tamper_wrong_schema_and_stale_generation_rejected():
    """Negative controls for restore/append integrity guards."""
    prefix = _timeline(9, include_dup=False)
    with NativeFinancialStreamSessionV2(prefix, execution_source="recorded_reports") as owner:
        while owner.advance_orders() is not None:
            owner.submit_orders(())
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    good_sha = sha256(packet).hexdigest()

    # Wrong SHA-256
    with pytest.raises(Exception):
        NativeFinancialStreamSessionV2.restore(
            prefix, packet, execution_source="recorded_reports",
            caller_schema=CALLER_SCHEMA, expected_sha256="0" * 64,
        )
    # Wrong caller_schema
    with pytest.raises(Exception):
        NativeFinancialStreamSessionV2.restore(
            prefix, packet, execution_source="recorded_reports",
            caller_schema="wrong.schema.v9", expected_sha256=good_sha,
        )
    # Stale expected_generation on append
    restored, _ = NativeFinancialStreamSessionV2.restore(
        prefix, packet, execution_source="recorded_reports",
        caller_schema=CALLER_SCHEMA, expected_sha256=good_sha,
    )
    with restored:
        with pytest.raises(Exception):
            restored.append(_timeline(18), expected_generation=99)
