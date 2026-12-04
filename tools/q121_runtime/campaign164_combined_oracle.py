"""Independent cold linear trading + quote-debt reconciliation, no simulation.

Uses the unchanged no-debt oracle's exact fill/funding/valuation primitives;
checks original wallet/NAV observations without removing financing effects.
The separate loan reference provides draw, accrual and interest-first repayment.
Requested order sizes and native posting deltas do not supply economic truth.
"""
from fractions import Fraction
import numpy as np

from . import family164_oracle as linear
from .campaign164_loan_evidence import LoanEvidence


class _PostingChain:
    """Structural before/after validation, not an economic cash/debt oracle."""
    def __init__(self,native,request):
        self.meta=linear._array(native,"posting_metadata",7,kind="i")
        self.counts=linear._array(native,"posting_counts",2,kind="i")
        linear._require(len(self.meta)==len(self.counts),"posting lengths differ")
        self.wallet={tuple(row[:2]):list(row[2]) for row in request.opening_balances};self.cursor=0

    def check(self,actual,at,*,flush=False):
        equal=lambda:all(tuple(actual.get(k,(0,)*7))==tuple(self.wallet.get(k,(0,)*7)) for k in actual.keys()|self.wallet.keys())
        while self.cursor<len(self.meta) and (flush or not equal()):
            if int(self.meta[self.cursor,3])>at:break
            operation=int(self.meta[self.cursor,0])
            while self.cursor<len(self.meta) and int(self.meta[self.cursor,0])==operation:
                row=self.meta[self.cursor];before,after=map(int,self.counts[self.cursor]);key=tuple(map(int,row[4:6]));bucket=int(row[6])
                linear._require(key in ((0,0),(0,1)) and bucket in (0,1,3,4),"unsupported posting bucket/key")
                wallet=self.wallet.setdefault(key,[0]*7)
                linear._require(int(row[3])<=at and wallet[bucket]==before and after>=0,"posting before/after chain differs")
                wallet[bucket]=after;self.cursor+=1
        linear._require(equal(),"loan/trading snapshot differs from posting chain")


