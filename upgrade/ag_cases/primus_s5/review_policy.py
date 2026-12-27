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
    != "01deb4c82b7f9fba8ce05658e68654c47250157ac58a59a20f3e514e3cacd3d2"
):
    raise RuntimeError("These probes require the pinned S5 helper")
a = ModuleType("primus_s5")
exec(compile(source, str(helper), "exec"), a.__dict__)

G = a.GIB
host = (1, 2, 3, 4, (("allocstall_normal", 0),))


class S5(unittest.TestCase):
    def guard(
        self, spare=4 * G, main=True, extra=None, lane="check", short=45, change=False
    ):
        before, after = {}, {}
        if main:
            before["main"] = (12, 0, 15)
            after["main"] = (15, 0, 100015)
        if extra:
            before[extra] = (3, 0, 1)
            after[extra] = (3 + int(change), 0, 100001)
        with (
            patch.object(
                Path, "read_text", return_value=f"full avg10={short} avg60=45"
            ),
            patch.object(
                a,
                "pressure_snapshot",
                side_effect=[(host, 100, before), (host, 100100, after)],
            ),
            patch.object(a.time, "sleep"),
        ):
            return a.pressure_guard(lane, spare)

    def test_boundary(self):
        self.assertTrue(self.guard())
        self.assertRaises(a.Busy, self.guard, 4 * G - 1)

    def test_medium(self):
        self.assertTrue(self.guard(short=3))
        self.assertRaises(a.Busy, self.guard, main=False, short=3)

    def test_quiet_second(self):
        self.assertTrue(self.guard(extra="quick"))

    def test_double_pressure(self):
        self.assertRaises(a.Busy, self.guard, extra="probe", change=True)

    def test_not_main(self):
        self.assertRaises(a.Busy, self.guard, main=False, extra="probe", change=True)

    def test_busy(self):
        self.assertRaises(a.Busy, self.guard, extra="check")

    def test_main_no_change(self):
        self.assertRaises(a.Busy, self.guard, lane="main")

    def test_recheck(self):
        with (
            patch.object(a, "validate"),
            patch.object(a, "read_lane", return_value="check"),
            patch.object(a, "waiters", return_value=[]),
            patch.object(
                a,
                "counters",
                return_value={"MemTotal:": 31 * 1024**2, "MemAvailable:": 14 * 1024**2},
            ),
            patch.object(a, "capacity", side_effect=[5 * G, 4 * G - 1]) as budget,
            patch.object(a, "pressure_guard", return_value=True),
            patch.object(a.subprocess, "run") as launch,
        ):
            self.assertRaisesRegex(a.Busy, "spare fell", a.attach, 123, "123")
            self.assertEqual(budget.call_count, 2)
            launch.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
