"""Explicit local cold diagnosis; never executes or certifies an account."""
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from tools.q121_runtime.packet_public import codec_v2
from tools.q121_runtime.packet_public.night_control import HOME, read, save
from tools.q121_runtime.packet_public.n07_audit import _bind_ids
from tools.q121_runtime.packet_public.n07_facts import facts
from tools.q121_runtime.packet_public.n07_getters import result
from tools.q121_runtime.packet_public.requests import build


@pytest.mark.parametrize("variant,round", (("literal", "01"), ("future", "03")))
def test_diagnose_saved_g01_without_rerunning_account(variant, round):
    root = HOME/"N08"/("round-"+round)/"commands"/("g01-"+variant+"-audit")
    identity = read(root/"packet-manifest-receipt.json")["manifest_sha256"]
    request = build("G01", variant=variant)
    packet = codec_v2.read(root/"packet", manifest_sha256=identity, case="G01", request=request)
    actual = packet.result
    expected = result("G01", variant=variant, bindings=_bind_ids(actual, facts("G01", variant), "audit"))
    differences = []

    def compare(a, e, path):
        if type(e) is np.ndarray:
            if a.dtype != e.dtype or a.shape != e.shape or not np.array_equal(a, e):
                differences.append(dict(path=path, actual=a.tolist(), expected=e.tolist(),
                    actual_shape=a.shape, expected_shape=e.shape, dtype=a.dtype.str))
        elif type(e) is SimpleNamespace:
            assert vars(a).keys() == vars(e).keys()
            for key in vars(e):
                compare(getattr(a, key), getattr(e, key), path+"."+key)
        elif type(e) is dict:
            assert a.keys() == e.keys()
            for key in e:
                compare(a[key], e[key], path+"."+key)
        elif type(e) in (tuple, list):
            if len(a) != len(e):
                differences.append(dict(path=path, actual_length=len(a), expected_length=len(e)))
            else:
                for i, (left, right) in enumerate(zip(a, e, strict=True)):
                    compare(left, right, path+f"[{i}]")
        elif a != e:
            differences.append(dict(path=path, actual=a, expected=e))

    compare(actual.native, expected.native, "native")
    compare(actual.observation_history, expected.observation_history, "history")
    save(Path(os.environ["Q121_NIGHT_COMMAND"])/("cold-differences-"+variant+".json"),
        dict(status="DIAGNOSIS_ONLY_NOT_FINANCIAL_PASS", packet_manifest_sha256=identity,
            differences=differences, new_financial_invocations=0))
    assert not differences


def test_complete_saved_g01_cold_recovery_has_zero_new_account_calls(tmp_path, monkeypatch):
    import shutil
    from tools.q121_runtime.packet_public import cold_recovery_v2 as c
    original = HOME/"N08/round-01/commands/g01-literal-audit"
    target = tmp_path/"N08/round-01/commands/g01"
    shutil.copytree(original, target)
    monkeypatch.setattr(c, "HOME", tmp_path)
    out = tmp_path/"N08/round-02/commands/recovery"
    assert c.recover(out, "G01-literal-audit") == 0
    proof = read(out/"result.json")
    assert proof["financial_calls"] == 1 and proof["new_financial_invocations"] == 0
    assert proof["ownership"]["status"] == "NOT_REACHED_ORIGINAL_PROCESS"
