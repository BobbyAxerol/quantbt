"""Action membership carried by the original financial stream admission."""
from dataclasses import asdict

from .financial_action_plan import (
    FinancialActionPlanV2, FinancialActionPlanV3, FinancialActionPlanV4, FinancialActionPlanV5, FinancialActionPlanV6,
    FinancialActionScopeV1,
)
from .financial_execution_binding import _component
from .financial_outcome_pages import _encode
from .outcome_source import OutcomeInvalid

ACTION_PLAN_CONTEXT = 'stream_root_action_plan'
ACTION_IMPORT_CONTEXT = 'stream_root_action_import_sha256'
_PARTITIONED_PLANS = {
    'quantbt.financial-action-plan.v2': FinancialActionPlanV2,
    'quantbt.financial-action-plan.v3': FinancialActionPlanV3,
    'quantbt.financial-action-plan.v4': FinancialActionPlanV4,
    'quantbt.financial-action-plan.v5': FinancialActionPlanV5,
    'quantbt.financial-action-plan.v6': FinancialActionPlanV6,
}


def validate_stream_action_plan(plan, request, *, execution_source, action_import_identity=None):
    from .financial_action import FinancialActionPlanV1

    if type(plan) is FinancialActionPlanV6:
        plan.validate_request(request, execution_source=execution_source, imported=action_import_identity is not None)
    elif type(plan) in _PARTITIONED_PLANS.values():
        plan.validate_request(request)
    elif type(plan) is FinancialActionPlanV1:
        plan.identity
        component, _ = _component(request)
        if component is None or len(component.accounts) != 1 or len(component.currencies) != 1:
            raise OutcomeInvalid('whole-request stream action requires one audited account and currency')
    else:
        raise OutcomeInvalid('exact financial action plan required for a stream root')
    return asdict(plan)


def decode_stream_action_plan(data):
    """Recover the exact typed plan from a sealed native before-admission witness."""
    from .financial_action import FinancialActionPlanV1

    if type(data) is not dict:
        raise OutcomeInvalid('invalid stream action plan')
    schema = data.get('schema')
    try:
        if schema == 'quantbt.financial-action-plan.v1':
            plan = FinancialActionPlanV1(action_id=data['action_id'],
                                         membership=data['membership'], completion=data['completion'])
        elif schema in _PARTITIONED_PLANS:
            scopes = tuple(
                FinancialActionScopeV1(action_id=row['action_id'], accounts=tuple(row['accounts']),
                                       strategy_id=row['strategy_id'], package_id=row['package_id'])
                for row in data['actions']
            )
            plan = _PARTITIONED_PLANS[schema](actions=scopes, reporting_currency=data['reporting_currency'],
                             completion=data['completion'])
        else:
            raise OutcomeInvalid('unknown stream action plan schema')
    except (KeyError, TypeError) as error:
        raise OutcomeInvalid('invalid stream action plan shape') from error
    if _encode(asdict(plan)) != _encode(data):
        raise OutcomeInvalid('stream action plan fields differ from the exact typed contract')
    return plan
