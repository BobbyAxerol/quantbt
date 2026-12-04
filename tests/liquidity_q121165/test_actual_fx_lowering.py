"""Tiny source-only witnesses; no payload reads or native/account execution."""
from copy import deepcopy
from fractions import Fraction
import unittest

from tools.q121_runtime.limited165.adapter import lower
from tools.q121_runtime.limited165.fx_lowering import SourceFxLowering
from tools.q121_runtime.limited165.source import Row
from tools.q121_runtime.limited165.units import MS
from tools.q121_runtime.limited165.view import ReferenceView


LEVELS = ((1, 99, 4_000_000), (-1, 100, 4_000_000))
OPTION = "source_invalidation_v1"


def row(number=1, at=0, levels=LEVELS, kind="snapshot"):
    return Row(number, at * MS, kind, levels)


def fixture(*, end=30, offsets=(10,), scenario="BASE"):
    window = dict(start_ms=0, end_exclusive_ms=end, window_id="TINY", lineage_descriptor={})
    slots = [dict(slot=i, decision_offset_ms=offset, reference_level=1,
                  quote_fee_inclusive_cap_usdt="1", command_id=i, order_id=i, probe_id=i)
             for i, offset in enumerate(offsets, 1)]
    return window, dict(case_id="TINY", scenario=scenario, probe_slots=slots)


def lowered(rows, *, end=30, offsets=(10,), scenario="BASE", **kwargs):
    window, case = fixture(end=end, offsets=offsets, scenario=scenario)
    return lower(window, rows, case, fx_lowering=OPTION, **kwargs)


def invalidations(descriptor):
    return [event for event in descriptor["fx"] if event["kind"] == "fx_invalidate"]


