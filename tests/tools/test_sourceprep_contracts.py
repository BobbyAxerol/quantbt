"""Pure acceptance specifications; no simulator, optimizer or native import."""
from dataclasses import FrozenInstanceError, replace
import json
from pathlib import Path
import sys

import pytest

from tools.q121_runtime.sourceprep_contracts import (
    CounterEvidence, DEFINITIONS, InvocationWork, SOURCES, aggregate_work,
    installed_roster, proposal_work, telemetry_plan,
)


def counter(name="fills", value=2):
    return CounterEvidence(name, "MEASURED", value, SOURCES[name], "a" * 64)


def leaf(identity="first", role="candidate_is"):
    return InvocationWork(identity, role, "b" * 64, True,
                          tuple(counter(name) for name in DEFINITIONS))


@pytest.mark.parametrize("value", [-1, True, 1.0, None])
def test_invalid_measured_count(value):
    with pytest.raises(ValueError, match="nonnegative integer"):
        counter(value=value)


@pytest.mark.parametrize("source", ["len(result.fills)", "execution_counters.fills_count",
                                     "prepared_window.native_calls", ""])
def test_inferred_and_subpath_sources_are_not_total_work(source):
    with pytest.raises(ValueError, match="execution authority"):
        replace(counter(), source=source)


def test_unknown_definition_and_unbound_producer_fail_closed():
    with pytest.raises(ValueError, match="unknown counter"):
        replace(counter(), name="position_changes")
    with pytest.raises(ValueError, match="SHA256"):
        replace(counter(), producer_revision="same-version")


def test_observed_zero_is_not_missing():
    assert counter(value=0).value == 0
    with pytest.raises(FrozenInstanceError):
        counter().value = 4


@pytest.mark.parametrize("status,source", [("UNAVAILABLE", "missing_producer"),
    ("NOT_APPLICABLE", "execution_contract.not_applicable")])
def test_unavailable_and_not_applicable_never_become_zero(status, source):
    value = replace(counter(), status=status, value=None, source=source, reason="declared contract")
    with pytest.raises(ValueError, match="null"):
        replace(value, value=0)
    assert value.value is None


def test_leaf_roster_rejects_incomplete_nonterminal_mutable_and_parent_rows():
    with pytest.raises(ValueError, match="terminal leaf"):
        replace(leaf(), terminal=False)
    with pytest.raises(ValueError, match="terminal leaf"):
        replace(leaf(), role="public_parent_total")
    with pytest.raises(ValueError, match="immutable evidence"):
        replace(leaf(), counters=leaf().counters[:-1])
    with pytest.raises(ValueError, match="immutable evidence"):
        replace(leaf(), counters=list(leaf().counters))


def test_disjoint_work_aggregates_roles_and_preserves_missing_support():
    first, second = leaf(), leaf("second", "selected_replay")
    assert aggregate_work((first, second))["counters"]["fills"]["value"] == 4
    missing = replace(second.counters[2], status="UNAVAILABLE", value=None,
                      source="missing_producer", reason="counter not exported")
    second = replace(second, counters=(*second.counters[:2], missing, *second.counters[3:]))
    row = aggregate_work((first, second))["counters"]["fills"]
    assert row["value"] is None and row["missing_invocations"] == ["second"]
    with pytest.raises(ValueError, match="double count"):
        aggregate_work((first, first))


def test_proposal_slots_do_not_become_execution_counts():
    row = dict(study_id="one", attempts=16, states={"COMPLETE": 7, "PRUNED": 9})
    assert proposal_work((row,))["attempts"] == 16
    for wrong in (dict(row, attempts=15), dict(row, states={"RUNNING": 16}), dict(row, attempts=True)):
        with pytest.raises(ValueError):
            proposal_work((wrong,))
    with pytest.raises(ValueError, match="duplicate"):
        proposal_work((row, row))


def test_source_contract_does_not_activate_telemetry_or_regate_old_timings():
    plan = telemetry_plan()
    assert plan["public_metadata_activation"] is False
    assert plan["old_comparisons"] == "UNCHANGED_6_PASS_28_INCONCLUSIVE"
    assert json.loads(json.dumps(plan, allow_nan=False)) == plan
    blocked = {"quantbt", "_quantbt_native", "quantbt_native", "optuna"}
    if blocked.isdisjoint(name.split(".")[0] for name in sys.modules):
        return

    # Hosted Core can warm these modules before the source-only tests run.
    # The sealed source-only worker is already cold and forbids child processes.
    import subprocess

    root = Path(__file__).resolve().parents[2]
    script = """
import json
from pathlib import Path
import sys

root = Path(sys.argv[1])
sys.path.insert(0, str(root))
from tools.q121_runtime import sourceprep_contracts

assert Path(sourceprep_contracts.__file__).resolve() == (
    root / "tools/q121_runtime/sourceprep_contracts.py")
plan = sourceprep_contracts.telemetry_plan()
print(json.dumps(dict(plan=plan, imports=list(sys.modules)), allow_nan=False))
"""
    result = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", script, str(root)],
                            check=True, capture_output=True, text=True, timeout=10)
    cold = json.loads(result.stdout)
    assert cold["plan"] == plan
    assert blocked.isdisjoint(name.split(".")[0] for name in cold["imports"])


def test_installed_roster_binds_real_current_seal_without_running_it(tmp_path):
    lane = tmp_path / ".maturin/q121-16-8/attempt-001/night-n05-03"
    lane.mkdir(parents=True)
    seal = {"artifacts": {"wheel": {"path": "/unused/core.whl", "sha256": "c" * 64},
        "sdist_wheel": {"path": "/unused/rebuilt.whl", "sha256": "c" * 64},
        "sdist": {"path": "/unused/core.tar.gz", "sha256": "d" * 64}}}
    (lane / "core-artifacts.json").write_text(json.dumps(seal))
    result = installed_roster(tmp_path)
    assert result["runtime_authorized"] is False and result["build_required"] is False
    assert result["proposals_total"] == 24 and result["financial_invocations_upper"] == 46
    assert [r["id"] for r in result["controls"]] == ["I01", "I02"]
    seal["artifacts"]["sdist_wheel"]["sha256"] = "e" * 64
    (lane / "core-artifacts.json").write_text(json.dumps(seal))
    with pytest.raises(ValueError, match="byte-identical"):
        installed_roster(tmp_path)
