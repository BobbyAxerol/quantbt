"""Lazy financial source adapter to the common completed-outcome consumer."""

from collections.abc import Mapping
from dataclasses import replace
from types import MappingProxyType

from ..core.financial_execution_binding import is_executed_financial_binding,executed_financial_binding
from ..core.financial_outcome_source import build_financial_outcome_source
from ..core.outcome_source import OutcomeInvalid, OutcomeUnavailable
from ..metrics.reporting.completed_outcomes import (
    _empty_group,
    completed_outcome_metrics,
)


def financial_completed_outcome_metrics(result):
    group = _financial_episode_metrics(result)
    if result.metadata.get("financial_action_binding_v1") is not None:
        from ..core.financial_action import financial_action_metrics
        try:
            group["closed_action"] = financial_action_metrics(result)
        except OutcomeUnavailable as error:
            group["closed_action"].update(status="unavailable", reason=str(error), metrics=[])
        except OutcomeInvalid as error:
            group["closed_action"].update(status="invalid", reason=str(error), metrics=[])
    return group


def _financial_episode_metrics(result):
    metadata = getattr(result, "metadata", None)
    group = _empty_group()
    try:
        eligible=isinstance(metadata,Mapping) and is_executed_financial_binding(executed_financial_binding(metadata))
    except OutcomeInvalid as error:
        group.update(status="invalid",reason=str(error));return group
    if not eligible:
        group["reason"] = (
            "actual before-execution financial request binding unavailable"
        )
        return group
    try:
        source = build_financial_outcome_source(result)
        from ..core.financial_outcome_history import bound_history_source
        source = bound_history_source(result,source)
        # Same native owner/history, new immutable view; no account replay.
        view = replace(
            result,
            metadata=MappingProxyType(
                {**metadata, "executed_outcome_source_v1": source}
            ),
        )
        return completed_outcome_metrics(view)
    except OutcomeUnavailable as error:
        group["reason"] = str(error)
        return group
    except OutcomeInvalid as error:
        group.update(status="invalid", reason=str(error))
        return group
    except BaseException as error:
        try:
            if getattr(error, "quantbt_financial_partial", None) is None:
                error.quantbt_financial_partial = getattr(result, "native", None)
        except BaseException:
            pass
        raise
