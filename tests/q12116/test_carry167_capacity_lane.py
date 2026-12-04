"""Cold admission checks; no historical input or account execution."""
from datetime import datetime, timezone
import json
from pathlib import Path

import pytest

from tools.q121_runtime import carry167_capacity_lane as lane


@pytest.mark.parametrize("name", lane.ORDER)
def test_exact_read_only_commands_and_numeric_thread_limits(name, tmp_path):
    context = lane.Context(root=tmp_path)
    command = context.command(name)
    assert command[:2] == [context.python, "-B"]
    assert "build" not in command and "study-carry-mode4" not in command
    env = context.environment(name, {"PATH": "/usr/bin", "Q121_ARBITRARY": "ignored"})
    assert "Q121_ARBITRARY" not in env
    assert all(env[key] == "1" for key in ("RAYON_NUM_THREADS", "OMP_THREAD_LIMIT", "NUMBA_NUM_THREADS"))
    assert context.rss_limit(name) == 512 * 1024**2


@pytest.mark.parametrize("name", ["native-build", "stage", "study-carry-mode4", "deduplicate", "cleanup-all"])
def test_unregistered_work_is_not_a_command(name):
    with pytest.raises(ValueError, match="registered capacity command"):
        lane.Context().command(name)


def test_frozen_roots_and_limits_do_not_admit_evidence_mutation():
    assert lane.ORDER == ("pure", "architecture", "inventory")
    assert lane.TARGETS == ("upgrade/local/mode5_upgrade_v1", "upgrade/private/mode5_upgrade_v1")
    assert lane.LIMITS["max_read_bytes"] == 32 * 1024**3
    assert lane.LIMITS["global_retained_bytes"] == 1342177280
    assert lane.DEADLINE == datetime(2026, 11, 15, 20, 38, tzinfo=timezone.utc).timestamp()
    assert not any(Path(root).is_absolute() or "alphas" in Path(root).parts for root in lane.TARGETS)


def test_seal_refuses_active_writers_before_io(tmp_path):
    context = lane.Context(root=tmp_path)
    with pytest.raises(ValueError, match="finished writers"):
        lane.seal(context)


def test_sources_define_no_financial_or_dedup_delegate():
    text = Path(lane.__file__).read_text()
    assert "mutation_authorized=False" in text
    assert 'from .carry167_capacity_inventory import inventory' in text
    assert 'host_owners(roots)' in text
    assert '"inventory.json.gz"' in text
    assert not any(name in text for name in ("os.unlink(", "os.link(", "os.replace(", "shutil.rmtree("))


@pytest.mark.parametrize("now", [100.0, 120.0, lane.DEADLINE])
def test_prelaunch_guard_preserves_exit_reserve(tmp_path, now):
    context = lane.Context(root=tmp_path)
    out = context.lane / "commands/pure"
    out.mkdir(parents=True)
    (out / "entry.json").write_text(json.dumps(dict(started_at=0, timeout=120)))
    with pytest.raises(ValueError, match="prelaunch/exit"):
        lane.launch_budget(context, "pure", now=now)


def test_prelaunch_guard_accepts_only_remaining_budget(tmp_path):
    context = lane.Context(root=tmp_path)
    out = context.lane / "commands/pure"
    out.mkdir(parents=True)
    (out / "entry.json").write_text(json.dumps(dict(started_at=0, timeout=120)))
    lane.launch_budget(context, "pure", now=89)


@pytest.mark.parametrize("ordinal", range(3))
def test_cleanup_rejects_any_non_pytest_scratch(tmp_path, ordinal):
    context = lane.Context(root=tmp_path)
    context.roots[ordinal].mkdir(parents=True)
    with pytest.raises(ValueError, match="only pytest deletion admitted"):
        lane.cleanup(context)
    assert context.roots[ordinal].is_dir()


def _result():
    return dict(schema="fixture", status="PASS_READ_ONLY_DUPLICATE_INVENTORY", complete=True,
        roots=[], limits={}, debits=dict(entries=1, read_bytes=5), skipped_counts={}, error=None,
        summary={}, mutation_authorized=False, completed_prefix=[])


def test_inventory_debit_precedes_full_serialization_failure(tmp_path):
    context = lane.Context(root=tmp_path)
    context.lane.mkdir(parents=True)
    result = _result()
    result["nonserializable_fixture"] = object()
    with pytest.raises(TypeError): lane.save_inventory(context, result)
    assert json.loads((context.lane / "inventory-debit.json").read_bytes())["debits"]["read_bytes"] == 5
    assert json.loads((context.lane / "inventory-custody-failure.json").read_bytes())["complete_debit_saved"]


def test_complete_inventory_output_is_hash_bound(tmp_path):
    context = lane.Context(root=tmp_path)
    context.lane.mkdir(parents=True)
    lane.save_inventory(context, _result())
    value = json.loads((context.lane / "inventory-output.json").read_bytes())
    assert value["sha256"] == lane.q.digest(context.lane / "inventory.json.gz")
    assert value["within_cap"] is True
    assert lane.load_inventory(context) == _result()


def test_inventory_overflow_is_preserved_not_truncated(tmp_path, monkeypatch):
    context = lane.Context(root=tmp_path)
    context.lane.mkdir(parents=True)
    monkeypatch.setitem(lane.LIMITS, "inventory_json_bytes", 1)
    with pytest.raises(ValueError, match="overflow retained"):
        lane.save_inventory(context, _result())
    assert (context.lane / "inventory.json.gz").stat().st_size > 1
    assert json.loads((context.lane / "inventory-output.json").read_bytes())["within_cap"] is False


@pytest.mark.parametrize("field", ["sha256", "raw_sha256", "raw_bytes", "extra"])
def test_inventory_encoded_and_decoded_metadata_tampering_fails(tmp_path, field):
    context = lane.Context(root=tmp_path)
    context.lane.mkdir(parents=True)
    lane.save_inventory(context, _result())
    path = context.lane / "inventory-output.json"
    value = json.loads(path.read_bytes())
    value[field] = 1 if field in {"raw_bytes", "extra"} else "0" * 64
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError): lane.load_inventory(context)


def test_final_custody_wall_is_debited_instead_of_controller_subtotal(tmp_path):
    from tools.q121_runtime.carry167_capacity_successor import ORIGINAL_SPENT
    context = lane.Context(root=tmp_path)
    out = context.lane / "commands/pure"
    out.mkdir(parents=True)
    (out / "entry.json").write_text("{}")
    receipt = out / "receipt.json"
    receipt.write_text(json.dumps(dict(status="PASS", wall_seconds=2)))
    custody = dict(status="PASS", wall_seconds=5, controller_receipt_sha256=lane.q.digest(receipt))
    (out / "custody.json").write_text(json.dumps(custody))
    assert ORIGINAL_SPENT(context) == 5
    custody["controller_receipt_sha256"] = "0" * 64
    (out / "custody.json").write_text(json.dumps(custody))
    with pytest.raises(ValueError, match="custody/debit drift"):
        ORIGINAL_SPENT(context)


def test_static_parametrize_gate_rejects_missing_function_argument(tmp_path):
    from tools.q121_runtime.carry167_capacity_successor import check_parameters
    path = tmp_path / "fixture.py"
    path.write_text('@pytest.mark.parametrize("name, value", [(1,2)])\ndef test_example(value): pass\n')
    with pytest.raises(ValueError, match="parametrized fixture argument missing"):
        check_parameters(path)
    path.write_text('@pytest.mark.parametrize("name, value", [(1,2)])\ndef test_example(name, value): pass\n')
    check_parameters(path)
