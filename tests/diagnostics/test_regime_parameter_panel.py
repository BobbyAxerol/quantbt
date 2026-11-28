"""Verify fixed-bank descriptive ranks with independent expected values."""

from dataclasses import replace

import pytest

from examples.ri_research_panel import panel_example, panel_inputs, seal_panel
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
