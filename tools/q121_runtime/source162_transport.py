"""Generate a reviewed transport successor without rewriting NAV source custody."""
from __future__ import annotations

import json
import subprocess

from tools.portfolio_repair_source_guard import _committed_source_hashes
from tools.q121_runtime.current_source import ROOT, SCOPES, safe_file, sha, working_names

PARENT="docs/upgrades/q121-16-2/current_source_contract.json"
PARENT_SHA="80184cd178ce98cf413269522aeebfd3b07c184abbabb328af2f12e35840cc94"
OUTPUT="docs/upgrades/q121-16-2/transport_source_contract.json"
APPROVED={
    "rust/native_event/src/financial_replay.rs", "rust/native_event/src/lib.rs",
    "rust/native_event/src/financial_transport.rs", "rust/native_event/src/order_request/recorded.rs",
    "rust/native_event/src/order_request/guards.rs", "rust/native_event/src/order_request/mod.rs",
    "src/quantbt/core/financial_transport.py", "src/quantbt/core/order_recorded.py",
    "src/quantbt/core/order_execution.py", "src/quantbt/core/financial_replay.py",
    "src/quantbt/backends/financial_order_adapter.py", "src/quantbt/backends/financial_replay_adapter.py",
}


def generate():
    raw=safe_file(ROOT,PARENT).read_bytes()
    if sha(raw)!=PARENT_SHA: raise ValueError("historical NAV contract changed")
    parent=json.loads(raw)
    commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    members=_committed_source_hashes(commit,list(SCOPES))
    if set(members)!=working_names(ROOT,SCOPES): raise ValueError("uncommitted production inventory")
    for name,digest in members.items():
        if sha(safe_file(ROOT,name).read_bytes())!=digest: raise ValueError("uncommitted production: "+name)
    changed={name for name in set(members)|set(parent["members"])
             if members.get(name)!=parent["members"].get(name)}
    if changed!=APPROVED: raise ValueError("unreviewed/missing delta: "+str(sorted(changed^APPROVED)))
    historical=dict(parent["historical_inputs"])
    historical[PARENT]=PARENT_SHA
    value=dict(schema="quantbt.q121162.current_source_contract.v1",
        identity="q121162-transport-source-only-1.2.1-0.4.4",pair=parent["pair"],
        scopes=list(SCOPES),source_commit=commit,members=members,historical_inputs=historical,
        parent_contract=PARENT,parent_sha256=PARENT_SHA,approved_delta=sorted(APPROVED),
        scope="FINANCIAL_TRANSPORT_RECORDED_NAV_SOURCE_NOT_FINANCIAL_WFO_OR_RELEASE")
    path=ROOT/OUTPUT
    with path.open("x") as stream:
        json.dump(value,stream,sort_keys=True,indent=2)
        stream.write("\n")
    print(json.dumps(dict(path=OUTPUT,sha256=sha(path.read_bytes()),members=len(members),
                         source_commit=commit,approved_delta=len(changed))))


if __name__=="__main__": generate()
