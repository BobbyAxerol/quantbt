"""Detached committed Rust closeout facts; no orders, matcher or mutable account."""
from dataclasses import dataclass, field
import hashlib
import json
import math
import numpy as np
from .outcome_source import OutcomeInvalid
from .position_episodes import near

STEP_SCHEMA = 'quantbt.native_event.chronology_closeout_step.v1'
OUTCOME_SCHEMA = 'quantbt.native_event.executed_closeout_outcomes.v1'
SYSTEM_ID_BASE = (1 << 63) - 1 - 16384

def need(ok, reason):
    if not ok: raise OutcomeInvalid('native actual closeout: ' + reason)

def finite(value, *, minimum=None):
    need(type(value) is float and math.isfinite(value)
         and (minimum is None or value >= minimum), 'finite exact float required')
    return value

def integer(value, minimum=0, maximum=(1 << 63) - 1):
    need(type(value) is int and minimum <= value <= maximum, 'exact integer/range required')
    return value

def closeout_witness(value, *, symbols, fee_rate, bar, liquidated, liquidation_bar, equity, multipliers):
    """Validate the native committed witness, including every system fill cost."""
    if value is None:
        need(not liquidated, 'liquidated native account needs its actual closeout witness')
        return None
    fields={'schema','bar','additional_fee_rate','equity_after_fills','insolvency_writeoff',
            'residual_equity','complete','orders'}
    need(type(value) is dict and set(value)==fields and value['schema']=='quantbt.native_event.forced_closeout.v1',
         'exact closeout witness schema/fields required')
    need(value['complete'] is True and liquidated and integer(value['bar'])==liquidation_bar<=bar,
         'complete current-owner liquidation frontier required')
    need(finite(value['additional_fee_rate'],minimum=0.)==fee_rate<1., 'declared liquidation fee policy mismatch')
    raw=finite(value['equity_after_fills']);credit=finite(value['insolvency_writeoff'],minimum=0.)
    residual=finite(value['residual_equity'],minimum=0.)
    near(credit,max(0.,-raw),'native actual insolvency credit')
    near(residual,raw+credit,'native preserved residual')
    near(equity,residual,'native halted account equity')
    rows=value['orders'];need(type(rows) in (tuple,list) and 0<len(rows)<=16384,'bounded actual system orders required')
    need(len(multipliers)==symbols,'explicit aligned closeout multipliers required')
    normalized=[]
    for index,row in enumerate(rows):
        need(type(row) in (tuple,list) and len(row)==9,'system-order row9 required')
        oid,owner,symbol,side,qty,price,ordinary,additional,turnover=row
        need(integer(oid,SYSTEM_ID_BASE)==SYSTEM_ID_BASE+index,'stable native system-order identity required')
        integer(owner);integer(symbol,0,symbols-1)
        need(type(side) is int and side in (-1,1),'actual system-order side required')
        need(finite(qty)>0. and finite(price)>0. and finite(turnover)>0.,'positive actual system execution required')
        finite(ordinary,minimum=0.);finite(additional,minimum=0.)
        near(turnover,qty*price*multipliers[symbol],'actual forced turnover')
        near(additional,turnover*fee_rate,'actual additional liquidation fee')
        normalized.append(tuple(row))
    return {**value,'orders':tuple(normalized)}

