"""Independent tiny-account arithmetic over original outputs, never a simulator."""
from decimal import Decimal
from math import isclose

import numpy as np


def need(value,reason):
    if not value:raise ValueError('controller work oracle: '+reason)


def rows(value,width,kind):
    need(type(value) is np.ndarray and value.ndim==1 and value.dtype.kind in kind
         and value.size%width==0,'complete primitive output rows')
    return value.reshape(-1,width)


def golden(*,event_only=False,stopped=False):
    if type(event_only) is not bool or type(stopped) is not bool or event_only and stopped:
        raise ValueError('registered account type required')
    fills=() if event_only else ((600,Decimal('100')),(200,Decimal('90')))
    if not event_only and not stopped:fills+=((400,Decimal('100')),)
    fees=sum((Decimal(q)*Decimal('.001')*p*Decimal('.0004') for q,p in fills),Decimal(0))
    pnl=Decimal(0) if event_only else Decimal('-.2')*Decimal('10')
    cash=Decimal('1000')+pnl-fees
    return dict(cash_count=int(cash*100000000),nav=None if stopped else float(cash),
        cash_only_reference_usd=float(cash) if stopped else None,
        lots=400 if stopped else 0,realized_count=int(pnl*100000000),
        fees_count=int(fees*100000000),fills=len(fills),commands=len(fills),
        prices=[float(p) for _,p in fills],quantities=[q for q,_ in fills])


def audit(native,*,event_only=False,stopped=False,retention='audit'):
    expected=golden(event_only=event_only,stopped=stopped)
    keys,counts=rows(native.balance_keys,2,'u'),rows(native.balance_counts,7,'i')
    need(len(keys)==len(counts) and len({tuple(k) for k in keys})==len(keys),'unique wallet keys')
    balances={tuple(map(int,k)):tuple(map(int,v)) for k,v in zip(keys,counts,strict=True)}
    need(balances.get((0,2))==(expected['cash_count'],0,0,0,0,0,0),'independent native USD buckets')
    need(not any(any(v) for k,v in balances.items() if k!=(0,2)),'no hidden funding, credit or other currency')
    pk,lots,realized=rows(native.position_keys,2,'u'),rows(native.position_lots,1,'i'),rows(native.position_realized_counts,1,'i')
    need(len(pk)==len(lots)==len(realized) and len({tuple(k) for k in pk})==len(pk),'position row identity')
    positions={tuple(map(int,k)):int(v[0]) for k,v in zip(pk,lots,strict=True)}
    need(positions.get((0,1),0)==expected['lots'] and not any(v for k,v in positions.items() if k!=(0,1)),
         'actual residual inventory; no flatten or unrelated exposure')
    need(sum(int(v[0]) for v in realized)==expected['realized_count'],'independent realized PnL')
    if stopped:
        need(native.nav is None and native.status=='INCOMPLETE','failed prefix has no terminal valuation')
    else:
        need(native.nav is not None and isclose(native.nav,expected['nav'],rel_tol=0,abs_tol=1e-7),'independent NAV')
    need(native.reservation_resources.size==0,'terminal pending reservation is not silently released/invented')
    orders=native.order_execution
    need(orders is not None and orders.command_count==expected['commands']
         and orders.original_fill_count==expected['fills'],'actual original order/fill population')
    if retention=='audit':
        metadata,changes=rows(native.posting_metadata,7,'i'),rows(native.posting_counts,2,'i')
        need(len(metadata)==len(changes)==native.audit_posting_rows,'complete account posting chain')
        state={(0,2):[100000000000,0,0,0,0,0,0]}
        for row,(before,after) in zip(metadata,changes,strict=True):
            _,_,economic,available,account,currency,bucket=map(int,row)
            need(0<=bucket<7 and economic<=available,'posting clocks and bucket')
            value=state.setdefault((account,currency),[0]*7)
            need(value[bucket]==int(before),'debit/credit chain continuity')
            value[bucket]=int(after)
        need({k:tuple(v) for k,v in state.items() if any(v)}=={k:v for k,v in balances.items() if any(v)},
             'all native balances reconcile to independent opening')
        fee_counts=orders.report_fee_counts
        need(sum(map(int,fee_counts))==expected['fees_count'],'all fee postings exactly once')
        need(orders.report_fill_delta_lots[orders.report_fill_delta_lots>0].tolist()==expected['quantities'],
             'actual partial fill quantities')
        need((orders.report_fill_price_ticks[orders.report_fill_price_valid]/100.).tolist()==expected['prices'],
             'actual native execution prices')
    if event_only:
        need(native.bar_controller is None,'event-only account has no controller state')
    else:
        controller=native.bar_controller
        need(controller['actual_position_lots']==expected['lots'],'controller agrees with actual inventory')
        if retention=='audit':
            need(controller['audit_detail_status']=='AVAILABLE' and controller['audit_dropped']==0,'full audit retained')
        else:
            need(controller['audit_detail_status']=='OMITTED_BY_RETENTION' and controller['audit']==[],
                 'retention omitted only declared audit')
    return dict(status='PASS_INDEPENDENT_ACCOUNT_MONEY',**expected,
        fee_detail_qualified=retention=='audit',full_horizon_completed=not stopped,
        synthetic_input_not_economic_edge=True)
