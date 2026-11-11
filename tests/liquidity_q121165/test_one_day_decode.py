"""Independent tiny source contracts, without native or ignored archive inputs."""
from copy import deepcopy
import gzip
import json
from pathlib import Path
import tempfile
import unittest

from tools.q121_runtime.l2day165.archives import DecodeBudget
from tools.q121_runtime.l2day165.book import BookScan, epoch_ms
from tools.q121_runtime.l2day165.decode import RetentionBudget, SliceWriter, trade_row

START = 1793750400000


def message(at, action="snapshot", asks=None, bids=None, **extra):
    return json.dumps({"instId": "ETH-USDT", "action": action, "ts": str(at),
                       "asks": asks if asks is not None else [["101", "3", "1"]],
                       "bids": bids if bids is not None else [["99", "2", "1"]], **extra}).encode()


class OneDayDecodeTests(unittest.TestCase):
    def test_native_milliseconds_are_not_guessed_or_shifted(self):
        self.assertEqual(epoch_ms(str(START)), START)
        for value in (START, str(START * 1000), str(START // 1000), "not-a-clock"):
            with self.subTest(value=value), self.assertRaises(ValueError): epoch_ms(value)

    def test_snapshot_and_absolute_update_zero_delete(self):
        scan = BookScan(); scan.add(message(START), "m", 1)
        scan.add(message(START + 10, "update", [["101", "0", "0"], ["102", "4", "1"]], []), "m", 2)
        self.assertEqual(scan.bootstrap(START + 10)["asks"], [["102", "4", "1"]])
        self.assertEqual(scan.sides["bids"][__import__('decimal').Decimal("99")], ["99", "2", "1"])

    def test_future_suffix_cannot_mutate_a_saved_bootstrap(self):
        scan = BookScan(); scan.add(message(START), "m", 1)
        before = scan.bootstrap(START); frozen = deepcopy(before)
        scan.add(message(START + 10, "update", [["101", "7", "4"]], []), "m", 2)
        self.assertEqual(before, frozen)
        with self.assertRaises(ValueError): scan.bootstrap(START)

    def test_midnight_plus_three_ms_is_not_opening_bootstrap(self):
        scan = BookScan()
        self.assertTrue(scan.bootstrap(START)["missing_bootstrap"])
        scan.add(message(START + 3), "m", 1)
        with self.assertRaises(ValueError): scan.bootstrap(START)

    def test_missing_sequence_is_not_synthesized_from_rows_or_time(self):
        scan = BookScan(); scan.add(message(START), "m", 1)
        scan.add(message(START + 10, "update", [], []), "m", 2)
        self.assertEqual(scan.summary()["sequence_status"], "SOURCE_SEQUENCE_NOT_PROVIDED")
        self.assertEqual(scan.summary()["missing_sequence_rows"], 2)

    def test_explicit_sequence_chain_does_not_require_plus_one(self):
        scan = BookScan(); scan.add(message(START, seqId=10, prevSeqId=-1), "m", 1)
        scan.add(message(START + 10, "update", [], [], seqId=100, prevSeqId=10), "m", 2)
        self.assertEqual(scan.summary()["sequence_gaps_observable"], 0)
        scan.add(message(START + 20, "update", [], [], seqId=110, prevSeqId=105), "m", 3)
        self.assertEqual(scan.summary()["sequence_gaps_observable"], 1)

    def test_source_price_alias_and_invalid_native_amount_are_rejected(self):
        for asks in ([["101", "1", "1"], ["101.0", "2", "1"]], [["101", "-1", "1"]], [["NaN", "1", "1"]]):
            with self.subTest(asks=asks), self.assertRaises(ValueError): BookScan().add(message(START, asks=asks), "m", 1)

    def test_timestamp_regression_remains_visible(self):
        scan = BookScan(); scan.add(message(START + 20), "m", 1)
        scan.add(message(START + 10, "update", [], []), "m", 2)
        self.assertEqual(scan.summary()["timestamp_regressions"], 1)

    def test_native_trade_side_and_quantity_survive_without_fee_or_aggressor_guess(self):
        self.assertEqual(trade_row(f"ETH-USDT,123,buy,100,0.1,{START},0\r\n".encode()), (123, START, "buy"))
        for row in (f"BTC-USDT,123,buy,100,0.1,{START},0", f"ETH-USDT,123,unknown,100,0.1,{START},0", f"ETH-USDT,123,buy,100,-1,{START},0"):
            with self.subTest(row=row), self.assertRaises(ValueError): trade_row(row.encode())

    def test_lossless_rows_readback_preserves_crlf_and_ordinals(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rows.gz"; writer = SliceWriter(path, RetentionBudget(10000))
            writer.add("source.csv", 2, b"original,row\r\n"); writer.close()
            result = writer.verify(DecodeBudget(10000)); self.assertEqual(result["rows"], 1)
            with gzip.open(path, "rt") as stream: value = json.loads(stream.readline())
            self.assertEqual(value, {"member": "source.csv", "row": 2, "raw": "original,row\r\n"})

    def test_normalized_output_budget_cannot_be_overrun(self):
        with tempfile.TemporaryDirectory() as directory:
            budget = RetentionBudget(5)
            with self.assertRaises(ValueError):
                SliceWriter(Path(directory) / "rows.gz", budget)
            self.assertLessEqual(budget.used, 5)


if __name__ == "__main__":
    unittest.main()
