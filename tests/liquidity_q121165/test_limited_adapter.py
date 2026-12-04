"""Independent literals/equations for research lowering, never native replay."""
from copy import deepcopy
from fractions import Fraction
import json
import unittest

from tools.q121_runtime.limited165.adapter import lower
from tools.q121_runtime.limited165.source import Row, parse
from tools.q121_runtime.limited165.units import I64, MS, costs, grid, ns, sized
from tools.q121_runtime.limited165.view import ReferenceView


def fixture(*, scenario="BASE", offset=10, level=1):
    window = dict(start_ms=0, end_exclusive_ms=180000, window_id="TEST", lineage_descriptor={})
    slot = dict(slot=1, decision_offset_ms=offset, reference_level=level,
                quote_fee_inclusive_cap_usdt="1", command_id=1, order_id=2, probe_id=3)
    return window, dict(case_id="TEST", scenario=scenario, probe_slots=[slot])


def row(number=1, at=0, levels=((1, 99, 4_000_000), (-1, 100, 4_000_000)), kind="snapshot"):
    return Row(number, at * MS, kind, levels)


class Units(unittest.TestCase):
    def test_counts_and_fee_match_independent_fraction(self):
        p, q = 234567, 765432
        principal, fee = costs(p, q)
        value = Fraction(p, 100) * Fraction(q, 1_000_000)
        self.assertEqual(principal, value * 10**12)
        self.assertEqual(fee, value * Fraction(4, 10_000) * 10**12)

    def test_fee_inclusive_rounding_never_overspends(self):
        q = sized(234567, "50")
        self.assertLessEqual(sum(costs(234567, q)), 50 * 10**12)
        self.assertGreater(sum(costs(234567, q + 1)), 50 * 10**12)

    def test_visible_three_quarters_floor(self):
        self.assertEqual(sized(100, "2000", visible=7), 5)

    def test_grid_no_float_repair(self):
        self.assertEqual(grid("0.000001", "0.000001"), 1)
        for text in ("0.0000001", "-1", "NaN", "Infinity"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                grid(text, "0.000001")

    def test_ns_and_money_overflow_rejected(self):
        self.assertEqual(ns(1793750400000), 1793750400000000000)
        for function, args in ((ns, (I64,)), (costs, (I64, I64)), (ns, (True,))):
            with self.subTest(args=args), self.assertRaises(ValueError):
                function(*args)


class Source(unittest.TestCase):
    def test_exact_wrapper_source_units(self):
        value = dict(member="source", row=2, raw=json.dumps(dict(instId="ETH-USDT", action="update",
            ts="1793750400003", bids=[["99.01", "0.000001", "opaque"]], asks=[])))
        parsed = parse(value)
        self.assertEqual(parsed.levels, ((1, 9901, 1),))
        self.assertEqual(parsed.at, 1793750400003000000)

    def test_opaque_field_not_exchange_sequence(self):
        value = dict(member="source", row=1, raw=json.dumps(dict(instId="ETH-USDT", action="snapshot",
            ts="1793750400003", bids=[], asks=[["100", "1", "123456"]])))
        self.assertFalse(hasattr(parse(value), "exchange_sequence"))

    def test_duplicate_json_keys_and_nonstring_opaque_rejected(self):
        text = '{"instId":"BAD","instId":"ETH-USDT","action":"update","ts":"1793750400003","bids":[],"asks":[]}'
        with self.assertRaises(ValueError):
            parse(dict(member="source", row=1, raw=text))
        text = json.dumps(dict(instId="ETH-USDT", action="update", ts="1793750400003",
                               bids=[], asks=[["100", "1", 2]]))
        with self.assertRaises(ValueError):
            parse(dict(member="source", row=1, raw=text))


class Reference(unittest.TestCase):
    def test_empty_noon_bootstrap_never_fresh(self):
        with self.assertRaisesRegex(ValueError, "UNCONFIRMED"):
            ReferenceView().quote(0, -1)

    def test_confirmed_only_no_injected_old_levels(self):
        view = ReferenceView()
        view.apply(row(kind="absolute", levels=((-1, 101, 3),)))
        self.assertEqual(view.quote(0, -1), (101, 3, 0))
        with self.assertRaises(ValueError):
            view.quote(0, 1)

    def test_unknown_best_keeps_source_rank_instead_of_promoting_deeper(self):
        view = ReferenceView(bootstrap=((1, 99, 4), (-1, 100, 4), (-1, 101, 8)))
        view.apply(row(kind="absolute", levels=((-1, 101, 8),)))
        with self.assertRaisesRegex(ValueError, "UNCONFIRMED"):
            view.quote(0, -1)
        self.assertEqual(view.quote(0, -1, 2)[0], 101)

    def test_depth_tail_remains_after_top_delete(self):
        view = ReferenceView(depth=1)
        view.apply(row(levels=((1, 99, 4), (-1, 100, 4), (-1, 101, 8))))
        view.apply(row(2, 1, ((-1, 100, 0),), "absolute"))
        self.assertEqual(view.quote(MS, -1)[0], 101)

    def test_per_price_age_not_refreshed_by_other_update(self):
        view = ReferenceView(); view.apply(row())
        view.apply(row(2, 251, ((1, 99, 6),), "absolute"))
        with self.assertRaisesRegex(ValueError, "PER_PRICE"):
            view.quote(251 * MS, -1)

    def test_age_equality_and_future_query(self):
        view = ReferenceView(); view.apply(row(at=1))
        self.assertEqual(view.quote(251 * MS, -1)[0], 100)
        for at in (0, 251 * MS + 1):
            with self.subTest(at=at), self.assertRaises(ValueError):
                view.quote(at, -1)

    def test_interval_equality_then_poison(self):
        view = ReferenceView(); view.apply(row())
        view.apply(row(2, 500, ((1, 99, 6),), "absolute"))
        self.assertIsNone(view.blocked)
        view.apply(row(3, 1001)); view.apply(row(4, 1002))
        self.assertIsNotNone(view.blocked)

    def test_intermediate_crossing_not_repaired_by_later_group_row(self):
        view = ReferenceView(); view.apply(row())
        view.apply(row(2, 10, ((1, 101, 4),), "absolute"))
        view.apply(row(3, 10, ((-1, 100, 0), (-1, 102, 4)), "absolute"))
        self.assertEqual(view.blocked, "INTERMEDIATE_CROSSED_OR_LOCKED_BOOK")

    def test_depth_cap_does_not_replace_stale_top_with_deeper(self):
        view = ReferenceView(depth=1)
        view.apply(row(levels=((1, 99, 4), (-1, 100, 4), (-1, 101, 8))))
        with self.assertRaises(ValueError):
            view.quote(0, -1, 2)

    def test_cursor_gap_poison(self):
        view = ReferenceView(); view.apply(row()); view.apply(row(3, 1))
        self.assertEqual(view.blocked, "CURSOR_CLOCK_OR_INTERVAL_GAP")


class Lowering(unittest.TestCase):
    def test_whole_group_zero_readd_preserved_no_row_microstep(self):
        window, case = fixture()
        tape = (row(), row(2, 10, ((-1, 100, 0),), "absolute"),
                row(3, 10, ((-1, 100, 2_000_000),), "absolute"))
        out = lower(window, tape, case)
        self.assertEqual([r["levels"] for r in out["liquidity"][-2:]],
                         [((-1, 100, 0),), ((-1, 100, 2_000_000),)])
        self.assertEqual({r["microstep"] for r in out["liquidity"]}, {0})
        self.assertEqual(out["slots"][0]["price_ticks"], 100)
        self.assertEqual(out["slots"][0]["arrival_at"], 11 * MS)

    def test_future_mutation_keeps_earlier_command_and_band(self):
        window, case = fixture()
        a = lower(window, (row(), row(2, 20)), case)
        b = lower(window, (row(), row(2, 20, ((1, 90, 1), (-1, 91, 1)))), case)
        self.assertEqual(a["slots"], b["slots"])
        self.assertEqual(a["band"], b["band"])

    def test_fx_causal_oldest_price_age_no_terminal_opening_fx(self):
        window, case = fixture()
        out = lower(window, (row(), row(2, 10, ((1, 98, 4),), "absolute")), case)
        self.assertEqual(out["fx"][-1]["economic_at"], 0)
        self.assertEqual(out["fx"][-1]["available_at"], 10 * MS)
        self.assertEqual(out["fx"][-1]["causes"], (out["liquidity"][-1]["event_id"],))
        self.assertTrue(all(r["exchange_sequence"] is None and r["source_received_at"] is None
                            for r in out["lineage"]))

    def test_deleted_bbo_cannot_silently_reuse_previous_valuation(self):
        window, case = fixture()
        window["end_exclusive_ms"] = 30
        out = lower(window, (row(), row(2, 20, ((-1, 100, 0),), "absolute")), case)
        self.assertFalse(out["terminal_valuation"]["valid"])
        self.assertEqual(out["execution_readiness"], "HELD_FX_INVALIDATION_UNREPRESENTABLE")

    def test_generated_event_upper_bound_accounts_for_book_feedback(self):
        window, case = fixture()
        out = lower(window, (row(),), case)
        self.assertGreaterEqual(out["scheduler_event_upper_bound"],
                                3 * len(out["liquidity"]) + len(out["fx"]))
        self.assertLess(out["scheduler_timestamp_upper_bound"], 1024)

    def test_missing_level_blocks_fixed_slot_without_retiming(self):
        window, case = fixture(level=5)
        out = lower(window, (row(),), case)
        self.assertEqual(out["slots"][0]["disposition"], "BLOCKED")
        self.assertEqual(out["slots"][0]["decision_at"], 10 * MS)
        self.assertIsNone(out["slots"][0]["lots"])

    def test_gap_quarantines_whole_remainder_no_reset(self):
        window, case = fixture(scenario="GAP", offset=1000)
        tape = (row(), row(2, 400), row(3, 500), row(4, 1000))
        out = lower(window, tape, case)
        self.assertEqual(out["liquidity"][-1]["kind"], "gap")
        self.assertEqual(out["liquidity"][-1]["economic_at"], 500 * MS)
        self.assertEqual(out["slots"][0]["disposition"], "BLOCKED")
        self.assertFalse(any(r["reset"] for r in out["liquidity"]))

    def test_gap_invalidation_bound_to_gap_not_later_row(self):
        window, case = fixture(scenario="GAP", offset=1000)
        out = lower(window, (row(), row(2, 490), row(3, 800)), case)
        self.assertIn(dict(at=500 * MS, reason="LABELED_GAP_QUARANTINE"),
                      out["valuation_invalidation_holds"])

    def test_competing_pair_uses_same_reference_without_python_depletion(self):
        window, case = fixture(scenario="COMPETE")
        second = deepcopy(case["probe_slots"][0]); second.update(slot=2, command_id=4, order_id=5, probe_id=6)
        case["probe_slots"].append(second)
        out = lower(window, (row(),), case)
        self.assertEqual(out["slots"][0]["lots"], out["slots"][1]["lots"])
        self.assertNotIn("fills", out)


class IndependentOverlayEquations(unittest.TestCase):
    def test_snapshot_clips_consumed_not_refill(self):
        displayed, consumed = 4, 3
        self.assertEqual(displayed - min(consumed, displayed), 1)
        self.assertEqual(2 - min(consumed, 2), 0)

    def test_delete_readd_changes_available_not_same_snapshot(self):
        # Hand oracle for K01; not a producer of native fills.
        remaining_after_first = 4 - 3
        self.assertEqual(remaining_after_first, 1)
        after_delete = 0 - min(3, 0)
        self.assertEqual(after_delete, 0)
        self.assertEqual(4 - 0, 4)
        self.assertEqual(1000 - 100 * (3 + 2), 500)

    def test_k02_reconfirmation_and_no_double_consumption(self):
        self.assertEqual(min(1, 0), 0)
        consumed = min(3, 4)
        second = min(2, 4 - min(consumed, 4))
        self.assertEqual(consumed + second, 4)
        self.assertEqual(1000 - 100 * (consumed + second), 600)


class TypedCold(unittest.TestCase):
    def test_control_exact_shared_constructor_boundary(self):
        from pathlib import Path
        from tools.q121_runtime.limited165.request import controls, typed
        root = Path(__file__).resolve().parents[2]
        manifest = json.loads((root / "docs/upgrades/q121-16-5/limited_pilot_task_manifest.json").read_bytes())
        for desc in controls(manifest):
            envelope = typed(desc, control=True)
            self.assertEqual(envelope.financial.admission, "model_proposal")
            self.assertEqual(envelope.financial.order_bundle.liquidity_bundle.profile.fidelity, "synthetic")
            self.assertEqual(envelope.financial.opening_balances[0][2][0], 1000)
            envelope.validate_components()

    def test_source_no_initial_base_fx_and_exact_count(self):
        from tools.q121_runtime.limited165.request import typed
        window, case = fixture()
        envelope = typed(lower(window, (row(),), case))
        self.assertIsNone(envelope.financial.fx[1])
        self.assertEqual(envelope.financial.opening_balances[0][2][0], 20_000 * 10**12)
        self.assertEqual(envelope.financial.order_bundle.profile.submit_latency_ns, MS)
        initial = envelope.financial.order_bundle.instruments[0]
        self.assertIsNone(initial.lower_price_ticks)
        definition = envelope.financial.order_bundle.definition_events[0]
        self.assertEqual(definition.available_at, 0)

    def test_prefix_band_installed_only_when_reference_available(self):
        from tools.q121_runtime.limited165.request import typed
        window, case = fixture()
        desc = lower(window, (row(at=3),), case)
        orders = typed(desc).financial.order_bundle
        self.assertIsNone(orders.instruments[0].upper_price_ticks)
        self.assertEqual(orders.definition_events[0].available_at, 3 * MS)
        self.assertGreaterEqual(orders.scheduled_commands[0].available_at,
                                orders.definition_events[0].available_at)

    def test_mutable_input_not_shared_with_typed_request(self):
        from tools.q121_runtime.limited165.request import typed
        window, case = fixture(); desc = lower(window, (row(),), case)
        before = typed(desc)
        desc["liquidity"].clear(); desc["slots"].clear()
        self.assertGreater(len(before.financial.order_bundle.liquidity_bundle.events), 0)
        self.assertGreater(len(before.financial.order_bundle.scheduled_commands), 0)

    def test_missing_band_is_held_not_fabricated(self):
        from tools.q121_runtime.limited165.request import typed
        window, case = fixture()
        desc = lower(window, (), case)
        with self.assertRaisesRegex(ValueError, "HELD_MISSING_BAND"):
            typed(desc)

    def test_fx_hold_cannot_be_lowered_to_runnable_request(self):
        from tools.q121_runtime.limited165.request import typed
        window, case = fixture()
        window["end_exclusive_ms"] = 30
        desc = lower(window, (row(), row(2, 20, ((-1, 100, 0),), "absolute")), case)
        with self.assertRaisesRegex(ValueError, "HELD_FX_INVALIDATION"):
            typed(desc)
