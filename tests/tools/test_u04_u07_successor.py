"""Four-case grant negative controls; no extraction, native import or finance."""
from hashlib import sha256
import json
import os
from types import SimpleNamespace as NS

import pytest

from tests.tools.test_u07_single_pilot import authored_wheel_owner, assert_wrong_wheel_identity
from tools.q121_runtime.pilot164 import successor as c
from tools.q121_runtime.pilot164.artifact import verified_members
from tools.q121_runtime.pilot164.forecast import forecast


def entry():
    return dict(schema=c.ENTRY_SCHEMA, owner_approved=True,
        maximum_calls=c.MAX_CALLS, selected=list(c.SELECTED), financial_selected=list(c.FINANCIAL_SELECTED), manifest_sha256=c.MANIFEST_SHA,
        wheel_sha256=c.WHEEL_SHA, candidate_sha256=c.CANDIDATE_SHA,
        intent_count_before=c.INTENT_COUNT_BEFORE, native_builds_authorized=0)


def test_exact_grant_and_unchanged_request_roster():
    c.validate_entry(entry())
    indexed=c.cases()
    assert tuple(indexed)==c.SELECTED and c.legacy.SELECTED[0] not in indexed
    assert [row[2]["number"] for row in indexed.values()]==[2,5,10,28]
    assert all(row[1].handshake.required_capabilities for row in indexed.values())


@pytest.mark.parametrize("field,value", [
    ("maximum_calls",5),("owner_approved",False),("intent_count_before",57),
    ("native_builds_authorized",1),("wheel_sha256","0"*64),
    ("candidate_sha256","0"*64),("manifest_sha256","0"*64),
    ("selected",list(reversed(c.SELECTED))),
    ("selected",[c.SELECTED[0]]*4),("selected",list(c.legacy.SELECTED))])
def test_wrong_or_expanded_grants_fail(field,value):
    value_entry=entry();value_entry[field]=value
    with pytest.raises(ValueError,match="exact four-case"):
        c.validate_entry(value_entry)


@pytest.mark.parametrize("kind",["request_ref","expected_ref"])
def test_blob_mutation_fails_before_native(kind,monkeypatch):
    from tools.q121_runtime.campaign164_store import BlobStore
    original=BlobStore.get
    row=json.loads(c.MANIFEST.read_text())["cases"][1]
    def changed(self,ref):
        raw=original(self,ref)
        return raw+b" " if ref==row[kind] else raw
    monkeypatch.setattr(BlobStore,"get",changed)
    with pytest.raises(ValueError,match="prepared input/expectation"):
        c.cases()


def test_current_output_seal_record_and_source_without_extraction(tmp_path):
    owner=NS(**vars(c));owner.TARGET=tmp_path/"not-extracted"
    candidate,selected,members,pins=verified_members(owner=owner)
    assert candidate["wheel_sha256"]==c.WHEEL_SHA and members==6 and pins==303
    assert len(selected)==2 and not owner.TARGET.exists()


@pytest.mark.parametrize("field",["WHEEL_SHA","CANDIDATE_SHA","BUILD_SHA","RUST_PINS_SHA"])
def test_wrong_artifact_identity_rejected_without_extracting(field,tmp_path,monkeypatch):
    assert_wrong_wheel_identity(authored_wheel_owner(tmp_path, monkeypatch), field)


def test_fixed_graph_forecast_accounts_for_all_four_packets():
    from tools.q121_runtime.request164.preflight import all_cases, validate_case

    cases = {case.key: case for case in all_cases()}
    index = {key: (cases[key], validate_case(cases[key]), None) for key in c.SELECTED}
    observed=[]
    report=forecast(index,owner=NS(SELECTED=c.SELECTED,
        resources=lambda **kwargs:observed.append(kwargs)))
    assert [r["padded_snapshot_estimate"] for r in report["cases"]]==[60,75,0,137]
    assert report["forecast_incremental_bytes"]==1536*1024
    assert observed==[{"forecast":1536*1024}]


def test_only_explicit_harness_deltas_not_financial_source(monkeypatch):
    pins,changed=c.qualified_source_lineage()
    assert set(changed)==c.HARNESS_DELTAS
    name=next(n for n in pins if n.startswith("rust/"))
    original=c.digest
    monkeypatch.setattr(c,"digest",lambda p:"0"*64 if p==c.ROOT/name else original(p))
    with pytest.raises(ValueError,match="explicit"):
        c.qualified_source_lineage()


