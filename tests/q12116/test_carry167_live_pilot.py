"""One-control registration/source guards only, no staged native or finance."""
import ast
from pathlib import Path

import pytest

from tools.q121_runtime import carry167_live_pilot as pilot


def projection():
    return dict(daily_endpoints=730, retention="audit", opening_at_ns=1577923200000000000,
        closing_at_ns=1640995200000000000)


def test_single_new_point_and_exact_native_wheel_registration():
    assert pilot.PARAMS == dict(funding_lookback=33, entry_bps=1.1)
    assert pilot.GRANTS == {"control-center-audit": 1}
    assert pilot.ORDER == ("pure", "architecture", "stage", "surface", "prepare", "control-center-audit")
    assert pilot.WHEEL == "e18239bc0f8637ba60c0805f7254e8cc9b73f4c94570ca2149a44807e4145903"
    context = pilot.Context()
    assert context.wheels.name == "wheels" and "native-work-public-01" in str(context.wheels)
    assert context.command("control-center-audit")[-1] == "control-center-audit"
    assert context.rss_limit("pure") == 512 * 1024**2
    assert context.rss_limit("control-center-audit") == 2 * 1024**3
    with pytest.raises(ValueError): context.command("native-build")


@pytest.mark.parametrize("name,value", [("daily_endpoints", 729), ("retention", "score"),
    ("opening_at_ns", 0), ("closing_at_ns", 1640995200000000001)])
def test_request_horizon_retention_and_closing_clock_fail_closed(name, value):
    row = projection()
    assert pilot.check_projection(row) is None
    row[name] = value
    with pytest.raises(ValueError, match="unchanged early730D/audit economic clocks required"):
        pilot.check_projection(row)


def test_prepare_guard_does_not_allow_native_session_construction():
    from tools.q121_runtime.carry167_pilot_worker import _zero_account
    def run_financial_replay():
        pytest.fail("financial body must never be reached")
    with pytest.raises(ValueError, match="Carry preparation execution boundary violated"):
        _zero_account(run_financial_replay)


def test_finance_is_only_the_admitted_shared_execution_call_not_optimizer_or_replay_loop():
    tree = ast.parse(Path(pilot.__file__).read_bytes())
    execute = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "execute")
    names = [n.func.id if isinstance(n.func, ast.Name) else n.func.attr
        for n in ast.walk(execute) if isinstance(n, ast.Call) and isinstance(n.func, (ast.Name, ast.Attribute))]
    assert names.count("execute_window") == 1
    assert "backtest" not in names and "optimize_params" not in names and "simulate" not in names
    assert names.count("record_study") == 1 and names.count("capture_actual_work") == 1
    assert "finalize" in names and "audit_actual_carry" in names and "iter_records" in names
    record = next(n for n in ast.walk(execute) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "record_study")
    assert {k.arg: ast.literal_eval(k.value) for k in record.keywords if k.arg in {"maximum_windows", "maximum_proposals"}} == {
        "maximum_windows": 1, "maximum_proposals": 1}


def test_worker_dispatch_roster_keeps_control_last_and_all_other_gates_zero_account():
    assert pilot.ORDER[-1] == "control-center-audit"
    assert [n for n in pilot.ORDER if n in pilot.GRANTS] == [pilot.ORDER[-1]]
    assert not any(n.startswith("rust") or n in {"native-build", "download", "study"} for n in pilot.ORDER)
