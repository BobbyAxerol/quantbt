"""Verify fixed-bank descriptive ranks with independent expected values."""

from dataclasses import replace

import pytest

from examples.ri_research_panel import panel_example, panel_inputs, seal_panel
from quantbt.diagnostics.geometry.regime import describe_regime_geometry
from quantbt.mode5.dossier.records import Record


def test_rank_tie_reversal_adverse_empty_and_missing_within_fixed_bank(tmp_path):
    result = panel_example(tmp_path / "panel").data
    panel = result["panel"]
    efficient, choppy, unknown, empty = panel["states"]
    assert panel["status"] == "PARTIAL"
    assert panel["usage"] == "DESCRIPTIVE_DEVELOPMENT_ONLY"
    assert [(cell["evaluation_id"], cell["rank"]) for cell in efficient["cells"]] == [
        ("a", 1), ("b", 3), ("c", 1), (None, None)]
    assert [cell["value"] for cell in efficient["cells"][:3]] == pytest.approx([.03, .01, .03])
    assert [(cell["evaluation_id"], cell["rank"]) for cell in choppy["cells"]] == [
        ("a", 2), ("b", 1), ("c", None), (None, None)]
    assert [cell["value"] for cell in choppy["cells"][:3]] == pytest.approx([-.07, -.02, -.05])
    assert choppy["adverse_values"] == 2
    assert choppy["cells"][2]["status"] == "OBSERVED_SUBSET"
    assert choppy["cells"][2]["observed_ids"] == ["period-2", "period-3"]
    assert unknown["cells"][0]["status"] == "UNKNOWN_STATE"
    assert unknown["cells"][0]["value"] == 0 and unknown["cells"][0]["rank"] is None
    assert all(cell["status"] == "EMPTY_STATE" and cell["value"] is None for cell in empty["cells"])
    assert result["coverage"]["status_counts"] == dict(COMPLETE=5, PRUNED=1, FAILED=1)
    assert result["coverage"]["distinct_eligible_evaluations"] == 4
    assert efficient["cells"][0]["active_axes"] == ["branch", "window"]
    assert next(row for row in panel["source_paths"] if row["evaluation_id"] == "a-alias")[
        "disposition"] == "SECONDARY_EVALUATION"


@pytest.mark.parametrize("fault,message", [
    ("path", "retained path metric, partition or trial ledger"),
    ("metric", "retained path metric, partition or trial ledger"),
    ("label", "opening-available"),
    ("support", "measured state support"),
    ("original", "original evaluation"),
    ("mean", "measured state support"), ("terminal", "returns after its terminal loss"),
])
def test_incompatible_retained_contract_fails_closed(tmp_path, fault, message):
    owner, rows, research, records = panel_inputs()
    paths, partition = records["paths"].data, records["partition"].data
    if fault == "path":
        paths["binding"]["path_kind"] = "INDEPENDENT_RESET_ENVIRONMENTS"
    elif fault == "metric":
        paths["metric"]["unit"] = "points"
    elif fault == "label":
        partition["intervals"][0]["available_ns"] += 1
    elif fault == "support":
        paths["paths"][0]["cells"][0]["interval_ids"].pop()
    elif fault == "original":
        paths["paths"][0]["source_ref"] = "another-source"
    elif fault == "mean":
        paths["paths"][0]["cells"][0]["value"] = 77
    elif fault == "terminal":
        paths["paths"][0]["samples"][0]["net_simple_return"] = -1
    records.update(partition=Record.of(partition), paths=Record.of(paths))
    with pytest.raises(ValueError, match=message):
        owner.qualify_regime_panel(rows, **seal_panel(tmp_path / "invalid", owner, research, records))


def test_current_permissions_and_exact_role_window_checked_on_every_read(tmp_path):
    owner, rows, research, records = panel_inputs()
    request = seal_panel(tmp_path / "valid", owner, research, records)
    assert owner.qualify_regime_panel(rows, **request) == owner.qualify_regime_panel(reversed(rows), **request)
    policy = owner.access
    owner.access = replace(policy, cutoff_ns=21)
    with pytest.raises(PermissionError, match="future or immature"):
        owner.qualify_regime_panel(rows, **request)
    owner.access = replace(policy, manifests=policy.manifests[:-1])
    with pytest.raises(PermissionError, match="authorized"):
        owner.qualify_regime_panel(rows, **request)
    role_window = seal_panel(tmp_path / "window", owner, research, records, clocks={"paths": (9, 16, 22)})
    with pytest.raises(PermissionError, match="exact role, window"):
        owner.qualify_regime_panel(rows, **role_window)


def test_paths_must_be_supplied_with_partition_and_old_default_stays_sparse(tmp_path):
    owner, rows, research, records = panel_inputs()
    request = seal_panel(tmp_path / "panel", owner, research, records)
    partition = request.pop("partition_ref")
    with pytest.raises(ValueError, match="supplied together"):
        owner.qualify_regime_panel(rows, **request)
    request.pop("paths_ref")
    assert owner.qualify_regime_panel(rows, **request).data["panel"]["status"] == "MISSING_PREREQUISITES"
    assert partition["source"] == "partition"