@dataclass(frozen=True,slots=True,kw_only=True)
class NativeCloseoutFactsV1:
    symbols: tuple
    multipliers: tuple
    header_json: str
    integer_data: bytes
    financial_data: bytes
    identity: str = field(init=False)

    def __post_init__(self):
        need(type(self.symbols) is tuple and self.symbols and all(type(s) is str and s for s in self.symbols)
             and len(set(self.symbols))==len(self.symbols), 'immutable symbols required')
        need(type(self.multipliers) is tuple and len(self.multipliers)==len(self.symbols)
             and all(type(v) is float and math.isfinite(v) and v>0. for v in self.multipliers),'finite positive multipliers required')
        need(type(self.header_json) is str and len(self.header_json.encode())<=256*1024,'bounded native header required')
        need(type(self.integer_data) is bytes and type(self.financial_data) is bytes
             and len(self.integer_data)+len(self.financial_data)<=4*1024**2,'bounded exact native fact bytes required')
        object.__setattr__(self,'identity',self._identity())
        project_closeout_facts(self)

    def _identity(self):
        h=hashlib.sha256(json.dumps([self.symbols,self.multipliers,self.header_json],separators=(',',':')).encode())
        h.update(self.integer_data);h.update(self.financial_data);return h.hexdigest()

    def validate(self):
        need(type(self) is NativeCloseoutFactsV1 and self.identity==self._identity(),'immutable native facts identity mismatch')

    @classmethod
    def from_payload(cls,payload,*,symbols,multipliers):
        need(type(payload) is dict and set(payload)=={'header','integers','financial'},'exact native outcome packet required')
        header=payload['header'];need(type(header) is dict,'native header required')
        rows=integer(header.get('retained_rows'),0,16384)
        a,b=payload['integers'],payload['financial']
        need(type(a) is np.ndarray and type(b) is np.ndarray and a.dtype==np.dtype('<i8') and b.dtype==np.dtype('<f8')
             and a.shape==(rows,5) and b.shape==(rows,8),'exact native fact shape/dtype required')
        return cls(symbols=tuple(symbols),multipliers=tuple(map(float,multipliers)),
            header_json=json.dumps(header,sort_keys=True,separators=(',',':'),allow_nan=False),
            integer_data=a.tobytes(order='C'),financial_data=b.tobytes(order='C'))

