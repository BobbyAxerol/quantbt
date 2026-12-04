"""Literal flat-carry loan oracle, independent of native postings/pricing law."""
from fractions import Fraction
import numpy as np

from .pilot164_policy import ENTRY, EXIT, DAY

Q = 100_000_000


def expected(request, *, rejected=False):
    package = request.order_bundle.package_bundle
    if package is None or len(package.plans) != 1:
        raise ValueError("one declared loan package required")
    plan = package.plans[0];nodes = plan.nodes
    terms = [e for e in request.carry_bundle.events if e.kind == "borrow_terms"]
    if (len(nodes)!=2 or len(terms)!=1 or nodes[0].event.kind!="borrow" or nodes[1].event.kind!="repay"
            or nodes[0].event.payload!=(0,0,1000*Q) or nodes[1].event.payload!=(0,0,2000*Q,1,1)
            or plan.starts_at!=ENTRY or nodes[1].not_before!=EXIT+1):
        raise ValueError("literal pilot loan/repayment contract differs")
    term = terms[0]
    if term.law!="nominal_apr" or term.rate!="0.05" or term.payload[:4]!=(0,0,365*DAY,0):
        raise ValueError("explicit simple 5% Actual/365 contract required")
    if (term.payload[4]<1000*Q) != rejected:
        raise ValueError("declared capacity does not match expected disposition")
    opening = 20_000*Q
    states = [(request.observation_plan.opening_at,(opening,0,0,0,0,0,0))]
    intervals=[]
    if rejected:
        return states,intervals,0
    states.append((ENTRY,(opening+1000*Q,0,0,1000*Q,0,0,0)))
    cursor, accrued = ENTRY,0
    for event in request.carry_bundle.events:
        if event.kind!="accrue":continue
        if event.payload!=(0,0,0) or event.economic_at<cursor:
            raise ValueError("noncapitalizing chronological accrual required")
        delta=round(Fraction(1000*Q,20)*Fraction(event.economic_at-cursor,365*DAY))
        accrued+=delta;cursor=event.economic_at
        intervals.append((event.event_id,delta))
        states.append((cursor,(opening+1000*Q,0,0,1000*Q,accrued,0,0)))
    accrued+=round(Fraction(1000*Q,20)*Fraction(EXIT+1-cursor,365*DAY))
    states.append((EXIT+1,(opening-accrued,0,0,0,0,0,0)))
    return states,intervals,accrued


def audit(result, request, *, rejected=False):
    native,history=result.native,result.observation_history
    if (native.order_execution.original_fill_count
            or getattr(native.order_execution, "command_count", 0)):
        raise ValueError("literal financing oracle requires the registered inactive basis case")
    if not history.complete or not bool(np.all(history.buffers["valid"])):
        raise AssertionError("complete valid loan observation history required")
    states,intervals,interest=expected(request,rejected=rejected)
    buffers=history.buffers;cursor=0;peak_principal=0;max_error=0.;seen=set()
    times = [int(row[0]) for row in buffers["clocks"]]
    kinds = list(map(int, buffers["kinds"]))
    if (not times or times != sorted(times)
            or [(t,k) for t,k in zip(times,kinds) if k in (0,5)]
            != [(request.observation_plan.opening_at,0),(request.as_of,5)]
            or [t for t,k in zip(times,kinds) if k==4]
            != list(request.observation_plan.grid_times)):
        raise AssertionError("requested opening/grid/closing coverage differs")
    for i,clock in enumerate(buffers["clocks"]):
        at=int(clock[0]);lo,hi=map(int,buffers["wallet_offsets"][i:i+2])
        wallets={tuple(map(int,k)):tuple(map(int,v)) for k,v in zip(buffers["wallet_keys"][lo:hi],buffers["wallet_counts"][lo:hi],strict=True)}
        if any(k!=(0,0) and any(v) for k,v in wallets.items()):
            raise AssertionError("nonzero nonquote exposure outside literal oracle")
        wallet=wallets.get((0,0),(0,)*7)
        if any(buffers["position_lots"][int(buffers["position_offsets"][i]):int(buffers["position_offsets"][i+1])]):
            raise AssertionError("unexpected financial position in flat-loan control")
        possible=[j for j,(t,value) in enumerate(states) if j>=cursor and t<=at and value==wallet]
        if len(possible)!=1:
            raise AssertionError("loan wallet differs from literal principal/accrual/repayment path")
        cursor=possible[0];seen.add(cursor)
        if buffers["kinds"][i] in (4,5) and cursor!=max(j for j,(t,_v) in enumerate(states) if t<=at):
            raise AssertionError("grid/closing loan observation omits due financial events")
        peak_principal=max(peak_principal,wallet[3])
        expected_nav=Fraction(wallet[0]-wallet[3]-wallet[4],Q)
        error=abs(float(buffers["nav"][i])-float(expected_nav));max_error=max(max_error,error)
        if error>1e-8:
            raise AssertionError("loan NAV books proceeds as income or omits interest")
        low,high=map(int,buffers["account_offsets"][i:i+2])
        if list(buffers["account_ids"][low:high])!=[0] or not all(buffers["account_valid"][low:high]):
            raise AssertionError("loan account NAV identity or validity differs")
        if abs(float(buffers["account_nav"][low])-float(expected_nav))>1e-8:
            raise AssertionError("loan account NAV differs")
    if seen != set(range(len(states))):
        raise AssertionError("loan history omits intermediate financial states")
    traces={int(r[0]):r for r in native.carry_trace.reshape(-1,9)}
    for identifier,delta in intervals:
        row=traces[identifier]
        if tuple(map(int,row[3:]))!=(0,0,1000*Q,delta,0,0):
            raise AssertionError("per-event Actual/365 rounded accrual differs from literal oracle")
    packages=native.order_execution.packages
    dispositions=packages.leg_dispositions
    if rejected:
        if peak_principal or interest or dispositions[0]=="APPLIED":
            raise AssertionError("rejected capacity produced credit or interest")
    else:
        if peak_principal!=1000*Q or dispositions!=["APPLIED","APPLIED"] or cursor!=len(states)-1:
            raise AssertionError("declared borrowing/repayment lifecycle is incomplete")
        borrow=[r for r in traces.values() if r[1]==ENTRY and r[3]==0 and r[4]==0 and r[7]==1000*Q]
        repay=[r for r in traces.values() if r[1]==EXIT+1 and r[3]==0 and r[4]==0 and r[7]==1000*Q+interest]
        if len(borrow)!=1 or len(repay)!=1 or int(borrow[0][6])!=1000*Q or int(repay[0][6])!=1000*Q+interest:
            raise AssertionError("actual draw/repayment amounts differ from literal cash/debt flow")
    terminal={tuple(map(int,k)):tuple(map(int,v)) for k,v in zip(native.balance_keys.reshape(-1,2),native.balance_counts.reshape(-1,7),strict=True)}
    if terminal.get((0,0))!=states[-1][1] or abs(native.nav-(20_000-interest/Q))>1e-8:
        raise AssertionError("terminal financing state does not reconcile")
    return dict(status="RECONCILED_LITERAL_FLAT_LOAN",observations_checked=len(buffers["nav"]),
        interest_quote_count=interest,peak_principal_count=peak_principal,terminal_quote_count=states[-1][1][0],
        maximum_nav_abs_error=max_error,capacity_rejected=rejected,
        scope="FIXED_FLAT_1000_USDT_LOAN_SIMPLE_5_PERCENT_365_DAY_EVENT_ROUNDING_NOT_TRADED_FINANCE_ORACLE")
