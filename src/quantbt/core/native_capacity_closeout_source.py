"""Verify retained FullSession V2 facts before using the common outcome reducer."""
import json
from .native_capacity_closeout_facts import NativeCapacityCloseoutFactsV2,project_capacity_closeout_facts
from .event_outcome_source import native_calendar_identity
from .outcome_source import OutcomeInvalid


def validate_capacity_source(result,source):
    metadata=result.metadata
    facts=metadata.get('native_capacity_closeout_facts_v2')
    policy=metadata.get('bar_outcome_policy_v1',{})
    if (type(facts) is not NativeCapacityCloseoutFactsV2
            or metadata.get('native_event_backend_resolved')!='rust'
            or metadata.get('liquidation_execution_v1')!=policy.get('liquidation_execution_v1')
            or not policy.get('liquidation_execution_v1')
            or metadata.get('execution_contract_id') not in (
                'event_lifecycle_v4_chronological','event_lifecycle_v5_close_chronological')):
        raise OutcomeInvalid('native committed capacity closeout authority required')
    facts.validate()
    header=json.loads(facts.header_json)
    progress=header['capacity_closeout']
    complete=progress is not None and progress['complete']
    if (facts.symbols!=source.symbols or facts.multipliers!=source.multipliers
            or facts.calendar_ns!=source.calendar_ns
            or policy.get('native_facts_identity')!=facts.identity
            or header['execution_contract_id']!=metadata['execution_contract_id']
            or header['native_scope_identity']!=policy.get('native_scope_identity')
            or header['native_scope_identity']!=metadata.get('native_event_outcome_scope_identity')
            or header['native_calendar_identity']!=native_calendar_identity(source.calendar_ns)
            or policy.get('execution_policy')!=metadata.get('native_event_outcome_policy_identity')
            or policy.get('market')!=metadata.get('native_event_outcome_market_identity')
            or tuple(header['quantity_steps'])!=tuple(policy.get('quantity_steps',()))
            or header['capacity_closeout_fee_rate']!=policy['liquidation_execution_v1']['additional_fee_rate']
            or complete!=source.liquidated
            or header['fill_count']!=source.fill_count
            or header['initial_equity']!=source.initial_equity or header['terminal_equity']!=source.terminal_equity
            or tuple(header['terminal_unrealized'])!=source.terminal_unrealized
            or tuple(project_capacity_closeout_facts(facts).rows)!=source.rows):
        raise OutcomeInvalid('actual native capacity facts differ from committed bar source')
