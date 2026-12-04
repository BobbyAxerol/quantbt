from dataclasses import replace
from types import MappingProxyType

import numpy as np
import pytest

from test_cold164_archives import packet, declaration, changed_array
from tools.q121_runtime.cold164.checkpoints import CONVENTION, project_checkpoints
from tools.q121_runtime.cold164.packets import freeze


def fixture():
    p = packet()
    return replace(p, request=freeze(dict(p.request) | {
        "observation_plan": {"schema_version": 1, "capture_events": True,
                             "opening_at": 1, "grid_times": []}, "as_of": 2}))


def project(p=None, d=None):
    return project_checkpoints(p or fixture(), d or declaration(), convention=CONVENTION)


def test_projection_keeps_invalid_event_and_original_c1_blockers():
    p = fixture(); result = project(p).record
    assert [r["equity"] for r in result["points"]] == [100., 99.]
    assert result["sidecar"]["invalid_indices"] == (1,)
    assert result["sidecar"]["nonselected_event_rows"] == (1,)
    assert result["sidecar"]["invalid_issues"]["1"] == ("StaleMark(0)",)
    assert result["sidecar"]["terminal_wallet_counts"][0][3] == 20
    assert not result["sidecar"]["all_event_valid_claim"]
    assert "CHECKPOINT_CONVENTION_NOT_APPROVED" in result["sidecar"]["historical_c1_blockers"]
    assert project(p).identity == project(p).identity
    with pytest.raises(TypeError):
        result["points"][0]["equity"] = 0


@pytest.mark.parametrize("convention", [None, "", "latest", "requested_checkpoint_projection_v2"])
def test_unapproved_convention_blocks(convention):
    with pytest.raises(ValueError, match="approved"):
        project_checkpoints(fixture(), declaration(), convention=convention)


@pytest.mark.parametrize("field,value", [("opening_at", 0), ("opening_at", True),
                                          ("grid_times", [2]), ("grid_times", [2, 1]),
                                          ("grid_times", [1, 1]), ("grid_times", [3])])
def test_requested_boundaries_are_not_synthesized(field, value):
    p = fixture(); plan = dict(p.request["observation_plan"]) | {field: value}
    with pytest.raises(ValueError):
        project(replace(p, request=freeze(dict(p.request) | {"observation_plan": plan})))


def coincident():
    p = fixture(); arrays = {}
    # Duplicate the closing row as a grid; all recorded row state is identical.
    for name, a in p.arrays.items():
        if name.endswith("_offsets"):
            a = np.arange(5, dtype="int64")
        elif name.startswith("history__"):
            a = np.concatenate([a, a[-1:]], axis=0)
        arrays[name] = np.frombuffer(a.tobytes(), dtype=a.dtype).reshape(a.shape)
    arrays["history__kinds"] = np.array([0, 1, 4, 5], dtype="uint8")
    header = dict(p.header) | {"history_header": {
        "schema_version": 1, "complete": True, "issues": [[], ["StaleMark(0)"], [], []]}}
    return replace(p, arrays=MappingProxyType(arrays), header=freeze(header), request=freeze(
        dict(p.request) | {"observation_plan": dict(p.request["observation_plan"]) | {"grid_times": [2]}}))


def test_only_identical_requested_boundary_rows_collapse_with_all_references():
    result = project(coincident()).record
    assert len(result["points"]) == 2
    assert result["points"][-1]["event_refs"] == ("history:2", "history:3")
    assert result["sidecar"]["checkpoint_references"][-1]["kinds"] == (4, 5)


@pytest.mark.parametrize("name", ["clocks", "identities", "nav", "wallet_counts", "account_ids",
                                  "account_nav", "position_lots", "position_basis", "position_value",
                                  "price_clocks", "price_revisions", "price_values", "price_keys",
                                  "wallet_keys", "position_keys"])
def test_every_recorded_state_group_is_compared_exactly(name):
    p = coincident(); a = p.arrays["history__" + name].copy()
    if name == "clocks":
        a[-1, 3] += 1
    elif name == "price_keys":
        a[-1, 0] = 1  # retain FX completeness with an extra immutable row below
        # Missing FX must also fail closed before equality.
    else:
        if a.ndim > 1:
            a[-1, 0] += 1
        else:
            a[-1] += 1
    with pytest.raises(ValueError):
        project(changed_array(p, name, a))


def test_issues_and_masks_cannot_be_hidden_by_same_nav():
    p = coincident(); header = dict(p.header) | {"history_header": {
        "schema_version": 1, "complete": True, "issues": [[], ["StaleMark(0)"], [], ["extra"]]}}
    with pytest.raises(ValueError, match="state differs"):
        project(replace(p, header=freeze(header)))
    a = p.arrays["history__valid"].copy();a[-1] = False
    with pytest.raises(ValueError):
        project(changed_array(p, "valid", a))


def test_invalid_selected_is_not_filtered_or_zero_filled():
    p = fixture(); p = changed_array(p, "kinds", np.array([0, 4, 5], dtype="uint8"))
    p = changed_array(p, "clocks", np.array([[1, 1, 1, 1], [2, 1, 1, 2], [3, 2, 2, 3]], dtype="int64"))
    p = replace(p, request=freeze(dict(p.request) | {"as_of": 3, "observation_plan": {
        "schema_version": 1, "capture_events": True, "opening_at": 1, "grid_times": [2]}}))
    result = project(p).record
    assert result["points"][1]["equity"] is None
    assert result["points"][1]["status"] == "UNVALUED"
    assert result["sidecar"]["invalid_selected_rows"] == (1,)


def test_flow_or_revision_or_availability_failure_is_not_a_projection_waiver():
    for d in (replace(declaration(), external_flows="UNKNOWN"),
              replace(declaration(), artifact_available_at_ns=1)):
        with pytest.raises(ValueError, match="BLOCKED"):
            project(d=d)
    with pytest.raises(ValueError, match="BLOCKED"):
        project(changed_array(fixture(), "flow_counts", np.array([0, 1, 1], dtype="uint64")))


def test_suffix_event_change_preserves_earlier_checkpoint_values():
    p = fixture(); a = p.arrays["history__nav"].copy();a[-1] = 80.
    result = project(changed_array(p, "nav", a)).record
    assert result["points"][0] == project(p).record["points"][0]
    assert result["sidecar"]["event_tape_sha256"] != project(p).record["sidecar"]["event_tape_sha256"]


@pytest.mark.parametrize("kinds", [[0, 99, 5], [0, 5, 5], [0, 4, 5]])
def test_unknown_repeated_or_unrequested_kind_does_not_silently_disappear(kinds):
    with pytest.raises(ValueError):
        project(changed_array(fixture(), "kinds", np.array(kinds, dtype="uint8")))
