"""Descriptive native action funding costs; authoritative net is never changed."""
from dataclasses import dataclass,field
import hashlib

from .financial_action_cash import _effective_operations,require,SIGNS
from .financial_outcome_pages import FinancialAuditPagesV1,_encode
from .financial_position_episodes import _unsigned,_signed
from .outcome_source import OutcomeUnavailable


def _sha(value):
    require(type(value) is str and len(value)==64 and all(c in '0123456789abcdef' for c in value),
        'exact native funding source digest required')


@dataclass(frozen=True,slots=True,kw_only=True)
class NativeActionFundingV2:
    source_identities:tuple[str,...]
    accounts:tuple[int,...]
    currencies:tuple[int,...]
    # Current native operation: source, operation, row, revision, account, currency, count.
    operations:tuple[tuple[str,int,int,int,int,int,int],...]
    counts:tuple[tuple[int,int,int],...]
    # Any nonzero original/current funding, including superseded vintages.
    activity:tuple[tuple[int,int],...]
    identity:str=field(init=False)

    def __post_init__(self):
        self._fields();object.__setattr__(self,'identity',self._identity())

    def _payload(self):
        return dict(schema='quantbt.native-action-funding.v2',source_identities=self.source_identities,
            accounts=self.accounts,currencies=self.currencies,operations=self.operations,counts=self.counts,activity=self.activity)

    def _identity(self):return hashlib.sha256(_encode(self._payload())).hexdigest()

    def _fields(self):
        require(type(self) is NativeActionFundingV2 and all(type(v) is tuple for v in
            (self.source_identities,self.accounts,self.currencies,self.operations,self.counts,self.activity)),
            'exact immutable native funding vector required')
        require(1<=len(self.source_identities)<=64 and len(set(self.source_identities))==len(self.source_identities),
            'complete distinct native funding source segments required')
        for value in self.source_identities:_sha(value)
        for roster,bits,label in ((self.accounts,32,'account'),(self.currencies,16,'currency')):
            require(bool(roster) and len(set(roster))==len(roster),'distinct native funding '+label+' roster required')
            for value in roster:_unsigned(value,label,bits)
        expected={(a,c):0 for a in self.accounts for c in self.currencies};seen=set()
        active=set()
        for row in self.activity:
            require(type(row) is tuple and len(row)==2,'immutable native funding activity key required')
            _unsigned(row[0],'funding activity account',32);_unsigned(row[1],'funding activity currency',16)
            require(row in expected and row not in active,'duplicate/foreign native funding activity')
            active.add(row)
        require(self.activity==tuple(sorted(active)),'canonical funding activity order required')
        for row in self.operations:
            require(type(row) is tuple and len(row)==7,'immutable native funding operation reference required')
            source,operation,index,revision,account,currency,count=row
            require(source in self.source_identities and (source,operation) not in seen,
                'duplicate or foreign funding operation reference')
            _unsigned(operation,'funding operation');_unsigned(index,'funding operation row')
            _unsigned(revision,'funding revision',32);_unsigned(account,'funding account',32)
            _unsigned(currency,'funding currency',16);_signed(count,'native funding count')
            require((account,currency) in expected,'funding operation lacks native account/currency ownership')
            require(count==0 or (account,currency) in active,'nonzero native funding lacks its activity evidence')
            expected[account,currency]+=count;seen.add((source,operation))
        for row in self.counts:
            require(type(row) is tuple and len(row)==3 and type(row[2]) is int,'exact immutable funding aggregate row required')
            _unsigned(row[0],'aggregate funding account',32);_unsigned(row[1],'aggregate funding currency',16)
        require(self.counts==tuple((a,c,count) for (a,c),count in sorted(expected.items())),
            'native funding aggregate differs from complete current operations')

    def validate(self):
        self._fields();require(self.identity==self._identity(),'native action funding vector changed')

    def for_accounts(self,accounts):
        self.validate()
        require(type(accounts) is tuple and bool(accounts) and len(set(accounts))==len(accounts)
            and all(type(a) is int and a in self.accounts for a in accounts),'declared funding account subset required')
        return {c:sum(n for a,k,n in self.counts if a in accounts and k==c) for c in self.currencies}

    def reporting_cost_count(self,accounts,currency):
        values=self.for_accounts(accounts)
        require(type(currency) is int and currency in values,'declared native funding reporting currency required')
        if any(a in accounts and c!=currency for a,c in self.activity):return None
        return -values[currency]

    def to_metadata(self):
        self.validate();return dict(self._payload(),identity=self.identity,
            authority='COMPLETE_CURRENT_NATIVE_FUNDING_OPERATIONS_NOT_RATES_OR_EQUITY',
            cash_reconciliation='CURRENT_FUNDING_MINUS_SEPARATE_CURRENT_FEES_EQUALS_ACTUAL_SIGNED_ROOT_POSTINGS',
            fx_policy='ANY_NONZERO_FOREIGN_FUNDING_ACTIVITY_REQUIRES_RECORDED_CONVERSION_BASIS_EVEN_IF_NET_ZERO',
            sign='ALLOCATION_COST_IS_NEGATIVE_SIGNED_NATIVE_FUNDING',
            authoritative_net_changed=False,foreign_conversion_inferred=False)

    def __reduce__(self):
        self.validate();return _restore,(self.source_identities,self.accounts,self.currencies,self.operations,self.counts,self.activity,self.identity)


