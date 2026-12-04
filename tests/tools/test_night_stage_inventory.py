"""Resource inventory races never relax protected-file or permission checks."""
from pathlib import Path

import pytest

from tools.q121_runtime.night_stage import scratch_allocated
from tools.q121_runtime.night165_native import allocated


def test_disappearing_scratch_lock_is_not_allocated(tmp_path,monkeypatch):
    keep=tmp_path/'keep'; keep.write_bytes(b'payload')
    gone=tmp_path/'fontlist.json.matplotlib-lock'; gone.write_bytes(b'')
    original=Path.stat
    def racing(path,*args,**kwargs):
        if path==gone: raise FileNotFoundError(str(path))
        return original(path,*args,**kwargs)
    expected=tmp_path.stat().st_blocks*512+keep.stat().st_blocks*512
    monkeypatch.setattr(Path,'stat',racing)
    assert scratch_allocated(tmp_path)==expected
    with pytest.raises(FileNotFoundError): allocated(tmp_path)


def test_scratch_inventory_propagates_permission_errors(tmp_path,monkeypatch):
    blocked=tmp_path/'blocked'; blocked.write_bytes(b'payload')
    original=Path.stat
    def denied(path,*args,**kwargs):
        if path==blocked: raise PermissionError(str(path))
        return original(path,*args,**kwargs)
    monkeypatch.setattr(Path,'stat',denied)
    with pytest.raises(PermissionError): scratch_allocated(tmp_path)


def test_scratch_inventory_counts_hard_links_once(tmp_path):
    original=tmp_path/'original'; original.write_bytes(b'payload')
    (tmp_path/'linked').hardlink_to(original)
    assert scratch_allocated(tmp_path)==tmp_path.stat().st_blocks*512+original.stat().st_blocks*512
