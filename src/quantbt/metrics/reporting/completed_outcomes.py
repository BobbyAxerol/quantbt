"""Cold completed-result reporting from admitted executed-outcome authority."""

from collections.abc import Mapping
from importlib import import_module
import sys

from .ledger import reduce_ledger


_PRODUCER_MODULE = "quantbt.core.executed_outcomes"
_SOURCES = (("quantbt.core.outcome_source", "ExecutedOutcomeSourceV1"),
            ("quantbt.core.financial_revision_source", "FinancialRevisionSourceV1"),
            ("quantbt.core.financial_funded_revision", "FinancialFundedRevisionSourceV1"),
            ("quantbt.core.financial_funded_revision_clock", "FinancialFundedRevisionSourceV2"),
            ("quantbt.core.intrabar_outcome_source", "IntrabarOutcomeSourceV1"),
            ("quantbt.core.event_outcome_source", "EventOutcomeSourceV1"),
            ("quantbt.core.event_outcome_source", "EventOutcomeSourceV2"),
            ("quantbt.core.event_outcome_source", "EventOutcomeSourceV3"),
            ("quantbt.core.financial_outcome_source", "FinancialOutcomeSourceV1"),
            ("quantbt.core.financial_funded_outcome_source", "FinancialFundedOutcomeSourceV1"),
            ("quantbt.core.bar_outcome_source", "BarOutcomeSourceV1"),
            ("quantbt.core.financial_outcome_history", "FinancialOutcomeHistoryV1"),
            ("quantbt.core.financial_outcome_history_v2", "FinancialOutcomeHistoryV2"))
_SOURCE_KEY = "executed_outcome_source_v1"
_VERSION = "quantbt.closed-outcomes-report.v1"


def _empty_group():
    return dict(
        version=_VERSION,
        status="unavailable",
        population="closed_position_episode",
        reason="typed executed-outcome source authority unavailable",
        currency=None,
        result_identity=None,
        source_identity=None,
        source=None,
        contract_identity=None,
        contract=None,
        input_identity=None,
        metrics=[],
        provenance={},
        closed_action=dict(
            status="unavailable",
            reason="native authoritative action roster and closed_action contract unavailable",
            metrics=[],
        ),
    )


def completed_outcome_metrics(result):
    """Return an additive report group; never infer outcomes or select a scope.

    A real typed witness necessarily has its defining module loaded already.
    Inspect that module without importing the producer on unsupported results.
    Source validation and episode/cost production belong to that producer;
    statistics and their finite-value statuses belong to Reporting V1.
    """
    group = _empty_group()
    metadata = getattr(result, "metadata", None)
    if not isinstance(metadata, Mapping):
        return group
    source = metadata.get(_SOURCE_KEY)
    source_types = tuple(vars(sys.modules[module]).get(name) for module, name in _SOURCES if module in sys.modules)
    if not any(isinstance(source_type, type) and type(source) is source_type for source_type in source_types):
        return group

    producer = import_module(_PRODUCER_MODULE)
    try:
        group.update(
            source=source.to_metadata(),
            source_identity=source.result_identity,
            result_identity=source.result_identity,
            currency=source.currency,
        )
        produced = producer.produce_completed_outcomes(result)
    except producer.OutcomeUnavailable as error:
        group["reason"] = str(error)
        return group
    except producer.OutcomeInvalid as error:
        group.update(status="invalid", reason=str(error))
        return group

    contract = produced.contract
    group.update(contract=contract.to_metadata(), contract_identity=contract.identity,
                 currency=contract.currency, input_identity=produced.ledger.identity)
    if (produced.source.result_identity != source.result_identity or
            produced.ledger.coverage.result_identity != source.result_identity):
        group.update(status="invalid", reason="produced outcome authority/result identity mismatch")
        return group
    if contract.unit != "closed_trade" or contract.matching != "position_episode":
        group.update(status="invalid", reason="completed outcomes require the closed position-episode contract")
        return group
    if contract.scope != "full":
        group["reason"] = "automatic completed outcomes require the admitted full result scope"
        return group

    reduced = reduce_ledger(produced.ledger, contract).to_metadata()
    group.update(reduced)
    reconciliation = getattr(produced, "reconciliation", ())
    if reconciliation:
        group["provenance"]["executed_account_reconciliation"] = dict(reconciliation)
    if not reduced["provenance"]["population_complete"]:
        group["reason"] = reduced["provenance"]["unavailable_reason"]
    else:
        group.update(status="available", reason=None)
    action_producer = getattr(producer, "produce_completed_actions", None)
    if callable(action_producer):
        try:
            actions = action_producer(result, produced)
        except producer.OutcomeUnavailable as error:
            group["closed_action"]["reason"] = str(error)
        except producer.OutcomeInvalid as error:
            group["closed_action"].update(status="invalid", reason=str(error))
            failure = getattr(error, "action_source_failure", None)
            if failure is not None:
                group["closed_action"]["source_failure"] = failure
        else:
            if (actions.source.parent_result_identity != source.result_identity
                    or actions.ledger.coverage.result_identity != source.result_identity
                    or actions.contract.unit != "closed_action" or actions.contract.scope != "full"
                    or actions.contract.grouping != "authoritative_action_id"):
                group["closed_action"].update(status="invalid", reason="native action authority/result contract mismatch")
            else:
                action_group = dict(status="available", reason=None, population="closed_native_campaign_action",
                    result_identity=source.result_identity, source_identity=actions.source.result_identity,
                    source=actions.source.to_metadata(), contract=actions.contract.to_metadata(),
                    **reduce_ledger(actions.ledger, actions.contract).to_metadata())
                if not action_group["provenance"]["population_complete"]:
                    action_group.update(status="unavailable", reason=action_group["provenance"]["unavailable_reason"])
                group["closed_action"] = action_group
    return group


__all__ = ["completed_outcome_metrics"]
