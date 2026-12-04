"""Mock/controller/method-level witnesses, never native financial proof."""
import ast
from contextlib import contextmanager
import json
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tools.q121_runtime import joint166_long_run as runner
from tools.q121_runtime import joint166_long_worker as worker
from tools.q121_runtime import qualify as q


def forbidden(*args, **kwargs):
    raise AssertionError("unexpected process/native/account action")


def test_daily_grid_keeps_invalid_and_nonpositive_nav_without_zero_fill():
    history = NS(buffers=dict(kinds=np.array([0, 4, 4, 4], dtype="uint8"),
        clocks=np.array([[10, 10, 10, 10], [20, 20, 20, 20], [30, 30, 30, 30], [40, 40, 40, 40]]),
        valid=np.array([True, False, True, True]), nav=np.array([20000., np.nan, 0., -1.]),
        flow_counts=np.zeros(4, dtype="uint64")))
    request = NS(financial=NS(observation_plan=NS(opening_at=10), as_of=40))
    value = worker.daily_facts(history, request)
    assert value["opening_nav"] == 20000. and value["external_flow_count"] == 0
    assert value["periods"] == [dict(period_start=10, period_end=20, nav=None, valid=False),
        dict(period_start=20, period_end=30, nav=0., valid=True),
        dict(period_start=30, period_end=40, nav=-1., valid=True)]
    history.buffers["valid"][1] = True
    with pytest.raises(ValueError, match="validity/nonfinite mismatch"):
        worker.daily_facts(history, request)


def test_already_started_case_cannot_even_load_native(tmp_path, monkeypatch):
    root = tmp_path/"cases/P0"
    root.mkdir(parents=True)
    monkeypatch.setattr(worker, "load", forbidden)
    with pytest.raises(ValueError, match="financial rerun forbidden"):
        worker.case(NS(lane=tmp_path), "P0")


def test_actual_method_seals_intent_and_packet_before_cold_assertions():
    # Exact source method ordering, not an installed endpoint/account certificate.
    source = ast.parse(Path(worker.__file__).read_bytes())
    case = next(n for n in source.body if isinstance(n, ast.FunctionDef) and n.name == "case")
    calls = [n for n in ast.walk(case) if isinstance(n, ast.Call)]
    simulate = [n for n in calls if isinstance(n.func, ast.Attribute) and n.func.attr == "simulate"]
    intent = [n for n in calls if isinstance(n.func, ast.Name) and n.func.id == "save"
              and isinstance(n.args[0], ast.BinOp) and isinstance(n.args[0].right, ast.Constant)
              and n.args[0].right.value == "account-intent.json"]
    capture = [n for n in calls if isinstance(n.func, ast.Name) and n.func.id == "write_output"]
    assertions = [n for n in calls if isinstance(n.func, ast.Name)
                  and n.func.id in {"complete_capture", "validate_history", "audit", "audit_history", "native_getters"}]
    assert len(simulate) == len(intent) == len(capture) == 1
    assert intent[0].lineno < simulate[0].lineno < capture[0].lineno < min(n.lineno for n in assertions)
    assert "native_currency_v1" in ast.unparse(case) and "joint.strategy()" in ast.unparse(case)


def fake_context(tmp_path):
    return NS(mode="runtime", lane=tmp_path, root=tmp_path,
              command=lambda name:["python", "-B", "mock_worker", name],
              roots=tuple(tmp_path/"scratch"/n for n in ("cargo", "ffi", "native", "pytest")),
              environment=lambda name:{}, rss_limit=lambda name:2*1024**3)


def patch_entry(monkeypatch, context, *, deadline=10**15):
    monkeypatch.setattr(runner.lane, "verify", lambda _:dict(prior_command_seconds=0, deadline=deadline))
    monkeypatch.setattr(runner.lane, "resources", lambda *a, **k:dict(scratch_bytes=0))
    monkeypatch.setattr(runner.subprocess, "Popen", forbidden)


def receipt(context, name, *, status="PASS", seconds=.1):
    out = context.lane/"commands"/name
    out.mkdir(parents=True)
    log = out/"command.log"
    log.write_text("AUTHORED MOCK; NO ACCOUNT\n")
    (out/"receipt.json").write_text(json.dumps(dict(status=status, source_unchanged=True,
        command=context.command(name), returncode=0, log_sha256=q.digest(log), wall_seconds=seconds)))


@pytest.mark.parametrize("fault", ["failed", "tamper", "command", "nan", "bool"])
def test_predecessor_must_be_authentic_pass_before_next_stage(tmp_path, monkeypatch, fault):
    context = fake_context(tmp_path)
    patch_entry(monkeypatch, context)
    receipt(context, "stage", status="FAIL_RETAINED" if fault == "failed" else "PASS")
    path = tmp_path/"commands/stage/receipt.json"
    row = json.loads(path.read_bytes())
    if fault == "tamper": (tmp_path/"commands/stage/command.log").write_text("changed")
    elif fault == "command": row["command"] = ["unknown"]
    elif fault == "nan": row["wall_seconds"] = float("nan")
    elif fault == "bool": row["wall_seconds"] = True
    path.write_text(json.dumps(row))
    with pytest.raises(ValueError, match="financial retry forbidden"):
        runner.run(context, "surface")
    assert not (tmp_path/"commands/surface").exists()


def test_exhausted_time_or_unknown_command_never_launches(tmp_path, monkeypatch):
    context = fake_context(tmp_path)
    patch_entry(monkeypatch, context, deadline=0)
    with pytest.raises(ValueError, match="time admission exhausted"):
        runner.run(context, "stage")
    with pytest.raises(ValueError, match="registered long runtime command"):
        runner.run(context, "optimizer")


def test_spawn_failure_is_durable_uncertified_not_retried(tmp_path, monkeypatch):
    context = fake_context(tmp_path)
    patch_entry(monkeypatch, context)
    calls = []
    def fail(*args, **kwargs):
        calls.append(args)
        raise OSError("authored prelaunch stop")
    @contextmanager
    def owner(*args, **kwargs):
        yield dict(lock_fd=1)
    monkeypatch.setattr(runner, "runtime_owner", owner)
    monkeypatch.setattr(runner.subprocess, "Popen", fail)
    result = runner.run(context, "stage")
    assert len(calls) == 1 and result["status"] == "FAIL_RETAINED" and result["source_unchanged"]
    assert result["financial_invocations_authorized"] == 0 and result["automatic_retry"] is False
    assert (tmp_path/"commands/stage/intent.json").is_file()
    assert (tmp_path/"commands/stage/receipt.json").is_file()
    with pytest.raises(FileExistsError):
        runner.run(context, "stage")
    assert len(calls) == 1


def test_zero_account_surface_is_not_a_finance_dispatch(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(worker, "load", lambda context:(object(),dict(origin="MOCK_NO_NATIVE")))
    monkeypatch.setattr(worker, "save", lambda path,value:calls.append((path,value)))
    proof = worker.surface(NS(lane=tmp_path))
    assert proof["financial_invocations"] == 0 and len(calls) == 1
