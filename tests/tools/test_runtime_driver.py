"""Negative finite-grant admissions; no runtime/financial imports."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest


source = Path(__file__).resolve().parents[2] / "tools/q121_runtime/runtime_driver.py"
# Successor controllers in the same shard configure the shared driver at import.
spec = spec_from_file_location("tools.q121_runtime._driver_contract_test", source)
assert spec is not None and spec.loader is not None
d = module_from_spec(spec)
spec.loader.exec_module(d)


def test_first_gate_is_collect():
    d.admission("collect", {}, d.START)


def test_requires_prior_gate():
    with pytest.raises(ValueError, match="MISSING_GATE"):
        d.admission("pexec", {}, d.START)


def test_no_successful_gate_retry():
    with pytest.raises(ValueError, match="NO_RETRY"):
        d.admission("collect", {"collect": {"status": "PASS", "seconds": 1}}, d.START)


def test_failure_stops():
    with pytest.raises(ValueError, match="FIRST_ERROR_STOP"):
        d.admission("pure", {"collect": {"status": "FAIL_RETAINED", "seconds": 1}}, d.START)


def test_budget_includes_metadata_and_cleanup():
    with pytest.raises(ValueError, match="COMMAND_BUDGET"):
        d.admission("pure", {"collect": {"status": "PASS", "seconds": 800}}, d.START)


def test_wall_does_not_reset():
    with pytest.raises(ValueError, match="WALL_ADMISSION"):
        d.admission("collect", {}, d.DEADLINE - 100)


def test_pexec_reserves_both_installed_consumers_and_cleanup():
    rows = {name: {"status": "PASS", "seconds": 1} for name in d.ORDER[:7]}
    with pytest.raises(ValueError, match="WALL_ADMISSION"):
        d.admission("pexec", rows, d.DEADLINE - 300)


def test_unknown_work_rejected():
    with pytest.raises(ValueError, match="EXPLICIT_WORK_KIND"):
        d.admission("research-study", {}, d.START)


def test_staging_and_identities_share_120_seconds():
    rows = {name: {"status": "PASS", "seconds": 0} for name in d.ORDER[:6]}
    rows["stage-wheel"]["seconds"] = 45
    rows["stage-sdist"]["seconds"] = 45
    rows["identity-wheel"]["seconds"] = 1
    with pytest.raises(ValueError, match="COMPONENT_COMMAND_BUDGET"):
        d.admission("identity-sdist", rows, d.START)


def test_exact_roster_and_unchanged_deadline():
    assert d.DEADLINE == 1794589300
    assert d.ORDER[-3:] == ("pexec", "installed-wheel", "installed-sdist")
    assert all(v <= 180 for v in d.TIMEOUT.values())


def test_worker_environment_is_whitelisted_and_cache_scoped(monkeypatch):
    monkeypatch.setenv("UNRELATED_SECRET", "do-not-inherit")
    env = d.environment()
    assert "UNRELATED_SECRET" not in env
    assert env["OMP_NUM_THREADS"] == env["OPENBLAS_NUM_THREADS"] == "1"
    assert env["NUMBA_CACHE_DIR"].startswith(str(d.SCRATCH) + "/")
    assert env["MPLCONFIGDIR"].startswith(str(d.SCRATCH) + "/")
    assert env["UV_OFFLINE"] == "1"
