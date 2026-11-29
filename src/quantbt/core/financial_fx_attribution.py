"""Analytical action FX attribution from native counts and qualified fixings."""
from dataclasses import dataclass

from .financial_action_cash import require,_effective_operations,_fee_owner
from .financial_fx_source import FinancialActionFxSourceV1
from .financial_fx_knowledge import FinancialFxKnowledgeV1
from .financial_fx_fixing import convert_fx_count
from .financial_outcome_pages import _encode,_decode
from .financial_funding_attribution import _digest
from .outcome_source import OutcomeUnavailable

@dataclass(frozen=True,slots=True)
class FinancialActionFxAttributionV1:
    """Transient deterministic reduction; retained authority lives in sources."""
    source_identities:tuple
    accounts:tuple
    currency:int
    scopes:tuple
    foreign_capital:tuple
    fees:tuple
    funding:tuple
    opening_foreign:tuple
    record_rows:tuple
    policy_json:bytes

    def for_scope(self,accounts):
        require(type(accounts) is tuple and all(type(a) is int for a in accounts)
            and accounts in self.scopes,'exact predeclared FX action scope required')
        selected=set(accounts)
        return dict(foreign_capital_count=sum(n for a,n in self.foreign_capital if a in selected),
            fee_count=sum(n for a,n in self.fees if a in selected),
            funding_count=sum(n for a,n in self.funding if a in selected),
            opening_foreign_count=sum(n for a,n in self.opening_foreign if a in selected))
    def to_metadata(self):
        payload=dict(schema='quantbt.financial-action-fx-attribution.v1',sources=self.source_identities,
            accounts=self.accounts,reporting_currency=self.currency,scopes=self.scopes,foreign_capital_counts=self.foreign_capital,
            fee_counts=self.fees,funding_counts=self.funding,opening_foreign_counts=self.opening_foreign,
            policy=_decode(self.policy_json),fixings=[_decode(r) for r in self.record_rows],
            rounding_scope='PER_MONETARY_ROOT',financial_executions=0,
            native_cash_or_matching_changed=False,capital_basis='PREDECLARED_PHYSICAL_ACTION_BOUNDARY')
        return dict(**payload,identity=_digest(payload))

def scope_opening_fx_cash(source, currency, start):
    """Value native Available cash immediately before the inclusive start."""
    values = {(row['account'], row['currency']): row['available']
              for row in source.pages.rows('account.opening_balances')}
    for posting in source.pages.rows('account.cash_postings'):
        if posting['bucket'] == 'Available' and posting['available_at'] < start:
            values[posting['account'], posting['currency']] = posting['after_count']
    definitions = {row['currency']: row for row in source.pages.rows('account.plan_currencies')}
    reporting = definitions[currency]
    knowledge = FinancialFxKnowledgeV1(source)
    quotes, witnesses = {}, []
    baseline = 0
    for (account, c), count in sorted(values.items()):
        if c == currency:
            baseline += count
        elif count:
            if c not in quotes:
                quotes[c] = knowledge.quote_before_scope(c, start)
            quote, witness = quotes[c]
            amount = convert_fx_count(count, definitions[c]['quantum'], quote,
                                      reporting['quantum'], reporting['rounding'])
            baseline += amount
            witnesses.append(dict(account=account, native_count=count, reporting_count=amount, **witness))
    return baseline, witnesses