@pytest.mark.parametrize("count",range(c.MAX_CALLS+1))
def test_case_sequence_no_duplicate_or_fifth_call(count,tmp_path,monkeypatch):
    monkeypatch.setattr(c,"LANE",tmp_path)
    ledger=tmp_path/"native-session-intents";ledger.mkdir()
    for i in range(count):
        output=tmp_path/"commands"/f"case-{i+1:02}"
        (ledger/f"{i+1:02}.json").write_text(json.dumps({"output":str(output),"binding":{"key":c.FINANCIAL_SELECTED[i]}}))
        guard=tmp_path/"guards"/output.name;guard.mkdir(parents=True)
        (guard/"receipt.json").write_text(json.dumps({"status":"PASS"}))
    if count<c.MAX_CALLS:
        c.require_case(c.FINANCIAL_SELECTED[count])
    for key in (*c.FINANCIAL_SELECTED[:count],c.legacy.SELECTED[0]):
        with pytest.raises(ValueError,match="order/cap/spent"):
            c.require_case(key)


def test_uncertain_prior_intent_blocks_next_account(tmp_path,monkeypatch):
    monkeypatch.setattr(c,"LANE",tmp_path)
    ledger=tmp_path/"native-session-intents";ledger.mkdir()
    (ledger/"01.json").write_text(json.dumps({"output":str(tmp_path/"commands/case-01"),
        "binding":{"key":c.FINANCIAL_SELECTED[0]}}))
    with pytest.raises(ValueError,match="not fully qualified"):
        c.require_case(c.FINANCIAL_SELECTED[1])


def test_missing_intent_cannot_make_completed_case_runnable_again(tmp_path,monkeypatch):
    monkeypatch.setattr(c,"LANE",tmp_path)
    (tmp_path/"guards/case-01").mkdir(parents=True)
    with pytest.raises(ValueError,match="missing intent"):
        c.require_case(c.FINANCIAL_SELECTED[0],current="case-02")


@pytest.mark.parametrize("guard_status",[None,"FAIL_RETAINED","PASS"])
def test_gate_needs_both_current_entry_child_and_guard(guard_status,tmp_path,monkeypatch):
    monkeypatch.setattr(c,"LANE",tmp_path);monkeypatch.setattr(c,"ENTRY",tmp_path/"entry.json")
    c.ENTRY.write_text("{}");sha=c.digest(c.ENTRY)
    out=tmp_path/"commands/pure-01";out.mkdir(parents=True)
    (out/"receipt.json").write_text(json.dumps({"status":"PASS","entry_sha256":sha}))
    if guard_status:
        guard=tmp_path/"guards/pure-01";guard.mkdir(parents=True)
        (guard/"receipt.json").write_text(json.dumps({"status":guard_status,"entry_sha256":sha}))
    if guard_status=="PASS":
        c.require_gate("pure")
        c.ENTRY.write_text('{"changed":true}')
    with pytest.raises(ValueError,match="current-entry"):
        c.require_gate("pure")


def test_incomplete_command_is_not_a_reset_budget(tmp_path,monkeypatch):
    monkeypatch.setattr(c,"LANE",tmp_path);monkeypatch.delenv("Q121_FOUR_PILOT_COMMAND",raising=False)
    out=tmp_path/"guards/case-01";out.mkdir(parents=True)
    (out/"entry.json").write_text("{}")
    with pytest.raises(ValueError,match="nonterminal"):
        c.spent()
    assert c.spent(current="case-01")==c.PRIOR_CHARGE


def test_hardlinked_pins_are_counted_once(tmp_path):
    a=tmp_path/"a";a.write_bytes(b"x"*8192);os.link(a,tmp_path/"b")
    assert c.allocated(tmp_path)==a.stat().st_blocks*512


def test_missing_parent_owner_cannot_run_worker(monkeypatch):
    monkeypatch.delenv("Q121_FOUR_PILOT_OWNER_FD",raising=False)
    with pytest.raises(ValueError,match="inherited serial"):
        c.command_owner(["not-authorized-child"])


@pytest.mark.parametrize("name",["case04","case-04/other","pure-01"])
def test_noncanonical_case_names_cannot_hide_used_guards(name):
    with pytest.raises(ValueError,match="hyphenated"):
        c.validate_command("case",name)


def test_qualified_pin_manifest_cannot_be_rebased(monkeypatch):
    original=c.digest;path=c.QUALIFICATION/"commands/native-domain-regression-01/source-pins.json"
    monkeypatch.setattr(c,"digest",lambda p:"0"*64 if p==path else original(p))
    with pytest.raises(ValueError,match="manifest/receipt custody"):
        c.qualified_source_lineage()


