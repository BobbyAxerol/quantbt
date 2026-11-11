"""Timestamp batching and independent public-trade visibility, without fills."""
from dataclasses import replace
import random
import sys
import tempfile
from pathlib import Path
import unittest

from tools.q121_runtime.rowprofile165.frontier import PublicTrade, TimestampGroups, display_frontier, joint_frontier
from test_row_order_contract import ASKS, BIDS, book, gate, ref


def trade(stamp=10, identity=1):
    return PublicTrade(ref(identity), stamp, identity, "100", "1e-06", "buy", "0")


class FrontierTests(unittest.TestCase):
    def test_incomplete_group_withheld_across_chunks(self):
        groups = TimestampGroups()
        self.assertEqual(groups.push(book()), ())
        self.assertEqual(groups.push(book(2, 10, "update")), ())
        closed = groups.push(book(3, 20, "update"))
        self.assertEqual(tuple(row.ref.row for row in closed), (1, 2))
        self.assertEqual({row.event_ms for row in closed}, {10})

    def test_closing_boundary_not_added_to_group(self):
        groups = TimestampGroups(); groups.push(book())
        closed = groups.close_before(11)
        self.assertEqual(closed, (book(),))
        with self.assertRaisesRegex(ValueError, "NOT_ESTABLISHED"):
            groups.close_before(11)

    def test_equal_or_earlier_closure_does_not_flush_pending(self):
        groups = TimestampGroups(); groups.push(book())
        for stamp in (9, 10):
            with self.assertRaises(ValueError):
                groups.close_before(stamp)
        self.assertEqual(groups.close_before(11), (book(),))

    def test_regression_rejected_without_losing_pending(self):
        groups = TimestampGroups(); groups.push(book())
        with self.assertRaisesRegex(ValueError, "REGRESSION"):
            groups.push(book(2, 9))
        self.assertEqual(groups.close_before(11), (book(),))

    def test_batch_limit_is_bounded_without_partial_emission(self):
        groups = TimestampGroups()
        for i in range(4096):
            self.assertEqual(groups.push(book(i + 1)), ())
        with self.assertRaisesRegex(ValueError, "BUDGET"):
            groups.push(book(4097))
        with self.assertRaisesRegex(ValueError, "POISONED"):
            groups.close_before(11)
        with self.assertRaisesRegex(ValueError, "POISONED"):
            groups.push(book(4098, 20))

    def test_trade_at_same_timestamp_is_display_not_book_mutation(self):
        state = gate(); state.observe((book(),)); before = state.view(10)
        display = display_frontier((trade(),), 10)
        self.assertEqual(display["joint_book_trade_order"], "UNRESOLVED")
        self.assertEqual(display["book_mutations"], 0)
        self.assertIsNone(display["own_fills"])
        self.assertEqual(state.view(10), before)
        self.assertEqual(display["trades"][0].size, "1e-06")

    def test_future_trade_changes_do_not_change_past_frontier(self):
        original = display_frontier((trade(), trade(11, 2)), 10)
        changed = display_frontier((trade(), replace(trade(12, 3), size="999")), 10)
        self.assertEqual(original, changed)
        self.assertEqual(display_frontier((trade(11),), 10)["trades"], ())

    def test_permitted_trade_order_is_not_silently_sorted(self):
        for rows in ((trade(10, 2), trade(9, 3)), (trade(10, 2), trade(10, 1))):
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, "PREFIX_ORDER"):
                display_frontier(rows, 10)

    def test_future_book_values_do_not_change_prior_output(self):
        rng = random.Random(731)
        state = gate(); state.observe((book(),)); sealed = state.view(10)
        for i in range(2, 34):
            state.observe((book(i, 10 + i, "update", (("99", str(rng.randint(1, 1000)), "x"),), ASKS),))
        self.assertEqual(sealed.bids, BIDS)
        self.assertEqual(sealed.asks, ASKS)
        with self.assertRaisesRegex(ValueError, "FUTURE"):
            state.view(10)

    def test_interleavings_do_not_assert_joint_order_or_fill(self):
        results = []
        for ordering in (("book", "trade"), ("trade", "book")):
            state = gate(); display = None
            for kind in ordering:
                if kind == "book":
                    state.observe((book(),))
                else:
                    display = display_frontier((trade(),), 10)
            results.append((state.view(10), display))
        self.assertEqual(results[0], results[1])

    def test_empty_group_and_mutable_trade_container_rejected(self):
        with self.assertRaises(ValueError):
            gate().observe(())
        with self.assertRaises(ValueError):
            display_frontier([trade()], 10)

    def test_closed_group_cannot_be_reintroduced_after_flush(self):
        groups = TimestampGroups(); groups.push(book()); groups.close_before(11)
        with self.assertRaisesRegex(ValueError, "ALREADY_CLOSED"):
            groups.push(book(2, 10))

    def test_explicit_closure_watermark_rejects_backdated_rows(self):
        groups = TimestampGroups(); groups.push(book()); groups.close_before(20)
        with self.assertRaisesRegex(ValueError, "ALREADY_CLOSED"):
            groups.push(book(2, 15))
        self.assertEqual(groups.push(book(2, 20)), ())

    def test_backdated_trade_beyond_future_boundary_is_not_selected(self):
        report = display_frontier((trade(10, 1), trade(20, 2), trade(10, 3)), 10)
        self.assertEqual(report["trades"], (trade(10, 1),))

    def test_joint_decision_waits_for_both_stream_closures(self):
        state = gate(); state.observe((book(),)); view = state.view(10)
        for book_close, trade_close in ((9, 10), (10, 9)):
            with self.subTest(clocks=(book_close, trade_close)), self.assertRaisesRegex(ValueError, "NOT_CLOSED"):
                joint_frontier(view, (trade(),), book_closed_through_ms=book_close,
                               trades_closed_through_ms=trade_close)
        result = joint_frontier(view, (trade(), trade(11, 2)),
                                book_closed_through_ms=10, trades_closed_through_ms=10)
        self.assertTrue(result["both_streams_closed"])
        self.assertEqual(result["public_trades"]["trades"], (trade(),))
        self.assertEqual(result["joint_order"], "UNRESOLVED_NOT_A_MATCHING_PROFILE")

    def test_worker_denies_native_import_audit_without_loading_native(self):
        from tools.q121_runtime.rowprofile165.worker import install_guard
        install_guard()
        with self.assertRaisesRegex(RuntimeError, "CORE_NATIVE_IMPORT_FORBIDDEN"):
            sys.audit("import", "quantbt_native", None, None, None, None)
        self.assertFalse(any(name.startswith(("quantbt", "_quantbt_native")) for name in sys.modules))

    def test_worker_denies_network_and_extra_process_audits(self):
        from tools.q121_runtime.rowprofile165.worker import install_guard
        install_guard()
        for event in ("socket.connect", "socket.getaddrinfo", "socket.sendto", "socket.__new__",
                      "subprocess.Popen", "os.system", "os.posix_spawn", "os.exec", "os.fork", "ctypes.dlopen"):
            with self.subTest(event=event), self.assertRaisesRegex(RuntimeError, "FORBIDDEN"):
                sys.audit(event)

    def test_added_file_with_no_tests_rejected_before_import(self):
        from tools.q121_runtime.rowprofile165.control import executable_inventory, verify_entry
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            folder = root / "tests/liquidity_q121165"; folder.mkdir(parents=True)
            entry = {"executable_inventory": executable_inventory(root), "pins": {}}
            verify_entry(root, entry)
            path = folder / "test_row_order_extra.py"
            path.write_text("raise RuntimeError('must never be imported')\n")
            with self.assertRaisesRegex(ValueError, "INVENTORY_CHANGED"):
                verify_entry(root, entry)

    def test_changed_sealed_bytes_rejected_without_import(self):
        from tools.q121_runtime.rowprofile165.control import digest, executable_inventory, verify_entry
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            path = root / "tests/liquidity_q121165/test_row_order_fixture.py"
            path.parent.mkdir(parents=True)
            path.write_text("original = True\n")
            entry = {"executable_inventory": executable_inventory(root),
                     "pins": {str(path.relative_to(root)): digest(path)}}
            verify_entry(root, entry)
            path.write_text("original = False\n")
            with self.assertRaisesRegex(ValueError, "SEALED_INPUT_CHANGED"):
                verify_entry(root, entry)


if __name__ == "__main__":
    unittest.main()
