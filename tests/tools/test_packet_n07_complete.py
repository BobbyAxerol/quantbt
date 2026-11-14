"""Pure authored getter tests. Main agent owns collection/execution budgets."""
from copy import deepcopy
from pathlib import Path
import re

import numpy as np
import pytest

from tools.q121_runtime.limited165.combined_goldens import _frozen
from tools.q121_runtime.packet_public.n07_audit import audit
from tools.q121_runtime.packet_public.n07_bounds import counts, explanation_bounds
from tools.q121_runtime.packet_public.n07_facts import facts, purposes
from tools.q121_runtime.packet_public.n07_getters import result
from tools.q121_runtime.packet_public.roster import check_tree

PURPOSES = tuple((r["case"], r["variant"], r["retention"]) for r in purposes())


@pytest.mark.parametrize("case,variant,retention", PURPOSES)
def test_complete_authored_positive(case, variant, retention):
    value = result(case, variant=variant, retention=retention)
    check_tree(value)
    report = audit(case, value, variant=variant, retention=retention)
    assert report["status"] == "PASS_COMPLETE_AUTHORED_GETTER_TREE"
    assert report["inherited_unmatched_fields"] == []
    assert report["whole_packet_native_qualified"] is False
    assert report["actual_status"] == "COMPLETE"
    reason = ("MAXIMUM_ACTIONS" if case == "G02" else "KNOWN_CANCEL_REJECTED"
              if case == "G03" and variant != "default" else "KNOWN_TARGET_FILLED"
              if case == "G01" and variant == "future" else "DEADLINE_INCOMPLETE")
    assert report["known_reason"] == reason
    assert report["known_status"] == ("Complete" if reason == "KNOWN_TARGET_FILLED" else "Incomplete")
    assert value.observation_history.buffers["clocks"][-1].tolist() == [100]*4


@pytest.mark.parametrize("case", ("G01", "G02", "G03"))
def test_opaque_ids_may_change_without_changing_semantics(case):
    baseline, renamed = result(case), result(case, salt=19)
    assert baseline.native.last_committed_operation != renamed.native.last_committed_operation
    assert audit(case, baseline)["money"] == audit(case, renamed)["money"]
    operations = baseline.native.posting_metadata.reshape(-1, 7)[:, 0]
    assert operations[0] > operations[-1]


@pytest.mark.parametrize("case,expected", (("G01", (1000, 10, 2000, 4, 7, 7)),
                                          ("G02", (1000, 10, 2000, 15, 17, 7)),
                                          ("G03", (1502, 5, 2002, 5, 9, 13))))
def test_independent_literal_terminal_and_complete_counters(case, expected):
    q, base, nav, actions, reports, operations = expected
    value = result(case)
    audit(case, value)
    assert value.native.balance_counts.reshape(2, 7)[:, 0].tolist() == [q, base]
    assert value.native.nav == nav
    assert value.native.order_execution.algorithms.task_values[-1] == actions
    assert value.native.order_execution.report_count == reports
    assert value.native.accepted_operations == operations
    assert value.native.posting_count == 2*operations


def test_g02_complete_cardinalities_and_unchanged_expanded_cap_hold():
    c = counts()
    assert (c["commands"], c["orders"], c["reports"], c["fills"]) == (15, 14, 17, 1)
    assert (c["dispatches"], c["history_snapshots"], c["frontiers"]) == (64, 76, 54)
    assert (c["native_frontiers"], c["client_frontiers"], c["corrective_frontiers"]) == (16, 17, 21)
    assert (c["frontier_order_rows"], c["frontier_request_rows"], c["frontier_terminal_rows"],
            c["frontier_child_rows"], c["frontier_policy_rows"]) == (399, 399, 336, 276, 37)
    bound = explanation_bounds()
    assert bound["raw_expanded_frontier_json_lower_bytes"] == 286290 > 256*1024
    assert bound["disposition"] == "HOLD_PROVEN_EXPANDED_FINANCIAL_JSON_OVERFLOW"
    assert bound["native_financial_invocations"] == 0
    future = explanation_bounds(variant="future")
    assert future["counts"]["frontiers"] == 55
    assert future["raw_expanded_frontier_json_lower_bytes"] > 286290
    assert counts(variant="default")["frontiers"] == 0