def geometry_plan(binding):
    return Record.of(dict(schema="quantbt.ri.regime_geometry_plan.v1", binding=binding,
                          minimum_periods=1, rank_tolerance=0, basin_floor=0, basin_tolerance=0))


def test_geometry_with_partial_retained_paths_preserves_failed_conditional_cells(tmp_path):
    owner, rows, research, records = panel_inputs()
    binding = dict(bank_id=records["bank"].identity, partition_id=records["partition"].identity,
                   ledger_snapshot_id=records["ledger"].data["snapshot_id"], metric=records["paths"].data["metric"])
    records["geometry"] = geometry_plan(binding)
    request = seal_panel(tmp_path / "geometry", owner, research, records,
                         clocks={"geometry": (10, 16, 22)})
    result = owner.qualify_regime_panel(rows, **request).data
    assert result["geometry"]["status"] == "INSUFFICIENT_COMMON_SUPPORT"
    assert result["geometry"]["dispersion"] is result["geometry"]["gap"] is None
    assert {"UNKNOWN_STATE", "OBSERVED_SUBSET", "RETAINED_PATH_UNAVAILABLE"} <= {
        row["reason"] for row in result["geometry"]["missing_probe_plan"]["requested_cells"]}
    assert result["geometry"]["plan_ref"] == request["geometry_ref"]
    assert result["coverage"]["status_counts"] == {"COMPLETE": 5, "PRUNED": 1, "FAILED": 1}
    current = owner.access
    owner.access = replace(current, manifests=current.manifests[:-1])
    with pytest.raises(PermissionError, match="not authorized"):
        owner.qualify_regime_panel(rows, **request)


@pytest.mark.parametrize("values,expected", [
    (((.125, .0625), (-.125, -.1875)), (0, 0, 0)),
    (((.125, .0625), (-.1875, -.125)), (1, 1 / 1024, .03125)),
    (((-.125, -.25), (-.25, -.125)), (1, 1 / 256, .0625)),
    (((0., 0.), (0., 0.)), (None, 0, 0)),
])
def test_geometry_additive_crossed_all_losing_and_tied_controls(values, expected):
    metric = dict(direction="maximize", estimator="arithmetic_mean.v1", unit="decimal_return")
    candidates = ["first", "second"]
    states = [dict(state=f"state-{index}", expected_ids=[f"period-{index}"], cells=[
        dict(candidate_id=key, value=value, status="COMPARABLE") for key, value in zip(candidates, row, strict=True)])
              for index, row in enumerate(values)]
    panel = dict(partition_id="partition", metric=metric, states=states)
    binding = dict(bank_id="bank", ledger_snapshot_id="ledger", partition_id="partition", metric=metric)
    report = describe_regime_geometry(panel, geometry_plan(binding).data, bank_id="bank",
                                     ledger_snapshot_id="ledger", candidates=candidates, work_budget=1)
    assert report["pairs"][0]["fraction"] == expected[0]
    assert report["dispersion"]["interaction"] == expected[1]
    assert report["gap"]["value"] == expected[2]
    assert report["gap"]["static_candidate"] == "first"
    if all(value < 0 for row in values for value in row):
        assert [basin["status"] for basin in report["basins"]] == ["NO_ADMISSIBLE_BASIN"] * 2
    if expected[0] is None:
        assert report["dispersion"]["interaction_share"] is None
        assert report["pairs"][0]["excluded_pairs"] == 1


def test_geometry_fixed_bank_refinement_preserves_static_and_may_enlarge_hindsight_gap():
    metric = dict(direction="maximize", estimator="arithmetic_mean.v1", unit="decimal_return")
    candidates = ["first", "second"]

    def gap(partition, rows, members):
        states = [dict(state=label, expected_ids=ids, cells=[
            dict(candidate_id=key, value=value, status="COMPARABLE") for key, value in zip(members, values, strict=True)])
            for label, ids, values in rows]
        binding = dict(bank_id="bank", ledger_snapshot_id="ledger", partition_id=partition, metric=metric)
        return describe_regime_geometry(dict(partition_id=partition, metric=metric, states=states),
            geometry_plan(binding).data, bank_id="bank", ledger_snapshot_id="ledger", candidates=members,
            work_budget=10)["gap"]

    coarse = gap("coarse", [("mixed", ["p1", "p2"], [0, 0]), ("fixed", ["p3"], [0, 0])], candidates)
    fine_rows = [("up", ["p1"], [.125, -.125]), ("down", ["p2"], [-.125, .125]), ("fixed", ["p3"], [0, 0])]
    fine = gap("fine", fine_rows, candidates)
    assert coarse["static"] == fine["static"] == 0
    assert coarse["value"] == 0 and fine["value"] == pytest.approx(1 / 12)
    augmented = [(label, ids, values + [.25]) for label, ids, values in fine_rows]
    assert gap("fine", augmented, candidates + ["dominant"])["value"] == 0
