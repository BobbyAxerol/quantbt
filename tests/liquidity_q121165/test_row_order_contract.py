"""Independent tiny source goldens; no QuantBT/native or acquired-data dependency."""
from dataclasses import FrozenInstanceError, replace
import copy
import pickle
import unittest

from tools.q121_runtime.rowprofile165.types import BookRow, DerivedBootstrap, Model, SourceRef, Window
from tools.q121_runtime.rowprofile165.gate import RowOrderGate


SHA = "a" * 64
MEMBER = "ETH-USDT.data"
BIDS = (("99", "2", "opaque"),)
ASKS = (("101", "3", "opaque"),)


def ref(row=1):
    return SourceRef(SHA, MEMBER, row)


def book(row=1, stamp=10, action="snapshot", bids=BIDS, asks=ASKS):
    return BookRow(ref(row), stamp, action, bids, asks)


def gate(first=1, start=0, end=180000, bootstrap=None):
    return RowOrderGate(Model(100, 50, "MODELED_EVENT_TIME_NO_RECEIVE_V1"),
                        Window(start, end), ref(first), bootstrap)


class ContractTests(unittest.TestCase):
    def test_native_absolute_update_and_zero_delete(self):
        state = gate(); state.observe((book(),))
        state.observe((book(2, 20, "update", (("99", "1.5", "x"),), (("101", "0", "x"),)),))
        self.assertEqual(state.view(20).status, "INSUFFICIENT_DEPTH_EVIDENCE")
        state.observe((book(3, 30, "update", (), (("102", "4", "y"),)),))
        self.assertEqual(state.view(30).bids, (("99", "1.5", "x"),))
        self.assertEqual(state.view(30).asks, (("102", "4", "y"),))

    def test_snapshot_replacement_removes_prior_levels(self):
        state = gate(); state.observe((book(),))
        state.observe((book(2, 20, bids=(("98", "4", "x"),), asks=(("102", "5", "y"),)),))
        self.assertEqual(state.view(20).bids, (("98", "4", "x"),))
        self.assertEqual(state.view(20).asks, (("102", "5", "y"),))

    def test_midnight_wait_does_not_backdate_or_change_window(self):
        state = gate()
        self.assertEqual(state.view(0).status, "WAIT_FOR_SNAPSHOT")
        state.observe((book(stamp=3),))
        self.assertEqual(state.view(3).unavailable_opening_ms, 3)
        self.assertEqual(state.window, Window(0, 180000))
        with self.assertRaisesRegex(ValueError, "FUTURE"):
            state.view(0)

    def test_update_without_snapshot_does_not_bootstrap(self):
        state = gate(); state.observe((book(action="update"),))
        self.assertEqual(state.view(10).status, "WAIT_FOR_SNAPSHOT")
        state.observe((book(2, 20),))
        self.assertEqual(state.view(20).unavailable_opening_ms, 20)

    def test_no_same_group_action_or_closing_action(self):
        state = gate(); state.observe((book(stamp=3),))
        self.assertFalse(state.action_allowed(3, 3))
        self.assertTrue(state.action_allowed(3, 4))
        self.assertFalse(state.action_allowed(3, 180000))
        self.assertFalse(state.action_allowed(3, 2))

    def test_half_open_boundary_rejects_end_row_without_mutation(self):
        state = gate(); state.observe((book(),)); before = state.view(10)
        with self.assertRaisesRegex(ValueError, "HALF_OPEN"):
            state.observe((book(2, 180000),))
        self.assertEqual(state.view(10), before)

    def test_age_boundary_is_inclusive_not_indefinite(self):
        state = gate(); state.observe((book(),))
        self.assertEqual(state.view(110).status, "CONDITIONAL_KNOWN_BOOK")
        self.assertEqual(state.view(111).status, "STALE_BOOK")
        self.assertEqual(state.view(111).bids, ())

    def test_gap_cannot_be_healed_by_ordinary_update(self):
        state = gate(); state.observe((book(),))
        state.observe((book(2, 61, "update"),))
        self.assertEqual(state.view(61).status, "INVALID_SEGMENT_WAIT_FOR_SNAPSHOT")
        state.observe((book(3, 62, "update"),))
        self.assertEqual(state.view(62).status, "INVALID_SEGMENT_WAIT_FOR_SNAPSHOT")
        state.observe((book(4, 70),))
        view = state.view(70)
        self.assertEqual(view.status, "CONDITIONAL_KNOWN_BOOK")
        self.assertTrue(any(item[0].startswith("INTERVAL_EXCEEDS") for item in view.invalidations))
        self.assertEqual(view.source_sequence, "NOT_PROVIDED")

    def test_local_row_gap_remains_distinct_from_exchange_sequence(self):
        state = gate(); state.observe((book(),))
        state.observe((book(3, 20, "update"),))
        self.assertEqual(state.view(20).status, "INVALID_SEGMENT_WAIT_FOR_SNAPSHOT")
        self.assertIn(("LOCAL_ROW_GAP_NOT_EXCHANGE_SEQUENCE", 20, 2, 3), state.view(20).invalidations)

    def test_explicit_invalidation_requires_snapshot(self):
        state = gate(); state.observe((book(),)); state.invalidate("unknown source interval")
        state.observe((book(2, 20, "update"),))
        self.assertEqual(state.view(20).status, "INVALID_SEGMENT_WAIT_FOR_SNAPSHOT")
        state.observe((book(3, 30),))
        self.assertEqual(state.view(30).status, "CONDITIONAL_KNOWN_BOOK")
        self.assertIn(("DECLARED_INVALID_SEGMENT", 10, "unknown source interval"), state.view(30).invalidations)

    def test_valid_derived_bootstrap_preserves_source_cursor(self):
        bootstrap = DerivedBootstrap(ref(2), 80, ref(5), 95, 100, "b" * 64, BIDS, ASKS)
        state = gate(first=6, start=100, bootstrap=bootstrap)
        self.assertEqual(state.view(100).status, "CONDITIONAL_KNOWN_BOOK")
        self.assertEqual(state.view(100).last_event_ms, 95)
        state.observe((book(6, 100, "update"),))
        self.assertEqual(state.view(100).unavailable_opening_ms, 0)

    def test_future_or_reversed_bootstrap_is_rejected(self):
        for kwargs in ({"last_ms": 101}, {"snapshot_ms": 99, "last_ms": 95}, {"snapshot": ref(6)}):
            with self.subTest(kwargs=kwargs), self.assertRaisesRegex(ValueError, "BOOTSTRAP_PREFIX"):
                values = dict(snapshot=ref(2), snapshot_ms=80, tail=ref(5), last_ms=95,
                              cutoff_ms=100, prefix_sha256="b" * 64, bids=BIDS, asks=ASKS)
                DerivedBootstrap(**(values | kwargs))

    def test_bootstrap_hash_member_cutoff_or_cursor_mismatch(self):
        base = DerivedBootstrap(ref(2), 80, ref(5), 95, 100, "b" * 64, BIDS, ASKS)
        for kwargs in ({"first": 7}, {"start": 101}):
            with self.subTest(kwargs=kwargs), self.assertRaisesRegex(ValueError, "BOOTSTRAP_WINDOW"):
                args = dict(first=6, start=100, bootstrap=base) | kwargs
                gate(**args)
        for tail in (SourceRef("c" * 64, MEMBER, 5), SourceRef(SHA, "other.data", 5)):
            with self.subTest(tail=tail), self.assertRaisesRegex(ValueError, "BOOTSTRAP_PREFIX"):
                replace(base, tail=tail)

    def test_whole_group_failure_is_transactional(self):
        state = gate(); state.observe((book(),)); before = state.view(10)
        wrong = replace(book(3, 20, "update"), ref=SourceRef(SHA, "other.data", 3))
        with self.assertRaisesRegex(ValueError, "SOURCE_REVISION"):
            state.observe((book(2, 20, "update", (("99", "8", "x"),), ()), wrong))
        self.assertEqual(state.view(10), before)

    def test_internal_row_gap_cannot_be_healed_in_same_timestamp_group(self):
        state = gate(); state.observe((book(),)); before = state.view(10)
        with self.assertRaisesRegex(ValueError, "INCOMPLETE_INTERNAL"):
            state.observe((book(2, 20, "update"), book(4, 20)))
        self.assertEqual(state.view(10), before)

    def test_one_timestamp_group_no_partial_reentry(self):
        state = gate()
        state.observe((book(), book(2, 10, "update", (("99", "1", "x"),), ())))
        self.assertEqual(state.view(10).bids, (("99", "1", "x"),))
        with self.assertRaisesRegex(ValueError, "GROUP_ALREADY_CLOSED"):
            state.observe((book(3, 10, "update"),))

    def test_mixed_group_or_regressing_cursor_rejected(self):
        state = gate()
        for rows in ((book(), book(2, 11)), (book(), book(1, 10))):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                state.observe(rows)
        self.assertEqual(state.view(10).status, "WAIT_FOR_SNAPSHOT")

    def test_exact_quantity_depth_without_fillability_claim(self):
        state = gate(); state.observe((book(asks=(("101", "400", "x"),)),))
        self.assertEqual(state.quantity_evidence("asks", "401", 10)["status"], "INSUFFICIENT_DEPTH_EVIDENCE")
        report = state.quantity_evidence("asks", "400", 10)
        self.assertEqual(report["known_quantity_ratio"], (400, 1))
        self.assertFalse(report["price_limit_and_eligibility_checked"])
        self.assertEqual(report["outside_truncated_book"], "UNKNOWN")

    def test_decimal_quantities_are_exact_not_context_rounded(self):
        state = gate(); state.observe((book(asks=(("101", "1e-06", "x"), ("102", "0.000002", "x"))),))
        self.assertEqual(state.quantity_evidence("asks", "0.000003", 10)["known_quantity_ratio"], (3, 1000000))

    def test_level_five_not_interpolated(self):
        state = gate(); state.observe((book(),))
        self.assertEqual(state.reference("asks", 1, 10), ASKS[0])
        with self.assertRaisesRegex(ValueError, "INSUFFICIENT_DEPTH"):
            state.reference("asks", 5, 10)

    def test_empty_or_crossed_book_is_not_an_executable_reference(self):
        for bids in ((), (("101", "1", "x"),), (("102", "1", "x"),)):
            with self.subTest(bids=bids):
                state = gate(); state.observe((book(bids=bids),))
                self.assertNotEqual(state.view(10).status, "CONDITIONAL_KNOWN_BOOK")
                with self.assertRaises(ValueError):
                    state.reference("asks", 1, 10)

    def test_duplicate_snapshot_does_not_emit_replenishment(self):
        state = gate(); state.observe((book(),)); before = state.view(10)
        state.observe((book(2, 20),)); after = state.view(20)
        self.assertEqual(before.bids, after.bids)
        self.assertEqual(before.asks, after.asks)
        self.assertFalse(any("REPLENISH" in item[0] for item in after.invalidations))
        self.assertEqual(after.scope, "DECLARED_ARCHIVE_MODEL_NOT_NATIVE_ADMISSION")

    def test_model_and_native_capabilities_stay_explicit(self):
        state = gate(); state.observe((book(),)); view = state.view(10)
        self.assertEqual(view.modeled_available_ms, 10)
        self.assertIsNone(view.received_ms)
        self.assertEqual(view.historical_rules, "UNQUALIFIED")
        for call, reason in ((state.require_native_admission, "NOT_ADMITTED"),
                             (state.require_source_continuity, "NOT_PROVIDED")):
            with self.assertRaisesRegex(ValueError, reason):
                call()

    def test_mutable_shapes_bad_decimals_and_duplicate_prices_rejected(self):
        for bids in (list(BIDS), (["99", "2", "x"],), (("99", "NaN", "x"),),
                     (("99", "-1", "x"),), (("99", "1", "x"), ("99.0", "2", "x"))):
            with self.subTest(bids=bids), self.assertRaises(ValueError):
                book(bids=bids)

    def test_explicit_model_units_and_clock_types_required(self):
        for value in (0, -1, True, float("nan"), 1.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                Model(value, 50, "MODELED_EVENT_TIME_NO_RECEIVE_V1")
        with self.assertRaises(ValueError):
            Model(100, 50, "observed_zero_latency")
        with self.assertRaises(ValueError):
            replace(book(), received_ms=10)
        with self.assertRaises(ValueError):
            replace(book(), instrument="BTC-USDT")

    def test_copy_pickle_view_immutability_and_scenario_isolation(self):
        first = gate(); second = gate(); first.observe((book(),)); second.observe((book(),))
        view = first.view(10)
        for clone in (copy.deepcopy(view), pickle.loads(pickle.dumps(view))):
            self.assertEqual(clone, view)
            with self.assertRaises(FrozenInstanceError):
                clone.status = "PASS"
        first.observe((book(2, 20, "update", (("99", "7", "x"),), ()),))
        self.assertEqual(second.view(10), view)
        self.assertEqual(view.bids, BIDS)

    def test_source_digest_path_and_bool_cursor_denied(self):
        for args in (("a" * 63, MEMBER, 1), (SHA, "../book", 1), (SHA, MEMBER, True)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                SourceRef(*args)

    def test_level_cap_never_silently_trims_source(self):
        entries = tuple((str(i), "1", "x") for i in range(1, 20002))
        with self.assertRaisesRegex(ValueError, "BOUNDED_LEVELS"):
            book(bids=entries)
        state = gate()
        state.observe((book(bids=entries[:-1], asks=(("30000", "1", "x"),)),))
        before = state.view(10)
        with self.assertRaisesRegex(ValueError, "BUDGET_EXCEEDED"):
            state.observe((book(2, 20, "update", (entries[-1],), ()),))
        self.assertEqual(state.view(10), before)


if __name__ == "__main__":
    unittest.main()
