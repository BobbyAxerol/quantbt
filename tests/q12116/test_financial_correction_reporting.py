"""Synthetic before-bound public report fixtures, not executed accounts."""

from copy import deepcopy
import json
import pickle

import pytest

from quantbt.backends._financial_outcome_reporting import (
    financial_completed_outcome_metrics,
)
from quantbt.backends.financial_replay_adapter import adapt_native_financial_result
from quantbt.core.financial_audit import (
    FinancialAuditPlanV1,
    FinancialAuditedReplayRequestV2,
)
from quantbt.core.financial_execution_binding import prepare_financial_binding
from quantbt.core.financial_outcome_source import build_financial_outcome_source
from quantbt.core.financial_outcomes import produce_financial_outcomes
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)

from .financial_outcome_report_fixture import SyntheticNativeDouble
from .test_financial_correction_attribution import _fixture


def _case(*, bound=True):
    header, rows = _fixture()
    header["sections"] = {name: len(values) for name, values in rows.items()}

    def operation(row):
        correction = row["kind"] == "Correction"
        return FinancialOperation(
            operation_id=row["operation_id"],
            source_event_id=row["source_event_id"],
            kind="correction" if correction else "position_fill",
            payload=(row["target"],)
            if correction
            else (row["account"], row["instrument"], row["lots"]),
            economic_at=row["economic_at"],
            available_at=row["available_at"],
            price="0" if correction else row["price"],
            revision=row["revision"],
            replacement=operation(rows["account.operations"][row["replacement_row"]])
            if correction
            else None,
            fees=tuple(
                (fee["currency"], fee["count"], fee["source_id"])
                for fee in rows["account.fees"]
                if fee["operation_row"] == row["row"]
            ),
        )

    request = FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,),
            currencies=(FinancialCurrency("0.01"),),
            instruments=(FinancialInstrument(0, "1"),),
            operations=tuple(
                operation(row)
                for row in rows["account.operations"]
                if row["parent_row"] is None
            ),
            as_of=100,
            reporting_currency=0,
            fx=(FinancialPrice(1.0, 0, 0),),
            opening_balances=((0, 0, (100000, 0, 0, 0, 0, 0, 0)),),
            marks=(FinancialPrice(112.0, 100, 100),),
            retention="audit",
            profile_revision=7,
            maximum_operations=32,
        ),
        audit_plan=FinancialAuditPlanV1(
            opening_at=0,
            maximum_operations=100,
            maximum_cash_postings=200,
            maximum_position_postings=100,
            maximum_state_cells=1000,
            maximum_auxiliary_rows=1000,
        ),
    )
    before = prepare_financial_binding(request) if bound else None
    native = SyntheticNativeDouble(header, rows, [])
    return adapt_native_financial_result(request, native, execution_binding=before)


def test_same_quantity_revision_uses_official_shared_reducer():
    result = _case()
    source = build_financial_outcome_source(result)
    assert source.profile == "corrected_static_linear_position_episode_v1"
    produced = produce_financial_outcomes(result, source)
    assert produced.ledger.records[0].net_pnl == pytest.approx(15.88)
    assert produced.ledger.records[0].gross_pnl == 16
    assert produced.ledger.records[0].allocated_fee == pytest.approx(0.12)
    group = financial_completed_outcome_metrics(result)
    assert group["status"] == "available"
    values = {row["metric_id"]: row["value"] for row in group["metrics"]}
    assert values["reporting.closed_trade.closed_count"] == 1
    assert values["reporting.closed_trade.win_rate"] == 1
    assert values["reporting.closed_trade.net_pnl"] == pytest.approx(15.88)
    assert group["closed_action"]["status"] == "unavailable"
    assert json.loads(json.dumps(group, allow_nan=False)) == group


def test_copy_pickle_source_preserves_revision_and_immutable_old_view():
    result = _case()
    source = build_financial_outcome_source(result)
    original = source.pages.identity
    for value in (deepcopy(source), pickle.loads(pickle.dumps(source))):
        assert value.result_identity == source.result_identity
        assert produce_financial_outcomes(result, value).ledger.records[
            0
        ].net_pnl == pytest.approx(15.88)
    assert source.pages.identity == original


def test_unbound_correction_has_no_reporting_authority():
    group = financial_completed_outcome_metrics(_case(bound=False))
    assert group["status"] == "unavailable"


def test_changed_native_revision_content_is_invalid_not_new_view():
    result = _case()
    source = build_financial_outcome_source(result)
    result.native.rows["account.operations"][-1]["price"] = "103"
    from quantbt.core.outcome_source import OutcomeInvalid

    with pytest.raises(OutcomeInvalid):
        produce_financial_outcomes(result, source)