class ActualFxLowering(unittest.TestCase):
    def test_default_keeps_historical_schema_events_and_holds(self):
        window, case = fixture()
        tape = (row(), row(2, 20, ((-1, 100, 0),), "absolute"))
        historical = lower(window, tape, case)
        self.assertEqual(historical, lower(window, tape, case, fx_lowering=None))
        self.assertEqual(historical["schema"], "quantbt.q121165.lowered_request.v1")
        self.assertEqual(historical["execution_readiness"], "HELD_FX_INVALIDATION_UNREPRESENTABLE")
        self.assertEqual(historical["valuation_invalidation_holds"], [
            dict(at=20 * MS, reason="MISSING_REFERENCE_LEVEL"),
            dict(at=30 * MS, reason="MISSING_REFERENCE_LEVEL")])
        self.assertEqual(historical["fx"], [dict(
            event_id=100_000, kind="fx", payload=(1, 250 * MS), economic_at=0,
            available_at=0, received_at=0, source_id=72, source_sequence=0,
            reference="0.995", revision=0, causes=(10_001,))])
        self.assertNotIn("fx_lowering_schema", historical)

    def test_option_is_explicit_and_versioned_without_execution_admission(self):
        window, case = fixture()
        for option in (False, True, 0, "invalidation", "source_invalidation_v2"):
            with self.subTest(option=option), self.assertRaisesRegex(ValueError, "UNSUPPORTED_FX"):
                lower(window, (row(),), case, fx_lowering=option)
        out = lowered((row(),))
        self.assertEqual(out["schema"], "quantbt.q121165.lowered_request.v2")
        self.assertEqual(out["fx_lowering_schema"], "quantbt.q121165.source_fx_lowering.v1")
        self.assertEqual(out["required_capabilities"], ("financial_fx_invalidation_v1",))
        self.assertEqual(out["execution_readiness"], "HELD_ACTUAL_FX_OUTPUT_BOUND")
        self.assertEqual(out["native_execution"], "NOT_RUN")
        self.assertIn("NOT_REQUALIFIED", out["capacity_evidence"])
        from tools.q121_runtime.limited165.request import typed
        with self.assertRaisesRegex(ValueError, "HELD_ACTUAL_FX_OUTPUT_BOUND"):
            typed(out)

    def test_delete_emits_literal_unavailable_with_exact_source_cause(self):
        out = lowered((row(), row(2, 20, ((-1, 100, 0),), "absolute")))
        invalid, = invalidations(out)
        self.assertEqual(invalid, dict(
            event_id=100_001, source_id=72, source_sequence=1, revision=1, microstep=0,
            kind="fx_invalidate", payload=(1, 1), economic_at=20 * MS,
            available_at=20 * MS, received_at=20 * MS, causes=(10_002,),
            reference="0", rate="0", law="per_period", fees=()))
        evidence = out["fx_invalidation_evidence"][-1]
        self.assertEqual(evidence["closed_group"]["rows"], (out["lineage"][-1],))
        self.assertEqual(evidence["closed_group"]["tail_event_id"], invalid["causes"][0])
        self.assertEqual(evidence["reason"], "MISSING_REFERENCE_LEVEL")
        self.assertFalse(out["terminal_valuation"]["valid"])
        self.assertEqual(out["valuation_invalidation_holds"], [])

    def test_tied_zero_readd_closes_before_fx_and_same_time_probe(self):
        tape = (row(), row(2, 20, ((-1, 100, 0),), "absolute"),
                row(3, 20, ((-1, 100, 2_000_000),), "absolute"))
        out = lowered(tape, offsets=(20,))
        self.assertEqual(invalidations(out), [])
        self.assertEqual(out["fx"][-1]["causes"], (10_003,))
        group = out["fx_invalidation_evidence"][-1]["closed_group"]
        self.assertEqual([r["source_row"] for r in group["rows"]], [2, 3])
        self.assertEqual([r["native_event_id"] for r in group["rows"]], [10_002, 10_003])
        self.assertEqual(out["slots"][0]["disposition"], "COMMAND_PREPARED_NOT_RUN")
        self.assertEqual(out["slots"][0]["decision_at"], out["fx"][-1]["available_at"])
        self.assertEqual({r["microstep"] for r in out["liquidity"] + out["fx"]}, {0})

    def test_same_time_delete_blocks_fixed_probe_without_new_command(self):
        out = lowered((row(), row(2, 20, ((-1, 100, 0),), "absolute")), offsets=(20,))
        self.assertEqual(out["slots"][0]["disposition"], "BLOCKED")
        self.assertIsNone(out["slots"][0]["lots"])
        self.assertEqual(invalidations(out)[0]["available_at"], 20 * MS)

    def test_intermediate_conflict_is_not_repaired_by_group_tail(self):
        out = lowered((row(), row(2, 20, ((1, 101, 4),), "absolute"),
                       row(3, 20, ((-1, 100, 0), (-1, 102, 4)), "absolute")), offsets=(20,))
        invalid, = invalidations(out)
        self.assertEqual(invalid["payload"], (1, 4))
        self.assertEqual(invalid["causes"], (out["liquidity"][-1]["event_id"],))
        self.assertEqual(out["liquidity"][-1]["kind"], "gap")
        self.assertEqual(len(out["fx_invalidation_evidence"][-1]["closed_group"]["rows"]), 2)
        self.assertEqual(out["slots"][0]["disposition"], "BLOCKED")

    def test_gap_frontier_is_not_retimed_to_later_quarantined_groups(self):
        tape = (row(), row(2, 490), row(3, 800), row(4, 900))
        out = lowered(tape, end=1000, offsets=(500, 900), scenario="GAP")
        gaps = [e for e in invalidations(out) if e["payload"] == (1, 3)]
        gap, = gaps
        self.assertEqual(gap["economic_at"], 500 * MS)
        self.assertEqual(gap["available_at"], 500 * MS)
        self.assertEqual(gap["causes"], (out["liquidity"][-1]["event_id"],))
        evidence = next(e for e in out["fx_invalidation_evidence"] if e["trigger"] == "labeled_gap")
        self.assertEqual(evidence["closed_group"]["at"], 490 * MS)
        self.assertTrue(all(s["disposition"] == "BLOCKED" for s in out["slots"]))
        self.assertFalse(any(e["kind"] == "fx" and e["available_at"] >= 500 * MS for e in out["fx"]))
        self.assertFalse(any(e["reset"] for e in out["liquidity"]))

    def test_source_cursor_gap_uses_gap_reason_and_remains_quarantined(self):
        out = lowered((row(), row(3, 20), row(4, 22)), offsets=(20, 22))
        invalid, = invalidations(out)
        self.assertEqual(invalid["payload"], (1, 3))
        self.assertEqual(invalid["available_at"], 20 * MS)
        self.assertEqual(invalid["causes"], (out["liquidity"][-1]["event_id"],))
        self.assertTrue(all(s["disposition"] == "BLOCKED" for s in out["slots"]))

    def test_age_equality_valid_expiry_next_nanosecond_even_without_rows(self):
        at_equality = lowered((row(),), end=250)
        self.assertEqual(invalidations(at_equality), [])
        self.assertTrue(at_equality["terminal_valuation"]["valid"])
        expired = lowered((row(),), end=251)
        invalid, = invalidations(expired)
        self.assertEqual(invalid["payload"], (1, 2))
        self.assertEqual(invalid["economic_at"], 250 * MS + 1)
        self.assertEqual(invalid["available_at"], 250 * MS + 1)
        self.assertEqual(invalid["causes"], (10_001, 100_000))

    def test_expiry_at_terminal_frontier_is_in_input_event_count(self):
        # Oldest quote can be one nanosecond before an integer-ms horizon boundary.
        tape = (Row(1, MS - 1, "snapshot", LEVELS),)
        out = lowered(tape, end=251)
        self.assertEqual(invalidations(out)[0]["available_at"], out["end"])
        self.assertEqual(out["scheduler_event_upper_bound"],
                         3 * len(out["liquidity"]) + len(out["fx"]) + len(out["slots"]) * (8 * 512 + 32) + 128)

    def test_fresh_closed_group_at_expiry_does_not_create_transient_tombstone(self):
        out = lowered((row(), Row(2, 250 * MS + 1, "snapshot", LEVELS)), end=251)
        self.assertEqual(invalidations(out), [])
        self.assertEqual(out["fx"][-1]["economic_at"], 250 * MS + 1)

    def test_per_price_age_not_refreshed_by_other_updates_or_repeated_holds(self):
        tape = (row(), row(2, 100, ((1, 99, 4),), "absolute"),
                row(3, 260, ((1, 99, 5),), "absolute"))
        out = lowered(tape, end=280, offsets=(260,))
        invalid, = invalidations(out)
        self.assertEqual(invalid["payload"], (1, 2))
        self.assertEqual(invalid["available_at"], 250 * MS + 1)
        self.assertEqual(invalid["causes"], (10_002, 100_001))
        self.assertEqual(out["slots"][0]["disposition"], "BLOCKED")
        self.assertEqual(out["fx_invalidation_evidence"][-1]["disposition"], "SAME_INVALID_STATE")

    def test_unknown_bootstrap_age_is_unavailable_not_fresh_or_stale(self):
        out = lowered((row(kind="absolute", levels=((1, 99, 4),)),), bootstrap=LEVELS)
        invalid, = invalidations(out)
        self.assertEqual(invalid["payload"], (1, 1))
        self.assertEqual(out["execution_readiness"], "HELD_MISSING_BAND")
        self.assertFalse(any(e["kind"] == "fx" for e in out["fx"]))

    def test_new_publication_of_old_or_equal_economic_witness_cannot_restore(self):
        for delete in (((-1, 100, 0),), ((1, 99, 4), (-1, 100, 0))):
            with self.subTest(delete=delete):
                tape = (row(), row(2, 20, delete, "absolute"),
                        row(3, 21, ((-1, 100, 4),), "absolute"),
                        row(4, 22, ((1, 99, 4),), "absolute"))
                out = lowered(tape)
                positive = [e for e in out["fx"] if e["kind"] == "fx"]
                self.assertEqual([e["available_at"] for e in positive], [0, 22 * MS])
                self.assertEqual(positive[-1]["economic_at"], 21 * MS)
                self.assertGreater(positive[-1]["economic_at"], invalidations(out)[0]["economic_at"])
                withheld = next(e for e in out["fx_invalidation_evidence"] if e["at"] == 21 * MS)
                self.assertEqual(withheld["disposition"], "WITHHELD_OLD_ECONOMIC_WITNESS")

    def test_deleting_best_cannot_regress_positive_economic_authority(self):
        tape = (row(levels=LEVELS + ((-1, 101, 4),)), row(2, 10, LEVELS, "absolute"),
                row(3, 20, ((-1, 100, 0),), "absolute"))
        out = lowered(tape)
        invalid, = invalidations(out)
        self.assertEqual(invalid["payload"], (1, 4))
        self.assertEqual(invalid["economic_at"], 20 * MS)
        self.assertEqual(out["fx_invalidation_evidence"][-1]["emitted_reason"],
                         "RETROGRADE_POSITIVE_ECONOMIC_WITNESS")

    def test_repeated_holds_are_evidence_not_unique_native_events(self):
        tape = (row(), row(2, 20, ((-1, 100, 0),), "absolute"),
                row(3, 21, (), "absolute"), row(4, 22, (), "absolute"))
        window, case = fixture()
        historical = lower(window, tape, case)
        out = lower(window, tape, case, fx_lowering=OPTION)
        self.assertGreater(len(historical["valuation_invalidation_holds"]), len(invalidations(out)))
        self.assertEqual(len(invalidations(out)), 1)
        self.assertEqual([e["disposition"] for e in out["fx_invalidation_evidence"][-2:]],
                         ["SAME_INVALID_STATE", "SAME_INVALID_STATE"])

    def test_source_invalidation_not_suppressed_for_zero_base_balance_no_commands(self):
        # No base opening inventory is supplied by this lowering; NAV stays native-owned.
        tape = (row(), row(2, 20, ((-1, 100, 0),), "absolute"))
        cash_only = lowered(tape, offsets=())
        with_probe = lowered(tape)
        self.assertEqual(cash_only["fx"], with_probe["fx"])
        self.assertEqual(cash_only["slots"], [])
        self.assertEqual(len(invalidations(cash_only)), 1)
        self.assertNotIn("balances", cash_only)
        self.assertNotIn("nav", cash_only["terminal_valuation"])

    def test_zero_displayed_bbo_is_unavailable_even_without_previous_positive(self):
        out = lowered((row(levels=((1, 99, 0), (-1, 100, 0))),), offsets=())
        self.assertEqual([e["kind"] for e in out["fx"]], ["fx_invalidate"])
        self.assertEqual(out["fx"][0]["payload"], (1, 1))
        self.assertEqual(out["execution_readiness"], "HELD_MISSING_BAND")

    def test_future_mutation_does_not_change_prefix_fx_causes_band_or_slots(self):
        prefix = (row(), row(2, 20, ((-1, 100, 0),), "absolute"),
                  row(3, 21, ((-1, 100, 4),), "absolute"),
                  row(4, 22, ((1, 99, 4),), "absolute"))
        a = lowered(prefix + (row(5, 40),), end=60, offsets=(10, 20))
        b = lowered(prefix + (row(5, 40, ((1, 90, 4), (-1, 91, 4))),), end=60, offsets=(10, 20))
        for key in ("fx", "fx_invalidation_evidence"):
            clock = "available_at" if key == "fx" else "at"
            self.assertEqual([e for e in a[key] if e[clock] <= 22 * MS],
                             [e for e in b[key] if e[clock] <= 22 * MS])
        self.assertEqual(a["slots"], b["slots"])
        self.assertEqual(a["band"], b["band"])
        self.assertEqual(a["lineage"][:4], b["lineage"][:4])

    def test_repeat_lowering_and_source_lane_are_deterministic_and_monotonic(self):
        tape = (row(), row(2, 20, ((-1, 100, 0),), "absolute"), row(3, 22))
        out = lowered(tape)
        self.assertEqual(out, lowered(tape))
        self.assertEqual([e["event_id"] for e in out["fx"]], [100_000, 100_001, 100_002])
        self.assertEqual([e["source_sequence"] for e in out["fx"]], [0, 1, 2])
        self.assertEqual([e["revision"] for e in out["fx"]], [0, 1, 2])
        self.assertEqual({e["source_id"] for e in out["fx"]}, {72})
        self.assertEqual([e["economic_at"] for e in out["fx"]], [0, 20 * MS, 22 * MS])
        self.assertFalse({e["event_id"] for e in out["liquidity"]} &
                         {e["event_id"] for e in out["fx"]})

    def test_exact_witness_retry_is_noop_conflicting_retry_rejects_atomically(self):
        view = ReferenceView()
        view.apply(row())
        mid, oldest = view.mid(0)
        tail = dict(event_id=10_001, source_id=71, source_sequence=1)
        lineage = (dict(source_row=1, source_member="synthetic", source_ts_ns=0,
                        native_event_id=10_001),)
        state = SourceFxLowering([])
        state.close_group(0, lineage, tail, view, mid=mid, oldest=oldest)
        before = deepcopy((state.events, state.evidence))
        state.close_group(0, lineage, tail, view, mid=mid, oldest=oldest)
        self.assertEqual((state.events, state.evidence), before)
        with self.assertRaisesRegex(ValueError, "CONFLICTING_FX_SOURCE_WITNESS"):
            state.close_group(0, lineage, tail, view, mid=Fraction(2), oldest=oldest)
        self.assertEqual((state.events, state.evidence), before)
        gap = dict(event_id=10_002, source_id=71, source_sequence=2)
        state.gap(20 * MS, gap, "LABELED_GAP_QUARANTINE")
        before = deepcopy((state.events, state.evidence))
        state.gap(20 * MS, gap, "LABELED_GAP_QUARANTINE")
        self.assertEqual((state.events, state.evidence), before)
        state.close_group(0, lineage, tail, view, mid=mid, oldest=oldest)
        self.assertEqual((state.events, state.evidence), before)
        self.assertEqual(state.invalid, 3)

        view.apply(row(2, 22))
        fresh_mid, fresh_oldest = view.mid(22 * MS)
        fresh_tail = dict(event_id=10_003, source_id=71, source_sequence=3)
        fresh_lineage = (dict(source_row=2, source_member="synthetic", source_ts_ns=22 * MS,
                              native_event_id=10_003),)
        state.close_group(22 * MS, fresh_lineage, fresh_tail, view,
                          mid=fresh_mid, oldest=fresh_oldest)
        before = deepcopy((state.events, state.evidence, state.group, state.expiry))
        state.close_group(0, lineage, tail, view, mid=mid, oldest=oldest)
        self.assertEqual((state.events, state.evidence, state.group, state.expiry), before)
        state.advance(300 * MS)
        self.assertEqual(state.events[-1]["causes"], (10_003, 100_002))

    def test_retrograde_source_timestamp_is_not_lowered_into_conflicting_clocks(self):
        with self.assertRaisesRegex(ValueError, "SOURCE_TIMESTAMP_ORDER"):
            lowered((row(at=10), row(2, 5)))
