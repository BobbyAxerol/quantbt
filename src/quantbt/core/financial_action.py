"""Explicit whole-request actions with committed cash and obligation authority.

An action plan is supplied before execution. It does not infer strategy groups
from inventory or turn account equity into a closed-trade population.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from fractions import Fraction
import hashlib
from types import MappingProxyType
from typing import TYPE_CHECKING

from .financial_execution_binding import (
    FinancialExecutedBindingV1, executed_financial_binding, is_executed_financial_binding, prepare_financial_binding,
)
from .financial_outcome_pages import collect_financial_audit_pages, _decode, _encode
from .financial_outcome_source import validate_financial_units
from .outcome_source import OutcomeInvalid, OutcomeUnavailable
from .financial_action_plan import (
    FinancialActionPlanV2, FinancialActionPlanV3, FinancialActionPlanV4, FinancialActionPlanV5, FinancialActionPlanV6,
)

_PARTITIONED_PLANS = (FinancialActionPlanV2, FinancialActionPlanV3, FinancialActionPlanV4, FinancialActionPlanV5,
                      FinancialActionPlanV6)

if TYPE_CHECKING:
    from .financial_stream_binding import FinancialExecutedBindingV2


def require(value,message):
    if not value: raise OutcomeInvalid(message)


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialActionPlanV1:
    action_id: str
    membership: str = 'whole_request_single_account_v1'
    completion: str = 'all_native_obligations_discharged_at_horizon_v1'
    schema: str = field(default='quantbt.financial-action-plan.v1', init=False)

    def __post_init__(self):
        require(type(self.action_id) is str and bool(self.action_id.strip()),'explicit financial action identity required')
        require(self.membership=='whole_request_single_account_v1'
            and self.completion=='all_native_obligations_discharged_at_horizon_v1','unsupported action plan contract')

    @property
    def identity(self):
        self.__post_init__()
        return hashlib.sha256(_encode([self.schema,self.action_id,self.membership,self.completion])).hexdigest()


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialActionBindingV1:
    plan: FinancialActionPlanV1 | FinancialActionPlanV2 | FinancialActionPlanV3 | FinancialActionPlanV4 | FinancialActionPlanV5 | FinancialActionPlanV6
    executed: FinancialExecutedBindingV1 | FinancialExecutedBindingV2

    def validate(self):
        require((type(self.plan) is FinancialActionPlanV1 or type(self.plan) in _PARTITIONED_PLANS)
                and is_executed_financial_binding(self.executed),
                'typed action plan and actual executed binding required')
        self.plan.identity
        self.executed.validate()
        if type(self.executed) is not FinancialExecutedBindingV1:
            require(self.executed.request.outcome_plan() == self.plan,
                    'stream action plan differs from the original before-execution membership')


def prepare_financial_action(plan,request):
    if plan is None: return None
    require(type(plan) is FinancialActionPlanV1 or type(plan) in _PARTITIONED_PLANS,
            'exact financial action plan V1 through V6 required')
    plan.identity
    if type(plan) in _PARTITIONED_PLANS:
        plan.validate_request(request)
    before=prepare_financial_binding(request)
    if before is None: raise ValueError('financial action plan requires explicit audited native request')
    return plan,before


def bind_financial_action(result,before):
    if before is None: return result
    plan,request=before
    executed=result.metadata.get('financial_execution_binding_v1')
    require(type(executed) is FinancialExecutedBindingV1 and executed.request==request,
            'financial action plan differs from its original execution')
    binding=FinancialActionBindingV1(plan=plan,executed=executed)
    binding.validate()
    return replace(result,metadata=MappingProxyType({**result.metadata,'financial_action_binding_v1':binding}))


def bind_stream_action(result, executed, expected_plan):
    """Publish only membership read from the actual native stream root."""
    plan = executed.request.outcome_plan()
    require(plan == expected_plan, 'native stream root lacks the submitted action membership')
    binding = FinancialActionBindingV1(plan=plan, executed=executed)
    binding.validate()
    return replace(result, metadata=MappingProxyType({**result.metadata, 'financial_action_binding_v1': binding}))


def _rows(pages,name):
    return pages.rows(name) if name in pages.metadata()['sections'] else ()


def _pending(pages):
    pending=[]
    for row in pages.rows('account.terminal_positions'):
        if row['lots']: pending.append(f"position:{row['account']}:{row['instrument']}")
    for row in pages.rows('account.terminal_balances'):
        for bucket in ('reserved','locked','principal','interest','receivable','payable'):
            if row[bucket]: pending.append(f"balance:{row['account']}:{row['currency']}:{bucket}")
    for row in pages.rows('account.terminal_reservations'):
        if row['remaining_count']: pending.append(f"reservation:{row['reservation_id']}")
    for row in pages.rows('account.terminal_transfer_claims'):
        if row['count']: pending.append(f"transfer:{row['claim_id']}")
    for row in _rows(pages,'carry.frontier'):
        if row['pending_events']: pending.append('carry:pending-events')
    for row in _rows(pages,'carry.entitlements'):
        if not row['paid']: pending.append(f"funding:{row['entitlement_id']}")
    for name,identity in (('carry.claims','claim_id'),('carry.products.claims','claim_id')):
        for row in _rows(pages,name):
            if row['remaining']: pending.append(f"{name}:{row[identity]}")
    for row in _rows(pages,'carry.redemptions'):
        if row['pending'] or row['locked']: pending.append(f"redemption:{row['request_id']}")
    return pending


def _cash(pages):
    accounts=pages.rows('account.plan_accounts')
    currencies=pages.rows('account.plan_currencies')
    if len(accounts)!=1 or len(currencies)!=1:
        raise OutcomeUnavailable('whole-request action requires one physical account and native currency')
    account,currency=accounts[0]['account'],currencies[0]['currency']
    balances=[]
    for side in ('opening','terminal'):
        rows=pages.rows('account.'+side+'_balances')
        require(len(rows)==1 and rows[0]['account']==account and rows[0]['currency']==currency,
                'complete singleton native action balances required')
        balances.append(rows[0])
    opening,terminal=balances
    if any(opening[key] for key in ('reserved','locked','principal','interest','receivable','payable')) or any(
        row['lots'] or row['realized_native_count'] for row in pages.rows('account.opening_positions')):
        raise OutcomeUnavailable('action lifetime requires flat opening assets/obligations or complete prior action history')
    signs=dict(Available=1,Reserved=1,Locked=1,Principal=-1,Interest=-1,Receivable=1,Payable=-1)
    counts={key:opening[key.lower()] for key in signs}
    operations={row['operation_id']:row for row in pages.rows('account.operations') if row['parent_row'] is None}
    net=0
    for row in pages.rows('account.cash_postings'):
        op=operations.get(row['operation_id'])
        require(op is not None and row['account']==account and row['currency']==currency
            and row['before_count']==counts[row['bucket']],'action native cash identity/continuity mismatch')
        for key in ('source_event_id','economic_at','available_at','definition_revision'):
            require(row[key]==op[key],'action native cash operation/clock mismatch')
        counts[row['bucket']]=row['after_count']
        net+=(row['after_count']-row['before_count'])*signs[row['bucket']]
    require(all(counts[key]==terminal[key.lower()] for key in signs),'action terminal cash buckets not reconciled')
    capital=0
    for row in pages.rows('account.capital_flows'):
        require(row['currency']==currency and row['operation_id'] in operations,'action capital flow owner/currency mismatch')
        capital+=row['count']*(int(row['to']==account)-int(row['from']==account))
    delta=sum(signs[key]*(terminal[key.lower()]-opening[key.lower()]) for key in signs)
    require(delta==net,'action cash conservation mismatch')
    effective={row['operation_id']:row['row'] for row in operations.values() if row['kind']!='Correction'}
    for row in pages.rows('account.operations'):
        if row['parent_row'] is None and row['kind']=='Correction':
            require(row['target'] in effective,'action correction has no original fee owner')
            effective[row['target']]=row['replacement_row']
    fee=sum(row['count'] for row in pages.rows('account.fees') if row['operation_row'] in effective.values())
    require(all(row['currency']==currency for row in pages.rows('account.fees')),'action fee currency mismatch')
    return account,currency,Fraction(currencies[0]['quantum']),opening['available'],net-capital,fee,capital


def _financial_action_context(result, *, allow_expiry_state=False):
    """Validate and detach actual action authority without reducing a report."""
    binding=result.metadata.get('financial_action_binding_v1')
    if binding is None: raise OutcomeUnavailable('explicit before-execution whole-request action plan is not present')
    require(type(binding) is FinancialActionBindingV1,'typed financial action binding required')
    binding.validate()
    executed=executed_financial_binding(result.metadata)
    require(executed==binding.executed,'action execution binding mismatch')
    executed.validate_native(result.native)
    if type(executed) is not FinancialExecutedBindingV1 and not executed.request.to_metadata()['finalized']:
        raise OutcomeUnavailable('closed actions require explicit finalization of the admitted financial stream')
    metadata=result.metadata
    require(metadata.get('backend')=='rust' and metadata.get('financial_contract')=='native_currency_v1'
        and metadata.get('retention')=='audit' and metadata.get('valuation_asof_ns')==executed.request.closing_ns,
        'action financial owner/scope/retention mismatch')
    header=_decode(executed.audit_header_json)
    if header['financial_status'] != 'COMPLETE':
        from .financial_actual_clock import FinancialClockBindingV2, METADATA_KEY
        clock = metadata.get(METADATA_KEY)
        if not (allow_expiry_state and header['financial_status'] == 'UNPRICEABLE'
                and type(binding.plan) is FinancialActionPlanV6 and type(executed) is not FinancialExecutedBindingV1
                and executed.request._fields()[0]['execution_source'] == 'recorded_reports'
                and type(clock) is FinancialClockBindingV2 and clock.executed == executed
                and clock.clock.metadata().get('expiry_state_only') is True):
            raise OutcomeUnavailable('action requires complete original financial execution')
        clock.validate_native(result.native)
    reader=result.native.financial_audit_page_v1
    pages=collect_financial_audit_pages(header,reader,maximum_pages=2048,maximum_rows=100000,maximum_bytes=16*1024**2)
    again=collect_financial_audit_pages(header,reader,maximum_pages=2048,maximum_rows=100000,maximum_bytes=16*1024**2)
    require(pages.identity==again.identity,'action retained facts changed between bounded reads')
    return binding, pages


def financial_action_metrics(result, *, interval=None):
    """Produce a closed-action report independently of episode availability."""
    binding, pages = _financial_action_context(result)
    if interval is not None and type(binding.plan) is not FinancialActionPlanV6:
        raise OutcomeUnavailable('explicit native action scope requires physical receipt authority V6')
    executed, metadata = binding.executed, result.metadata
    if type(binding.plan) in _PARTITIONED_PLANS:
        from .financial_action_partition import partitioned_action_metrics
        return partitioned_action_metrics(result, binding, pages,
            history=result.metadata.get("financial_action_history_v1"), interval=interval)
    account,currency,quantum,opening,net,fee,capital=_cash(pages)
    validate_financial_units(metadata,pages,currency)
    from .financial_action_funding import native_action_funding
    funding=native_action_funding((pages,),accounts=(account,),currencies=(currency,))
    funding_count=funding.for_accounts((account,))[currency]
    pending=_pending(pages)
    from .financial_action_orders import order_obligations
    extra,order_identity=order_obligations(result,account)
    pending.extend(extra)
    pending=tuple(sorted(set(pending)))
    source_identity=hashlib.sha256(_encode([binding.plan.identity,executed.result_identity,pages.identity,order_identity])).hexdigest()
    from ..metrics.reporting.action_lifecycle import ActionRosterV2,ActionCompletionV1
    from ..metrics.reporting.ledger_inputs import LedgerObservations,RecordedOutcome
    from ..metrics.report_contracts import ReportingContractV1,ReportingCoverageV1
    from ..metrics.reporting.ledger import reduce_ledger
    from .financial_outcomes import _amount
    horizon=executed.request.closing_ns
    name=binding.plan.action_id
    row_id=source_identity+':native-cash-lifetime'
    completion=ActionCompletionV1(action_id=name,source_identity=source_identity,
        request_identity=executed.request.identity,result_identity=source_identity,observed_at_ns=horizon,
        available_at_ns=horizon,membership_complete=True,status='open' if pending else 'closed',
        pending_obligation_ids=pending,terminal_at_ns=None if pending else horizon,
        terminal_sequence=None if pending else 0,completion_witness=None if pending else source_identity)
    row=RecordedOutcome(trade_id=row_id,symbol='whole-account:'+str(account),side='mixed',currency=f'currency:{currency}',
        opened_at_ns=executed.request.opening_ns,closed_at_ns=None if pending else horizon,close_sequence=0,
        action_id=name,net_pnl=_amount(net,quantum),allocated_fee=_amount(fee,quantum),
        allocated_funding_cost=_amount(-funding_count,quantum),
        close_reason=None if pending else 'OBSERVED_ALL_OBLIGATIONS_DISCHARGED_AT_DECLARED_HORIZON')
    coverage=ReportingCoverageV1(result_identity=source_identity,producer='native_whole_request_action_v1',
        profile='complete-native-obligations-and-cash-v1',ledger='complete',retained_rows=1,dropped_rows=0)
    roster=ActionRosterV2(action_id=name,outcome_ids=(row_id,),shared_net_adjustment=0.,
        allocation_witness=source_identity+':all-native-costs-once',completion=completion)
    ledger=LedgerObservations(records=(row,),coverage=coverage,matching='recorded_lot',rosters=(roster,),valuation_time_ns=horizon)
    contract=ReportingContractV1(scope='full',unit='closed_action',currency=f'currency:{currency}',
        baseline_equity=_amount(opening,quantum),baseline_time_ns=executed.request.opening_ns,scope_end_ns=horizon,
        sampling='explicit_period_returns',annual_periods=365.,equity_clock='recorded_event',matching='recorded_lot',
        grouping='authoritative_action_id',ledger_scope='closed_in_scope_lifetime',cost_basis='authoritative_net',
        slippage_basis='included_in_fill_price')
    reduced=reduce_ledger(ledger,contract).to_metadata()
    return dict(status='available',reason=None,population='explicit_whole_request_action',source_identity=source_identity,
        result_identity=source_identity,source=dict(schema='quantbt.financial-action-source.v1',
            plan_identity=binding.plan.identity,request_identity=executed.request.identity,audit_identity=pages.identity,
            completion=completion.to_metadata(),net_native_count=net,fee_native_count=fee,external_capital_count=capital,
            funding_native_count=funding_count,funding_attribution=funding.to_metadata(),
            costs='NATIVE_CASH_BUCKETS_ONCE_NOT_EQUITY_OR_ORDER_COMPLETION',order_identity=order_identity),
        contract=contract.to_metadata(),**reduced)
