"""Bind a bounded declared loan to committed evidence, not requested cash."""
from dataclasses import is_dataclass, replace
from fractions import Fraction
from types import SimpleNamespace

import numpy as np

from . import family164_oracle as linear
from .campaign164_loan import LoanPoint,LoanTerms,FinancialSnapshot,draw,accrue,repay,Q,YEAR_NS


def changed(record, **values):
    return replace(record,**values) if is_dataclass(record) else SimpleNamespace(**(vars(record)|values))


class LoanEvidence:
    """Expected loan path advanced only by the bound committed event identity.

    Supports one accepted quote draw and one interest-first repayment. Actual
    trading cash must be independently reconstructed by the caller. Fees,
    correction, recall, repeated servicing and capitalizing debt reject.
    """

    def __init__(self, request, native):
        package=request.order_bundle.package_bundle
        if package is None or len(package.plans)!=1:
            raise linear.UnsupportedFinancingError("one declared financial package required")
        plan=package.plans[0];nodes=plan.nodes
        if (plan.account!=0 or plan.policy!="sequential" or plan.maximum_attempts!=1
                or getattr(plan,"hedge",None) is not None or getattr(plan,"risk_recovery",False)
                or len(nodes)!=2 or any(type(n).__name__!="PackageFinancial" for n in nodes)
                or nodes[0].event.kind!="borrow" or nodes[1].event.kind!="repay"
                or nodes[0].after or nodes[1].after!=(nodes[0].node_id,)
                or any(n.resource is not None or n.reference_node is not None or n.recovery or n.event.fees for n in nodes)):
            raise linear.UnsupportedFinancingError("bounded independent borrow/repay package differs")
        borrowing,payment=(n.event.payload for n in nodes)
        if (len(borrowing)!=3 or borrowing[:2]!=(0,0)
                or len(payment)!=5 or payment[:2]!=(0,0) or payment[3:]!=(1,1)):
            raise linear.UnsupportedFinancingError("quote loan and interest-first partial repay required")
        times=(max(plan.starts_at,nodes[0].not_before),max(plan.starts_at,nodes[1].not_before))
        if not request.observation_plan.opening_at<=times[0]<times[1]<plan.deadline_at<=request.as_of:
            raise linear.UnsupportedFinancingError("explicit draw/repay clocks must fit the capture horizon")
        events=tuple(request.carry_bundle.events);terms=[e for e in events if e.kind=="borrow_terms"]
        linear._require(len({e.event_id for e in events})==len(events),"duplicate requested carry identity")
        if len(terms)!=1:raise linear.UnsupportedFinancingError("one fixed borrow-terms vintage required")
        term=terms[0]
        if (len(term.payload)!=7 or term.payload[:4]!=(0,0,YEAR_NS,0) or term.law!="nominal_apr" or term.rate!="0.05"
                or not request.observation_plan.opening_at<=term.economic_at<=times[0]
                or times[0]-term.available_at>term.payload[6] or term.revision!=0 or term.fees
                or request.currencies[0].principal_limit<borrowing[2]):
            raise linear.UnsupportedFinancingError("explicit 5% Actual/365 finite quote credit required")
        self.terms=LoanTerms(*times,term.payload[4],principal_count=borrowing[2],rate=Fraction(1,20))
        self.point=LoanPoint(self.terms,request.observation_plan.opening_at)
        self.budget=payment[2];self.cash_delta=0;self.interest=0;self.seen=set()
        self.events={e.event_id:e for e in events if e.kind in ("borrow_terms","accrue")}
        for event in self.events.values():
            if (event.economic_at!=event.available_at or event.received_at not in (None,event.available_at)
                    or event.revision or event.fees
                    or event.kind=="accrue" and (event.payload!=(0,0,0) or not times[0]<event.economic_at<times[1])):
                raise linear.UnsupportedFinancingError("explicit noncapitalizing loan clocks/units differ")
        market=tuple(e for e in events if e.event_id not in self.events)
        if any(e.kind not in ("fx","mark","funding_entitlement","funding_payment") for e in market):
            raise linear.UnsupportedFinancingError("unsupported extra financing/carry event")
        trace=linear._array(native,"carry_trace",9,kind="i")
        rows={int(row[0]):tuple(map(int,row)) for row in trace}
        linear._require(len(rows)==len(trace),"duplicate carry trace identity")
        request_ids={e.event_id for e in events}
        endogenous={key:row for key,row in rows.items() if key not in request_ids}
        if len(endogenous)!=2:raise linear.UnsupportedFinancingError("two actual endogenous loan actions required")
        self.actions={}
        for name,at in zip(("borrow","repay"),times):
            matches=[key for key,row in endogenous.items() if row[1:3]==(at,at)]
            linear._require(len(matches)==1,"actual endogenous loan clock differs")
            identifier=matches[0]
            linear._require(identifier>>56==2,"loan action outside internal identity namespace")
            self.actions[identifier]=name
        self.rows={key:row for key,row in rows.items() if key in self.events or key in self.actions}
        linear._require(self.rows.keys()==self.events.keys()|self.actions.keys(),"missing declared financial trace")
        packages=native.order_execution.packages
        if packages is None or packages.leg_dispositions!=["APPLIED","APPLIED"]:
            raise linear.UnsupportedFinancingError("accepted one-attempt loan actions required; rejection has separate oracle")
        ids=linear._array(packages,"leg_ids",2)
        linear._require(ids.tolist()==[[plan.package_id,n.node_id] for n in nodes],"financial node identity differs")
        traces=linear._array(packages,"trace_ids",3)
        values=linear._array(packages,"trace_values",2,kind="i")
        linear._require(len(traces)==len(values)==len(packages.trace_kinds),"package financial trace lengths differ")
        for node,at in zip(nodes,times):
            matches=[i for i,(key,kind) in enumerate(zip(traces,packages.trace_kinds))
                if tuple(map(int,key[:2]))==(plan.package_id,node.node_id) and kind=="FINANCIAL_EFFECTIVE"]
            linear._require(len(matches)==1 and int(values[matches[0],0])==at,"financial node effective clock differs")
        self.market_request=changed(request,order_bundle=changed(request.order_bundle,package_bundle=None),
            carry_bundle=changed(request.carry_bundle,events=market))
        market_ids={e.event_id for e in market}
        self.market_native=SimpleNamespace(carry_trace=np.asarray([row for row in trace if int(row[0]) in market_ids],dtype=np.int64).reshape(-1,9))

    def observe(self, identity, clocks, source, sequence, *, available_cash):
        if identity not in self.rows:return False
        linear._require(identity not in self.seen,"duplicate committed loan identity")
        sampled,economic,available,received=clocks
        expected=self.rows[identity]
        linear._require(expected[1:3]==(economic,available) and sampled==received==available==economic,
            "loan observation economic/available/received clocks differ")
        event=self.events.get(identity)
        if event is not None:
            linear._require((source,sequence)==(event.source_id,event.source_sequence),"external loan observation source differs")
            if event.kind=="borrow_terms":
                payload=(0,0,0,0,0,1)
            else:
                effect=accrue(self.point,at_ns=economic,cursor_ns=self.point.cursor_ns)
                payload=(0,0,self.point.principal_count,effect.accrued_count,0,0)
                self.point=effect.point;self.interest+=effect.accrued_count
        else:
            linear._require((source,sequence)==((1<<63)|identity,0),"internal loan observation source differs")
            if self.actions[identity]=="borrow":
                effect=draw(self.point,at_ns=economic)
                payload=(0,0,0,effect.proceeds_count,effect.proceeds_count,0)
            else:
                effect=repay(self.point,FinancialSnapshot(economic,available_cash),budget_count=self.budget,cursor_ns=self.point.cursor_ns)
                requested=min(self.budget,self.point.debt_count+effect.accrued_count)
                if effect.paid_count<requested:
                    raise linear.UnsupportedFinancingError("cash-shortfall repayment needs a separately admitted oracle")
                payload=(0,0,0,effect.paid_count,requested,0)
            self.point=effect.point;self.cash_delta+=effect.cash_delta_count;self.interest+=effect.accrued_count
        linear._require(expected[3:]==payload,"financial trace differs from independent loan arithmetic")
        self.seen.add(identity)
        return True

    def complete(self):
        linear._require(self.seen==self.rows.keys() and self.point.repaid,"missing committed loan observations")
