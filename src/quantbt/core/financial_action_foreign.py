"""Original foreign capital/cost activity is not a reporting-currency fixing."""
from dataclasses import dataclass,field

from .financial_outcome_pages import FinancialAuditPagesV1,_encode
from .financial_funding_attribution import _digest,_sha
from .financial_position_episodes import _unsigned,_signed
from .financial_action_cash import require,_fee_owner
from .outcome_source import OutcomeUnavailable

@dataclass(frozen=True,slots=True,kw_only=True)
class NativeActionForeignActivityV1:
    source_identities:tuple
    accounts:tuple
    currencies:tuple
    capital:tuple
    fees:tuple
    identity:str=field(init=False)

    def __post_init__(self):
        self._fields();object.__setattr__(self,'identity',_digest(self._payload()))

    def _fields(self):
        require(type(self) is NativeActionForeignActivityV1,'exact native foreign activity required')
        for values in (self.source_identities,self.accounts,self.currencies,self.capital,self.fees):
            require(type(values) is tuple,'immutable native foreign activity tuples required')
        require(1<=len(self.source_identities)<=64 and all(type(s) is str for s in self.source_identities)
            and len(set(self.source_identities))==len(self.source_identities),
            'distinct original foreign activity sources required')
        for value in self.source_identities:_sha(value)
        for values,bits in ((self.accounts,32),(self.currencies,16)):
            require(values and all(type(v) is int for v in values) and len(set(values))==len(values),
                'distinct native foreign activity owners/units required')
            for value in values:_unsigned(value,'native foreign activity owner/unit',bits)
        if len(self.capital)+len(self.fees)>200_000:
            raise OutcomeUnavailable('foreign activity exceeds200000source rows')
        for kind,rows in (('capital',self.capital),('fees',self.fees)):
            seen=set()
            for row in rows:
                require(type(row) is tuple and len(row)==7 and row[0] in self.source_identities,
                    'exact original foreign activity reference required')
                if kind=='capital':
                    source,ordinal,operation,source_owner,destination,currency,count=row
                    _unsigned(operation,'native capital operation')
                    for owner in (source_owner,destination):
                        require(owner is None or type(owner) is int and owner in self.accounts,
                            'capital activity lacks a declared physical owner')
                    require(source_owner is not None or destination is not None,'capital activity lacks both owners')
                    key=source,ordinal
                else:
                    source,ordinal,fee_ordinal,operation,owner,currency,count=row
                    _unsigned(fee_ordinal,'native fee ordinal');_unsigned(operation,'native fee operation')
                    require(type(owner) is int and owner in self.accounts,'fee activity lacks its original native payer')
                    key=source,ordinal,fee_ordinal
                _unsigned(ordinal,'native activity row');_unsigned(currency,'native activity currency',16)
                _signed(count,'signed native activity count')
                require(currency in self.currencies and count!=0 and key not in seen,
                    'duplicate/zero/foreign-unit native activity reference')
                seen.add(key)
        _encode(self._payload(),16*1024**2)

    def _payload(self):
        return dict(schema='quantbt.native-action-foreign-activity.v1',source_identities=self.source_identities,
            accounts=self.accounts,currencies=self.currencies,capital=self.capital,fees=self.fees)
    def validate(self):
        self._fields();require(self.identity==_digest(self._payload()),'native foreign activity identity mismatch')
    def _scope(self,accounts,currency):
        self.validate()
        require(type(accounts) is tuple and accounts and all(type(a) is int for a in accounts)
            and len(set(accounts))==len(accounts) and set(accounts)<=set(self.accounts),
            'exact declared foreign activity scope required')
        require(type(currency) is int and currency in self.currencies,'declared reporting currency required')
        return set(accounts)
    def requires_capital_basis(self,accounts,currency):
        selected=self._scope(accounts,currency)
        # A transfer within the same action is not external contributed capital.
        return any(c!=currency and (source in selected)!=(destination in selected)
            for _,_,_,source,destination,c,_ in self.capital)
    def requires_fee_basis(self,accounts,currency):
        selected=self._scope(accounts,currency)
        return any(owner in selected and c!=currency for _,_,_,_,owner,c,_ in self.fees)
    def to_metadata(self):
        self.validate()
        return dict(**self._payload(),identity=self.identity,
            lens='ALL_OBSERVED_CAPITAL_AND_COST_ACTIVITY_NOT_CURRENT_NET_TOTAL',
            internal_action_transfers_are_external_capital=False,
            foreign_conversion_inferred=False,authoritative_net_changed=False)
    def __reduce__(self):
        self.validate();return _restore,(self.source_identities,self.accounts,self.currencies,self.capital,self.fees,self.identity)

def _restore(sources,accounts,currencies,capital,fees,identity):
    value=NativeActionForeignActivityV1(source_identities=sources,accounts=accounts,currencies=currencies,capital=capital,fees=fees)
    require(value.identity==identity,'transported native foreign activity identity mismatch')
    return value

def native_action_foreign_activity(pages,*,accounts,currencies):
    require(type(pages) is tuple and pages and all(type(p) is FinancialAuditPagesV1 for p in pages),
        'original immutable native pages required for foreign activity')
    if sum(p.metadata()['sections']['account.fees']+p.metadata()['sections']['account.capital_flows'] for p in pages)>200_000:
        raise OutcomeUnavailable('foreign activity exceeds200000source rows')
    capital=[];fees=[]
    for page in pages:
        page.validate();operations=page.rows('account.operations')
        roots={r['operation_id']:r for r in operations if r['parent_row'] is None}
        claims={r['claim_id']:r['from'] for r in operations if r['kind']=='TransferPending'}
        claims.update({r['claim_id']:r['from'] for r in page.rows('account.opening_transfer_claims')})
        for row in page.rows('account.capital_flows'):
            require(row['operation_id'] in roots and row['economic_at']==roots[row['operation_id']]['economic_at'],
                'foreign capital activity lacks its actual root/clock')
            if row['count']:
                capital.append((page.identity,row['row'],row['operation_id'],row['from'],row['to'],row['currency'],row['count']))
        for row in page.rows('account.fees'):
            require(0<=row['operation_row']<len(operations),'foreign fee activity lacks its actual operation')
            op=operations[row['operation_row']]
            if row['count']:
                fees.append((page.identity,row['operation_row'],row['ordinal'],op['operation_id'],
                    _fee_owner(op,claims),row['currency'],row['count']))
    return NativeActionForeignActivityV1(source_identities=tuple(p.identity for p in pages),accounts=accounts,
        currencies=currencies,capital=tuple(capital),fees=tuple(fees))
