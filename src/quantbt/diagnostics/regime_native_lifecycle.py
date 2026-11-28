"""Read retained native settlement and closeout authority into RI mechanism reports."""

from collections import defaultdict
from fractions import Fraction

from quantbt.mode5.diagnostics.access import AccessPolicy
from quantbt.mode5.diagnostics.identity import digest
from quantbt.mode5.dossier.records import Record, require_text

from .apf.errors import EvidenceError, ResourceLimit
from .quick_context import QuickContextV1, align_openings_asof
from .regime_catalog import require_regime_catalog_sources


SCHEMA = "quantbt.ri.native_mechanism_lifecycle.v1"


def _seal(*, scope_id, opening_ns, closing_ns, ready_ns, owner, profile, currency, facts):
    require_text(scope_id)
    if type(ready_ns) is not int or not opening_ns < closing_ns <= ready_ns:
        raise EvidenceError("completed native lifetime and publication clock required")
    return Record.of(dict(schema=SCHEMA, scope_id=scope_id, start_ns=opening_ns, end_ns=closing_ns,
                          ready_ns=ready_ns, owner_id=owner, currency=currency, profile=profile, facts=facts))


def _ratio(amount):
    return dict(numerator=amount.numerator, denominator=amount.denominator)


def freeze_regime_funded_lifecycle(result, *, scope_id, ready_ns):
    """Seal native paid linear facts using the existing financial outcome producer."""
    from quantbt.core.financial_funded_outcome_source import FinancialFundedOutcomeSourceV1
    from quantbt.core.financial_funded_revision import FinancialFundedRevisionSourceV1
    from quantbt.core.financial_outcome_source import build_financial_outcome_source
    from quantbt.core.financial_outcomes import produce_financial_outcomes

    source = build_financial_outcome_source(result)
    if type(source) is FinancialFundedRevisionSourceV1:
        chronology = source.funded.chronology
    elif type(source) is FinancialFundedOutcomeSourceV1:
        chronology = source.chronology
    else:
        raise EvidenceError("retained paid native funded source required")
    produced = produce_financial_outcomes(result, source)
    reconciliation = dict(produced.reconciliation)
    attribution = reconciliation["native_funding_attribution"]
    if attribution["chronology_identity"] != chronology.identity:
        raise EvidenceError("native funding and event chronology identities differ")
    trace = {row["event_id"]: row for row in chronology.rows()}
    opening, closing = source.binding.request.opening_ns, source.binding.request.closing_ns
    cash_rows = [row for row in source.pages.rows("account.operations")
                 if row["kind"] == "SettledCashflow" and row["channel"] == "Funding" and row["correlation_id"]]
    cash_events = {row["correlation_id"]: row for row in cash_rows}
    if len(cash_events) != len(cash_rows):
        raise EvidenceError("ambiguous original cash operation correlation")
    payments = []
    for payment, entitlement, episode, amount, revision in attribution["payments"]:
        if revision != 0:
            raise EvidenceError("RI settlement currently requires an original uncorrected payment")
        recognized, settled = trace[entitlement], trace[payment]
        if recognized["amount_count"] != 0 or settled["amount_count"] != amount:
            raise EvidenceError("recorded entitlement and cash posting do not match the paid funding")
        operation = cash_events.get(payment)
        if (amount and operation is None) or (operation is not None and (
                (operation["account"], operation["currency"], operation["count"],
                 operation["economic_at"], operation["available_at"])
                != (attribution["account"], source.currency_id, amount,
                    settled["economic_at"], settled["available_at"]))):
            raise EvidenceError("native cash operation scope, amount or clock differs from paid funding")
        payments.append(dict(payment_id=str(payment), entitlement_id=str(entitlement), episode_id=episode,
            cash_operation_id=None if operation is None else str(operation["operation_id"]),
            amount_count=amount, entitlement_ns=recognized["economic_at"],
            entitlement_available_ns=recognized["available_at"], booking_ns=settled["economic_at"],
            payment_ns=settled["economic_at"], payment_available_ns=settled["available_at"]))
    projection = reconciliation["native_count_projection"]
    gross = projection["gross_count"]
    fees = Fraction(projection["fee_count"]["numerator"], projection["fee_count"]["denominator"])
    void_fee = reconciliation.get("native_correction_attribution", {}).get("unallocated_void_fee_count", 0)
    funding = sum(row["amount_count"] for row in payments)
    if funding != attribution["funding_count"]:
        raise EvidenceError("original funding payments do not conserve the owner attribution")
    opening_count = reconciliation["opening_available_count"]
    closing_count = reconciliation["terminal_available_count"]
    net = gross - fees - void_fee + funding
    residual = Fraction(closing_count - opening_count) - net
    if residual:
        raise EvidenceError("native available cash does not reconcile to gross, fees and paid funding")
    return _seal(scope_id=scope_id, opening_ns=opening, closing_ns=closing, ready_ns=ready_ns,
        owner=source.result_identity, profile="NATIVE_LINEAR_PAID_FUNDING", currency=source.currency,
        facts=dict(account_id=attribution["account"], currency_id=source.currency_id, quantum=str(source.quantum),
            funding_identity=attribution["identity"], chronology_identity=chronology.identity,
            funding_book_basis="PAID_CASH_AT_SETTLEMENT",
            entitlement_basis="AS_OF_PAID_AMOUNT_ATTRIBUTED_TO_ENTITLED_EPISODE",
            payments=payments, economics=dict(gross_count=gross, episode_fee_count=_ratio(fees),
                unallocated_void_fee_count=void_fee, paid_funding_count=funding, net_count=_ratio(net),
                opening_available_count=opening_count, closing_available_count=closing_count,
                residual_count=_ratio(residual)),
            fills=projection["fill_count"], opportunity_status="UNAVAILABLE_NO_REGISTERED_ORIGINS"))


