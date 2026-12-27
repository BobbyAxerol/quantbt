import json
from pathlib import Path
import hashlib
from types import ModuleType
import unittest
from unittest.mock import patch

# Offline policy tests. No attachment or job submission.
helper = Path("/usr/local/lib/primus-build/attach.py")
source = helper.read_bytes()
if (
    hashlib.sha256(source).hexdigest()
    != "3390032e8e742be65c30196f47c3b674f069a7d39ab3d559bd34749c0178d57e"
):
    raise RuntimeError("These probes require the pinned S4 helper")
a = ModuleType("primus_s4")
exec(compile(source, str(helper), "exec"), a.__dict__)

G = a.GIB
host = (1, 2, 3, 4, (("allocstall_normal", 0),))
before = (host, 100, {"main": (11, 0, 500), "check": (2, 1, 500)})
after = (host, 150100, {"main": (12, 0, 150500), "check": (2, 1, 500)})


class S4(unittest.TestCase):
    def guard(self, lane, spare=2 * G, second=after):
        with (
            patch.object(Path, "read_text", return_value="full avg10=41.70 avg60=41.0"),
            patch.object(a, "pressure_snapshot", side_effect=(before, second)),
            patch.object(a.time, "sleep"),
        ):
            return a.pressure_guard(lane, spare)

    def test_host_sample(self):
        rows = [
            json.loads(line)
            for line in Path(__file__)
            .with_name("sample-before.jsonl")
            .read_text()
            .splitlines()
        ]
        self.assertEqual(len(rows), 3)
        for row in rows:
            self.assertTrue(a.local_only(row["before"], row["after"]))
            self.assertGreater(min(row["spare"].values()), 2 * G)

    def test_only_small_profiles(self):
        for lane in ("probe", "quick"):
            self.assertTrue(self.guard(lane))
        for lane in ("main", "check", "other"):
            self.assertRaises(a.Busy, self.guard, lane, 10 * G)

    def test_one_byte_short(self):
        self.assertRaises(a.Busy, self.guard, "quick", 2 * G - 1)

    def test_reclaim_or_oom(self):
        for i in range(len(host)):
            change = list(host)
            change[i] = 42
            self.assertRaises(
                a.Busy, self.guard, "probe", 4 * G, (tuple(change), *after[1:])
            )

    def test_no_local_high(self):
        self.assertRaises(a.Busy, self.guard, "quick", 2 * G, before)

    def test_two_slices_cannot_add_simultaneous_stalls(self):
        x = (host, 150100, {"main": (12, 0, 90500), "check": (3, 1, 90500)})
        self.assertFalse(a.local_only(before, x))

    def test_insufficient_local_duration(self):
        for us in (0, 1, 49999, 149999):
            self.assertFalse(
                a.local_only(
                    before, (host, 150100, dict(after[2], main=(12, 0, 500 + us)))
                )
            )
        self.assertFalse(
            a.local_only(before, (host, 100, dict(after[2], main=(12, 0, 50499))))
        )

    def test_hard_cap_hit_or_reset(self):
        for node in ((3, 2, 500), (3, 0, 500), (1, 1, 500), (2, 1, 499)):
            self.assertFalse(
                a.local_only(before, (host, 150100, dict(after[2], check=node)))
            )

    def test_scope_exits(self):
        self.assertFalse(
            a.local_only(before, (host, 150100, {"main": after[2]["main"]}))
        )

    def test_stale_total(self):
        self.assertFalse(a.local_only(before, (host, 99, after[2])))

    def test_incomplete(self):
        for exc in (FileNotFoundError(), KeyError(), ValueError(), StopIteration()):
            self.assertRaises(a.Busy, self.guard, "probe", 3 * G, exc)

    def test_sample_oom(self):
        def counters(p):
            if p.name == "vmstat":
                return dict(
                    oom_kill=0,
                    pgscan_direct=0,
                    pgscan_kswapd=0,
                    pgscan_direct_throttle=0,
                )
            return {"oom": 1, "oom_kill": 0}

        with (
            patch.object(a, "counters", side_effect=counters),
            patch.object(a, "populated", return_value=True),
            patch.object(Path, "exists", return_value=True),
        ):
            self.assertRaises(a.Busy, a.pressure_snapshot)

    def test_budget_rechecked_before_attach(self):
        with (
            patch.object(a, "validate"),
            patch.object(a, "read_lane", return_value="probe"),
            patch.object(a, "waiters", return_value=[]),
            patch.object(
                a,
                "counters",
                return_value={"MemTotal:": 31 * 1024**2, "MemAvailable:": 14 * 1024**2},
            ),
            patch.object(a, "capacity", side_effect=(4 * G, 2 * G - 1)) as budget,
            patch.object(a, "pressure_guard", return_value=True),
            patch.object(a.subprocess, "run") as launch,
        ):
            self.assertRaisesRegex(a.Busy, "spare fell", a.attach, 123, "123")
            self.assertEqual(budget.call_count, 2)
            launch.assert_not_called()

    def test_fifo_first(self):
        with (
            patch.object(a, "validate"),
            patch.object(a, "read_lane", return_value="probe"),
            patch.object(a, "waiters", return_value=[((1, 1), "probe")]),
            patch.object(a, "pressure_guard") as guard,
        ):
            self.assertRaisesRegex(a.Busy, "FIFO", a.attach, 2, "2")
            guard.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
