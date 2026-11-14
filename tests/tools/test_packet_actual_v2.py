import pytest

from tools.q121_runtime.packet_public import actual_v2 as a
from tools.q121_runtime.packet_public.n07_getters import result


def test_synthetic_cross_checks_do_not_call_any_account(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from tools.q121_runtime.packet_public.requests import manifest
    rows = {tuple(row[k] for k in ("case", "variant", "retention")):
        (SimpleNamespace(result=result(row["case"], variant=row["variant"], retention=row["retention"])),
         dict(ownership=dict(status="PASS_GETTER_CONTAINER_COPY")),
         dict(evidence="SYNTHETIC_TEST_ONLY")) for row in manifest()}
    monkeypatch.setattr(a, "collect", lambda: rows)
    monkeypatch.setattr(a, "native_admission", lambda: None)
    monkeypatch.setattr(a, "HOME", tmp_path)
    assert a.reconcile(tmp_path/"report") == 0
    proof = a.read(tmp_path/"N08/actual-reconciliation.json")
    assert len(proof["prefixes"]) == 3 and len(proof["retention_parity"]) == 6


def test_empty_actual_roster_never_passes(tmp_path, monkeypatch):
    monkeypatch.setattr(a, "HOME", tmp_path)
    with pytest.raises(ValueError, match="complete unique"):
        a.collect()