def attribute_action_fx(sources,plan,*,opening,expected_capital,expected_fees,expected_funding):
    require(type(sources) is tuple and sources and all(type(s) is FinancialActionFxSourceV1 for s in sources),
        'complete immutable actual FX source sequence required')
    require(len({s.segment.identity for s in sources})==len(sources),'duplicate actual FX source segment')
    accounts=plan.accounts;currency=plan.reporting_currency
    action_for={a:scope.action_id for scope in plan.actions for a in scope.accounts}
    def external(row):return action_for.get(row['from'])!=action_for.get(row['to'])
    definitions=sources[0].pages.rows('account.plan_currencies')
    quantum={r['currency']:r['quantum'] for r in definitions}
    rounding={r['currency']:r['rounding'] for r in definitions}
    require(currency in quantum,'declared FX reporting currency absent from native plan')
    keys={(a,c) for a in accounts for c in quantum}
    native_capital=dict.fromkeys(keys,0);native_fees=dict.fromkeys(keys,0);native_funding=dict.fromkeys(keys,0)
    capital=dict.fromkeys(accounts,0);fees=dict.fromkeys(accounts,0);funding=dict.fromkeys(accounts,0)
    opening_foreign=dict.fromkeys(accounts,0);records=[];bytes_used=0
    policy=sources[0].policy.to_metadata()
    def retain(row):
        nonlocal bytes_used
        encoded=_encode(row);bytes_used+=len(encoded)
        if bytes_used>16*1024**2 or len(records)>=200_000:
            raise OutcomeUnavailable('FX attribution exceeds16MiB/200000fixing records')
        records.append(encoded)
    for index,source in enumerate(sources):
        source.validate()
        require(source.segment.binding.plan.identity==plan.identity and source.policy.to_metadata()==policy,
            'FX sources changed before-execution action membership or fixing policy')
        require(source.pages.rows('account.plan_currencies')==definitions,'FX history currency definitions differ')
        knowledge=FinancialFxKnowledgeV1(source)
        original=source.pages.rows('account.operations')
        aliases={r['operation_id']:r['operation_id'] for r in original if r['parent_row'] is None and r['kind']!='Correction'}
        for r in original:
            if r['parent_row'] is None and r['kind']=='Correction':
                require(r['target'] in aliases,'FX correction lacks its original monetary root')
                aliases[r['operation_id']]=aliases[r['target']]
        cache={}
        def fixing(identity,c):
            require(identity in aliases and c in quantum,'FX root/currency lacks native original authority')
            key=aliases[identity],c
            if key not in cache:cache[key]=knowledge.quote_at_root(*key)
            return cache[key]
        def value(identity,c,count,kind,owner=None):
            if c==currency:return count
            if not count:return 0
            quote,witness=fixing(identity,c)
            converted=convert_fx_count(count,quantum[c],quote,quantum[currency],rounding[currency])
            retain(dict(source=source.identity,kind=kind,account=owner,native_count=count,
                reporting_count=converted,**witness))
            return converted
        # Establish all original nonzero foreign activity, even where the
        # current accounting vintage became zero. This supplies the authority
        # that the default foreign-activity guard deliberately refuses to guess.
        for row in source.pages.rows('account.capital_flows'):
            if row['currency']!=currency and row['count'] and external(row):
                _,witness=fixing(row['operation_id'],row['currency'])
                retain(dict(source=source.identity,kind='ORIGINAL_CAPITAL_AUTHORITY_ONLY',
                    native_flow_row=row['row'],**witness))
        for row in source.pages.rows('account.fees'):
            if row['currency']!=currency and row['count']:
                _,witness=fixing(original[row['operation_row']]['operation_id'],row['currency'])
                retain(dict(source=source.identity,kind='ORIGINAL_FEE_AUTHORITY_ONLY',
                    native_operation_row=row['operation_row'],native_fee_ordinal=row['ordinal'],**witness))
        for op in original:
            if (op['parent_row'] is None and op['kind']=='SettledCashflow' and op['channel']=='Funding'
                and op['currency']!=currency and op['count']):
                _,witness=fixing(op['operation_id'],op['currency'])
                retain(dict(source=source.identity,kind='ORIGINAL_FUNDING_AUTHORITY_ONLY',**witness))
        current=source.current_pages
        operations,effective=_effective_operations(current)
        by_row={r['row']:r for r in effective.values()}
        known={r['operation_id']:r for r in operations if r['parent_row'] is None}
        claims={r['claim_id']:r['from'] for r in operations if r['kind']=='TransferPending'}
        claims.update({r['claim_id']:r['from'] for r in current.rows('account.opening_transfer_claims')})
        for row in current.rows('account.capital_flows'):
            require(row['operation_id'] in known and row['currency'] in quantum,'current FX capital lacks native root/currency')
            c=row['currency'];crosses=external(row)
            converted=value(row['operation_id'],c,row['count'],'CURRENT_EXTERNAL_CAPITAL') if crosses else 0
            for field,sign in (('from',-1),('to',1)):
                owner=row[field]
                if owner is not None:
                    require((owner,c) in native_capital,'FX capital has undeclared physical owner')
                    native_capital[owner,c]+=sign*row['count']
                    if c!=currency and crosses:capital[owner]+=sign*converted
        for row in current.rows('account.fees'):
            op=by_row.get(row['operation_row'])
            if op is None:continue
            owner=_fee_owner(op,claims);c=row['currency']
            require((owner,c) in native_fees,'FX fee lacks its current native payer/currency')
            native_fees[owner,c]+=row['count']
            fees[owner]+=value(op['operation_id'],c,row['count'],'CURRENT_FEE',owner)
        for op in effective.values():
            if op['kind']!='SettledCashflow' or op['channel']!='Funding':continue
            owner,c=op['account'],op['currency']
            require((owner,c) in native_funding,'FX funding lacks its current native owner/currency')
            native_funding[owner,c]+=op['count']
            funding[owner]+=value(op['operation_id'],c,op['count'],'CURRENT_OBSERVED_FUNDING',owner)
        if index==0:
            for (owner,c),state in opening.items():
                if c==currency or state['Available']==0:continue
                quote,witness=knowledge.quote_at_opening(c)
                converted=convert_fx_count(state['Available'],quantum[c],quote,quantum[currency],rounding[currency])
                opening_foreign[owner]+=converted
                retain(dict(source=source.identity,kind='OPENING_FOREIGN_AVAILABLE',account=owner,
                    native_count=state['Available'],reporting_count=converted,**witness))
    require(native_capital==expected_capital and native_fees==expected_fees and native_funding==expected_funding,
        'FX current capital/fee/funding population differs from actual native reconciliation')
    return FinancialActionFxAttributionV1(tuple(s.identity for s in sources),accounts,currency,tuple(scope.accounts for scope in plan.actions),
        tuple(capital.items()),tuple(fees.items()),tuple(funding.items()),tuple(opening_foreign.items()),
        tuple(records),_encode(policy))
