"""Check the cold verifier boundary, without decoding financial evidence."""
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
