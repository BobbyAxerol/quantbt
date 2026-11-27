"""Immutable native capacity-closeout facts reduced by the common passive journal."""
from dataclasses import dataclass,field
import hashlib,json,math
import numpy as np
from .native_closeout_facts import need,finite,integer
from .native_capacity_closeout_witness import OUTCOME_SCHEMA,capacity_closeout_witness
from .position_episodes import near
from .outcome_source import OutcomeUnavailable

@dataclass(frozen=True,slots=True,kw_only=True)
class NativeCapacityCloseoutFactsV2:
 symbols:tuple
 multipliers:tuple
 opening_ns:tuple
 calendar_ns:tuple
 header_json:str
 integer_data:bytes
 financial_data:bytes
 identity:str=field(init=False)
 def __post_init__(self):
  need(type(self.symbols) is tuple and self.symbols and all(type(s) is str and s for s in self.symbols)
   and len(set(self.symbols))==len(self.symbols),'immutable native capacity symbols required')
  need(type(self.multipliers) is tuple and len(self.multipliers)==len(self.symbols)
   and all(type(v) is float and math.isfinite(v) and v>0. for v in self.multipliers),'exact native capacity multipliers required')
  need(type(self.opening_ns) is tuple and type(self.calendar_ns) is tuple
   and len(self.opening_ns)==len(self.calendar_ns)>0,'complete immutable capacity calendars required')
  previous=None
  for opening,closing in zip(self.opening_ns,self.calendar_ns,strict=True):
   integer(opening,-(1<<63)+1);integer(closing,-(1<<63)+1)
   need(opening<closing and (previous is None or opening>=previous),'capacity calendar overlap/frontier mismatch');previous=closing
  need(type(self.header_json) is str and len(self.header_json.encode())<=4*1024**2,'bounded native capacity header required')
  need(type(self.integer_data) is bytes and type(self.financial_data) is bytes,'immutable native capacity fact bytes required')
  if len(self.integer_data)+len(self.financial_data)+len(self.header_json.encode())+16*len(self.calendar_ns)>16*1024**2:
   raise OutcomeUnavailable('capacity facts and actual calendars exceed16MiB retention bound')
  object.__setattr__(self,'identity',self._identity());project_capacity_closeout_facts(self)
 def _identity(self):
  h=hashlib.sha256(json.dumps([self.symbols,self.multipliers,self.header_json],separators=(',',':')).encode())
  for values in (self.opening_ns,self.calendar_ns):h.update(np.asarray(values,dtype='<i8').tobytes())
  h.update(self.integer_data);h.update(self.financial_data);return h.hexdigest()
 def validate(self):
  need(type(self) is NativeCapacityCloseoutFactsV2 and self.identity==self._identity(),'native capacity facts identity changed')
 @classmethod
 def from_payload(cls,payload,*,symbols,multipliers,opening_ns,calendar_ns):
  need(type(payload) is dict and set(payload)=={'header','integers','financial'},'exact native capacity fact packet required')
  h=payload['header'];need(type(h) is dict,'native capacity header required');rows=integer(h.get('retained_rows'),0,16384)
  a,b=payload['integers'],payload['financial']
  need(type(a) is np.ndarray and type(b) is np.ndarray and a.dtype==np.dtype('<i8') and b.dtype==np.dtype('<f8')
   and a.shape==(rows,5) and b.shape==(rows,8),'exact native capacity fact shape/dtype required')
  return cls(symbols=tuple(symbols),multipliers=tuple(map(float,multipliers)),opening_ns=tuple(map(int,opening_ns)),
   calendar_ns=tuple(map(int,calendar_ns)),header_json=json.dumps(h,sort_keys=True,separators=(',',':'),allow_nan=False),
   integer_data=a.tobytes(),financial_data=b.tobytes())

