"""Reuse exact RECORD/source verification with this grant's distinct paths."""
import argparse
import json

from . import CANDIDATE, LANE, TARGET, WHEELS
from ..dust164_candidate import build_identity, stage, verify_candidate


def verify(*, require_output_seal=True):
    return verify_candidate(receipt_path=CANDIDATE, target=TARGET, wheel_directory=WHEELS,
                            require_output_seal=require_output_seal)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-name", required=True)
    args = parser.parse_args()
    if not args.build_name.replace("-", "").isalnum():
        raise ValueError("explicit immutable build name required")
    candidate = stage(LANE / "commands" / args.build_name / "receipt.json",
        receipt_path=CANDIDATE, target=TARGET, wheel_directory=WHEELS,
        scope="U04_RISK_PRICE_LOCAL_QUALIFICATION_NOT_SEALED_PILOT_OR_RELEASE",
        require_output_seal=True)
    print(json.dumps(candidate, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