def test_g02_absolute_expiry_retries_are_not_suppressed():
    f = facts("G02")
    retries = [c for c in f.commands if c.side and c.oid >= 10003]
    assert len(retries) == 11
    assert all((c.at, c.lots, c.price, c.expiry) == (5, 6, 94, 5) for c in retries)
    rejected = [r for e in f.events if e.action != "feedback" for r in e.reports
                if r.reason == "EXPIRED_ON_ARRIVAL"]
    assert len(rejected) == 11
    assert len(f.commands) == 15 < 16


def test_native_locus_cancel_does_not_use_external_profile_latency():
    root = Path(__file__).resolve().parents[2]
    orders = root/"rust/crates/quantbt-engine/src/account/carry/orders"
    assert "locus == AlgorithmLocusV1::Native" in (orders/"algorithms.rs").read_text()
    assert "if local || declared" in (orders/"scheduling.rs").read_text()
    for case, variant in (("G02", "literal"), ("G03", "default")):
        f = facts(case, variant)
        cancel = next(e for e in f.events if e.label == "arrival.tp.cancel")
        assert cancel.at == 5
        assert all(r.at == 5 for r in cancel.reports)
        assert result(case, variant=variant).native.order_execution.cancel_latency_ns == 2


@pytest.mark.parametrize("case,expected", (("G01", (2200, 0, 2200)),
                                          ("G02", (1000, 10, 2000)),
                                          ("G03", (1742, 3, 2042))))
def test_future_terminal_money_and_all_earlier_observations(case, expected):
    literal, future = result(case), result(case, variant="future")
    audit(case, literal)
    audit(case, future, variant="future")
    assert (future.native.balance_counts[0], future.native.balance_counts[7], future.native.nav) == expected
    cutoff = 6 if case == "G03" else 5
    for field in literal.observation_history.buffers:
        # Ragged arrays are compared by their own snapshot offsets below.
        if field not in ("clocks", "identities", "kinds", "nav", "valid", "flow_counts"):
            continue
        lh, fh = literal.observation_history.buffers, future.observation_history.buffers
        n = int((lh["clocks"][:, 0] <= cutoff).sum())
        m = int((fh["clocks"][:, 0] <= cutoff).sum())
        assert n == m
        assert np.array_equal(lh[field][:n], fh[field][:n])
    left = [r for r in literal.native.order_execution.report_frontiers if r.at <= cutoff]
    right = [r for r in future.native.order_execution.report_frontiers if r.at <= cutoff]
    assert [vars(r) for r in left] == [vars(r) for r in right]


def test_release_debits_reserved_before_crediting_available_without_sorting():
    for case in ("G01", "G02", "G03"):
        for event in facts(case).events:
            for label, rows in event.operations:
                if "release" in label:
                    assert tuple(row[1] for row in rows) == (1, 0)
                    assert rows[0][3]-rows[0][2] == -(rows[1][3]-rows[1][2])


def test_buy_and_sell_spot_postings_both_debit_spent_currency_first():
    for case in ("G01", "G02", "G03"):
        for variant in ("literal", "future", "default"):
            for event in facts(case, variant).events:
                for label, rows in event.operations:
                    if "trade" in label:
                        assert rows[0][3] < rows[0][2]
                        assert rows[1][3] > rows[1][2]


def test_swapped_release_posting_rows_are_not_treated_as_equivalent():
    value = result("G01")
    for name, width in (("posting_metadata", 7), ("posting_counts", 2)):
        rows = getattr(value.native, name).copy().reshape(-1, width)
        rows[[2, 3]] = rows[[3, 2]]
        rows.flags.writeable = False
        setattr(value.native, name, rows.reshape(-1))
    with pytest.raises(ValueError, match="native.posting_metadata values"):
        audit("G01", value)


