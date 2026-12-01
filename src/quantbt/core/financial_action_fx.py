"""Explicit FX reporting views on the same predeclared native action owners."""
from dataclasses import replace
from types import MappingProxyType

from .financial_fx_source import FinancialActionFxSourceV1,capture_action_fx_source
from .financial_action_plan import FinancialActionPlanV6
from .financial_action_cash import require
from .outcome_source import OutcomeUnavailable

FX_KEY='financial_action_fx_source_v1'
FX_PREFIX_KEY='financial_action_fx_prefix_v1'

def with_action_fx_basis(result,request,*,policy=None):
    source=capture_action_fx_source(result,request,policy=policy)
    view=replace(result,metadata=MappingProxyType({**result.metadata,FX_KEY:source}))
    # An audited expiry state can supply a future owner with its original inputs.
    if source.segment.pages.metadata()['financial_status'] == 'COMPLETE':
        from .financial_action import financial_action_metrics
        financial_action_metrics(view)
    return view

def action_fx_prefix(previous_results):
    values=[]
    for prior in previous_results:
        history=prior.metadata.get('financial_action_history_v1')
        if history is not None:
            old=prior.metadata.get(FX_PREFIX_KEY)
            if old is None:values.extend((None,)*len(history.segments))
            else:
                require(type(old) is tuple and len(old)==len(history.segments)
                    and all(v is None or type(v) is FinancialActionFxSourceV1 for v in old),
                    'complete immutable prior FX prefix required')
                values.extend(old)
        source=prior.metadata.get(FX_KEY)
        require(source is None or type(source) is FinancialActionFxSourceV1,'typed original prior FX source required')
        values.append(source)
    return tuple(values) if any(v is not None for v in values) else None

def validate_action_fx_prefix(sources, segments):
    if sources is None:
        raise OutcomeUnavailable('complete imported action FX sources are missing; attach each original request before joining')
    require(type(sources) is tuple and len(sources) == len(segments)
            and all(source is None or type(source) is FinancialActionFxSourceV1 for source in sources),
            'exact complete imported FX source sequence required')
    if any(source is None for source in sources):
        raise OutcomeUnavailable('complete imported action FX sources are missing; attach each original request before joining')
    predecessor = None
    for source, segment in zip(sources, segments, strict=True):
        source.validate()
        require(source.segment == segment, 'FX prefix differs from the actual imported native lifetime')
        if predecessor is not None:
            predecessor.validate_successor_opening(source.component)
        if type(segment.binding.plan) is FinancialActionPlanV6:
            from .financial_fx_knowledge import FinancialFxKnowledgeV1
            current = FinancialFxKnowledgeV1(source)
            current.continue_source_authority(predecessor)
            predecessor = current
    return predecessor

def selected_action_fx_sources(result,history):
    source=result.metadata.get(FX_KEY)
    if source is None:return None
    require(type(source) is FinancialActionFxSourceV1,'typed original actual FX source required')
    source.validate()
    current=capture_action_fx_source(result,source.request,policy=source.policy)
    require(current==source,'current native request/book/order/clock/FX facts changed between reads')
    old=result.metadata.get(FX_PREFIX_KEY)
    if history is None:
        require(old is None,'FX prefix without its complete native action history')
        return (source,)
    predecessor = validate_action_fx_prefix(old, history.segments)
    if predecessor is not None:
        predecessor.validate_successor_opening(source.component)
        from .financial_fx_knowledge import FinancialFxKnowledgeV1
        FinancialFxKnowledgeV1(source).continue_source_authority(predecessor)
    return (*old,source)
