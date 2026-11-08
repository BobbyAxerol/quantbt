"""Generate a reviewed transport successor without rewriting NAV source custody."""
from __future__ import annotations

import argparse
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


def generate(revision=1):
    parent_name,parent_sha,output,approved,identity=PARENT,PARENT_SHA,OUTPUT,APPROVED,"q121162-transport-source-only-1.2.1-0.4.4"
    if revision==2:
        parent_name="docs/upgrades/q121-16-2/transport_source_contract.json"
        parent_sha="27666f967a91f30d31d146ea7ba87fd38c052b0213efba54d5a6d2c6bdb0cade"
        output="docs/upgrades/q121-16-2/transport_source_contract_v2.json"
        approved={"rust/native_event/src/feedback_financial.rs",
            "src/quantbt/backends/financial_order_adapter.py", "src/quantbt/backends/financial_replay_adapter.py"}
        identity="q121162-transport-owner-source-only-1.2.1-0.4.4"
    raw=safe_file(ROOT,parent_name).read_bytes()
    if sha(raw)!=parent_sha: raise ValueError("historical parent contract changed")
    parent=json.loads(raw)
    commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    members=_committed_source_hashes(commit,list(SCOPES))
    if set(members)!=working_names(ROOT,SCOPES): raise ValueError("uncommitted production inventory")
    for name,digest in members.items():
        if sha(safe_file(ROOT,name).read_bytes())!=digest: raise ValueError("uncommitted production: "+name)
    changed={name for name in set(members)|set(parent["members"])
             if members.get(name)!=parent["members"].get(name)}
    if changed!=approved: raise ValueError("unreviewed/missing delta: "+str(sorted(changed^approved)))
    historical=dict(parent["historical_inputs"])
    historical[parent_name]=parent_sha
    value=dict(schema="quantbt.q121162.current_source_contract.v1",
        identity=identity,pair=parent["pair"],
        scopes=list(SCOPES),source_commit=commit,members=members,historical_inputs=historical,
        parent_contract=parent_name,parent_sha256=parent_sha,approved_delta=sorted(approved),
        scope="FINANCIAL_TRANSPORT_RECORDED_NAV_SOURCE_NOT_FINANCIAL_WFO_OR_RELEASE")
    path=ROOT/output
    with path.open("x") as stream:
        json.dump(value,stream,sort_keys=True,indent=2)
        stream.write("\n")
    print(json.dumps(dict(path=output,sha256=sha(path.read_bytes()),members=len(members),
                         source_commit=commit,approved_delta=len(changed))))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision",type=int,choices=(1,2),default=1)
    generate(parser.parse_args().revision)
