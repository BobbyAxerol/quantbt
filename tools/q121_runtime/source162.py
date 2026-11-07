"""Generate the narrow NAV successor; retain Q121-16.1's exact source contract."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess

from tools.portfolio_repair_source_guard import _committed_source_hashes
from tools.q121_runtime.current_source import ROOT, SCOPES, safe_file, sha, working_names

PARENT = "docs/upgrades/q121-16-1/current_source_contract.json"
PARENT_SHA = "66e5f5f2dc741899242557de2c12430a2f87fe739404548970049453ca92ca5d"
OUTPUT = "docs/upgrades/q121-16-2/current_source_contract.json"
APPROVED = {
    "rust/crates/quantbt-engine/src/account/carry/mod.rs",
    "rust/crates/quantbt-engine/src/account/carry/observations.rs",
    "rust/crates/quantbt-engine/src/account/carry/orders/control.rs",
    "rust/crates/quantbt-engine/src/account/carry/runtime.rs",
    "rust/crates/quantbt-engine/src/account/native_currency/mod.rs",
    "rust/crates/quantbt-engine/src/account/native_currency/observations.rs",
    "rust/crates/quantbt-engine/src/account/native_currency/replay.rs",
    "rust/crates/quantbt-engine/src/account/native_currency/valuation.rs",
    "rust/crates/quantbt-engine/tests/q121_financial_observations.rs",
    "rust/native_event/src/feedback_financial.rs",
    "rust/native_event/src/financial_observations.rs",
    "rust/native_event/src/financial_output.rs",
    "rust/native_event/src/financial_replay.rs",
    "rust/native_event/src/lib.rs",
    "src/quantbt/backends/financial_observations.py",
    "src/quantbt/backends/financial_replay_adapter.py",
    "src/quantbt/core/financial_observations.py",
    "src/quantbt/core/financial_replay.py",
}


def generate():
    raw = safe_file(ROOT, PARENT).read_bytes()
    if sha(raw) != PARENT_SHA:
        raise ValueError("historical source contract changed")
    parent = json.loads(raw)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    members = _committed_source_hashes(commit, list(SCOPES))
    if set(members) != working_names(ROOT, SCOPES):
        raise ValueError("commit all approved production members before source qualification")
    for name, digest in members.items():
        if sha(safe_file(ROOT, name).read_bytes()) != digest:
            raise ValueError("uncommitted production change: " + name)
    changed = {name for name in set(members) | set(parent["members"])
        if members.get(name) != parent["members"].get(name)}
    if changed != APPROVED:
        raise ValueError("unreviewed or missing source delta: " + str(sorted(changed ^ APPROVED)))
    historical = dict(parent["historical_inputs"])
    historical[PARENT] = PARENT_SHA
    value = dict(schema="quantbt.q121162.current_source_contract.v1",
        identity="q121162-nav-source-only-1.2.1-0.4.4", pair=parent["pair"],
        scopes=list(SCOPES), source_commit=commit, members=members,
        historical_inputs=historical, parent_contract=PARENT, parent_sha256=PARENT_SHA,
        approved_delta=sorted(APPROVED), scope="OPT_IN_NAV_ONLY_NOT_WHOLE_PHASE_CERTIFICATE")
    path = ROOT / OUTPUT
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"path": OUTPUT, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "members": len(members), "source_commit": commit, "approved_delta": len(changed)}))


if __name__ == "__main__":
    generate()
