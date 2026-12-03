"""Source controls only; authored getters are not executed native accounts."""

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.contracts.compatibility import BoundaryHandshakeV1
from quantbt.core.financial_carry_trace_count import (
    CAPABILITY,
    retained_carry_trace_rows,
)
from quantbt.core.financial_outcome_source import build_financial_outcome_source
from quantbt.core.financial_outcomes import produce_financial_outcomes
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable

from .financial_funded_report_fixture import make_funded_case, no_financial_runtime


def test_mixed_order_dispatch_reproduces_old_counter_failure_without_a_new_grant():
    case = make_funded_case("ORDER_DEBIT")
    case.native.carry_visited = 18
    assert len(case.native.carry_trace) == 18
    with pytest.raises(OutcomeUnavailable, match="complete native nine-column"):
        build_financial_outcome_source(case.result)


@pytest.mark.parametrize(
    "name", ["LONG_DEBIT", "ORDER_DEBIT", "PAID_ZERO", "PARTIAL", "LATE_PAY"]
)
def test_explicit_native_trace_population_does_not_change_money_or_source_identity(
    name,
):
    case = make_funded_case(name)
    baseline = build_financial_outcome_source(case.result)
    expected = produce_financial_outcomes(case.result, baseline)
    count = case.native.carry_visited
    case.native.carry_visited = 18 + count
    case.native.carry_trace_rows_v1 = count
    source = build_financial_outcome_source(case.result)
    actual = produce_financial_outcomes(case.result, source)
    assert source == baseline
    assert source.chronology.visited == count
    assert actual == expected
    assert case.native.carry_visited == 18 + count


@pytest.mark.parametrize("value", [True, False, -1, 19, 2.0, "2", None])
def test_bad_native_trace_counter_never_falls_back_to_array_length(value):
    case = make_funded_case()
    case.native.carry_visited = 18
    case.native.carry_trace_rows_v1 = value
    with pytest.raises(OutcomeInvalid, match="retained carry trace row count"):
        build_financial_outcome_source(case.result)


@pytest.mark.parametrize("count", [0, 1, 3])
def test_truncated_or_extra_buffer_is_not_complete_with_a_counter(count):
    case = make_funded_case()
    case.native.carry_visited = 18
    case.native.carry_trace_rows_v1 = count
    with pytest.raises(OutcomeUnavailable, match="complete native nine-column"):
        build_financial_outcome_source(case.result)


def test_native_total_remains_an_independent_exact_counter():
    for total in (True, -1, 18.0):
        with pytest.raises(OutcomeInvalid, match="carry visited"):
            retained_carry_trace_rows(
                SimpleNamespace(carry_visited=total, carry_trace_rows_v1=2)
            )
    with pytest.raises(OutcomeUnavailable, match="visited count is not retained"):
        retained_carry_trace_rows(SimpleNamespace(carry_trace_rows_v1=2))


def test_old_static_count_and_explicit_zero_are_not_missing():
    assert retained_carry_trace_rows(SimpleNamespace(carry_visited=2)) == 2
    assert (
        retained_carry_trace_rows(
            SimpleNamespace(carry_visited=18, carry_trace_rows_v1=0)
        )
        == 0
    )


def test_new_output_capability_is_explicit_and_old_reader_fails_before_execution():
    case = make_funded_case()
    old = FinancialExecutionRequestV1(financial=case.request)
    assert CAPABILITY not in old.handshake.required_capabilities
    requested = replace(
        old.handshake,
        required_capabilities=old.handshake.required_capabilities + (CAPABILITY,),
    )
    FinancialExecutionRequestV1(
        financial=case.request, handshake=requested
    ).validate_components()
    with pytest.raises(ContractError, match="MISSING_NATIVE_CAPABILITY"):
        requested.require_reader(old.handshake)
    assert requested.require_reader(requested) == requested.fingerprint


def test_native_count_is_sampled_before_flat_export_not_derived_by_python():
    root = Path(__file__).resolve().parents[2]
    text = (root / "rust/native_event/src/financial_output.rs").read_text()
    assert "pub carry_trace_rows_v1: usize" in text
    compact = "".join(text.split())
    assert compact.index("self.carry_trace_rows_v1=report.trace.len();") < compact.index(
        "forrowinreport.trace{"
    )
    assert (
        '"financial_carry_trace_rows_v1"'
        in (root / "rust/native_event/src/financial_transport.rs").read_text()
    )
