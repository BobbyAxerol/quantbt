"""Cold Stage2 supplied-fill/loan/common-FX reconciliation, never execution."""
from fractions import Fraction

import numpy as np

from .family164_oracle import _array, _check_prices, _eligible, _history, _near, _pairs, _price, _require, _slice
from .spot164_math import fill_flows, fill_fees


class PostingChain:
    """Observed bucket continuity only; independent arithmetic checks economics."""
    def __init__(self,native,request):
        self.meta=_array(native,'posting_metadata',7,kind='i')
        self.values=_array(native,'posting_counts',2,kind='i')
        _require(len(self.meta)==len(self.values),'posting column lengths differ')
        self.accounts=set(request.accounts);self.currencies=len(request.currencies)
        self.wallet={(a,c):list(v) for a,c,v in request.opening_balances};self.cursor=0

    def check(self,actual,at,*,flush=False):
        def equal():return all(tuple(actual.get(k,(0,)*7))==tuple(self.wallet.get(k,(0,)*7))
                               for k in actual.keys()|self.wallet.keys())
        while self.cursor<len(self.meta) and (flush or not equal()):
            if int(self.meta[self.cursor,3])>at:break
            operation=int(self.meta[self.cursor,0])
            while self.cursor<len(self.meta) and int(self.meta[self.cursor,0])==operation:
                row=self.meta[self.cursor];a,c,b=map(int,row[4:]);before,after=map(int,self.values[self.cursor])
                _require(a in self.accounts and 0<=c<self.currencies and b in (0,1,3,4)
                    and int(row[3])<=at and after>=0,'unsupported posting/account/clock')
                values=self.wallet.setdefault((a,c),[0]*7)
                _require(values[b]==before,'posting before-count discontinuity')
                values[b]=after;self.cursor+=1
        _require(equal(),'observed wallet differs from full posting chain')


def contract(result,request,family):
    expected={'stat_arb_pair':((0,),3),'cross_exchange':((0,1),2)}
    _require(family in expected,'registered Stage2 oracle family required')
    accounts,currencies=expected[family];native=result.native
    _require(request.accounts==accounts and len(request.currencies)==currencies
        and request.reporting_currency==0 and not request.instruments and not request.marks
        and not request.operations and not request.opening_positions and not request.opening_reservations
        and not request.opening_transfer_claims and request.product_bundle is None,'bounded spot family scope required')
    _require(all(c.quantum=='0.00000001' and c.rounding=='half_even' for c in request.currencies),'currency quantum convention differs')
    _require(not np.asarray(native.transfer_claims).size and not np.asarray(native.capital_flows).size
        and not native.carry_pending_events and not native.carry_rejected,'unexpected pending/rejected carry/flow/claim')
    if family=='cross_exchange':
        _require(not native.carry_shortfalls and all(c.principal_limit==0 for c in request.currencies),'prefunded venue cannot borrow')
    for name in ('position_keys','position_lots','position_basis','position_realized_counts'):
        _require(not np.asarray(getattr(native,name)).size,'derivative outside Stage2 spot scope')
    for a,c,v in request.opening_balances:
        _require(a in accounts and 0<=c<currencies and min(v)>=0 and not any(v[1:]),'available-only opening required')


def fill_prefixes(request,fills,currencies):
    keys=tuple((a,c) for a in request.accounts for c in range(len(currencies)))
    initial={(a,c):v[0] for a,c,v in request.opening_balances}
    states=[tuple(initial.get(k,0) for k in keys)]
    fees=[0]*len(currencies)
    for row in fills:
        counts=list(states[-1])
        for flow in fill_flows(row.fill):counts[keys.index((row.account,currencies.index(flow.currency)))]+=flow.count
        for fee in fill_fees(row.fill):fees[currencies.index(fee.currency)]+=fee.count
        # A borrowed spot sale may make the fill-only base prefix negative.
        # The loan witness, not fabricated quote credit, supplies its draw.
        states.append(tuple(counts))
    return keys,states,fees


def fx_events(request,native):
    events={e.event_id:e for e in request.carry_bundle.events if e.kind=='fx'}
    _require(len(events)==sum(e.kind=='fx' for e in request.carry_bundle.events),'duplicate FX witness')
    rows=_array(native,'carry_trace',9,kind='i')
    actual={int(row[0]):tuple(map(int,row)) for row in rows if int(row[0]) in events}
    expected={key:(key,e.economic_at,e.available_at,-1,e.payload[0],0,0,0,1) for key,e in events.items()}
    _require(actual==expected and len(actual)==sum(int(row[0]) in events for row in rows),'FX carry trace differs from request')
    return events


