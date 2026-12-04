"""Prospective full-period clocks/counts, not a financial admission or run."""
from bisect import bisect_right
from collections import Counter
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import resource
import time

import numpy as np

from .campaign164_facts import START,STOP,HOUR,prepare
from .collection164_http import save
from .family164_preflight import weekly_support
from .owner import runtime_owner

ROOT=Path(__file__).resolve().parents[2]
LANE=ROOT/".maturin/q121-16-4/attempt-001"


def permitted_view(facts,decision):
    """Calendar/prefix identity cannot depend on full-source custody or suffix."""
    if type(decision) is not int or decision%HOUR!=1:
        raise ValueError("decision must be an explicit hourly boundary plus one ns")
    prior=decision//HOUR*HOUR-HOUR
    bars=[]
    for rows in (facts.spot,facts.perpetual):
        times=[row[0] for row in rows];index=bisect_right(times,prior)-1
        if index<0 or rows[index][0]!=prior:raise ValueError("exact prior completed candle required")
        bars.append(rows[index])
    times=[row[0] for row in facts.funding];index=bisect_right(times,decision)
    rates=facts.funding[max(0,index-3):index]
    if len(rates)!=3:raise ValueError("three available funding records required")
    view=dict(cutoff=decision,bars=tuple(bars),rates=rates)
    identity=hashlib.sha256(json.dumps(view,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return view,identity


def snapshot_inventory(packet):
    """Count already saved native observation namespaces, not new simulation."""
    with np.load(packet,allow_pickle=False) as archive:
        kinds=archive["history__kinds"];identities=archive["history__identities"]
        if identities.shape!=(len(kinds),3):raise ValueError("typed pilot identity shape differs")
        groups=Counter((int(identifier)>>56,int(source)>>63) for identifier,source,_seq in identities[kinds==1])
        return dict(snapshots=len(kinds),boundaries=int(np.count_nonzero(kinds!=1)),
            event_namespaces=[dict(id_high_byte=a,internal_source=bool(b),count=n) for (a,b),n in sorted(groups.items())])


def inspect(facts, *, start=START,stop=STOP):
    rows=weekly_support(start_ms=start//1_000_000,stop_ms=stop//1_000_000,
        spot_open_ms=[r[0]//1_000_000 for r in facts.spot],
        perpetual_open_ms=[r[0]//1_000_000 for r in facts.perpetual],
        funding_time_ms=[r[0]//1_000_000 for r in facts.funding])
    admitted=[r for r in rows if r["exit_inside_horizon"]]
    actions=sorted({at for r in admitted for at in (r["first_permitted_action_ns"],r["scheduled_exit_ns"])})
    source=({r[0]:r[1:] for r in facts.spot},{r[0]:r[1:] for r in facts.perpetual})
    missing=[];off_grid=[];views=[]
    for row in admitted:
        try:
            view,identity=permitted_view(facts,row["decision_at_ns"])
            views.append(dict(decision_at_ns=row["decision_at_ns"],permitted_identity=identity,
                prior_open_ns=view["bars"][0][0],funding_times_ns=[r[0] for r in view["rates"]]))
        except ValueError as exc:
            missing.append(dict(decision_at_ns=row["decision_at_ns"],reason=str(exc)))
    for at in actions:
        for symbol,values in enumerate(source):
            if at not in values:
                missing.append(dict(at=at,symbol=symbol,reason="MISSING_EXACT_ACTION_OPEN"));continue
            value=Decimal(values[at][0])*100
            if value!=value.to_integral_value() or value<=0:
                off_grid.append(dict(at=at,symbol=symbol,value=str(value)))
    funding=[r for r in facts.funding if start<r[0]<=stop]
    missing_references=[at for at,_ in funding if at//HOUR*HOUR-HOUR not in source[1]]
    closing_times=({at+HOUR for at in values if start<at+HOUR<=stop} for values in source)
    spot_closes,perp_closes=closing_times
    # Conservative nonzero spot + derivative exposure at every known sample.
    # A clock proof does not certify actual wallet/risk/account semantics.
    instants=sorted(spot_closes|perp_closes|set(actions)|{at for at,_ in funding})
    updates=[sorted({start}|spot_closes|{at for at in actions if at in source[0]}),
        sorted({start}|perp_closes|{at for at in actions if at in source[1]})]
    breaches=[];max_age=[0,0]
    for at in instants:
        for symbol,times in enumerate(updates):
            index=bisect_right(times,at)-1;age=at-times[index]
            max_age[symbol]=max(max_age[symbol],age)
            if age>2*HOUR:breaches.append(dict(at=at,symbol=symbol,source_age_ns=age))
    counts=dict(spot_closes=len(spot_closes),perpetual_closes=len(perp_closes),
        funding_records=len(funding),funding_events=2*len(funding),action_price_updates=2*len(actions),
        decision_frontiers=len(admitted),action_frontiers=len(actions))
    counts["base_external_carry_events"]=counts["spot_closes"]+counts["perpetual_closes"]+counts["funding_events"]+counts["action_price_updates"]
    return dict(source_checks="PASS_SOURCE_ONLY" if not (missing or off_grid or missing_references or breaches) else "SOURCE_PREFLIGHT_BLOCKED",
        scope_start_ns=start,scope_end_exclusive_ns=stop,complete_weekly_input_slots=len(admitted),
        first_entry_ns=actions[0] if actions else None,last_entry_ns=admitted[-1]["first_permitted_action_ns"] if admitted else None,
        last_exit_ns=actions[-1] if actions else None,omitted_unclosable_new_entries=len(rows)-len(admitted),
        missing_inputs=missing,off_grid=off_grid,missing_funding_reference_ns=missing_references,
        conservative_price_age_breaches=breaches,maximum_source_age_ns=max_age,counts=counts,
        weekly_permitted_views=views,actual_fills=None,actual_closed_campaigns=None,financial_executions=0)


def main():
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",default="campaign-source-preflight-01")
    args=parser.parse_args()
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock",phase="q121-16-4-full-source-only",command=[__file__]):
        output=LANE/args.output
        if output.resolve().parent!=LANE or output.is_symlink():raise ValueError("direct nonsymlink receipt path required")
        if output.exists():raise ValueError("fresh immutable receipt path required")
        fs=os.statvfs(ROOT)
        if fs.f_bavail*fs.f_frsize<5*1024**3+32*1024**2:raise ValueError("source preflight reserve")
        names=("tools/q121_runtime/campaign164_facts.py","tools/q121_runtime/campaign164_preflight.py")
        pins={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in names}
        started=time.monotonic();facts,market=prepare(ROOT);result=inspect(facts)
        pilot=LANE/"pilot-finance"
        profiles={name:snapshot_inventory(pilot/f"{name}-family-00004-audit-base"/"buffers.npz")
            for name in ("funding","basis","financed_carry")}
        # Prospective screening, not an observed long count or proof of linearity.
        projections={k:dict(observed_week_snapshots=v["snapshots"],linear_104_week_screen=104*v["snapshots"],
            exceeds_current_public_snapshot_cap=104*v["snapshots"]>100_000) for k,v in profiles.items()}
        same=all(hashlib.sha256((ROOT/n).read_bytes()).hexdigest()==v for n,v in pins.items())
        peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        if not same or peak>2*1024**3:raise ValueError("source preflight source/RSS changed")
        result.update(status="SOURCE_PREFLIGHT_NOT_FINANCIAL_ADMISSION",source_pins=pins,source_unchanged=same,
            facts_identity=facts.source_identity,market_identity=market.identity,custody_identity=market.custody_identity,
            source_archives=len(market.sources),pilot_snapshot_inventory=profiles,linear_capacity_screen=projections,
            complete_capture_admitted=False,exact_long_event_bound="NOT_YET_PROVEN",network_requests=0,optimizer_attempts=0,
            seconds=time.monotonic()-started,peak_rss_bytes=peak)
        output.mkdir();save(output/"receipt.json",result)
        print(json.dumps({k:v for k,v in result.items() if k not in ("weekly_permitted_views","source_pins")}))


if __name__=="__main__":main()
