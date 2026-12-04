from dataclasses import replace
from types import MappingProxyType

import numpy as np
import pytest

from tools.q121_runtime.cold164.archives import ArchiveDeclaration, Revision, inspect_archive, revision_reasons
from tools.q121_runtime.cold164.packets import ColdPacket, freeze


def packet():
    h = {
        "clocks": np.array([[1, 1, 1, 1], [1, 1, 1, 2], [2, 2, 2, 2]], dtype="int64"),
        "identities": np.zeros((3, 3), dtype="uint64"), "kinds": np.array([0, 1, 5], dtype="uint8"),
        "nav": np.array([100., np.nan, 99.]), "valid": np.array([True, False, True]),
        "flow_counts": np.zeros(3, dtype="uint64"),
        "account_offsets": np.arange(4, dtype="int64"), "account_ids": np.zeros(3, dtype="uint32"),
        "account_nav": np.array([100., np.nan, 99.]), "account_valid": np.array([True, False, True]),
        "wallet_offsets": np.arange(4, dtype="int64"), "wallet_keys": np.zeros((3, 2), dtype="uint32"),
        "wallet_counts": np.array([[10000, 0, 10, 20, 1, 0, 0]] * 3, dtype="int64"),
        "position_offsets": np.arange(4, dtype="int64"), "position_keys": np.zeros((3, 2), dtype="uint32"),
        "position_lots": np.ones(3, dtype="int64"), "position_basis": np.ones(3),
        "position_value": np.array([1., np.nan, 1.]), "position_valid": np.array([True, False, True]),
        "price_offsets": np.arange(4, dtype="int64"), "price_keys": np.zeros((3, 2), dtype="uint32"),
        "price_clocks": np.array([[1, 1, 10], [1, 1, 10], [2, 2, 10]], dtype="int64"),
        "price_revisions": np.zeros(3, dtype="uint64"), "price_values": np.ones(3),
    }
    arrays = {"history__" + k: np.frombuffer(v.tobytes(), dtype=v.dtype).reshape(v.shape) for k, v in h.items()}
    arrays["native__capital_flows"] = np.empty(0, dtype="int64")
    return ColdPacket("literal", "a" * 64, "b" * 64, MappingProxyType(arrays),
                      freeze({"history_header": {"schema_version": 1, "complete": True, "issues": [[], ["StaleMark(0)"], []]},
                              "native": {"status": "COMPLETE", "carry_outstanding": ["principal=20"]}}),
                      freeze({}), freeze({"operations": [], "carry_bundle": {"events": []}, "currencies": [0]}),
                      freeze({"request_sha256": "request", "native_wheel_sha256": "wheel"}), freeze({}),
                      freeze({"request": "request"}))


def declaration():
    return ArchiveDeclaration("synthetic-public", "run", 10,
                              (Revision("request", 0), Revision("report", 0, (("request", 0),))),
                              (1,), external_flows="ATTESTED_NONE")


def changed_array(p, key, value):
    return replace(p, arrays=MappingProxyType(dict(p.arrays) | {"history__" + key: value}))


def test_complete_event_mapping_is_blocked_not_an_implicit_checkpoint_selector():
    p = packet();before = p.arrays["history__clocks"].tobytes()
    result = inspect_archive(p, declaration())
    assert result["snapshots"] == 3 and result["distinct_sampled_times"] == 2
    assert result["invalid_indices"] == [1] and result["invalid_issues"] == {"1": ["StaleMark(0)"]}
    assert "DUPLICATE_MARK_TIMES_REQUIRE_REVIEWED_PROJECTION" in result["blockers"]
    assert result["canonical_returns"] is None and not result["positive_chain_executed"]
    assert result["terminal_wallet_counts"] == [[10000, 0, 10, 20, 1, 0, 0]]
    assert result["remaining_obligations"] == ["principal=20"]
    assert p.arrays["history__clocks"].tobytes() == before
    assert result["saved_final_nav_not_recomputed"] == 99.


def test_unique_times_do_not_implicitly_approve_positive_chain():
    times = np.array([[1, 1, 1, 1], [2, 1, 1, 2], [3, 2, 2, 2]], dtype="int64")
    result = inspect_archive(changed_array(packet(), "clocks", times), declaration())
    assert "CHECKPOINT_CONVENTION_NOT_APPROVED" in result["blockers"]
    assert result["canonical_returns"] is None


@pytest.mark.parametrize("flows", ["UNKNOWN", "NONE", "ASSUMED_ZERO"])
def test_zero_buffers_do_not_implicitly_attest_no_external_flows(flows):
    result = inspect_archive(packet(), replace(declaration(), external_flows=flows))
    assert result["external_flow_attestation"] == "UNKNOWN"
    assert "EXTERNAL_FLOW_RECONCILIATION_REQUIRED" in result["blockers"]


def test_declared_none_conflicts_with_actual_flow_evidence():
    p = changed_array(packet(), "flow_counts", np.array([0, 1, 1], dtype="uint64"))
    assert "EXTERNAL_FLOW_RECONCILIATION_REQUIRED" in inspect_archive(p, declaration())["blockers"]