@pytest.mark.parametrize("role",["probe","finance"])
def test_corrupt_staging_is_denied_before_native_import(role,tmp_path,monkeypatch):
    from tools.q121_runtime.pilot164 import worker
    def deny():raise ValueError("corrupt staging before import")
    owner=NS(ROOT=c.ROOT,LANE=tmp_path,SELECTED=c.SELECTED,
        require_gate=lambda role:None,require_case=lambda key:None,
        resources=lambda **kwargs:{},verify_staging=deny)
    monkeypatch.setattr(worker,"require_core_origin",lambda **kwargs:"checked-source")
    with pytest.raises(ValueError,match="corrupt staging before import"):
        if role=="probe":worker.probe(owner=owner)
        else:worker.finance(c.SELECTED[0],tmp_path/"output",owner=owner)
    assert not list(tmp_path.rglob("native-session-intents/*.json"))


@pytest.mark.parametrize("mutation",[None,"missing","duplicate","changed-request"])
def test_cold_gate_requires_exact_four_intent_bound_packets(mutation,tmp_path,monkeypatch):
    monkeypatch.setattr(c,"RECOVERY",False);monkeypatch.setattr(c,"MAX_CALLS",4)
    monkeypatch.setattr(c,"FINANCIAL_SELECTED",c.SELECTED)
    monkeypatch.setattr(c,"ROOT",tmp_path);monkeypatch.setattr(c,"LANE",tmp_path/"lane")
    monkeypatch.setattr(c,"ENTRY",c.LANE/"entry.json")
    c.LANE.mkdir();c.ENTRY.write_text("{}");sha=c.digest(c.ENTRY)
    rows = {
        key: {
            "key": key,
            "request_sha256": sha256(f"request:{key}".encode()).hexdigest(),
            "expected_sha256": sha256(f"expected:{key}".encode()).hexdigest(),
        }
        for key in c.SELECTED
    }
    manifest = tmp_path / "synthetic-case-manifest.json"
    manifest.write_text(json.dumps({"cases": list(rows.values())}))
    monkeypatch.setattr(c, "MANIFEST", manifest)
    ledger=c.LANE/"native-session-intents";ledger.mkdir()
    for i,key in enumerate(c.SELECTED,1):
        output=c.LANE/"commands"/f"case-{i:02}";output.mkdir(parents=True)
        binding=dict(key=key,entry_sha256=sha,native_wheel_sha256=c.WHEEL_SHA,
            request_sha256=rows[key]["request_sha256"],expected_sha256=rows[key]["expected_sha256"])
        if i==4 and mutation=="duplicate":binding["key"]=c.SELECTED[0]
        if i==4 and mutation=="changed-request":binding["request_sha256"]="0"*64
        (output/"binding.json").write_text(json.dumps(binding))
        if i!=4 or mutation!="missing":(output/"full-output.json").write_text("{}")
        (ledger/f"{i:02}.json").write_text(json.dumps(dict(binding=binding,
            output=str(output.relative_to(tmp_path)),native_calls=1)))
        guard=c.LANE/"guards"/output.name;guard.mkdir(parents=True)
        (guard/"receipt.json").write_text(json.dumps(dict(status="PASS",entry_sha256=sha)))
    if mutation is None:assert len(c.saved_packets())==4
    else:
        with pytest.raises(ValueError,match="intent-bound packet"):
            c.saved_packets()


@pytest.mark.parametrize("prior,elapsed",[(0,120.001),(1199,2),(0,float("nan")),(float("inf"),0)])
def test_terminal_command_budget_cannot_skip_current_elapsed(prior,elapsed):
    with pytest.raises(ValueError,match="time guard"):
        c.validate_elapsed(prior,elapsed)
    c.validate_elapsed(1100,100)


def test_cleanup_charges_guard_duration_not_shorter_child(tmp_path,monkeypatch):
    monkeypatch.setattr(c,"LANE",tmp_path)
    (tmp_path/"entry-timing.json").write_text('{"seconds":1}')
    out=tmp_path/"guards/pure-01";out.mkdir(parents=True)
    (out/"entry.json").write_text("{}")
    (out/"receipt.json").write_text('{"seconds":3}')
    child=tmp_path/"commands/pure-01";child.mkdir(parents=True)
    (child/"receipt.json").write_text('{"seconds":0.5}')
    assert c.cleanup_command_seconds(1)==3+c.PRIOR_CHARGE