def freeze_regime_liquidation_lifecycle(result, *, scope_id, ready_ns):
    """Seal terminal facts and use the existing owner to admit actual closures."""
    from quantbt.core.bar_outcome_source import BarOutcomeSourceV1
    from quantbt.core.event_outcome_source import event_calendar, event_fills_identity, event_path_identities
    from quantbt.core.executed_outcomes import produce_completed_outcomes
    from quantbt.core.native_closeout_facts import NativeCloseoutFactsV1
    from quantbt.core.results import BacktestResultV2

    if (type(result) is not BacktestResultV2 or result.liquidated is not True
            or result.metadata.get("native_event_backend_resolved") != "rust"):
        raise EvidenceError("original Rust event liquidation result required")
    times = event_calendar(result)
    terminal, index = float(result.equity.iloc[-1]), result.liquidation_bar
    if type(index) is not int or not 0 <= index < len(times):
        raise EvidenceError("exact result-local liquidation index required")
    paths, closes = event_path_identities(result, tuple(result.symbols))
    fills = event_fills_identity(result)
    source = result.metadata.get("executed_outcome_source_v1")
    witness = result.metadata.get("native_forced_closeout_facts_v1")
    forced = (type(source) is BarOutcomeSourceV1 and source.producer == "native_fullsession_closeout_v1")
    outcomes = []
    if forced:
        if type(witness) is not NativeCloseoutFactsV1:
            raise EvidenceError("forced closeout requires the original native facts")
        produced = produce_completed_outcomes(result)
        outcomes = [dict(id=row.trade_id, closed_at_ns=row.closed_at_ns, gross_pnl=row.gross_pnl,
                         fee=row.allocated_fee, funding_cost=row.allocated_funding_cost, net_pnl=row.net_pnl)
                    for row in produced.ledger.records if row.close_reason == "liquidation"]
        if not outcomes:
            raise EvidenceError("native forced closeout supplies no validated liquidation episodes")
        owner, currency = source.result_identity, source.currency
        status, reason = "COMPLETE", None
    else:
        if witness is not None:
            raise EvidenceError("unbound native forced closeout facts")
        owner = Record.of(dict(paths=paths, closes=closes, fills=fills, index=index)).identity
        currency = result.metadata.get("native_account_currency")
        status, reason = "UNAVAILABLE", "NO_ADMITTED_ORIGINAL_FORCED_CLOSEOUT_FILL"
    return _seal(scope_id=scope_id, opening_ns=times[0], closing_ns=times[-1], ready_ns=ready_ns,
        owner=owner, profile="ACTUAL_NATIVE_CLOSEOUT" if forced else "NATIVE_NON_FILL_TERMINATION", currency=currency,
        facts=dict(liquidation_ns=times[index], local_bar=index,
            source_bar=result.metadata.get("absolute_liquidation_bar"), terminal_equity=terminal,
            actual_fills=len(result.fills), fill_identity=fills, outcome_status=status, outcome_reason=reason,
            outcomes=outcomes))


def _state_events(context, access, payments):
    keys = sorted({row[field] for row in payments for field in ("entitlement_ns", "payment_ns")})
    # Carry chronology has no shared cross-stream sequence. Admit states strictly before each event.
    intervals = ((dict(time_ns=key, sequence=0), dict(time_ns=key)) for key in keys)
    labels, witnesses = align_openings_asof(intervals, context, access)
    return {row["start_ns"]: row for row in labels}, witnesses