@pytest.mark.parametrize("clock,rate,reason", [([0, 0, 0], 1., "FX_STALE"),
                                               ([2, 3, 10], 1., "FX_CLOCK_INVALID"),
                                               ([1, 1, 10], 0., "FX_INVALID"),
                                               ([1, 1, 10], np.nan, "FX_INVALID")])
def test_fx_absence_age_and_availability_are_not_peg_or_zero_fallbacks(clock, rate, reason):
    p = packet();clocks = p.arrays["history__price_clocks"].copy();clocks[0] = clock
    values = p.arrays["history__price_values"].copy();values[0] = rate
    p = changed_array(changed_array(p, "price_clocks", clocks), "price_values", values)
    assert reason in inspect_archive(p, declaration())["blockers"]


def test_missing_currency_fx_is_explicit():
    p = replace(packet(), request=freeze({"operations": [], "carry_bundle": {"events": []}, "currencies": [0, 1]}))
    assert "FX_MISSING" in inspect_archive(p, declaration())["blockers"]


def test_mask_cannot_be_suppressed_or_filled_with_a_fake_zero():
    with pytest.raises(ValueError, match="mask suppressed"):
        inspect_archive(changed_array(packet(), "nav", np.array([100., 0., 99.])), declaration())
    with pytest.raises(ValueError, match="invalid mask differs"):
        inspect_archive(packet(), replace(declaration(), expected_invalid_indices=()))


def test_missing_reason_terminal_only_and_broken_offsets_reject():
    p = packet();header = {"history_header": {"schema_version": 1, "complete": True, "issues": [[], [], []]}, "native": dict(p.header["native"])}
    with pytest.raises(ValueError, match="reason suppression"):
        inspect_archive(replace(p, header=freeze(header)), declaration())
    with pytest.raises(ValueError, match="terminal-only"):
        inspect_archive(replace(p, arrays=MappingProxyType({"history__nav": np.array([99.])})), declaration())
    with pytest.raises(ValueError, match="offsets mismatch"):
        inspect_archive(changed_array(p, "wallet_offsets", np.array([0, 1, 2, 9], dtype="int64")), declaration())


def test_incomplete_status_and_request_revision_are_not_overwritten():
    p = packet();header = {"history_header": {"schema_version": 1, "complete": False, "issues": [[], ["StaleMark(0)"], []]},
                          "native": {"status": "INCOMPLETE", "carry_outstanding": ["principal=20"]}}
    assert "INCOMPLETE_HISTORY_OR_ACCOUNT_STATUS" in inspect_archive(replace(p, header=freeze(header)), declaration())["blockers"]
    with pytest.raises(ValueError, match="request revision"):
        inspect_archive(replace(p, payload_digests=freeze({"request": "different"})), declaration())


@pytest.mark.parametrize("revisions,reason", [
    ((Revision("a", 0), Revision("a", 1)), "MISSING_OR_DUPLICATE_SOURCE_REVISION"),
    ((Revision("a", 0, (("missing", 0),)),), "DEPENDENCY_REVISION_MISMATCH"),
    ((Revision("a", 0), Revision("b", 0, (("a", 1),))), "DEPENDENCY_REVISION_MISMATCH"),
    ((Revision("a", 0, (("b", 0),)), Revision("b", 0, (("a", 0),))), "SOURCE_DEPENDENCY_CYCLE"),
])
def test_revision_provenance_failures_are_preserved(revisions, reason):
    assert reason in revision_reasons(revisions)
    assert reason in inspect_archive(packet(), replace(declaration(), revisions=revisions))["blockers"]


def test_retrospective_archive_cannot_be_relabeled_as_asof_evidence():
    with pytest.raises(ValueError, match="role"):
        inspect_archive(packet(), replace(declaration(), roles=("training", "causal")))


def test_copying_export_rows_does_not_mutate_saved_arrays():
    p = packet();result = inspect_archive(p, declaration());result["terminal_wallet_counts"][0][0] = 0
    assert p.arrays["history__wallet_counts"][-1, 0] == 10000
    with pytest.raises(ValueError):
        p.arrays["history__nav"].setflags(write=True)


def test_artifact_creation_cannot_be_backdated_to_before_saved_facts():
    result = inspect_archive(packet(), replace(declaration(), artifact_available_at_ns=1))
    assert "ARTIFACT_AVAILABILITY_PRECEDES_SAVED_FACTS" in result["blockers"]


@pytest.mark.parametrize("indices", [(True,), (2, 1), (1, 1), (-1,)])
def test_invalid_mask_declaration_is_exact_and_ordered(indices):
    with pytest.raises(ValueError, match="exact invalid snapshot"):
        replace(declaration(), expected_invalid_indices=indices)


def test_source_revision_true_is_not_integer_one():
    assert "DEPENDENCY_REVISION_MISMATCH" in revision_reasons((Revision("a", 1), Revision("b", 0, (("a", True),))))
