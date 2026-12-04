"""Strict passive native V2 progress decoding; never calculates or posts a fill."""
from .native_closeout_facts import need,finite,integer,SYSTEM_ID_BASE
from .position_episodes import near

SCHEMA='quantbt.native_event.capacity_closeout.v2'
STEP_SCHEMA='quantbt.native_event.chronology_capacity_closeout_step.v2'
OUTCOME_SCHEMA='quantbt.native_event.executed_capacity_closeout_outcomes.v2'
FIELDS={'schema','additional_fee_rate','triggered_bar','reason','trigger_point','trigger_positions',
 'trigger_prices','trigger_equity','trigger_fill_count','last_attempt_bar','completed_bar','complete',
 'equity_after_final_fills','insolvency_writeoff','orders','current_equity','remaining_positions'}

def _vector(values,n,positive=False):
 need(type(values) in (tuple,list) and len(values)==n,'complete native capacity vector required')
 values=tuple(finite(v) for v in values)
 need(not positive or all(v>0. for v in values),'positive native capacity quotes required')
 return values

def _point(value,bar,opening_ns,calendar_ns):
 need(type(value) in (tuple,list) and len(value)==5,'native modeled point5 required')
 phase,segment,fraction,opening,closing=value
 integer(phase,0,2);integer(segment,-1,2);finite(fraction,minimum=0.)
 need(fraction<=1. and opening==opening_ns[bar] and closing==calendar_ns[bar]
  and type(opening) is int and type(closing) is int and opening<closing,
  'actual native capacity point/calendar mismatch')
 need((phase==0 and segment==-1 and fraction==0.) or (phase==2 and segment==2 and fraction==1.)
  or (phase==1 and segment>=0),'native capacity phase/segment mismatch')
 return tuple(value)

def capacity_closeout_witness(value,*,symbols,multipliers,fee_rate,bar,positions,equity,
                              liquidated,liquidation_bar,opening_ns,calendar_ns):
 if value is None:
  need(not liquidated,'liquidated capacity owner requires its actual progress witness')
  return None
 need(type(value) is dict and set(value)==FIELDS and value['schema']==SCHEMA,
  'exact native capacity progress schema/fields required')
 need(type(opening_ns) is tuple and type(calendar_ns) is tuple and len(opening_ns)==len(calendar_ns)>bar,
  'bound complete modeled native calendar required')
 need(len(multipliers)==symbols and positions is not None,'complete actual native capacity positions/units required')
 trigger=integer(value['triggered_bar'],0,bar);integer(value['reason'],1,3)
 _point(value['trigger_point'],trigger,opening_ns,calendar_ns)
 original=_vector(value['trigger_positions'],symbols);need(any(original),'nonflat actual trigger inventory required')
 _vector(value['trigger_prices'],symbols,True);finite(value['trigger_equity'])
 # The live owner need not retain automatic outcome rows. Its optional prefix
 # count is then unavailable; this does not invalidate committed reductions.
 if value['trigger_fill_count'] is not None:integer(value['trigger_fill_count'],0,16384)
 last=integer(value['last_attempt_bar'],trigger,bar)
 need(finite(value['additional_fee_rate'],minimum=0.)==fee_rate<1.,'native capacity fee policy mismatch')
 need(type(value['complete']) is bool and value['complete']==liquidated,'actual capacity completion mismatch')
 current=_vector(value['remaining_positions'],symbols);need(current==tuple(positions),'native capacity remaining units differ from step')
 need(finite(value['current_equity'])==equity,'native capacity equity differs from step')
 credit=finite(value['insolvency_writeoff'],minimum=0.)
 if value['complete']:
  final=integer(value['completed_bar'],trigger,bar)
  need(final==last==liquidation_bar and not any(current),'native capacity final inventory/frontier mismatch')
  raw=finite(value['equity_after_final_fills'])
  need(credit==max(0.,-raw) and equity==raw+credit,'native capacity once-only flat credit mismatch')
 else:
  need(value['completed_bar'] is None and value['equity_after_final_fills'] is None and credit==0.
   and any(current) and liquidation_bar==-1,'pending capacity obligation cannot erase position/debt')
 rows=value['orders'];need(type(rows) in (tuple,list) and len(rows)<=16384,'bounded actual capacity orders required')
 normalized=[];previous=trigger
 for index,row in enumerate(rows):
  need(type(row) in (tuple,list) and len(row)==3,'capacity order requires bar/execution/point')
  at,execution,point=row;integer(at,previous,last);previous=at
  need(type(execution) in (tuple,list) and len(execution)==9,'actual capacity execution9 required')
  oid,owner,symbol,side,quantity,price,ordinary,additional,turnover=execution
  need(integer(oid,SYSTEM_ID_BASE)==SYSTEM_ID_BASE+index,'stable actual capacity order identity required')
  integer(owner,0,16383);integer(symbol,0,symbols-1)
  need(type(side) is int and side in (-1,1),'actual capacity side required')
  need(finite(quantity)>0. and finite(price)>0. and finite(turnover)>0.,'positive actual capacity fill required')
  finite(ordinary,minimum=0.);finite(additional,minimum=0.)
  near(turnover,quantity*price*multipliers[symbol],'native capacity actual turnover')
  near(additional,turnover*fee_rate,'native capacity additional fee')
  normalized.append((at,tuple(execution),_point(point,at,opening_ns,calendar_ns)))
 if value['complete']:
  need(normalized and normalized[-1][0]==value['completed_bar'],'native capacity completion needs its final actual order')
 return {**value,'orders':tuple(normalized),'trigger_point':tuple(value['trigger_point']),
         'trigger_positions':original,'trigger_prices':tuple(value['trigger_prices']),'remaining_positions':current}
