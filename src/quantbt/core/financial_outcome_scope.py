"""Explicit closed-in-scope reporting from complete native lifetime facts.

This can include positions opened before the requested report interval. Missing
lifetime facts remain unavailable; slicing an equity curve never supplies them.
"""
from dataclasses import replace
from fractions import Fraction
from types import MappingProxyType

from .outcome_source import OutcomeInvalid,OutcomeUnavailable


def financial_outcomes_in_scope(result,*,start_ns,end_ns):
    from .financial_outcome_source import build_financial_outcome_source
    from .financial_outcome_history import FinancialOutcomeHistoryV1
    from .financial_revision_source import FinancialRevisionSourceV1
    from .financial_funded_revision import FinancialFundedRevisionSourceV1
    from .financial_funded_revision_clock import FinancialFundedRevisionSourceV2
    from .executed_outcomes import produce_completed_outcomes
    from .financial_outcomes import _amount
    from ..metrics.reporting.completed_outcomes import _empty_group
    from ..metrics.reporting.ledger import reduce_ledger
    group=_empty_group()
    try:
        if type(start_ns) is not int or type(end_ns) is not int or start_ns>end_ns:
            raise OutcomeInvalid('exact ordered integer report interval required')
        source=build_financial_outcome_source(result)
        history=result.metadata.get('financial_outcome_history_v1')
        if history is not None:
            if type(history) is not FinancialOutcomeHistoryV1: raise OutcomeInvalid('typed native lifetime history required')
            source=history.append(source)
        view=replace(result,metadata=MappingProxyType({**result.metadata,'executed_outcome_source_v1':source}))
        produced=produce_completed_outcomes(view)
        segments=source.segments if type(source) is FinancialOutcomeHistoryV1 else (source,)
        pages=[segment.revision.revised if type(segment) in (FinancialFundedRevisionSourceV1,FinancialFundedRevisionSourceV2) else
            segment.revised if type(segment) is FinancialRevisionSourceV1 else segment.pages for segment in segments]
        first,last=pages[0].metadata(),pages[-1].metadata()
        if start_ns<first['declared_opening_at'] or end_ns>last['requested_as_of']:
            raise OutcomeUnavailable('report interval exceeds the complete recorded lifetime')
        applicable=next((p for p in reversed(pages) if p.metadata()['declared_opening_at']<=start_ns),None)
        balances=applicable.rows('account.opening_balances')
        if len(balances)!=1: raise OutcomeUnavailable('native scope baseline requires singleton available-currency authority')
        baseline=balances[0]['available']
        for row in applicable.rows('account.cash_postings'):
            if row['available_at']<start_ns and row['bucket']=='Available': baseline=row['after_count']
        if baseline<=0:
            raise OutcomeUnavailable('Reporting V1 scope needs a positive observed native Available baseline')
        contract=replace(produced.contract,scope='scoped',baseline_time_ns=start_ns,scope_end_ns=end_ns,
            baseline_equity=_amount(baseline,Fraction(segments[-1].quantum)))
        reduced=reduce_ledger(produced.ledger,contract).to_metadata()
        group.update(reduced,status='available',reason=None,currency=source.currency,
            result_identity=source.result_identity,source_identity=source.result_identity,source=source.to_metadata(),
            contract=contract.to_metadata(),contract_identity=contract.identity,input_identity=produced.ledger.identity)
        if not reduced['provenance']['population_complete']:
            group.update(status='unavailable',reason=reduced['provenance']['unavailable_reason'])
        group['provenance']['executed_account_reconciliation']=dict(produced.reconciliation)
        group['provenance']['scope_authority']='COMPLETE_NATIVE_LIFETIME_CLOSED_IN_EXPLICIT_INTERVAL'
        group['closed_action']['reason']='explicit episode interval is not an earlier async obligation snapshot'
    except OutcomeUnavailable as error:
        group.update(status='unavailable',reason=str(error))
    except (OutcomeInvalid,ValueError) as error:
        group.update(status='invalid',reason=str(error))
    return group
