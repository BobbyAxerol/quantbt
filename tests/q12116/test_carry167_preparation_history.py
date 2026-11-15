"""Authored retained-source proof; no actual financial or optimizer calls."""
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from tools.q121_runtime import carry167_preparation_history as history
from tools.q121_runtime.carry167_full_lane import read

REAL_THIRD = history._third


@pytest.fixture
def h(tmp_path, monkeypatch):
    root, files = tmp_path, {}
    def save(name, value):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, sort_keys=True))
        files[name] = path
        return path
    first, second = (history.BASE + "/carry-full-preparation-0" + i for i in ("1", "2"))
    save("src/owner.py", "unchanged financial source")
    save(first + "/full-lane-before.py", "first wrapper")
    save(second + "/recovery-source-e32/tools/q121_runtime/carry167_full_lane.py", "second wrapper")
    digest = history.q.digest
    seal1 = save(first + "/seal.json", dict(pins={"src/owner.py": digest(files["src/owner.py"]),
        "tools/q121_runtime/carry167_full_lane.py": digest(files[first + "/full-lane-before.py"])}))
    seal2 = save(second + "/seal.json", dict(pins={"src/owner.py": digest(files["src/owner.py"]),
        "tools/q121_runtime/carry167_full_lane.py": digest(files[second + "/recovery-source-e32/tools/q121_runtime/carry167_full_lane.py"])}))
    first_failure = save(first + "/prelaunch-failure.json", dict(status="FAIL_RETAINED_PRELAUNCH_MODULE_IDENTITY",
        financial_invocations=0, registration_and_prelaunch_conservative_debit_seconds=30))
    first_cleanup = save(first + "/cleanup/receipt.json", dict(status="PASS_HOST_VERIFIED_CLEANUP", wall_seconds=5.))
    receipts = {}
    for name in ("pure", "architecture", "stage", "surface", "prepare"):
        log = save(second + f"/commands/{name}/command.log", "actual authored log")
        receipt = save(second + f"/commands/{name}/receipt.json", dict(
            status="FAIL_RETAINED" if name == "prepare" else "PASS", financial_attempt_slots_debited=0,
            source_unchanged=True, wall_seconds=10., log_sha256=digest(log),
            stop_reason="ValueError: FULL_CARRY_TIME_OR_RSS_GUARD" if name == "prepare" else None))
        receipts[name] = digest(receipt)
    cleanup = save(second + "/cleanup-watcher-successor-01/cleanup/receipt.json",
        dict(status="PASS_HOST_VERIFIED_CLEANUP", wall_seconds=3.))
    held = save(second + "/cleanup/receipt.json", dict(status="FAIL_RETAINED_CLEANUP", wall_seconds=2.))
    prelaunch = save(second + "/cleanup-watcher-prelaunch-failure.json", dict(conservative_debit_seconds=1))
    roster = {f"is-{i:02d}-{s}.json": digest(save(second + f"/preparation/is-{i:02d}-{s}.json", dict(fold=i, side=s)))
        for i in range(8) for s in ("low", "high")}
    roster["is-08-low.json"] = digest(save(second + "/preparation/is-08-low.json", dict(fold=8, side="low")))
    prefix = save(second + "/prefix-readback.json", dict(status="PASS_RETAINED_PREPARATION_PREFIX_NOT_FULL114",
        complete_records=17, byte_and_typed_equal_pairs=list(range(8)), unmatched_folds=[8],
        financial_invocations=0, source_seal_sha256=digest(seal2), case_files=roster, seconds=4.))
    monkeypatch.setattr(history, "PREFIX_SHA256", digest(prefix))
    index = save("docs/upgrades/q121-16/carry_full_preparation_result.json", dict(lane=second,
        current_distinct_test_nodes=121, preparation=dict(complete_records=17), financial_invocations=0,
        seal_sha256=digest(seal2), receipts=receipts, cleanup_successor_receipt_sha256=digest(cleanup),
        watcher_held_cleanup_sha256=digest(held), original_cleanup_receipt_sha256=digest(first_cleanup)))
    monkeypatch.setattr(history, "INDEX_SHA256", digest(index))
    monkeypatch.setattr(history, "FIRST_FAILURE_SHA256", digest(first_failure))
    monkeypatch.setattr(history, "WATCHER_PRELAUNCH_SHA256", digest(prelaunch))
    monkeypatch.setattr(history, "_third", lambda *args, **kwargs: dict(seconds=0., cases=17,
        prefix_root=second + "/preparation"))
    return NS(root=root, save=save, files=files, first=first, second=second, index=index, prefix=prefix,
        context=NS(root=root))


def test_all_old_source_preimages_prefix_and_costs_remain_authoritative(h):
    result = history.validate(h.context, read=read)
    assert result["prior_command_seconds"] == 125.
    assert result["metadata_conservative_seconds"] == 60.
    assert result["recovered_cases"] == 17
    assert len(result["pins"]) >= 35
    assert str(h.files["src/owner.py"].relative_to(h.root)) in result["pins"]
    assert not (h.root / h.second / "preparation/result.json").exists()


