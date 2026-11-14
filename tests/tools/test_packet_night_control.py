import json

import pytest

from tools.q121_runtime.packet_public import night_control as c
from tools.q121_runtime.packet_public.requests import manifest


def receipts(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "HOME", tmp_path)
    (tmp_path/"request-roster.json").write_text(json.dumps(list(manifest())))
    for stage, status in (("N06", "PASS_COMPLETE_OUTPUT_BOUND"), ("N07", "PASS_WHOLE_PACKET_SYNTHETIC")):
        path = tmp_path/stage
        path.mkdir()
        row = dict(status=status, requests=list(manifest()), all_required_gates_pass=True,
            request_roster_sha256=c.q.digest(tmp_path/"request-roster.json"),
            source_pins={"tools/q121_runtime/packet_public/requests.py":
                         c.q.digest(c.ROOT/"tools/q121_runtime/packet_public/requests.py")})
        (path/"qualification.json").write_text(json.dumps(row))


def test_native_requires_both_complete_source_qualifications(tmp_path, monkeypatch):
    receipts(tmp_path, monkeypatch)
    assert c.native_admission()["financial_calls"] == 0


def test_runtime_admission_uses_sealed_roster_not_request_construction(tmp_path, monkeypatch):
    from tools.q121_runtime.packet_public import requests
    receipts(tmp_path, monkeypatch)
    monkeypatch.setattr(requests, "manifest", lambda: pytest.fail("preflight imported request constructors"))
    assert c.native_admission()["financial_calls"] == 0


def test_successor_selection_preserves_old_hold_and_rejects_tampering(tmp_path, monkeypatch):
    receipts(tmp_path, monkeypatch)
    path = tmp_path/"N06/qualification.json"
    row = path.read_bytes()
    successor = path.with_name("qualification-successor.json")
    successor.write_bytes(row)
    path.write_text('{"status":"HOLD_COMPLETE_OUTPUT_BOUND"}')
    pointer = dict(name=successor.name, sha256=c.q.digest(successor))
    (path.parent/"qualification-selection.json").write_text(json.dumps(pointer))
    assert c.native_admission()["financial_calls"] == 0
    assert json.loads(path.read_bytes())["status"] == "HOLD_COMPLETE_OUTPUT_BOUND"
    successor.write_bytes(row+b"\n")
    with pytest.raises(ValueError, match="custody changed"):
        c.native_admission()


def test_immutable_later_selection_does_not_rewrite_the_previous_receipt(tmp_path, monkeypatch):
    receipts(tmp_path, monkeypatch)
    path = tmp_path/"N06/qualification.json"
    successor = path.with_name("qualification-new.json")
    successor.write_bytes(path.read_bytes())
    path.write_text('{"status":"OLD_HOLD_RETAINED"}')
    pointer = path.with_name("qualification-selection-successor-round-44.json")
    pointer.write_text(json.dumps(dict(name=successor.name, sha256=c.q.digest(successor))))
    assert c.native_admission()["financial_calls"] == 0
    assert json.loads(path.read_bytes())["status"] == "OLD_HOLD_RETAINED"


@pytest.mark.parametrize("stage", ("N06", "N07"))
@pytest.mark.parametrize("fault", ("partial", "flag", "roster", "pins", "changed", "missing"))
def test_native_cannot_start_from_partial_stale_or_missing_proof(tmp_path, monkeypatch, stage, fault):
    receipts(tmp_path, monkeypatch)
    path = tmp_path/stage/"qualification.json"
    row = json.loads(path.read_text())
    if fault == "missing":
        path.unlink()
    else:
        if fault == "partial":
            row["status"] = "PARTIAL_WITH_NAMED_HOLDS"
        elif fault == "flag":
            row["all_required_gates_pass"] = False
        elif fault == "roster":
            row["requests"].pop()
        elif fault == "pins":
            row["source_pins"] = {}
        else:
            row["source_pins"]["tools/q121_runtime/packet_public/requests.py"] = "0"*64
        path.write_text(json.dumps(row))
    with pytest.raises((ValueError, FileNotFoundError)):
        c.native_admission()


def test_inventory_includes_directory_overhead(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "PHASE", tmp_path)
    monkeypatch.setattr(c, "HOME", tmp_path/"owned")
    root = tmp_path/"owned"
    root.mkdir()
    scratch = root/"N06/round-01/scratch"
    scratch.mkdir(parents=True)
    retained, allocated, phase = c.scan()
    assert retained >= root.stat().st_blocks*512
    assert allocated == scratch.stat().st_blocks*512
    assert phase >= retained


def test_stage_allocation_is_within_total_and_ignores_only_scratch(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "HOME", tmp_path)
    root = tmp_path/"N06"
    root.mkdir()
    scratch = root/"round-01/scratch"
    scratch.mkdir(parents=True)
    (scratch/"temporary").write_bytes(b"x"*8192)
    held = root/"evidence.json"
    held.write_bytes(b"retained")
    expected = sum(p.stat().st_blocks*512 for p in (root, root/"round-01", held))
    assert c.stage_retained("N06") == expected
    assert sum(v[1] for v in c.ALLOCATIONS.values()) == 144


def test_source_inventory_guards_static_json_and_new_helper_files(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "ROOT", tmp_path)
    folder = tmp_path/"tools/q121_runtime"
    folder.mkdir(parents=True)
    (folder/"code.py").write_bytes(b"source")
    (folder/"roster.json").write_bytes(b"{}")
    roster = c.source_inventory()
    assert roster == ["tools/q121_runtime/code.py", "tools/q121_runtime/roster.json"]
    lane = tmp_path/"lane"
    lane.mkdir()
    (lane/"seal.json").write_text(json.dumps(dict(tool_roster=roster,
        pins={name: c.q.digest(tmp_path/name) for name in roster})))
    c.verify(lane)
    (folder/"new.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="roster changed"):
        c.verify(lane)
    (folder/"new.json").unlink()
    (folder/"roster.json").write_bytes(b"changed")
    with pytest.raises(ValueError, match="sealed source changed"):
        c.verify(lane)


def test_final_metadata_cannot_recreate_scratch_after_cleanup():
    prefix = ["python", "-B", "-m", "worker"]
    assert not c.needs_scratch("source", prefix+["package-report", "final"])
    assert not c.needs_scratch("metadata", prefix+["cleanup"])
    assert c.needs_scratch("source", prefix+["pytest", "tests/fixture.py"])
    assert c.needs_scratch("native", prefix+["run"])


def test_final_inventory_checks_every_role_not_only_calling_role(monkeypatch):
    monkeypatch.setattr(c, "resources", lambda: dict(scratch_bytes=0))
    monkeypatch.setattr(c, "stage_retained", lambda stage: 0)
    assert c.final_resources()["status"] == "PASS_FINAL_RESOURCE_INVENTORY"
    monkeypatch.setattr(c, "stage_retained", lambda stage: c.ALLOCATIONS[stage][1]*1024**2+4096)
    with pytest.raises(ValueError, match="final role"):
        c.final_resources()
