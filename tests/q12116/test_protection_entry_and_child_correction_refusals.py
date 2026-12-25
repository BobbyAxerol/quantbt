"""AG-R003 (Hypotheses #2/#3 closure): Entry and child fill corrections refused pre-mutation.

Answers Claude's 09:15:50Z REVIEW point (3) directly:
  - On the public `RecordedAlgorithmOrderBundleV2` route (the only public route that
    accepts caller-supplied order fills alongside an `ActualFillBracket`), editing or
    canceling a fill of EITHER the entry parent OR a protective exit child via
    `report_revision > 0` / `previous_report_id` is rejected pre-mutation by
    `order_recorded_algorithms.py:54-68`.
  - Supplying a competing raw `FinancialOperation(kind="correction" | "position_fill"
    | "spot_fill")` alongside `RecordedAlgorithmOrderBundleV2` is rejected
    pre-mutation by `order_recorded_algorithms.py:88-90`.
  - Therefore Hypotheses #2 (downward entry revision shrinking `protected_fills < released`
    on `protection_rights.rs:133`) and #3 (upward entry revision inside `protection.rs:467`)
    are UNREACHABLE via any supported public route today; `protection_rights.rs` and
    `protection.rs` are intentionally left unchanged.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_recorded import OrderExecutionRecordedReport
from tests.q12116 import test_fill_anchored_bracket_contract as fixture
from tests.q12116.test_recorded_algorithm_contract import bundle, report


@pytest.mark.parametrize("role,order_id", (("entry_parent", 100), ("protective_child", 101)))
def test_recorded_algorithm_v2_refuses_entry_and_child_fill_revision(role, order_id):
    op = FinancialOperation(
        operation_id=30, source_event_id=1, kind="position_fill",
        payload=(0, 0, 3 if role == "entry_parent" else -3),
        price="100", economic_at=20, available_at=21,
    )
    corr_op = FinancialOperation(
        operation_id=31, source_event_id=1, kind="correction",
        payload=(30,), economic_at=21, available_at=22, revision=1,
        replacement=replace(op, revision=1, available_at=22),
    )
    revised = report(
        order_id=order_id,
        report_id=18,
        report_revision=1,
        previous_report_id=17,
        economic_at=21,
        available_at=22,
        received_at=23,
        operation=corr_op,
    )
    with pytest.raises(ValueError, match="recorded algorithm v2 does not support report corrections"):
        bundle(recorded_reports=(revised,))


@pytest.mark.parametrize("kind", ("correction", "position_fill", "spot_fill"))
def test_recorded_algorithm_v2_refuses_competing_raw_fill_or_correction_op(kind):
    b = bundle()
    base_req = fixture.request(b)
    if kind == "correction":
        orig = FinancialOperation(
            operation_id=700, source_event_id=700, kind="position_fill",
            payload=(0, 0, -2), price="100", economic_at=25, available_at=25,
        )
        op = FinancialOperation(
            operation_id=701, source_event_id=700, kind="correction",
            payload=(700,), economic_at=26, available_at=26, revision=1,
            replacement=replace(orig, revision=1, available_at=26, payload=(0, 0, 0)),
        )
    elif kind == "position_fill":
        op = FinancialOperation(
            operation_id=700, source_event_id=700, kind="position_fill",
            payload=(0, 0, -2), price="100", economic_at=25, available_at=25,
        )
    else:
        op = FinancialOperation(
            operation_id=700, source_event_id=700, kind="spot_fill",
            payload=(0, 0, 1, 2), price="100", economic_at=25, available_at=25,
        )
    with pytest.raises(ValueError, match="recorded algorithm v2 requires recorded_reports as the sole fill authority"):
        FinancialExecutionRequestV1(financial=replace(base_req, operations=(op,)))


def test_unrevised_recorded_algorithm_v2_request_control_is_accepted():
    b = bundle()
    req = FinancialExecutionRequestV1(financial=fixture.request(b))
    assert isinstance(req.financial.order_bundle.recorded_reports[0], OrderExecutionRecordedReport)
    assert req.financial.operations == ()


@pytest.mark.parametrize("target", ("entry_fill", "protective_child_fill"))
@pytest.mark.parametrize("delta_lots", (-2, 2))
def test_modeled_algorithm_raw_correction_targeting_generated_fill_is_refused(target, delta_lots):
    """Modeled (non-recorded) ExecutionAlgorithmBundle with order_raw_correction_authority_v1:
    a raw correction targeting an engine-generated entry or protective exit operation_id
    MUST be refused before mutating cash, lots, or protection rights."""
    from tests.algorithms_q12110.test_q12110_public import reports
    from tests.q12116.protected_tape import run, tape

    base = tape(1, "native", cut=60)
    baseline = run(base)
    fill_ops = [
        r for r in baseline.financial_audit_page("account.operations", 0)["rows"]
        if r["kind"] == "PositionFill"
    ]
    assert len(fill_ops) == 2
    op_row = fill_ops[0] if target == "entry_fill" else fill_ops[1]
    op_id = int(op_row["operation_id"])
    orig_lots = int(op_row["lots"])
    new_lots = orig_lots + delta_lots
    repl = FinancialOperation(
        op_id, op_id, "position_fill", (0, 0, new_lots),
        int(op_row["economic_at"]), 20, revision=1, price=str(op_row["price"]),
    )
    corr = FinancialOperation(
        900, op_id, "correction", (op_id,), 20, 20, revision=1, replacement=repl,
    )
    caps = tuple(sorted({*base.handshake.required_capabilities, "order_raw_correction_authority_v1"}))
    bad = replace(
        base,
        handshake=replace(base.handshake, required_capabilities=caps),
        financial=replace(base.financial, operations=(corr,)),
    )
    with pytest.raises(ValueError, match="intrudes into reserved namespace"):
        run(bad)
