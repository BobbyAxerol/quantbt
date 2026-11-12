"""Reuse explicit RECORD/source primitives without historical lane globals."""
import json

from ..dust164_candidate import stage, verify_candidate
from ..qualify import digest
from .context import CONTEXT, ROOT


def verify():
    value = verify_candidate(receipt_path=CONTEXT.candidate, target=CONTEXT.roots[1],
        wheel_directory=CONTEXT.wheels, require_output_seal=True)
    wheel = ROOT / value["wheel"]
    if wheel.stat().st_size > 4 * 1024**2:
        raise ValueError("sealed wheel exceeds artifact admission")
    actual = {str(p.relative_to(CONTEXT.roots[1])) for p in CONTEXT.roots[1].rglob("*") if p.is_file()}
    if actual != set(value["files"]):
        raise ValueError("unexpected staged members")
    for name, expected in value["files"].items():
        if digest(CONTEXT.roots[1] / name) != expected:
            raise ValueError("staged identity changed")
    return value


def main():
    build = CONTEXT.lane / "commands/native-build/receipt.json"
    value = stage(build, receipt_path=CONTEXT.candidate, target=CONTEXT.roots[1],
        wheel_directory=CONTEXT.wheels, require_output_seal=True,
        scope="Q121_16_5_SYNTHETIC_FX_LOCAL_NOT_MARKET_OR_RELEASE")
    verify()
    print(json.dumps(value, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
