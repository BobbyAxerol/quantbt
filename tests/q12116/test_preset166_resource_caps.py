"""Unspent source allowance must not mask runtime overflow, no real workload."""
from types import SimpleNamespace

import pytest

from tools.q121_runtime import preset166_lane as subject


def environment(tmp_path,monkeypatch,*,source_mib,runtime_mib):
    base = tmp_path/"phase"; base.mkdir()
    for name in ("preset166-source-02","preset166-runtime-02"): (base/name).mkdir()
    monkeypatch.setattr(subject,"BASE",base)
    monkeypatch.setattr(subject.os,"statvfs",lambda _:SimpleNamespace(f_bavail=20*1024**3//4096,
        f_frsize=4096,f_favail=100000))
    monkeypatch.setattr(subject,"Path",lambda _:SimpleNamespace(read_text=lambda:"MemAvailable: 2097152 kB\n"))
    monkeypatch.setattr(subject,"allocated",lambda _:0)
    def retained(path):
        return {"preset166-source-02":source_mib,"preset166-runtime-02":runtime_mib}.get(path.name,0)*1024**2
    monkeypatch.setattr(subject.q,"retained_bytes",retained)
    return subject.Context("runtime")


def test_unused_source_quota_cannot_mask_runtime_overflow(tmp_path,monkeypatch):
    context = environment(tmp_path,monkeypatch,source_mib=2,runtime_mib=69)
    with pytest.raises(ValueError,match="PRESET166_COMPLETION_RESOURCE_GUARD"): subject.resources(context)


def test_exact_runtime_cap_and_source_cap_are_both_allowed(tmp_path,monkeypatch):
    context = environment(tmp_path,monkeypatch,source_mib=8,runtime_mib=64)
    facts = subject.resources(context)
    assert facts["retained_bytes"] == facts["phase_retained_bytes"] == 72*1024**2


def test_unused_runtime_quota_cannot_mask_source_overflow(tmp_path,monkeypatch):
    context = environment(tmp_path,monkeypatch,source_mib=9,runtime_mib=63)
    with pytest.raises(ValueError,match="PRESET166_COMPLETION_RESOURCE_GUARD"): subject.resources(context)