def test_one_match_dispatch_can_close_two_orders_with_one_terminal_ordinal():
    value = result("G01", variant="future")
    orders = value.native.order_execution.order_ids.reshape(-1, 6)
    # TP and retry stop both close in match.future; their identity is distinct,
    # while the dispatch ordinal is shared, not a per-order unique ID.
    assert orders[1, 0] != orders[3, 0] and orders[1, 5] == orders[3, 5]
    audit("G01", value, variant="future")
    wrong = value.native.order_execution.order_ids.copy().reshape(-1, 6)
    wrong[3, 5] += 1
    wrong.flags.writeable = False
    value.native.order_execution.order_ids = wrong.reshape(-1)
    with pytest.raises(ValueError, match="ordinal consistent identity"):
        audit("G01", value, variant="future")


@pytest.mark.parametrize("retention", ("score", "compact"))
@pytest.mark.parametrize("case", ("G01", "G02", "G03"))
def test_only_registered_optional_detail_is_omitted(case, retention):
    value = result(case, retention=retention)
    audit(case, value, retention=retention)
    order = value.native.order_execution
    assert order.report_ids is order.report_definitions is order.report_reasons is None
    assert order.algorithms.trace_ids is order.algorithms.child_ids is None
    assert order.report_frontiers and value.native.observation_history is not None
    assert value.native.posting_metadata.size == 0 and value.native.posting_count > 0
    value.native.order_execution.report_frontiers = None
    with pytest.raises(ValueError, match="N07 invariant: complete frontier cardinality"):
        audit(case, value, retention=retention)


@pytest.mark.parametrize("path,index,invariant", (
    ("command_ids", 3, "native.order_execution.command_ids values"),
    ("command_times", 0, "native.order_execution.command_times values"),
    ("order_ids", 1, "native.order_execution.order_ids values"),
    ("order_quantities", 6, "native.order_execution.order_quantities values"),
    ("report_ids", 4, "native.order_execution.report_ids values"),
    ("report_times", 0, "native.order_execution.report_times values"),
    ("report_quantities_valid", 0, "native.order_execution.report_quantities_valid values"),
    ("algorithms.task_values", 11, "native.order_execution.algorithms.task_values values"),
    ("algorithms.child_values", 0, "native.order_execution.algorithms.child_values values"),
    ("algorithms.trace_values", 0, "native.order_execution.algorithms.trace_values values"),
))
def test_one_field_negative_after_complete_positive(path, index, invariant):
    value = result("G03")
    audit("G03", value)
    owner = value.native.order_execution
    parts = path.split(".")
    for name in parts[:-1]:
        owner = getattr(owner, name)
    old = getattr(owner, parts[-1])
    changed = old.copy()
    changed[index] = not changed[index] if old.dtype == np.dtype("bool") else changed[index]+1
    setattr(owner, parts[-1], _frozen(changed, old.dtype))
    with pytest.raises(ValueError, match=re.escape("N07 invariant: "+invariant)):
        audit("G03", value)


def test_no_schema_only_later_retry_suffix_can_pass():
    value = result("G02")
    audit("G02", value)
    order = value.native.order_execution
    order.command_ids = _frozen(order.command_ids[:-4], "uint64")
    with pytest.raises(ValueError, match="command_ids dtype/shape"):
        audit("G02", value)


def test_journal_and_public_history_negatives_are_not_hidden_by_terminal_nav():
    value = result("G03")
    audit("G03", value)
    old = value.native.posting_counts
    changed = old.copy()
    changed[-1] += 1
    value.native.posting_counts = _frozen(changed, "int64")
    with pytest.raises(ValueError, match="native.posting_counts values"):
        audit("G03", value)
    value = result("G03")
    audit("G03", value)
    b = value.observation_history.buffers
    changed = b["nav"].copy()
    changed[-2] += 1
    b["nav"] = _frozen(changed, "float64")
    with pytest.raises(ValueError, match="observation_history.buffers.nav values"):
        audit("G03", value)


def test_received_wallet_and_corrective_phase_one_field_negatives():
    for field in ("known_balances", "phase"):
        value = result("G03")
        audit("G03", value)
        row = next(r for r in value.native.order_execution.report_frontiers
                   if r.at == 6 and r.phase == "corrective_dispatch_completed")
        if field == "phase":
            row.phase = "native_report_applied"
        else:
            row.known_balances = deepcopy(row.known_balances)
            row.known_balances[1][2][0] += 1
        with pytest.raises(ValueError, match=re.escape(field)):
            audit("G03", value)