def _restore(sources,accounts,currencies,operations,counts,activity,identity):
    value=NativeActionFundingV2(source_identities=sources,accounts=accounts,currencies=currencies,
        operations=operations,counts=counts,activity=activity)
    require(value.identity==identity,'transported native action funding identity mismatch');return value


def _funding_postings(page,effective,detached):
    """Reconcile funding roots through actual correction deltas, not total NAV."""
    operations=page.rows('account.operations')
    aliases={op['operation_id']:op['operation_id'] for op in operations
        if op['parent_row'] is None and op['kind']!='Correction'}
    for op in operations:
        if op['parent_row'] is None and op['kind']=='Correction':
            require(op['target'] in aliases or op['operation_id'] in detached,
                    'funding correction has no original posting root')
            aliases[op['operation_id']]=aliases.get(op['target'], op['target'])
    eligible={key:op for key,op in effective.items() if op['kind']=='SettledCashflow' and op['channel']=='Funding'}
    by_root={key:{} for key in eligible};fees={}
    for fee in page.rows('account.fees'):
        fees.setdefault(fee['operation_row'],[]).append(fee)
    for row in page.rows('account.cash_postings'):
        require(row['operation_id'] in aliases and row['bucket'] in SIGNS,
            'native funding posting lacks its original root/bucket')
        root=aliases[row['operation_id']]
        if root not in by_root:continue
        key=row['account'],row['currency'];values=by_root[root]
        values[key]=values.get(key,0)+SIGNS[row['bucket']]*(row['after_count']-row['before_count'])
    for root,op in eligible.items():
        expected={(op['account'],op['currency']):op['count']}
        for fee in fees.get(op['row'],()):
            key=op['account'],fee['currency'];expected[key]=expected.get(key,0)-fee['count']
        require({k:v for k,v in by_root[root].items() if v}=={k:v for k,v in expected.items() if v},
            'native funding amount/current fees differ from actual signed root postings')


def native_action_funding(pages,*,accounts,currencies):
    require(type(pages) is tuple and 1<=len(pages)<=64
        and all(type(p) is FinancialAuditPagesV1 for p in pages),'complete immutable native funding pages required')
    require(type(accounts) is tuple and type(currencies) is tuple,'immutable native funding account/currency roster required')
    references=[];sources=[];counts={(a,c):0 for a in accounts for c in currencies};definitions=None;activity=set()
    work=sum(len(p.rows('account.operations')) for p in pages)
    if work>200_000:raise OutcomeUnavailable('native action funding source exceeds200000 operation rows')
    from .financial_correction_history import detached_fill_corrections
    for index, page in enumerate(pages):
        page.validate();sources.append(page.identity)
        unit_rows=tuple(sorted(_encode({k:v for k,v in r.items() if k!='row'}) for r in page.rows('account.plan_currencies')))
        if definitions is None:definitions=unit_rows
        else:require(definitions==unit_rows,'native funding history currency definition/rounding changed')
        require({r['account'] for r in page.rows('account.plan_accounts')}==set(accounts)
            and {r['currency'] for r in page.rows('account.plan_currencies')}==set(currencies),
            'native funding pages differ from physical account/currency roster')
        detached = detached_fill_corrections(page, pages[:index])
        _,effective=_effective_operations(page, detached)
        _funding_postings(page,effective,detached)
        for op in page.rows('account.operations'):
            if op['kind']=='SettledCashflow' and op['channel']=='Funding' and op['count']:
                key=op['account'],op['currency'];require(key in counts,'foreign historical funding activity owner/currency')
                activity.add(key)
        for op in effective.values():
            if op['kind']!='SettledCashflow' or op['channel']!='Funding':continue
            key=op['account'],op['currency'];require(key in counts,'foreign native funding owner/currency')
            counts[key]+=op['count'];references.append((page.identity,op['operation_id'],op['row'],
                op['revision'],*key,op['count']))
    return NativeActionFundingV2(source_identities=tuple(sources),accounts=accounts,currencies=currencies,
        operations=tuple(references),counts=tuple((a,c,n) for (a,c),n in sorted(counts.items())),activity=tuple(sorted(activity)))