def project_closeout_facts(facts):
    """A passive reduction of committed deltas, never a financial account replay."""
    from .event_outcome_source import _HEADER,_RULE_BINDINGS_V2
    from .generated_owned_execution_contracts import OWNED_EXECUTION_FINGERPRINT
    from .bar_outcome_journal import BarOutcomeJournalV1
    facts.validate();h=json.loads(facts.header_json)
    need(set(h)==_HEADER|set(_RULE_BINDINGS_V2)|{'closeout_fee_rate','closeout'}
         and h['schema']==OUTCOME_SCHEMA,'exact versioned native closeout fact header required')
    need(h['complete'] is True and h['invalid'] is False and h['non_fill_liquidation'] is False,
         'complete actual-fill source required')
    count=integer(h['retained_rows'],0,16384);integer(h['capture_limit'],0,16384)
    need(count<=h['capture_limit'] and integer(h['dropped_rows'])==0 and integer(h['event_count'])==count,'complete native row population required')
    bars=integer(h['bar_count'],1);processed=integer(h['processed_bar'],0,bars-1)
    need(processed==bars-1,'full native static scope required')
    need(type(h['source_binding_version']) is int and h['source_binding_version']==2
         and h['owned_execution_fingerprint']==OWNED_EXECUTION_FINGERPRINT
         and h['execution_contract_id'] in ('event_lifecycle_v4_chronological','event_lifecycle_v5_close_chronological'),
         'native clock and lot-rule authority required')
    for key,size in (('native_scope_identity',64),('native_calendar_identity',32)):
        need(type(h[key]) is str and len(h[key])==size and all(c in '0123456789abcdef' for c in h[key]),'native scope/calendar identity required')
    steps=h['quantity_steps'];need(type(steps) is list and len(steps)==len(facts.symbols),'native quantity-step vector required')
    for v in steps:finite(v,minimum=0.)
    for key in ('initial_equity','terminal_equity','total_realized','total_fee','total_funding',
                'total_account_adjustment','total_terminated_unrealized','closeout_fee_rate'):finite(h[key])
    need(h['initial_equity']>0. and 0.<=h['closeout_fee_rate']<1. and h['total_fee']>=0.,'valid native equity/fee policy required')
    a=np.frombuffer(facts.integer_data,dtype='<i8');b=np.frombuffer(facts.financial_data,dtype='<f8')
    need(a.size==count*5 and b.size==count*8 and np.isfinite(b).all(),'complete finite native fact bytes required')
    journal=BarOutcomeJournalV1(facts.symbols,facts.multipliers,quantity_steps=steps)
    witness=h['closeout'];fill_count=integer(h['fill_count'],0,16384)
    if witness is not None:
        need(type(witness) is dict and 'bar' in witness,'actual closeout witness required')
        witness=closeout_witness(witness,symbols=len(facts.symbols),fee_rate=h['closeout_fee_rate'],bar=processed,
            liquidated=True,liquidation_bar=witness['bar'],equity=h['terminal_equity'],multipliers=facts.multipliers)
    system=() if witness is None else witness['orders']
    forced_start=fill_count-len(system)
    need(forced_start>=0,'complete actual system-fill population required')
    fill_cursor=0;last_bar=-1;adjustment=0.;gross_total=fees_total=funding_total=0.
    for sequence,(codes,values) in enumerate(zip(a.reshape((-1,5)),b.reshape((-1,8)),strict=True)):
        seq,bar,kind,symbol,fill=map(int,codes)
        before,after,quantity,price,gross,fee,cost,credit=map(float,values)
        need(seq==sequence and last_bar<=bar<bars,'native event/bar continuity mismatch');last_bar=bar
        if kind==0:
            need(0<=symbol<len(facts.symbols) and fill==fill_cursor and not cost and not credit,'native fill lineage invalid')
            forced=bool(system) and fill_cursor>=forced_start
            if forced:
                need(fill_cursor-forced_start<len(system),'excess native forced-fill population')
                order=system[fill_cursor-forced_start]
                need(bar==witness['bar'] and symbol==order[2] and quantity==order[3]*order[4]
                     and price==order[5] and fee==order[6]+order[7], 'native forced-fill witness lineage mismatch')
            journal.fill(bar=bar,symbol=symbol,before=before,quantity=quantity,price=price,fee=fee,
                recorded_gross=gross,reason='liquidation' if forced else 'fill')
            near(journal.positions[symbol],after,'native committed after inventory',quantity=True)
            fill_cursor+=1;gross_total+=gross;fees_total+=fee
        elif kind==1:
            need(0<=symbol<len(facts.symbols) and fill==-1 and not any((quantity,price,gross,fee,credit))
                 and (not system or fill_cursor<=forced_start), 'native funding fact invalid')
            near(before,after,'native funding preserves inventory',quantity=True)
            journal.funding(bar=bar,symbol=symbol,position=before,cost=cost);funding_total+=cost
        elif kind==3:
            need(symbol==fill==-1 and not any((before,after,quantity,price,gross,fee,cost)) and credit>0. and adjustment==0.,
                 'only once-only actual insolvency credit is admitted')
            need(witness is not None and bar==witness['bar'] and fill_cursor==fill_count
                 and not any(journal.positions) and journal.rows and journal.rows[-1][0]==bar
                 and journal.rows[-1][-1]=='liquidation','actual insolvency boundary required')
            journal.adjustment(bar=bar,amount=credit);adjustment+=credit
        else:raise OutcomeInvalid('native closeout cannot contain non-fill termination/unknown facts')
    need(integer(h['fill_count'])==fill_cursor,'complete native fill population required')
    for actual,key in ((gross_total,'total_realized'),(fees_total,'total_fee'),(funding_total,'total_funding'),
                       (adjustment,'total_account_adjustment'),(0.,'total_terminated_unrealized')):
        near(actual,h[key],'native closeout '+key)
    for key in ('terminal_positions','terminal_unrealized'):
        need(type(h[key]) is list and len(h[key])==len(facts.symbols),'native terminal vectors required')
        for v in h[key]:finite(v)
    for actual,expected in zip(journal.positions,h['terminal_positions'],strict=True):near(actual,expected,'native terminal position',quantity=True)
    if witness is not None:
        near(adjustment,witness['insolvency_writeoff'],'native actual insolvency population')
    else:need(adjustment==0.,'no insolvency credit without a native closeout')
    near(h['initial_equity']+gross_total-fees_total-funding_total+sum(h['terminal_unrealized'])+adjustment,
         h['terminal_equity'],'native closeout complete cash identity')
    return journal