def project_capacity_closeout_facts(facts):
 from .event_outcome_source import _HEADER,_RULE_BINDINGS_V2
 from .generated_owned_execution_contracts import OWNED_EXECUTION_FINGERPRINT
 from .bar_outcome_journal import BarOutcomeJournalV1
 facts.validate();h=json.loads(facts.header_json)
 need(set(h)==_HEADER|set(_RULE_BINDINGS_V2)|{'capacity_closeout_fee_rate','capacity_closeout'}
  and h['schema']==OUTCOME_SCHEMA,'exact native V2 capacity fact header required')
 need(h['complete'] is True and h['invalid'] is False and h['non_fill_liquidation'] is False,'complete actual native capacity facts required')
 count=integer(h['retained_rows'],0,16384);integer(h['capture_limit'],0,16384)
 if integer(h['dropped_rows']) or count!=integer(h['event_count']):
  raise OutcomeUnavailable('native capacity outcome population was not completely retained')
 need(count<=h['capture_limit'],'capacity capture population exceeds its limit')
 bars=integer(h['bar_count'],1);processed=integer(h['processed_bar'],0,bars-1)
 need(processed==bars-1 and bars==len(facts.calendar_ns),'complete native capacity horizon/calendar required')
 need(type(h['source_binding_version']) is int and h['source_binding_version']==2
  and h['owned_execution_fingerprint']==OWNED_EXECUTION_FINGERPRINT
  and h['execution_contract_id'] in ('event_lifecycle_v4_chronological','event_lifecycle_v5_close_chronological'),
  'actual capacity clock and lot-rule binding required')
 for key,size in (('native_scope_identity',64),('native_calendar_identity',32)):
  need(type(h[key]) is str and len(h[key])==size and all(c in '0123456789abcdef' for c in h[key]),'capacity scope/calendar identity required')
 steps=h['quantity_steps'];need(type(steps) is list and len(steps)==len(facts.symbols),'complete native capacity quantity rules required')
 for value in steps:finite(value,minimum=0.)
 for key in ('initial_equity','terminal_equity','total_realized','total_fee','total_funding','total_account_adjustment',
             'total_terminated_unrealized','capacity_closeout_fee_rate'):finite(h[key])
 need(h['initial_equity']>0. and h['total_fee']>=0. and 0.<=h['capacity_closeout_fee_rate']<1.,'native capacity capital/fee policy required')
 for key in ('terminal_positions','terminal_unrealized'):
  need(type(h[key]) is list and len(h[key])==len(facts.symbols),'complete native capacity terminal vectors required')
  for value in h[key]:finite(value)
 raw=h['capacity_closeout'];complete=raw is not None and raw.get('complete') is True
 w=capacity_closeout_witness(raw,symbols=len(facts.symbols),multipliers=facts.multipliers,
  fee_rate=h['capacity_closeout_fee_rate'],bar=processed,positions=h['terminal_positions'],equity=h['terminal_equity'],
  liquidated=complete,liquidation_bar=raw.get('completed_bar') if complete else -1,
  opening_ns=facts.opening_ns,calendar_ns=facts.calendar_ns)
 fills=integer(h['fill_count'],0,16384);system=() if w is None else w['orders'];start=fills if w is None else w['trigger_fill_count']
 if start is None:
  raise OutcomeUnavailable('native capacity outcome source lacks its original pre-trigger fill count')
 need(start+len(system)==fills,'actual capacity trigger/system-fill population mismatch')
 a=np.frombuffer(facts.integer_data,dtype='<i8');b=np.frombuffer(facts.financial_data,dtype='<f8')
 need(a.size==count*5 and b.size==count*8 and np.isfinite(b).all(),'complete finite native capacity rows required')
 journal=BarOutcomeJournalV1(facts.symbols,facts.multipliers,quantity_steps=steps)
 cursor=0;last_bar=-1;gross=fees=funding=credit=0.
 for sequence,(codes,values) in enumerate(zip(a.reshape((-1,5)),b.reshape((-1,8)),strict=True)):
  seq,bar,kind,symbol,fill=map(int,codes);before,after,quantity,price,realized,fee,cost,adjustment=map(float,values)
  need(seq==sequence and last_bar<=bar<bars,'native capacity event/bar continuity mismatch');last_bar=bar
  if kind==0:
   need(0<=symbol<len(facts.symbols) and fill==cursor and cost==adjustment==0.,'native capacity actual fill lineage mismatch')
   forced=cursor>=start
   if forced:
    if cursor==start:
     for actual,observed in zip(journal.positions,w['trigger_positions'],strict=True):
      near(actual,observed,'native capacity actual trigger units',quantity=True)
    at,order,_=system[cursor-start]
    need(bar==at and symbol==order[2] and quantity==order[3]*order[4] and price==order[5]
     and fee==order[6]+order[7],'native capacity system fill differs from its actual witness')
   journal.fill(bar=bar,symbol=symbol,before=before,quantity=quantity,price=price,fee=fee,
    recorded_gross=realized,reason='liquidation' if forced else 'fill')
   near(journal.positions[symbol],after,'native capacity committed units',quantity=True)
   cursor+=1;gross+=realized;fees+=fee
  elif kind==1:
   need(0<=symbol<len(facts.symbols) and fill==-1 and quantity==price==realized==fee==adjustment==0.,'native capacity funding lineage mismatch')
   near(before,after,'capacity funding leaves native inventory intact',quantity=True)
   journal.funding(bar=bar,symbol=symbol,position=before,cost=cost);funding+=cost
  elif kind==3:
   need(w is not None and w['complete'] and bar==w['completed_bar'] and cursor==fills and not any(journal.positions)
    and symbol==fill==-1 and before==after==quantity==price==realized==fee==cost==0. and adjustment>0. and credit==0.,
    'capacity credit needs once-only actual flat completion')
   journal.adjustment(bar=bar,amount=adjustment);credit+=adjustment
  else:
   need(False,'capacity closeout cannot contain a non-fill termination/unknown event')
 need(cursor==fills,'complete native capacity fill population required')
 if w is not None and start==fills:
  for actual,observed in zip(journal.positions,w['trigger_positions'],strict=True):
   near(actual,observed,'native capacity pending trigger units',quantity=True)
 for actual,key in ((gross,'total_realized'),(fees,'total_fee'),(funding,'total_funding'),
                    (credit,'total_account_adjustment'),(0.,'total_terminated_unrealized')):
  near(actual,h[key],'native capacity '+key)
 for actual,expected in zip(journal.positions,h['terminal_positions'],strict=True):near(actual,expected,'capacity terminal units',quantity=True)
 near(credit,0. if w is None else w['insolvency_writeoff'],'native capacity credit population')
 near(h['initial_equity']+gross-fees-funding+sum(h['terminal_unrealized'])+credit,h['terminal_equity'],'native capacity complete cash identity')
 return journal
