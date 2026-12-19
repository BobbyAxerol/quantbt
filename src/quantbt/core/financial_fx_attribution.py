"""Analytical action FX attribution from native counts and qualified fixings."""
from dataclasses import dataclass

from .financial_action_cash import require,_effective_operations,_fee_owner
from .financial_action_plan import FinancialActionPlanV6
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
    interest:tuple
    record_rows:tuple
    policy_json:bytes

    def for_scope(self,accounts):
        require(type(accounts) is tuple and all(type(a) is int for a in accounts)
            and accounts in self.scopes,'exact predeclared FX action scope required')
        selected=set(accounts)
        result = dict(foreign_capital_count=sum(n for a,n in self.foreign_capital if a in selected),
            fee_count=sum(n for a,n in self.fees if a in selected),
            funding_count=sum(n for a,n in self.funding if a in selected),
            opening_foreign_count=sum(n for a,n in self.opening_foreign if a in selected))
        owned_interest = [(accrued, paid) for a, accrued, paid in self.interest if a in selected]
        if owned_interest:
            result.update(accrued_interest_count=sum(a for a, _ in owned_interest),
                          paid_interest_count=sum(p for _, p in owned_interest))
        return result
    def to_metadata(self):
        payload=dict(schema='quantbt.financial-action-fx-attribution.v1',sources=self.source_identities,
            accounts=self.accounts,reporting_currency=self.currency,scopes=self.scopes,foreign_capital_counts=self.foreign_capital,
            fee_counts=self.fees,funding_counts=self.funding,opening_foreign_counts=self.opening_foreign,
            policy=_decode(self.policy_json),fixings=[_decode(r) for r in self.record_rows],
            rounding_scope='PER_MONETARY_ROOT',financial_executions=0,
            native_cash_or_matching_changed=False,capital_basis='PREDECLARED_PHYSICAL_ACTION_BOUNDARY')
        if self.interest:
            payload['interest_counts'] = self.interest
        return dict(**payload,identity=_digest(payload))

def _fx_knowledge(source, predecessor):
    knowledge = FinancialFxKnowledgeV1(source)
    if type(source.segment.binding.plan) is FinancialActionPlanV6:
        if predecessor is not None:
            knowledge.inherit_quote_witnesses(predecessor)
            knowledge.inherit_funding_inputs(predecessor)
        knowledge.continue_source_authority(predecessor)
    return knowledge


def scope_opening_fx_cash(sources, currency, start, *, include_debt=False):
    """Read cash and its net debt adjustment just before the inclusive start."""
    source = sources[-1]
    knowledge = None
    for segment in sources:
        knowledge = _fx_knowledge(segment, knowledge)
    opening = source.pages.rows('account.opening_balances')
    values = {(row['account'], row['currency']): row['available'] for row in opening}
    liabilities = {(row['account'], row['currency']): row['principal'] + row['interest']
                   for row in opening} if include_debt else {}
    for posting in source.pages.rows('account.cash_postings'):
        if posting['available_at'] >= start:
            continue
        key = posting['account'], posting['currency']
        if posting['bucket'] == 'Available':
            values[key] = posting['after_count']
        elif include_debt and posting['bucket'] in ('Principal', 'Interest'):
            liabilities[key] = liabilities.get(key, 0) + posting['after_count'] - posting['before_count']
    definitions = {row['currency']: row for row in source.pages.rows('account.plan_currencies')}
    reporting = definitions[currency]
    quotes, witnesses = {}, []
    baseline = debt_adjustment = 0
    for account, denomination in sorted(values.keys() | liabilities.keys()):
        count = values.get((account, denomination), 0)
        owed = liabilities.get((account, denomination), 0)
        if denomination == currency:
            baseline += count
            debt_adjustment += owed
        elif count or owed:
            if denomination not in quotes:
                quotes[denomination] = knowledge.quote_before_scope(denomination, start)
            quote, witness = quotes[denomination]
            terms = quote, reporting['quantum'], reporting['rounding']
            quantum = definitions[denomination]['quantum']
            amount = convert_fx_count(count, quantum, *terms)
            details = dict(account=account, native_count=count, reporting_count=amount, **witness)
            if owed:
                net = convert_fx_count(count - owed, quantum, *terms)
                debt_adjustment += amount - net
                details.update(native_debt_count=owed, reporting_net_count=net)
            baseline += amount
            witnesses.append(details)
    return baseline, debt_adjustment, witnesses


def _fee_totals(pages):
    """One signed amount per operation vintage and denomination before FX rounding."""
    totals = {}
    for fee in pages.rows('account.fees'):
        amounts = totals.setdefault(fee['operation_row'], {})
        currency = fee['currency']
        amounts[currency] = amounts.get(currency, 0) + fee['count']
    return totals


