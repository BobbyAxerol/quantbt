"""Check the cold verifier boundary, without decoding financial evidence."""
from dataclasses import dataclass
from types import SimpleNamespace

import pytest

from tools.q121_runtime import carry167_metadata_cold as cold
from tools.q121_runtime.wfo163_study_archive import StudyEvidenceArchive


def test_inspection_uses_preverified_seal_before_archive_read(monkeypatch):
    class ArchiveBoundaryReached(Exception):
        pass

    def forbidden(*args, **kwargs):
        raise AssertionError("source verifier must run before subprocess IO denial")

    def boundary(*args, **kwargs):
        raise ArchiveBoundaryReached

    monkeypatch.setattr(cold.controller, "verify", forbidden)
    monkeypatch.setattr(StudyEvidenceArchive, "from_manifest", boundary)
    with pytest.raises(ArchiveBoundaryReached):
        cold.inspect(SimpleNamespace(), {"selected": {}})


@pytest.mark.parametrize("bytes_,passes", [(64 * 1024**2, True), (64 * 1024**2 + 1, False)])
def test_resource_roster_keeps_prior_evidence_and_enforces_new_cap(monkeypatch, bytes_, passes):
    seen = []
    monkeypatch.setattr(cold, "ORIGINAL_RESOURCES", lambda c, **kw: {"retained_bytes": 12})
    def allocation(roots):
        seen.extend(roots)
        return bytes_
    monkeypatch.setattr(cold.base, "retained_allocation", allocation)
    context = SimpleNamespace(lane=cold.ROOT / "fresh-lane")
    if passes:
        assert cold.resources(context)["combined_retained_bytes"] == bytes_
    else:
        with pytest.raises(ValueError, match="combined cold capacity retained guard"):
            cold.resources(context)
    assert len(seen) == 10
    assert context.lane in seen
    assert any(p.name == "carry-dedup-approved-04" for p in seen)
    assert any(p.name == "carry-metadata-cold-01" for p in seen)


@pytest.mark.parametrize("lag", [0, 3600])
def test_authored_storage_outcome_preserves_original_label_clock(lag):
    import pandas as pd
    from quantbt.optimization.meta_selection.records import OutcomeStatus
    end = pd.Timestamp("2022-02-01", tz="UTC")
    @dataclass(frozen=True)
    class Observation:
        status: object = OutcomeStatus.UNVERIFIED
        window_start: object = end - pd.Timedelta(days=1)
        window_end: object = end
        input_frontier: object = end
        input_signature: str = "authored"
    task = SimpleNamespace(task_id="storage-task", forward_start=Observation().window_start, forward_end=end)
    candidate = SimpleNamespace(evaluation_id="storage-candidate", observation=Observation())
    label = end + pd.Timedelta(seconds=lag + 7)
    template = SimpleNamespace(label_available_at=label, reporting_lag_seconds=lag, publication_order=3)
    actual = cold.storage_outcome(task, candidate, template)
    assert actual.label_available_at == label
    assert actual.reporting_lag_seconds == lag
    assert actual.publication_order == 3
    assert actual.observation.status == OutcomeStatus.UNVERIFIED
    template.label_available_at = end - pd.Timedelta(seconds=1)
    with pytest.raises(ValueError, match="label precedes forward end/reporting lag"):
        cold.storage_outcome(task, candidate, template)


def test_successor_launch_counts_prior_failed_work(monkeypatch):
    calls = []
    monkeypatch.setattr(cold, "prior_cost", lambda: (23.5, {}))
    def current(context, **kwargs):
        calls.append(kwargs)
        return 7
    monkeypatch.setattr(cold, "ORIGINAL_SPENT", current)
    assert cold.spent(object(), permit_failure=True) == 30.5
    assert calls == [{"permit_failure": True}]


def test_capacity_launch_uses_registered_total_not_literal_600(tmp_path, monkeypatch):
    from tools.q121_runtime.controller_native import run as controller
    monkeypatch.setattr(cold.base, "LIMITS", dict(command_seconds=1200, inventory_seconds=600))
    monkeypatch.setattr(cold.base, "ORDER", ("inventory",))
    monkeypatch.setattr(cold.base, "DEADLINE", cold.base.time.time() + 2000)
    monkeypatch.setattr(cold.base, "spent", lambda c: 700)
    monkeypatch.setattr(controller, "run", lambda n, c: dict(status="PASS", allowed=controller.available_seconds(c)))
    result = cold.base.run(SimpleNamespace(lane=tmp_path), "inventory")
    assert result["allowed"] == 470


def prefix_fixture(folder, *, names=("case-001.json",), raw_bytes=20):
    import json
    out = folder / "commands/inspect"
    out.mkdir(parents=True)
    (folder / "inspection").mkdir()
    cold.q.save(out / "entry.json", dict(started_at=0, command=["authored"], python_financial_calls_authorized=0))
    cold.q.save(out / "receipt.json", dict(source_unchanged=True, command=["authored"], status="FAIL_RETAINED"))
    row = dict(role="historical_live_snapshot", ordinal=0, raw_bytes=raw_bytes,
        gzip_bytes=10, raw_sha256="a" * 64, logical_digest="b" * 64)
    for name in names: cold.q.save(folder / "inspection" / name, row)
    cold.q.save(out / "custody.json", dict(controller_receipt_sha256=cold.q.digest(out / "receipt.json")))
    return row


def test_completed_prefix_reads_only_complete_case_descriptors(tmp_path):
    row = prefix_fixture(tmp_path)
    cold.q.save(tmp_path / "inspection/intent-002.json", dict(not_complete=True))
    assert cold.completed_prefix(tmp_path) == {1: row}


@pytest.mark.parametrize("kind", ["hole", "bool", "late", "link"])
def test_completed_prefix_rejects_missing_changed_or_invalid_custody(tmp_path, kind):
    import os
    prefix_fixture(tmp_path, names=("case-003.json",) if kind == "hole" else ("case-001.json",),
        raw_bytes=True if kind == "bool" else 20)
    if kind == "late":
        os.utime(tmp_path / "commands/inspect/custody.json", ns=(1, 1))
    if kind == "link":
        os.link(tmp_path / "inspection/case-001.json", tmp_path / "alias")
    with pytest.raises(ValueError, match="prior case (prefix has a hole|descriptor invalid|file changed outside command clock)"):
        cold.completed_prefix(tmp_path)
