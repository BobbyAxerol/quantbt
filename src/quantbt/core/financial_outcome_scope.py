"""Explicit closed-in-scope reporting from complete native lifetime facts.

This can include positions opened before the requested report interval. Missing
lifetime facts remain unavailable; slicing an equity curve never supplies them.
"""
from dataclasses import replace
from fractions import Fraction
from types import MappingProxyType

from .outcome_source import OutcomeInvalid,OutcomeUnavailable


def available_before_scope(pages, start_ns):
    """Read Available strictly before an inclusive report start."""
    # At an imported boundary the successor opens with the predecessor's
    # terminal balance, which can include postings timestamped at the start.
    applicable = next(
        (segment for segment in reversed(pages) if segment.metadata()['declared_opening_at'] < start_ns),
        pages[0],
    )
    balances = applicable.rows('account.opening_balances')
    if len(balances) != 1:
        raise OutcomeUnavailable('native scope baseline requires singleton available-currency authority')
    baseline = balances[0]['available']
    for row in applicable.rows('account.cash_postings'):
        if row['available_at'] < start_ns and row['bucket'] == 'Available':
            baseline = row['after_count']
    if baseline <= 0:
        raise OutcomeUnavailable('Reporting V1 scope needs a positive observed native Available baseline')
    return baseline


def financial_outcomes_in_scope(result,*,start_ns,end_ns):
    from .financial_outcome_source import build_financial_outcome_source
    from .financial_outcome_history import FinancialOutcomeHistoryV1
    from .financial_outcome_history_v2 import FinancialOutcomeHistoryV2
    from .financial_revision_source import FinancialRevisionSourceV1
    from .financial_funded_revision import FinancialFundedRevisionSourceV1
    from .financial_funded_revision_clock import FinancialFundedRevisionSourceV2
    from .executed_outcomes import produce_completed_outcomes
    from .financial_outcomes import _amount
    from ..metrics.reporting.completed_outcomes import _empty_group
    from ..metrics.reporting.ledger import reduce_ledger
    group=_empty_group()
    if type(start_ns) is not int or type(end_ns) is not int or start_ns > end_ns:
        group.update(status='invalid', reason='exact ordered integer report interval required')
        return group
    try:
        source=build_financial_outcome_source(result)
        from .financial_outcome_history import bound_history_source
        source=bound_history_source(result,source)
        view=replace(result,metadata=MappingProxyType({**result.metadata,'executed_outcome_source_v1':source}))
        history = type(source) in (FinancialOutcomeHistoryV1, FinancialOutcomeHistoryV2)
        segments = source.segments if history else (source,)
        pages=[segment.revision.revised if type(segment) in (FinancialFundedRevisionSourceV1,FinancialFundedRevisionSourceV2) else
            segment.revised if type(segment) is FinancialRevisionSourceV1 else segment.pages for segment in segments]
        first,last=pages[0].metadata(),pages[-1].metadata()
        if start_ns<first['declared_opening_at'] or end_ns>last['requested_as_of']:
            raise OutcomeUnavailable('report interval exceeds the complete recorded lifetime')
        if history:
            produced = produce_completed_outcomes(view, history_scope=(start_ns, end_ns))
            contract = produced.contract
            baseline = dict(produced.reconciliation)['scope_opening_available_count']
        else:
            baseline = available_before_scope(pages, start_ns)
            produced = produce_completed_outcomes(view)
            contract = replace(produced.contract, scope='scoped', baseline_time_ns=start_ns, scope_end_ns=end_ns,
                baseline_equity=_amount(baseline, Fraction(segments[-1].quantum)))
        reduced=reduce_ledger(produced.ledger,contract).to_metadata()
        group.update(reduced,status='available',reason=None,currency=source.currency,
            result_identity=source.result_identity,source_identity=source.result_identity,source=source.to_metadata(),
            contract=contract.to_metadata(),contract_identity=contract.identity,input_identity=produced.ledger.identity)
        if not reduced['provenance']['population_complete']:
            group.update(status='unavailable',reason=reduced['provenance']['unavailable_reason'])
        group['provenance']['executed_account_reconciliation'] = dict(
            produced.reconciliation, scope_opening_available_count=baseline,
        )
        group['provenance']['scope_authority']='COMPLETE_NATIVE_LIFETIME_CLOSED_IN_EXPLICIT_INTERVAL'
        group['closed_action']['reason']='explicit episode interval is not an earlier async obligation snapshot'
    except OutcomeUnavailable as error:
        group.update(status='unavailable',reason=str(error))
    except (OutcomeInvalid,ValueError) as error:
        group.update(status='invalid',reason=str(error))
    from .financial_action import FinancialActionBindingV1, financial_action_metrics
    from .financial_action_plan import FinancialActionPlanV6
    binding = result.metadata.get('financial_action_binding_v1')
    if type(binding) is FinancialActionBindingV1 and type(binding.plan) is FinancialActionPlanV6:
        try:
            group['closed_action'] = financial_action_metrics(result, interval=(start_ns, end_ns))
        except OutcomeUnavailable as error:
            group['closed_action'].update(status='unavailable', reason=str(error), metrics=[])
        except (OutcomeInvalid, ValueError) as error:
            group['closed_action'].update(status='invalid', reason=str(error), metrics=[])
    return group
