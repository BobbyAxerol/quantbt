"""Legacy and newer AG summaries must agree with actual workload and JUnit."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_ready import check_summary_count


class SummaryCountTests(unittest.TestCase):
    def test_both_forms(self):
        for row in (
            {"count": 1},
            {"receipt_count": 1},
            {"count": 1, "receipt_count": 1},
        ):
            check_summary_count(row, 1, "digest")

    def test_no_ambiguous_count(self):
        for row in (
            {},
            {"count": True},
            {"receipt_count": 1.0},
            {"count": 2, "receipt_count": 1},
            {"count": 1, "receipt_count": 0},
        ):
            with self.assertRaises(ValueError):
                check_summary_count(row, 1, "digest")

    def test_optional_junit(self):
        totals = dict(tests=1, passed=1, failures=0, errors=0, skipped=0, failed_ids=[])
        row = dict(receipt_count=1, junit=totals, junit_sha256="bound")
        check_summary_count(row, 1, "bound")
        with self.assertRaises(ValueError):
            check_summary_count(row, 1, "changed")
        for key in totals:
            changed = dict(totals, **{key: ["case"] if key == "failed_ids" else 5})
            with self.assertRaises(ValueError):
                check_summary_count(dict(row, junit=changed), 1, "bound")
