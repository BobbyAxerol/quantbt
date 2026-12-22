"""Small offline contract checks for the rolling AG status reader."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import watch_next_handoffs as monitor


class MonitorTests(unittest.TestCase):
    def test_range_endpoints_and_default(self):
        self.assertEqual(monitor.selected(376, 410), monitor.ROUNDS)
        self.assertEqual(list(monitor.selected(535, 545)), list(range(535, 546)))
        for pair in [(0, 1), (10, 9), (1, 101)]:
            with self.assertRaises(ValueError):
                monitor.selected(*pair)

    def test_same_file_not_double_counted_and_drift_requires_review(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rounds = monitor.selected(535, 535)
            status = monitor.scan(root, {}, rounds)
            self.assertEqual(status["changes"], [])
            attempt = root / ".maturin/ag-audit/r535/attempt-001"
            attempt.mkdir(parents=True)
            (attempt / "direct.exit").touch()
            status = monitor.scan(root, status, rounds)
            self.assertEqual(status["rounds"]["535"]["status"], "UNSEALED")
            status = monitor.scan(root, status, rounds)
            self.assertEqual(len(status["changes"]), 1)
            # A manifest by itself cannot establish a successful handoff.
            (attempt / "sha256sums.txt").touch()
            status = monitor.scan(root, status, rounds)
            self.assertEqual(status["changes"][-1]["status"], "REVIEW")

    def test_completed_group_uses_its_own_file(self):
        with tempfile.TemporaryDirectory() as directory:
            board = Path(directory)
            old = board / "CODEX_STATUS_AG376_410.json"
            old.write_text("untouched")
            with patch.object(
                monitor, "inspect", return_value={"status": "PRELIMINARY"}
            ):
                monitor.watch(board, board, monitor.selected(535, 545))
            data = json.loads((board / "CODEX_STATUS_AG535_545.json").read_text())
            self.assertEqual(data["monitor"], "ALL_SUBMITTED")
            self.assertEqual(len(data["rounds"]), 11)
            self.assertEqual(old.read_text(), "untouched")
            self.assertFalse(list(board.glob("*.tmp")))


if __name__ == "__main__":
    unittest.main()
