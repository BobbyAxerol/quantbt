"""Derive the Q121 acceptance current view without changing historical receipts."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import time

from tools.q121_runtime.current_source import ROOT, profile, sha
from tools.q121_runtime.evidence161 import EvidenceIndex
from tools.q121_runtime.slices161 import SLICES
from tools.q121_runtime.gaps161 import REMAINING, COMPOUND_KEYS

BASE = "docs/upgrades/q121-16/"
TEST_INDEX_SHA256 = "630b39844e49109a7b35b99518d7095f0ff12d592b5a53498d43f91678fe2aed"
GROUPS = ("financial", "compound_orders", "reporting", "public_wfo")
NATIVE_NON_PASS = (
    "tests/native_event/contract/test_phase54a_productization.py::test_generated_product_and_lifecycle_artifacts_are_clean",
    "tests/native_event/test_reactive_backend_matrix.py::test_native_event_rust_vs_replay_randomized",
    "tests/native_event/test_reactive_backend_matrix.py::test_native_event_backend_version_mismatch_falls_back",
)
PRECEDENCE = ("historical_snapshot", "reviewed_supplement", "executed_compound_slice",
    "installed_successor", "scoped_owner_disposition")


def canonical_node(value: str) -> str:
    module, fn = value.split("::", 1)
    return (module if module.endswith(".py") else module.replace(".", "/") + ".py") + "::" + fn


def validate_ids(closure, overlay):
    expected = {r["id"] for r in closure}
    if len(expected) != 310 or len(closure) != 310:
        raise ValueError("frozen register must have exactly 310 distinct records")
    seen = [r["id"] for r in overlay]
    if len(seen) != len(set(seen)) or set(seen) != expected:
        raise ValueError("orphan/unknown/duplicate requirement in current projection")
    return expected


def next_gate(row, has_slice):
    """A required unproved scope is a debt card, not an inferred runtime defect."""
    ident, phases = row["id"], set(row["owner_phases"])
    if ident.startswith(("API-", "A121-", "I72-")):
        owner, lane = "Q121-16.6", "actual archive/APF role, cashflow, FX, estimator and replay contract"
    elif ident in {"T72", "R121-10", "R121-11", "R121-12"}:
        owner, lane = "Q121-16.7", "matched work/counters, timing support and resource verdict"
    elif ident in {"T74", "T79", "T80", "ACC-01", "ACC-09", "ACC-11", "ACC-12", "R121-15", "R121-16"}:
        owner, lane = "Q121-16.8", "final source/public/installed tuple and exact independent regression witness"
    elif ident in {"ACC-02", "ACC-03", "CAU-03", "CAU-05"}:
        owner, lane = "Q121-16.2", "opening state, canonical data/clock provenance and public transport"
    elif "Q121-15" in phases or ident in {"T66", "ACC-05", "ACC-06", "ACC-07", "ACC-08"}:
        owner, lane = "Q121-16.3", "declared public WFO/continuation/retention and cancellation contract"
    elif phases & {"Q121-08", "Q121-09", "Q121-10", "Q121-11"}:
        owner, lane = "Q121-16.5", "parent/package combination and admitted observed/model profile"
    else:
        owner, lane = "Q121-16.4", "public instrument-family financial campaign and independent postings oracle"
    return dict(id=ident + ":remaining-required-scope", owner=owner,
        status="SCOPED_EVIDENCE_NOT_FULL_CERTIFICATE" if has_slice else "NO_DIRECT_ASSERTION_JOINED_NOT_RUNTIME_FAILURE",
        required_expected=list(row["expected"]), original_owners=row["owner_phases"],
        specific_unvisited_branch=REMAINING.get(ident, " / ".join(row["expected"])),
        public_route=row["public_route"].get("baseline_route"),
        action=f"{ident}: bind and execute {lane} for every expected clause below; retain amount/unit/event-order/status assertions and exact source/artifact receipts. Reuse the joined slice, do not rerun it without a changed dependency.",
        missing_tuple_fields=["applicable product/account/data/profile", "independent expected trace",
            "unvisited expected clauses", "final public/installed binding"],
        scope_approval="SEPARATE_SUBPHASE_APPROVAL_REQUIRED", runtime_bug_inferred=False)


def build(root=ROOT):
    started = time.perf_counter()
    authority = profile()
    source_check = authority.verify()
    index = EvidenceIndex(root, dict(authority.members))
    owner = index.document(BASE + "owner_disposition.json",
        authority.historical_inputs[BASE + "owner_disposition.json"])
    if owner["status"] != "OWNER_ACCEPTED_SCOPED_LOCAL_DISPOSITION":
        raise ValueError("owner scoped disposition identity differs")
    protected = {r["path"]: r["sha256"] for r in owner["historical_evidence"]}
    overlay = index.document(BASE + "final_coverage_overlay.json", protected[BASE + "final_coverage_overlay.json"])
    terminal = index.document(BASE + "terminal_receipt.json",
        authority.historical_inputs[BASE + "terminal_receipt.json"])
    closure = index.document(BASE + "acceptance_closure_v1_4.json")
    supplement = index.document(BASE + "requirement_map_supplement.json", overlay["supplement"]["sha256"])
    original = overlay["original_index"]
    index.read(original["path"], original["sha256"])
    guide = next(r for r in owner["historical_evidence"] if r["path"].startswith("upgrade/"))
    index.read(guide["path"], guide["sha256"])
    required = validate_ids(closure["rows"], overlay["rows"])
    cleanup_pins = index.document(terminal["cleanup_pins"]["path"], terminal["cleanup_pins"]["sha256"])
    if cleanup_pins.get(BASE + "full_test_and_mutation_index.json") != TEST_INDEX_SHA256:
        raise ValueError("test index differs from authenticated historical cleanup custody")
    test_index = index.document(BASE + "full_test_and_mutation_index.json", TEST_INDEX_SHA256)
    for name in GROUPS:
        index.add_group(test_index["groups"][name])
    index.add_group(test_index["groups"]["native"], retained_non_pass=NATIVE_NON_PASS)
    reviewed = {ident: [] for ident in required}
    for ids, node, claim in SLICES:
        if not set(ids.split()) <= required:
            raise ValueError("unknown ID in reviewed slice")
        witness = index.witness(node)
        for ident in ids.split():
            reviewed[ident].append(dict(expected_slice=claim, cases=witness))
    rust_source = "rust/crates/quantbt-engine/src/account/carry/orders/packages/atomic_tests.rs"
    for ident, fn, claim in (
        ("ATM-07", "every_precommit_fault_restores_the_full_fingerprint_except_typed_rejection",
         "Book/quote precommit stages1..7 restore complete financial/liquidity fingerprint except typed rejection; kernel only."),
        ("ATM-08", "stage_eight_keeps_committed_fills_and_consumption_and_poison_stops_resume",
         "Stage8 preserves committed fills/cash/consumption, marks output incomplete and poisons resume; no financial rollback/reapply."),
    ):
        symbol = "account::carry::orders::packages::atomic_tests::" + fn
        witness = index.rust_witness(test_index["groups"]["rust"], rust_source, symbol)
        reviewed[ident].append(dict(expected_slice=claim, cases=[witness]))
    for ident, source, symbol, claim in (
        ("T29", "rust/crates/quantbt-engine/src/orders/lifecycle_v1/command_tests.rs",
         "orders::lifecycle_v1::command_tests::total_amendment_ten_filled_three_to_eight_leaves_five_then_two_is_rejected",
         "TOTAL amendment10, filled3, newtotal8 leaves5; newtotal2 rejects. Exact Rust lifecycle oracle."),
        ("T30", "rust/crates/quantbt-engine/tests/q121_order_recorded.rs",
         "cumulative_one_two_three_retry_and_repeated_total_post_only_three_actual_units",
         "Recorded cumulative1/2/3 plus retry and repeated total posts three actual units, not summed snapshots."),
    ):
        witness = index.rust_witness(test_index["groups"]["rust"], source, symbol)
        reviewed[ident].append(dict(expected_slice=claim, cases=[witness]))
    by_id = {row["id"]: row for row in overlay["rows"]}
    rows = []
    for original in closure["rows"]:
        ident = original["id"]
        previous = by_id[ident]
        inherited, unresolved = [], []
        for node in previous["current_named_pass_witnesses"]:
            try:
                inherited.extend(index.witness(canonical_node(node)))
            except ValueError as error:
                unresolved.append(dict(node=node, reason=str(error)))
        slices = reviewed[ident]
        all_nodes = {w["node"] for s in slices for w in s["cases"]} | {w["node"] for w in inherited}
        rows.append(dict(id=ident, expected=original["expected"],
            historical_status=previous["status"], historical_remaining_profile=previous["remaining_profile"],
            inherited_named_cases=inherited, historical_names_not_reissued=unresolved,
            reviewed_assertion_slices=slices, direct_case_identities=sorted(all_nodes),
            current_status="NAMED_SCOPED_EVIDENCE_PLUS_EXPLICIT_REQUIRED_GATE" if all_nodes else "EXPLICIT_REQUIRED_GATE_NO_DIRECT_JOIN",
            superseded_scope_description=(overlay["compound_scope_clarifications"][COMPOUND_KEYS[ident]]
                if ident in COMPOUND_KEYS and slices else None),
            next_gate=next_gate(original, bool(all_nodes)), whole_requirement_pass=False,
            observed_integration="NOT_QUALIFIED_BY_THIS_JOIN", empirical_calibration="NOT_QUALIFIED_BY_THIS_JOIN"))
    index.verify_unchanged()
    authority.verify()
    manifest = index.pins()
    result = dict(schema="quantbt.q121161.current_acceptance.v1", status="RECONCILED_SCOPES_NOT_WHOLE_GUIDE_PASS",
        pair={"core": "1.2.1", "native": "0.4.4"}, precedence=PRECEDENCE,
        snapshot_mutation=False, tests_executed_by_this_join=0, finance_executed_by_this_join=0,
        source_qualification=source_check, rows=rows, input_pins=manifest,
        owner_disposition=owner["status"], installed_successor=dict(
            historical_receipt=BASE + "terminal_receipt.json", status=terminal["status"],
            source_candidate=terminal["source_candidate"], capability_scope=terminal["capability_scope"],
            consumer_state=terminal["consumer_state"],
            new_source_or_platform_certification=False,
            current_phase_exit="SCOPED_LOCAL_DISPOSITION_OWNER_ACCEPTED_NOT_WHOLE_GUIDE"),
        compound_scope_clarifications=overlay["compound_scope_clarifications"],
        unexpanded_selectors=closure["unexpanded_selectors"],
        old_owner_actions_superseded=["Accept tested local scope only; owner accepted, not whole-guide acceptance"],
        performance_27_inconclusive="UNCHANGED", publication="NOT_AUTHORIZED")
    result["summary"] = dict(requirements=len(rows), historical_suite_bound=153,
        rows_with_direct_cases=sum(bool(r["direct_case_identities"]) for r in rows),
        formerly_suite_bound_now_with_direct_cases=sum(bool(r["direct_case_identities"]) and
            not by_id[r["id"]]["current_named_pass_witnesses"] for r in rows),
        distinct_case_identities=len({n for r in rows for n in r["direct_case_identities"]}),
        explicit_remaining_required_gates=len(rows), whole_requirement_passes=0,
        next_gate_owners=dict(Counter(r["next_gate"]["owner"] for r in rows)))
    result["cost"] = dict(index.counts, wall_seconds=time.perf_counter()-started,
        indexed_input_bytes=sum(len(v) for v in index.content.values()),
        production_snapshot_validations=2, financial_runs=0, optimizer_attempts=0)
    return result


def readable(result):
    lines = ["# Q121-16.1 Current Acceptance Projection", "",
        "Source-bound assertion slices are not whole requirements, observed integration or calibration.", "",
        "Summary: `" + json.dumps(result["summary"], sort_keys=True) + "`", "",
        "| ID | Direct cases | Next approval/gate | Required scope still to certify |", "|---|---:|---|---|"]
    for row in result["rows"]:
        expected = " / ".join(row["expected"]).replace("|", "/").replace("\n", " ")
        lines.append(f'| {row["id"]} | {len(row["direct_case_identities"])} | {row["next_gate"]["owner"]} | {expected} |')
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    if output.resolve() != output or output.exists() or not output.resolve().is_relative_to(ROOT / ".maturin/q121-16-1/attempt-001"):
        raise ValueError("new registered output directory required")
    result = build()
    output.mkdir(parents=True, exist_ok=False)
    raw = json.dumps(result, sort_keys=True, indent=2, ensure_ascii=True, allow_nan=False) + "\n"
    (output / "current_projection.json").write_text(raw)
    (output / "current_projection.md").write_text(readable(result))
    print(json.dumps(dict(result["summary"], output_bytes=len(raw.encode()), cost=result["cost"])))


if __name__ == "__main__":
    main()
