"""Non-JSON archive input is rejected, never handed to an object decoder."""
from pathlib import Path
import pickle

import pytest

import quantbt
from quantbt.diagnostics.apf import safe_io, sources
from quantbt.diagnostics.apf.errors import EvidenceError
from quantbt.diagnostics.apf.sources import DirectoryEvidenceSource

from .test_sources import _bundle, _directory, _envelope


def _forbid_pickle(monkeypatch):
    calls = []

    def forbidden(*args, **kwargs):
        calls.append(True)
        raise AssertionError("archive input reached an executable decoder")

    monkeypatch.setattr(pickle, "load", forbidden)
    monkeypatch.setattr(pickle, "loads", forbidden)
    return calls


@pytest.mark.parametrize("format_name", ["pickle", "parquet", "npz"])
def test_non_json_descriptor_is_rejected_before_table_access(tmp_path, monkeypatch, format_name):
    bundle = _bundle()
    root = tmp_path / "run"
    payload = pickle.dumps([dict(time_ns=5, equity=100.0)], protocol=4)
    envelope = _directory(root, bundle, payload=payload)
    envelope["tables"]["economic_path"]["format"] = format_name
    _envelope(root, envelope)
    decoder_calls = _forbid_pickle(monkeypatch)
    table_reads = []
    original = safe_io.SafeDirectory.read_bytes

    def read_control_only(self, path, **kwargs):
        if path.startswith("tables/"):
            table_reads.append(path)
            raise AssertionError("unsupported descriptor reached table access")
        return original(self, path, **kwargs)

    monkeypatch.setattr(safe_io.SafeDirectory, "read_bytes", read_control_only)
    with pytest.raises(EvidenceError, match="only JSON table arrays are supported"):
        DirectoryEvidenceSource(root).catalog(20)
    assert table_reads == []
    assert decoder_calls == []


def test_pickle_payload_labeled_json_is_not_unpickled(tmp_path, monkeypatch):
    bundle = _bundle()
    root = tmp_path / "run"
    payload = pickle.dumps([dict(time_ns=5, equity=100.0)], protocol=4)
    _directory(root, bundle, payload=payload)
    decoder_calls = _forbid_pickle(monkeypatch)
    catalog = DirectoryEvidenceSource(root).catalog(20)
    with pytest.raises(EvidenceError):
        catalog.snapshot((bundle.manifest.key,))
    assert decoder_calls == []


def test_json_positive_control_uses_current_reader_and_same_public_route(tmp_path, monkeypatch):
    bundle = _bundle()
    root = tmp_path / "run"
    _directory(root, bundle)
    decoder_calls = _forbid_pickle(monkeypatch)
    current = Path(__file__).resolve().parents[2] / "src/quantbt/diagnostics/apf/sources.py"
    package = Path(quantbt.__file__).resolve().parent
    reader = Path(sources.__file__).resolve()
    assert reader == package / "diagnostics/apf/sources.py"
    assert reader.read_bytes() == current.read_bytes()
    loaded, = DirectoryEvidenceSource(root).catalog(20).snapshot((bundle.manifest.key,))
    assert loaded.identity == bundle.identity
    assert decoder_calls == []