def attribute_action_fx(sources,plan,*,opening,expected_capital,expected_fees,expected_funding,native_debt=None):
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
    interest = {}
    native_interest = {}
    opening_foreign=dict.fromkeys(accounts,0);records=[];bytes_used=0
    policy=sources[0].policy.to_metadata()
    def retain(row):
        nonlocal bytes_used
        encoded=_encode(row);bytes_used+=len(encoded)
        if bytes_used>16*1024**2 or len(records)>=200_000:
            raise OutcomeUnavailable('FX attribution exceeds16MiB/200000fixing records')
        records.append(encoded)
    from .financial_correction_history import detached_fill_corrections
    knowledge = None
    previous_pages = []
    history_knowledge = {}
    journal_start = 0
    for index,source in enumerate(sources):
        source.validate()
        require(source.segment.binding.plan.identity==plan.identity and source.policy.to_metadata()==policy,
            'FX sources changed before-execution action membership or fixing policy')
        require(source.pages.rows('account.plan_currencies')==definitions,'FX history currency definitions differ')
        knowledge = _fx_knowledge(source, knowledge)
        original=source.pages.rows('account.operations')
        detached = detached_fill_corrections(source.pages, previous_pages)
        imported = source.imports_correction_journal
        if not imported:
            journal_start = index
        expanded = imported and source.revised is not None
        if detached or expanded:
            require(source.revised is not None and journal_start < index,
                    'detached FX revision lacks its complete native book')
            opening_pages = previous_pages[journal_start]
            for name in ('opening_balances', 'opening_positions'):
                require(source.revised.rows('account.'+name) == opening_pages.rows('account.'+name),
                        'detached FX revised opening differs from its original lifetime')
        aliases={r['operation_id']:(knowledge, r['operation_id']) for r in original
                 if r['parent_row'] is None and r['kind']!='Correction'}
        for r in original:
            if r['parent_row'] is None and r['kind']=='Correction':
                link = detached.get(r['operation_id'])
                if link is not None:
                    aliases[r['target']] = history_knowledge[link.original_pages.identity], r['target']
                require(r['target'] in aliases,'FX correction lacks its original monetary root')
                aliases[r['operation_id']]=aliases[r['target']]
        cache={}
        def fixing(identity,c):
            require(identity in aliases and c in quantum,'FX root/currency lacks native original authority')
            original_knowledge, root = aliases[identity]
            key = original_knowledge, root, c
            if key not in cache:cache[key]=original_knowledge.quote_at_root(root,c)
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
        # The prefix has already contributed its cash and fees. Project only
        # this segment and charge the delta for revisions of earlier fills.
        current=source.pages if detached or expanded else source.current_pages
        operations,effective=_effective_operations(current, detached)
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
        # Keep per-ordinal authority above. Round monetary roots, never the
        # fee lines separately or the difference between two revisions.
        for operation_row, amounts in _fee_totals(current).items():
            op = by_row.get(operation_row)
            if op is None:
                continue
            owner = _fee_owner(op, claims)
            for denomination, count in amounts.items():
                require((owner, denomination) in native_fees, 'FX fee lacks its current native payer/currency')
                native_fees[owner, denomination] += count
                fees[owner] += value(op['operation_id'], denomination, count, 'CURRENT_FEE', owner)
        revised_targets = set()
        prior_totals = {}
        for link in detached.values():
            identity = link.original['operation_id']
            if identity in revised_targets:
                continue
            revised_targets.add(identity)
            owner = link.prior['account']
            page_id = link.prior_pages.identity
            if page_id not in prior_totals:
                prior_totals[page_id] = _fee_totals(link.prior_pages)
            for denomination, count in prior_totals[page_id].get(link.prior['row'], {}).items():
                native_fees[owner, denomination] -= count
                fees[owner] -= value(identity, denomination, count, 'SUPERSEDED_DETACHED_FEE', owner)
        for op in effective.values():
            if native_debt and op['kind'] in ('AccrueInterest', 'PayInterest'):
                owner, denomination = op['account'], op['currency']
                require((owner, denomination) in native_debt, 'FX interest lacks its actual native debt owner')
                kind_index = 0 if op['kind'] == 'AccrueInterest' else 1
                native_interest.setdefault((owner, denomination), [0, 0])[kind_index] += op['count']
                label = 'NATIVE_ACCRUED_INTEREST' if kind_index == 0 else 'NATIVE_PAID_INTEREST'
                interest.setdefault(owner, [0, 0])[kind_index] += value(
                    op['operation_id'], denomination, op['count'], label, owner
                )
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
        previous_pages.append(source.pages)
        history_knowledge[source.pages.identity] = knowledge
    require(native_capital==expected_capital and native_fees==expected_fees and native_funding==expected_funding,
        'FX current capital/fee/funding population differs from actual native reconciliation')
    if native_debt:
        require(all(native_interest.get(key, [0, 0]) == [counts['accrued_interest_count'], counts['paid_interest_count']]
                    for key, counts in native_debt.items()), 'FX interest differs from the native cash and liability proof')
    return FinancialActionFxAttributionV1(tuple(s.identity for s in sources),accounts,currency,tuple(scope.accounts for scope in plan.actions),
        tuple(capital.items()),tuple(fees.items()),tuple(funding.items()),tuple(opening_foreign.items()),
        tuple((owner, *values) for owner, values in sorted(interest.items())), tuple(records),_encode(policy))
