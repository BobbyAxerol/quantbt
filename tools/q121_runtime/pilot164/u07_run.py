"""Explicit entry point for the owner-approved single U07 successor package."""
import sys

from . import u07 as c

TESTS = ("tests/tools/test_u04_u07_native_packet.py", "tests/tools/test_u04_u07_native_oracle.py",
    "tests/tools/test_request164_cases.py", "tests/tools/test_request164_u06.py",
    "tests/tools/test_campaign164_store.py", "tests/tools/test_cold164_packets.py",
    "tests/tools/test_u04_u07_committed.py", "tests/tools/test_u07164_fee_successor.py",
    "tests/tools/test_u07_single_pilot.py")


def main():
    if sys.argv[1:] == ["--init"]:
        from ..owner import runtime_owner
        with runtime_owner(c.ROOT/".maturin/q121-runtime-owner.lock",phase=c.OWNER_PHASE+"-init",command=sys.argv):
            c.init()
        print("PASS one-case source entry sealed; no native import/account")
        return 0
    if sys.argv[1:] == ["--cleanup"]:
        from .cleanup import main as cleanup
        return cleanup(owner=c)
    if sys.argv[1:2] == ["--child"]:
        sys.argv.pop(1)
        from .worker import main as worker
        return worker(owner=c,tests=TESTS)
    from .successor_run import main as monitor
    return monitor(owner=c,child_module="tools.q121_runtime.pilot164.u07_run")


if __name__ == "__main__":
    raise SystemExit(main())
