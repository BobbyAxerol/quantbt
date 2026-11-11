"""Exact native trade notation and byte-only prefix recovery on synthetic files."""
from decimal import localcontext
from io import BytesIO
from pathlib import Path
import tarfile
import tempfile
import unittest

from tools.q121_runtime.l2day165.archives import ArchiveError, DecodeBudget
from tools.q121_runtime.l2day165.decode import trade_decimal, trade_row
from tools.q121_runtime.l2day165.recover import verify_book_prefix


def source(path, body=b"first\nsecond\nthird\n"):
    with tarfile.open(path, "w:gz") as archive:
        info = tarfile.TarInfo("book.data"); info.size = len(body)
        archive.addfile(info, BytesIO(body))


class TradeRecoveryTests(unittest.TestCase):
    def test_scientific_quantity_is_exact_and_context_independent(self):
        with localcontext() as context:
            context.prec = 2
            self.assertEqual(trade_decimal("1e-06").as_integer_ratio(), (1, 1000000))
            self.assertEqual(trade_decimal("1.25E-5").as_integer_ratio(), (1, 80000))

    def test_source_scientific_row_uses_same_clock_identity_and_side(self):
        raw = b"ETH-USDT,890375460,buy,2300.27,1e-06,1793721601317,0\r\n"
        self.assertEqual(trade_row(raw), (890375460, 1793721601317, "buy"))

    def test_nonpositive_nonfinite_and_unbounded_exponents_stay_invalid(self):
        for text in ("0", "-1e-6", "NaN", "Infinity", "1e999", "1_000", " 1e-6", "1e"):
            with self.subTest(text=text), self.assertRaises(ValueError): trade_decimal(text)

    def test_prefix_comparison_reuses_bytes_without_parsing_or_state_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "book.tar.gz"; source(path)
            self.assertEqual(verify_book_prefix(path, {("book.data", 1): b"first\n", ("book.data", 2): b"second\n"}, DecodeBudget(100000)), 2)

    def test_changed_source_row_is_not_accepted_by_saved_summary(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "book.tar.gz"; source(path)
            with self.assertRaisesRegex(ValueError, "DIFFERS_FROM_SOURCE"):
                verify_book_prefix(path, {("book.data", 1): b"changed\n"}, DecodeBudget(100000))

    def test_missing_row_and_empty_witness_are_not_prefix_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "book.tar.gz"; source(path)
            with self.assertRaisesRegex(ValueError, "NOT_FOUND"):
                verify_book_prefix(path, {("book.data", 99): b"missing\n"}, DecodeBudget(100000))
            with self.assertRaisesRegex(ValueError, "NO_SAVED"):
                verify_book_prefix(path, {}, DecodeBudget(100000))

    def test_recovery_has_no_free_decompression_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "book.tar.gz"; source(path)
            budget = DecodeBudget(512)
            with self.assertRaises(ArchiveError):
                verify_book_prefix(path, {("book.data", 1): b"first\n"}, budget)
            self.assertLessEqual(budget.used, budget.limit)


if __name__ == "__main__":
    unittest.main()
