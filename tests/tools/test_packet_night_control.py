import json

import pytest

from tools.q121_runtime.packet_public import night_control as c
from tools.q121_runtime.packet_public.requests import manifest


def receipts(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "HOME", tmp_path)
    for stage, status in (("N06", "PASS_COMPLETE_OUTPUT_BOUND"), ("N07", "PASS_WHOLE_PACKET_SYNTHETIC")):
        path = tmp_path/stage
        path.mkdir()
        row = dict(status=status, requests=list(manifest()), all_required_gates_pass=True,
            source_pins={"tools/q121_runtime/packet_public/requests.py":
                         c.q.digest(c.ROOT/"tools/q121_runtime/packet_public/requests.py")})
        (path/"qualification.json").write_text(json.dumps(row))


def test_native_requires_both_complete_source_qualifications(tmp_path, monkeypatch):
    receipts(tmp_path, monkeypatch)
    assert c.native_admission()["financial_calls"] == 0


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


def test_final_metadata_cannot_recreate_scratch_after_cleanup():
    prefix = ["python", "-B", "-m", "worker"]
    assert not c.needs_scratch("source", prefix+["package-report", "final"])
    assert not c.needs_scratch("metadata", prefix+["cleanup"])
    assert c.needs_scratch("source", prefix+["pytest", "tests/fixture.py"])
    assert c.needs_scratch("native", prefix+["run"])