def audit(result,request,*,fee_rate="0.0004"):
    native=result.native;loan=LoanEvidence(request,native)
    # This view validates only shared non-financing denominations/opening state.
    # The original financial request, traces and observations remain untouched.
    linear._contract(loan.market_request,native)
    rate=linear._rational(fee_rate)
    if rate<0:raise ValueError("fee_rate must be nonnegative")
    fills=linear._fills(native,rate)
    events,payments,entitlements=linear._carry(loan.market_request,loan.market_native,fills)
    buffers=linear._history(result.observation_history,request);chain=_PostingChain(native,request)
    states=[linear._State()]
    for fill in fills:
        linear._require(request.observation_plan.opening_at<=fill.economic<=fill.available<=request.as_of,"fill outside horizon")
        states.append(states[-1].fill(fill))
    prices={(0,i):linear._price(p) for i,p in enumerate(request.fx) if p is not None}
    prices.update({(1,i):linear._price(p) for i,p in enumerate(request.marks) if p is not None})
    seen=set();paid=set();cursor=0;funding=0;maximum_error=0.
    all_events=events.keys()|loan.events.keys()|loan.actions.keys()
    for i,kind in enumerate(buffers["kinds"]):
        clocks=tuple(map(int,buffers["clocks"][i]));sampled,economic,available,received=clocks
        identity,source,sequence=map(int,buffers["identities"][i])
        linear._require(economic<=available<=received and available<=sampled,"observation clocks differ")
        if kind not in (0,1,4,5):raise linear.UnsupportedOraclePath("pre/post-flow observations unsupported")
        if kind==1:
            linear._require(identity and identity not in seen,"duplicate committed identity");seen.add(identity)
        else:
            linear._require((economic,available,received)==(sampled,)*3 and (identity,source,sequence)==(0,0,0),"boundary clocks/identity differ")
        event=events.get(identity) if kind==1 else None
        if event is not None:
            linear._require((economic,available,received,source,sequence)==(event.economic_at,event.available_at,
                event.available_at if event.received_at is None else event.received_at,event.source_id,event.source_sequence),"carry observation clocks/source differ")
            if event.kind in ("fx","mark"):
                identifier,age=event.payload;key=(0 if event.kind=="fx" else 1,identifier);value=linear._rational(event.reference)
                linear._require(key!=(0,0) or value==1,"USDT reporting FX differs")
                prices[key]=(economic,available,age,event.revision,value)
            elif event.kind=="funding_entitlement":
                if available==economic:linear._require(all(f.economic<economic for f in fills[:cursor] if f.symbol==1),"fill preceded same-clock funding")
            else:
                entitlement,amount=payments[identity]
                linear._require(entitlement in seen,"payment before entitlement")
                funding+=amount;paid.add(entitlement)
        if kind==1:
            if identity in loan.actions and loan.actions[identity]=="repay":
                linear._require(all(f.available<sampled for f in fills[cursor:]),"repayment must follow all actual fills")
                linear._require(chain.wallet.get((0,0),[0]*7)[1]==0,"repayment with outstanding reserve requires separate oracle")
            loan.observe(identity,clocks,source,sequence,available_cash=states[cursor].quote+funding+loan.cash_delta)
        linear._check_prices(buffers,i,prices)
        wallet=linear._pairs(linear._slice(buffers,"wallet",i,"wallet_keys"),
            [tuple(map(int,v)) for v in linear._slice(buffers,"wallet",i,"wallet_counts")],"wallet")
        linear._require((0,0) in wallet,"quote principal/interest wallet missing")
        for key,value in wallet.items():
            linear._require(key in ((0,0),(0,1)) and min(value)>=0 and not any(value[j] for j in (2,5,6)),"unsupported wallet resource")
            expected=(loan.point.principal_count,loan.point.interest_count) if key==(0,0) else (0,0)
            linear._require(value[3:5]==expected,"observed principal/interest differs from independent loan")
        positions=linear._pairs(linear._slice(buffers,"position",i,"position_keys"),list(zip(
            linear._slice(buffers,"position",i,"position_lots"),linear._slice(buffers,"position",i,"position_basis"),strict=True)),"position")
        linear._require(positions.keys()<={(0,0)},"unexpected financial position")
        low=cursor
        while low<len(fills) and fills[low].available<sampled:low+=1
        high=low
        if kind in (4,5):
            while high<len(fills) and fills[high].available<=sampled:high+=1
            low=high
        elif kind==1 and identity not in all_events:
            while high<len(fills) and (fills[high].economic,fills[high].available)==(economic,available):high+=1
        else:low=high=cursor
        matches=[j for j in range(low,high+1) if linear._matches(states[j],wallet,positions,funding+loan.cash_delta)]
        linear._require(len(matches)==1,"wallet/position differs or actual-fill prefix ambiguous")
        cursor=matches[0];state=states[cursor]
        linear._require(cursor==len(fills) or fills[cursor].available>=sampled,"overdue fill absent")
        chain.check(wallet,sampled,flush=kind in (4,5))
        quote=state.quote+funding+loan.cash_delta
        nav=Fraction(0)
        for currency,count in ((0,quote-loan.point.debt_count),(1,state.base)):
            if count:nav+=count*linear._Q*linear._eligible(prices,(0,currency),sampled)
        upl=None
        if state.lots:
            upl=state.lots*linear._LOT*(linear._eligible(prices,(1,0),sampled)-state.basis)
            nav+=upl*linear._eligible(prices,(0,0),sampled)
        for value,valid in zip(linear._slice(buffers,"position",i,"position_value"),linear._slice(buffers,"position",i,"position_valid"),strict=True):
            linear._require(bool(valid)==(upl is not None),"position valuation validity differs")
            if upl is None:linear._require(np.isnan(value),"flat position valuation must be absent")
            else:linear._near(value,upl,"position unrealized PNL")
        linear._require(bool(buffers["valid"][i]),"invalid NAV observation")
        linear._near(buffers["nav"][i],nav,"loan/trading NAV")
        maximum_error=max(maximum_error,abs(float(buffers["nav"][i])-float(nav)))
        linear._require(tuple(map(int,linear._slice(buffers,"account",i,"account_ids")))==(0,)
            and all(linear._slice(buffers,"account",i,"account_valid")),"account NAV identity/validity differs")
        linear._near(linear._slice(buffers,"account",i,"account_nav")[0],nav,"account loan/trading NAV")
    loan.complete()
    linear._require(all_events<=seen and paid==entitlements.keys() and cursor==len(fills)
        and chain.cursor==len(chain.meta),"unreconciled terminal event/fill/posting")
    terminal=linear._pairs(linear._array(native,"balance_keys",2),[tuple(map(int,v)) for v in linear._array(native,"balance_counts",7,kind="i")],"terminal wallet")
    terminal_positions=linear._pairs(linear._array(native,"position_keys",2),list(zip(linear._array(native,"position_lots",kind="i"),linear._array(native,"position_basis",kind="f"),strict=True)),"terminal positions")
    linear._require(terminal==wallet and terminal_positions==positions,"terminal wallet/positions differ")
    realized=linear._array(native,"position_realized_counts",kind="i")
    linear._require(len(realized)==len(positions) and sum(map(int,realized))==state.realized,"realized PNL differs")
    linear._near(native.nav,nav,"terminal loan/trading NAV")
    return dict(status="RECONCILED_BOUNDED_TRADING_AND_QUOTE_LOAN" if fills else "RECONCILED_BOUNDED_LOAN_WITHOUT_TRADES",
        observations_checked=len(buffers["nav"]),original_fills=len(fills),funding_quote_count=funding,
        fees_quote_count=state.fees,realized_perp_quote_count=state.realized,interest_quote_count=loan.interest,
        terminal_principal_count=loan.point.principal_count,terminal_interest_count=loan.point.interest_count,
        terminal_quote_count=quote,terminal_spot_count=state.base,terminal_perp_lots=state.lots,
        terminal_nav=float(nav),maximum_nav_abs_error=maximum_error,
        limits=["One accepted quote draw/one interest-first repayment; no recall/corrections/fees on loan.",
            "Repayment must follow fills with no pending cash reservation; cash shortfall is separately unsupported.",
            "Posting continuity is structural; no spending/risk/policy/venue acceptance claim."])