@pytest.mark.parametrize("name", ["src/owner.py", "first-wrapper", "second-wrapper", "case", "command-log", "prefix"])
def test_changed_source_evidence_or_packet_is_rejected_before_recovery(h, name):
    names = {"first-wrapper": h.first + "/full-lane-before.py",
        "second-wrapper": h.second + "/recovery-source-e32/tools/q121_runtime/carry167_full_lane.py",
        "case": h.second + "/preparation/is-00-low.json",
        "command-log": h.second + "/commands/pure/command.log", "prefix": h.second + "/prefix-readback.json"}
    h.files[names.get(name, name)].write_text("changed bytes")
    with pytest.raises(ValueError): history.validate(h.context, read=read)


def test_original_failure_is_not_relabelled_pass(h, monkeypatch):
    path = h.files[h.second + "/commands/prepare/receipt.json"]
    row = read(path)
    row["status"] = "PASS"
    path.write_text(json.dumps(row))
    index = read(h.index)
    index["receipts"]["prepare"] = history.q.digest(path)
    h.index.write_text(json.dumps(index))
    monkeypatch.setattr(history, "INDEX_SHA256", history.q.digest(h.index))
    with pytest.raises(ValueError, match="disposition"): history.validate(h.context, read=read)


def test_missing_case_or_source_manifest_remains_incomplete(h):
    h.files[h.second + "/preparation/is-08-low.json"].unlink()
    with pytest.raises(ValueError, match="custody file"): history.validate(h.context, read=read)


def test_rewriting_receipt_cost_and_self_consistent_index_cannot_reset_history(h):
    path = h.files[h.second + "/commands/pure/receipt.json"]
    row, index = read(path), read(h.index)
    row["wall_seconds"] = 0.
    path.write_text(json.dumps(row))
    index["receipts"]["pure"] = history.q.digest(path)
    h.index.write_text(json.dumps(index))
    with pytest.raises(ValueError, match="debit anchor drift"): history.expected_debit(h.context, read=read)


@pytest.fixture
def third(h, monkeypatch):
    base = history.BASE + "/carry-full-preparation-03"
    seal = h.save(base + "/seal.json", dict(pins={"src/owner.py": history.q.digest(h.files["src/owner.py"])}))
    script = h.save(base + "/cold-completion-prefix.py", "authored cold source")
    names = [f"is-{i:02d}-{s}.json" for i in range(28) for s in ("low", "high")]
    names += [f"forward-{i:02d}-{s}.json" for i in range(27) for s in ("score", "audit")]
    roster = {n: history.q.digest(h.save(base + "/preparation/" + n, dict(authored=n))) for n in names}
    proof = h.save(base + "/completion-prefix-readback.json", dict(
        status="PASS_RETAINED_110_PREPARATION_PREFIX_NOT_FULL114", complete_records=110,
        financial_invocations=0, source_seal_sha256=history.q.digest(seal), byte_and_typed_equal_pairs=list(range(28)),
        original_lineage={"FRESH": 93, "REUSED_VERIFIED_PREFIX": 17}, case_files=roster,
        script_sha256=history.q.digest(script), seconds=3.))
    cleanup = h.save(base + "/cleanup/receipt.json", dict(status="PASS_HOST_VERIFIED_CLEANUP", wall_seconds=2.))
    receipts = {}
    for name in history.THIRD_RECEIPTS:
        log = h.save(base + f"/commands/{name}/command.log", "authored terminal log")
        path = h.save(base + f"/commands/{name}/receipt.json", dict(
            status="FAIL_RETAINED" if name == "prepare" else "PASS", financial_attempt_slots_debited=0,
            source_unchanged=True, wall_seconds=10., log_sha256=history.q.digest(log)))
        receipts[name] = history.q.digest(path)
    for key, path in (("THIRD_SEAL", seal), ("THIRD_PREFIX", proof), ("THIRD_CLEANUP", cleanup)):
        monkeypatch.setattr(history, key, history.q.digest(path))
    monkeypatch.setattr(history, "THIRD_RECEIPTS", receipts)
    return NS(base=base, proof=proof, seal=seal, cleanup=cleanup)


def test_current110_proof_source_and_all_old_debits_remain_separate(h, third, monkeypatch):
    monkeypatch.setattr(history, "_third", REAL_THIRD)
    result = history.validate(h.context, read=read)
    assert result["recovered_cases"] == 110 and result["original_recovered_cases"] == 17
    assert result["prior_command_seconds"] == 210.
    assert result["prefix_root"] == third.base + "/preparation"
    assert len(result["pins"]) >= 150


@pytest.mark.parametrize("name", ["seal.json", "completion-prefix-readback.json", "cleanup/receipt.json", "commands/prepare/receipt.json"])
def test_current110_custody_anchor_cannot_be_rewritten(h, third, name):
    h.files[third.base + "/" + name].write_text("changed")
    with pytest.raises(ValueError, match="custody anchor drift"): REAL_THIRD(h.context, read=read)