def _funding_views(facts, context, access):
    payments = facts["payments"]
    labels, witnesses = _state_events(context, access, payments)
    totals = defaultdict(lambda: dict(entitled_count=0, recognized_count=0, settled_count=0))
    rows = []
    for row in payments:
        entitled, paid = (labels[row[key]] for key in ("entitlement_ns", "payment_ns"))
        amount = row["amount_count"]
        totals[entitled["label"]]["entitled_count"] += amount
        totals[paid["label"]]["recognized_count"] += amount
        totals[paid["label"]]["settled_count"] += amount
        rows.append(dict(row, entitlement_state=entitled["label"], booking_state=paid["label"],
                         settlement_state=paid["label"], entitlement_state_id=entitled["state_ref"],
                         settlement_state_id=paid["state_ref"]))
    return dict(facts, payments=rows, states=[dict(label=label, **amounts)
                                             for label, amounts in sorted(totals.items())]), witnesses


def analyze_native_lifecycle(service, *, catalog, evidence_ref, context, access):
    """Add a scoped mechanism view over a retained, current-grant original."""
    if type(context) is not QuickContextV1 or type(access) is not AccessPolicy or access.purpose != "diagnostic":
        raise PermissionError("explicit regime context and diagnostic grant required")
    if len(context.observations) > service.budget.max_rows:
        raise ResourceLimit("native lifecycle context exceeds evidence row budget")
    (witness,) = require_regime_catalog_sources(catalog, access, evidence_ref)
    size = next(row["bytes"] for row in catalog.manifest.data["sources"] if row["source_id"] == evidence_ref["source"])
    if size > min(service.budget.max_artifact_bytes, service.budget.max_total_bytes):
        raise ResourceLimit("native lifecycle source exceeds evidence byte budget")
    catalog.verify_current()
    source = catalog.require_ref(evidence_ref)
    if (source["schema"] != SCHEMA or source["scope_id"] != context.scope_id
            or (source["start_ns"], source["end_ns"], source["ready_ns"])
            != (witness.start_ns, witness.end_ns, witness.ready_ns)):
        raise EvidenceError("native lifecycle source scope or original witness differs")
    profile, facts = source["profile"], source["facts"]
    labels, hypotheses = (), []
    if profile == "NATIVE_LINEAR_PAID_FUNDING":
        if len(facts["payments"]) > service.budget.max_rows:
            raise ResourceLimit("native funding payments exceed evidence row budget")
        view, labels = _funding_views(facts, context, access)
        if any(row["amount_count"] and "UNKNOWN" not in (row["entitlement_state"], row["settlement_state"])
               and row["entitlement_state"] != row["settlement_state"] for row in view["payments"]):
            hypotheses.append(dict(id="FUNDING_STATE_CLOCK_SENSITIVITY", evidence_ref=evidence_ref,
                control="Reconcile the same funding payments using the registered entitlement and settlement clocks.",
                falsification="Both clocks allocate the same nonzero funding payments to identical state totals."))
    elif profile in ("ACTUAL_NATIVE_CLOSEOUT", "NATIVE_NON_FILL_TERMINATION"):
        view = facts
    else:
        raise EvidenceError("unsupported retained native lifecycle profile")
    from .regime_mechanism import OUTPUT_SCHEMA

    dependencies = sorted({item.identity for item in (witness, *labels)})
    report = Record.of(dict(schema=OUTPUT_SCHEMA, scope="NATIVE_LIFECYCLE", status="PARTIAL", profile=profile,
        binding=dict(scope_id=context.scope_id, axis_id=context.axis_id, currency=source["currency"],
                     owner_id=source["owner_id"]),
        cutoff_ns=access.cutoff_ns, source_ref=evidence_ref, source_witness_id=witness.identity,
        usage_id=digest(dict(access=access.identity, dependencies=dependencies)), dependency_ids=dependencies,
        components=dict(PARTICIPATION=dict(status="UNAVAILABLE", reason="ORIGINAL_OPPORTUNITY_ROSTER_REQUIRED"),
                        REALIZED_EXPOSURE_TIME=dict(status="UNAVAILABLE", reason="CONTINUOUS_EXPOSURE_PATH_REQUIRED"),
                        COST_ATTRIBUTION=dict(status="UNAVAILABLE", reason="CANONICAL_CONTINUOUS_PATH_REQUIRED")),
        native_lifecycle=view, interpretation=dict(status="HYPOTHESIS" if hypotheses else "ABSTAINED",
            reason=None if hypotheses else "NO_NATIVE_CLOCK_CONTRAST", hypotheses=hypotheses)))
    if len(report.payload.encode()) > service.budget.max_total_bytes:
        raise ResourceLimit("native lifecycle report exceeds evidence byte budget")
    return report
