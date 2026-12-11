"""Native counts to recorded outcomes, then the existing reporting contracts."""

from fractions import Fraction
import math

from ..metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from ..metrics.reporting.ledger_inputs import LedgerObservations, RecordedOutcome
from .financial_outcome_projection import project_recorded_financial_pages
from .financial_outcome_source import (
    FinancialOutcomeSourceV1,
    validate_financial_result,
    validate_financial_units,
    validate_financial_facts,
    validate_financial_profile,
)
from .outcome_source import OutcomeInvalid, OutcomeUnavailable


def _amount(count, quantum):
    if (
        type(count) not in (int, Fraction)
        or type(quantum) is not Fraction
        or quantum <= 0
    ):
        raise OutcomeInvalid(
            "exact financial count and positive rational quantum required"
        )
    exact = Fraction(count) * quantum
    try:
        value = float(exact)
    except (ValueError, OverflowError) as error:
        raise OutcomeUnavailable(
            "native financial amount cannot be represented by Reporting V1"
        ) from error
    if not math.isfinite(value) or exact and value == 0:
        raise OutcomeUnavailable(
            "nonfinite or nonzero-to-zero financial report conversion"
        )
    return value


def produce_financial_outcomes(result, source):
    funded = False
    correction = None
    from .financial_revision_source import FinancialRevisionSourceV1, validate_revision
    from .financial_funded_revision import FinancialFundedRevisionSourceV1, validate_funded_revision
    from .financial_funded_revision_clock import FinancialFundedRevisionSourceV2, validate_funded_revision_v2
    composed = type(source) in (FinancialFundedRevisionSourceV1,FinancialFundedRevisionSourceV2)
    revised = composed or type(source) is FinancialRevisionSourceV1
    if composed:
        validator=validate_funded_revision_v2 if type(source) is FinancialFundedRevisionSourceV2 else validate_funded_revision
        recorded,correction=validator(result,source)
        funded=True
        order=source.funded.base.profile=='order_linear_position_episode_v1'
        funding=dict(recorded.funding.episode_amounts)
    elif revised:
        recorded, correction = validate_revision(result, source)
        order, funding = source.base.profile == "order_linear_position_episode_v1", None
    elif type(source) is not FinancialOutcomeSourceV1:
        from .financial_funded_outcome_source import (
            FinancialFundedOutcomeSourceV1,
            validate_funded_native_facts,
        )

        funded = type(source) is FinancialFundedOutcomeSourceV1
        if not funded:
            raise OutcomeInvalid("typed native financial outcome source required")
    source.validate()
    if revised:
        pass
    elif funded:
        metadata = validate_funded_native_facts(result, source)
        order = source.base.profile == "order_linear_position_episode_v1"
        from .financial_funded_outcome_projection import project_funded_financial_pages

        recorded = project_funded_financial_pages(
            source.pages, source.chronology, reporting_currency=source.currency_id, clock=source.clock
        )
        funding = dict(recorded.funding.episode_amounts)
    else:
        metadata = validate_financial_result(result, source.binding)
        validate_financial_facts(result, source)
        validate_financial_units(metadata, source.pages, source.currency_id)
        validate_financial_profile(metadata, source)
        order = source.profile == "order_linear_position_episode_v1"
        funding = None
    if revised:
        pass
    elif not funded and order:
        from .financial_order_outcome_projection import project_order_financial_pages

        recorded = project_order_financial_pages(
            source.pages, reporting_currency=source.currency_id
        )
    elif not funded and source.profile == "corrected_static_linear_position_episode_v1":
        from .financial_correction_attribution import project_corrected_financial_pages

        recorded, correction = project_corrected_financial_pages(
            source.pages, reporting_currency=source.currency_id
        )
    elif not funded:
        recorded = project_recorded_financial_pages(
            source.pages, reporting_currency=source.currency_id
        )
    quantum = Fraction(recorded.quantum)
    initial = _amount(recorded.opening_available_count, quantum)
    if initial <= 0:
        raise OutcomeUnavailable(
            "Reporting V1 requires a positive observed scope-opening baseline"
        )
    rows = tuple(
        RecordedOutcome(
            trade_id=row.trade_id,
            symbol=f"instrument:{row.instrument}",
            side=row.side,
            currency=source.currency,
            closed_at_ns=row.closed_at_ns,
            close_sequence=row.close_sequence,
            opened_at_ns=row.opened_at_ns,
            net_pnl=_amount(
                row.net_count + funding[row.trade_id] if funded else row.net_count,
                quantum,
            ),
            gross_pnl=_amount(row.gross_count, quantum),
            allocated_fee=_amount(row.fee_count, quantum),
            allocated_funding_cost=_amount(-funding[row.trade_id], quantum)
            if funded
            else 0.0,
            allocated_slippage_cost=None,
            open_unrealized_pnl=None,
            close_reason=None if row.closed_at_ns is None else row.close_transition,
        )
        for row in recorded.projection.episodes
    )
    coverage_profile = (
        "order-linear-native-counts-v1" if order else "static-linear-native-counts-v1"
    )
    if funded:
        coverage_profile = "funded-" + coverage_profile
    if correction is not None:
        coverage_profile = "corrected-" + coverage_profile
    coverage = ReportingCoverageV1(
        result_identity=source.result_identity,
        producer=source.producer,
        profile=coverage_profile,
        ledger="complete",
        retained_rows=len(rows),
        dropped_rows=0,
    )
    closing = source.binding.request.closing_ns
    ledger = LedgerObservations(
        records=rows,
        coverage=coverage,
        matching="position_episode",
        valuation_time_ns=closing,
    )
    contract = ReportingContractV1(
        scope="full",
        unit="closed_trade",
        currency=source.currency,
        baseline_equity=initial,
        baseline_time_ns=source.binding.request.opening_ns,
        scope_end_ns=closing,
        sampling="explicit_period_returns",
        annual_periods=365.0,
        equity_clock="recorded_event",
        matching="position_episode",
        ledger_scope="closed_in_scope_lifetime",
        cost_basis="authoritative_net",
        slippage_basis="included_in_fill_price",
    )
    from .executed_outcomes import ProducedOutcomesV1

    funding_metadata = None
    if funded:
        funding_metadata = recorded.funding.to_metadata()
        for name in ("episode_amounts", "payments"):
            funding_metadata[name] = [list(row) for row in funding_metadata[name]]
    reconciliation = (
        (
            ("native_funding_attribution", funding_metadata),
            (
                "funding_basis",
                "PAID_NATIVE_FINAL_VINTAGE_AS_OF_OBSERVATION_NOT_FUTURE_OR_ACTION_COMPLETION",
            ),
        )
        if funded
        else ()
    )
    if correction is not None:
        reconciliation += (("native_correction_attribution", correction),)
    return ProducedOutcomesV1(
        ledger,
        contract,
        source,
        (
            ("native_count_projection", recorded.projection.to_metadata()),
            (
                "cash_reconciliation",
                "EXACT_NATIVE_COUNTS_WITH_PAID_FUNDING_NOT_FX_NAV"
                if funded
                else "EXACT_NATIVE_COUNTS_AVAILABLE_BUCKET_ONLY_NOT_FX_NAV",
            ),
            ("opening_available_count", recorded.opening_available_count),
            ("terminal_available_count", recorded.terminal_available_count),
            (
                "financial_discrepancies",
                list(source.pages.rows("account.discrepancies")),
            ),
            ("slippage", "ACTUAL_FILL_PRICE_ALREADY_INCLUDED_NO_SECOND_CHARGE"),
        )
        + reconciliation,
    )
