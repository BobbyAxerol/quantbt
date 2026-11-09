"""No native work: explicit grant, finite roster and prior-cost ownership."""
import json

import pytest

from tools.q121_runtime import campaign164_guard as guard


def test_only_registered_commands_and_no_optimizer_build_network(tmp_path):
    for role in ("tests","preflight","restore","finance","readback"):
        args=guard.commands(role,tmp_path)
        assert args[:3]==[guard.PYTHON,"-B","-m"]
        assert not any(s in args for s in ("cargo","maturin","pip","curl","optuna"))
    for role in ("build","http","optimizer","retry"):
        with pytest.raises(ValueError,match="unregistered"):
            guard.commands(role,tmp_path)


def test_unknown_prior_command_cost_blocks_new_owner(tmp_path,monkeypatch):
    monkeypatch.setattr(guard,"QUEUE",tmp_path)
    folder=tmp_path/"commands/test";folder.mkdir(parents=True)
    (folder/"entry.json").write_text("{}")
    with pytest.raises(ValueError,match="nonterminal"):
        guard.used_seconds()
    (folder/"receipt.json").write_text(json.dumps(dict(wall_seconds=13.25)))
    assert guard.used_seconds()==13.25


def test_nine_explicit_cases_and_budget_do_not_reset_old_grants():
    grant=json.loads(guard.ADMISSION.read_bytes())
    assert grant["status"]=="OWNER_APPROVED_CONDITIONAL_ON_PREFLIGHT"
    assert len(grant["cases"])==len(set(grant["cases"]))==grant["maximum_native_sessions_including_failed"]==9
    assert grant["maximum_workers"]==grant["numeric_threads"]==1
    assert grant["maximum_session_seconds"]==600 and grant["maximum_queue_seconds"]==3600
    assert grant["maximum_retained_bytes"]==128*1024**2
    assert grant["target_retained_bytes"]==96*1024**2
    assert grant["decision_offset_ns"]==1_000_000
    assert "native_control_rerun" in grant["forbidden"] and "automatic_retry" in grant["forbidden"]
    assert grant["forecast_is_worst_case_guarantee"] is False
