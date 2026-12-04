"""Cold cumulative-ledger checks with tiny local fixtures, never HTTP."""
import hashlib
import json

import pytest

from tools.q121_runtime.collection164_chain import usage


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def build(root, *, duplicate=False):
    producer=root/"producer.py";producer.write_text("fixture")
    refs=[]
    for i in (1,2):
        folder=root/f".maturin/q121-16-4/attempt-001/collection-{i:02}";folder.mkdir(parents=True)
        identifier=f"r-{1 if duplicate else i}"
        row=dict(id=identifier,url=f"https://fixture.invalid/{identifier}",body_bytes=2,
            body_sha256=hashlib.sha256(b"{}").hexdigest(),collection_request_ordinal=i,total_with_discovery_ordinal=32+i)
        (folder/(identifier+".body")).write_bytes(b"{}")
        (folder/(identifier+".json")).write_text(json.dumps(row))
        (folder/"entry.json").write_text(json.dumps(dict(source_pins={"producer.py":sha(producer)})))
        receipt=dict(status="COLLECTION_COMPLETE_NOT_FINANCIAL_ADMITTED",source_unchanged=True,
            financial_executions=0,optimizer_attempts=0,collection_requests=i,collection_body_bytes=2*i,objects=[row])
        path=folder/"collection.json";path.write_text(json.dumps(receipt))
        refs.append(dict(path=str(path.relative_to(root)),sha256=sha(path)))
    return refs


def test_exact_chain_keeps_cumulative_cost_and_all_members(tmp_path):
    refs=build(tmp_path);rows,count,size,pins=usage(tmp_path,refs)
    assert count==2 and size==4 and len(rows)==2 and len(pins)==9


@pytest.mark.parametrize("target", ["body","record","producer","receipt_hash"])
def test_changed_custody_is_not_a_new_allowance(tmp_path,target):
    refs=build(tmp_path);folder=tmp_path/".maturin/q121-16-4/attempt-001/collection-02"
    path={"body":folder/"r-2.body","record":folder/"r-2.json","producer":tmp_path/"producer.py","receipt_hash":folder/"collection.json"}[target]
    path.write_text("[]" if target == "body" else "{}")
    with pytest.raises((ValueError,KeyError)):usage(tmp_path,refs)


@pytest.mark.parametrize("change", [dict(status="FAIL_RETAINED"),dict(collection_requests=1),dict(collection_body_bytes=0),dict(financial_executions=1)])
def test_invalid_prefix_cannot_reset_counters(tmp_path,change):
    refs=build(tmp_path);path=tmp_path/refs[1]["path"];value=json.loads(path.read_bytes());value.update(change);path.write_text(json.dumps(value));refs[1]["sha256"]=sha(path)
    with pytest.raises(ValueError):usage(tmp_path,refs)


def test_duplicate_source_work_and_nonsequential_paths_reject(tmp_path):
    refs=build(tmp_path,duplicate=True)
    with pytest.raises(ValueError,match="duplicate"):usage(tmp_path,refs)
    with pytest.raises(ValueError,match="sequential"):usage(tmp_path,list(reversed(refs)))
