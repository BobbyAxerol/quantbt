"""Configure the existing host cleanup/readback for the Stage 3 pure lane."""
import argparse
import json
import sys

from . import stage2164_closeout as shared
from . import stage3164_guard as gate
from .owner import runtime_owner

READBACK_PASS = "PASS_STAGE3_PURE_LOCAL_NOT_FINANCIAL"


def configure():
    gate.configure()
    shared.gate = gate.runner
    shared.READBACK_PASS = READBACK_PASS


def _require_configuration():
    if (shared.gate is not gate.runner or shared.gate.LANE != gate.LANE
        or shared.gate.OWNER_ENV != gate.OWNER_ENV or shared.READBACK_PASS != READBACK_PASS):
        raise ValueError("explicit fresh Stage3 closeout configuration required")


def cleanup():
    _require_configuration()
    return shared.cleanup()


def readback():
    _require_configuration()
    return shared.readback()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--action", choices=("cleanup", "readback"), required=True)
    args = parser.parse_args()
    configure()
    with runtime_owner(gate.ROOT / ".maturin/q121-runtime-owner.lock",
            phase="q121-16-4-stage3-pure-closeout", command=sys.argv):
        result = cleanup() if args.action == "cleanup" else readback()
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"].startswith("PASS_") else 1


if __name__ == "__main__":
    raise SystemExit(main())
