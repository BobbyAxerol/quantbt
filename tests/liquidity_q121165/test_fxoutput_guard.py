"""Pure path policy tests; never opens any retained payload."""
import os

from tools.q121_runtime.fxoutput165_source import ROOT, LANE, SCRATCH, allowed_open


def test_directory_ancestors_are_traversable_but_not_readable_as_payloads():
    for path in (ROOT / ".maturin", LANE.parent, SCRATCH.parent):
        assert allowed_open(path, os.O_RDONLY | os.O_DIRECTORY)
        assert not allowed_open(path, os.O_RDONLY)


def test_scoped_synthetic_files_and_current_evidence_are_allowed():
    assert allowed_open(SCRATCH / "new-synthetic.json.gz")
    assert allowed_open(LANE / "02/result.json")


def test_retained_payload_and_other_artifact_paths_are_denied():
    assert not allowed_open(LANE.parent / "preparation-successor-05/progress/old.blob")
    assert not allowed_open(ROOT / ".maturin/q121-16-4/old.whl")
    assert not allowed_open(SCRATCH / ".." / "other/old.blob")


def test_project_source_and_environment_are_not_confused_with_retained_payload():
    assert allowed_open(ROOT / "src/quantbt/core/carry.py")