def audit(result,request,family):
    from .stage2164_reports import reports
    from .stage2164_loan_actual import LoanWitness
    contract(result,request,family)
    currencies,fills,resource_checks=reports(result.native,request,family)
    keys,states,fees=fill_prefixes(request,fills,currencies)
    loan=LoanWitness(request,result.native) if family=='stat_arb_pair' else None
    events=fx_events(request,result.native)
    if loan is None:_require(len(_array(result.native,'carry_trace',9,kind='i'))==len(events),'unexpected venue financing trace')
    b=_history(result.observation_history,request);chain=PostingChain(result.native,request)
    prices={(0,i):_price(p) for i,p in enumerate(request.fx) if p is not None}
    cursor=0;seen=set();max_error=0.;nav=Fraction(0)
    for i,kind in enumerate(b['kinds']):
        clocks=tuple(map(int,b['clocks'][i]));sampled,economic,available,received=clocks
        identity,source,sequence=map(int,b['identities'][i])
        _require(economic<=available<=received and available<=sampled and kind in (0,1,4,5),'unsupported observation clock/kind')
        if kind!=1:
            _require((economic,available,received)==(sampled,)*3 and (identity,source,sequence)==(0,0,0),'opening/grid/closing identity differs')
        else:
            _require(identity and identity not in seen,'duplicate committed identity');seen.add(identity)
        event=events.get(identity) if kind==1 else None
        if event is not None:
            _require((economic,available,received,source,sequence)==(event.economic_at,event.available_at,event.received_at,
                event.source_id,event.source_sequence),'FX source observation clock differs')
            prices[0,event.payload[0]]=(economic,available,event.payload[1],event.revision,Fraction(event.reference))
        financial=False
        if loan is not None and kind==1:
            base=states[cursor][keys.index((0,loan.base_currency))]+loan.asset_delta_count
            financial=loan.observe(identity,clocks,source,sequence,available_base_count=base)
        _check_prices(b,i,prices)
        wallet=_pairs(_slice(b,'wallet',i,'wallet_keys'),[tuple(map(int,v)) for v in _slice(b,'wallet',i,'wallet_counts')],'wallet')
        for (a,c),v in wallet.items():
            _require(a in request.accounts and 0<=c<len(currencies) and min(v)>=0
                and not any(v[k] for k in (2,5,6)),'undeclared account/currency/locked/claim')
            principal=loan.point.principal_count if loan is not None and (a,c)==(0,loan.base_currency) else 0
            interest=loan.point.interest_count if loan is not None and (a,c)==(0,loan.base_currency) else 0
            _require(v[3:5]==(principal,interest),'observed principal/interest differs from loan oracle')
        _require(not _slice(b,'position',i,'position_keys').size,'observed derivative outside spot scope')
        actual=tuple(sum(wallet.get(k,(0,)*7)[:2]) for k in keys)
        def adjusted(j):
            counts=list(states[j])
            if loan is not None:counts[keys.index((0,loan.base_currency))]+=loan.asset_delta_count
            return tuple(counts)
        low=cursor
        while low<len(fills) and fills[low].available<sampled:low+=1
        high=low
        if kind in (4,5):
            while high<len(fills) and fills[high].available<=sampled:high+=1
            low=high
        elif kind==1 and event is None and not financial:
            while high<len(fills) and (fills[high].economic,fills[high].available)==(economic,available):high+=1
        else:low=high=cursor
        matches=[j for j in range(low,high+1) if adjusted(j)==actual]
        _require(len(matches)==1,f'snapshot {i} missing/ambiguous independent fill/loan prefix')
        cursor=matches[0];counts=adjusted(cursor)
        _require(min(counts)>=0 and (cursor==len(fills) or fills[cursor].available>=sampled),'unfunded or overdue actual fill')
        chain.check(wallet,sampled,flush=kind in (4,5))
        navs={a:Fraction(0) for a in request.accounts}
        for (a,c),count in zip(keys,counts,strict=True):
            net=count
            if loan is not None and (a,c)==(0,loan.base_currency):net-=loan.point.debt_count
            if net:navs[a]+=net*currencies[c].quantum*_eligible(prices,(0,c),sampled)
        nav=sum(navs.values(),Fraction(0))
        _require(bool(b['valid'][i]),'invalid native NAV');_near(b['nav'][i],nav,f'Stage2 NAV {i}')
        max_error=max(max_error,abs(float(b['nav'][i])-float(nav)))
        ids=tuple(map(int,_slice(b,'account',i,'account_ids')))
        _require(ids==request.accounts and all(_slice(b,'account',i,'account_valid')),'physical account roster/validity differs')
        for a,value in zip(ids,_slice(b,'account',i,'account_nav'),strict=True):_near(value,navs[a],'physical account NAV')
    _require(events.keys()<=seen and cursor==len(fills) and chain.cursor==len(chain.meta),'unreconciled terminal facts')
    if loan is not None:loan.complete()
    terminal=_pairs(_array(result.native,'balance_keys',2),[tuple(map(int,v)) for v in _array(result.native,'balance_counts',7,kind='i')],'terminal wallet')
    _require(terminal==wallet,'terminal wallet differs from final observation');_near(result.native.nav,nav,'terminal NAV')
    opening_now=sum((v[0]*currencies[c].quantum*_eligible(prices,(0,c),request.as_of)
        for a,c,v in request.opening_balances if v[0]),Fraction(0))
    return dict(status='RECONCILED_STAGE2_COUNTS_LOAN_AND_COMMON_NAV',family=family,observations_checked=len(b['nav']),
        original_fills=len(fills),terminal_nav=float(nav),maximum_nav_abs_error=max_error,
        terminal_wallet_counts={f'{a}/{currencies[c].code}':list(v) for (a,c),v in sorted(wallet.items())},
        fees_currency_counts={c.code:n for c,n in zip(currencies,fees,strict=True)},resource_checks=resource_checks,
        principal_count=0 if loan is None else loan.point.principal_count,
        interest_count=0 if loan is None else loan.point.interest_count,
        accrued_interest_count=0 if loan is None else loan.interest_count_total,
        opening_holdings_marked_at_close=float(opening_now),incremental_trading_pnl=float(nav-opening_now),
        limits=['Independent net economics plus observed reservation continuity, not independent margin sizing',
            'Unique monotone same-clock fill prefix, not full matching-cause calibration',
            'Opening-inventory MTM reference is arithmetic attribution, not an extra simulated account',
            'Short hybrid conformance pilot, not alpha profitability or venue liquidity calibration'])
