"""Check retained CI distributions against their staged and installed receipts."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import zipfile

from tools.ci_native_identity import native_extension_sha256
from tools.verify_wheels import sha256_file


def verify(
    core_wheel: Path,
    core_sdist: Path,
    native_wheel: Path,
    staged_report: Path,
    native_identity: Path,
    *,
    staged_native: str,
) -> dict[Path, str]:
    paths = dict(core_wheel=core_wheel, core_sdist=core_sdist, native_wheel=native_wheel)
    artifacts = {role: sha256_file(path) for role, path in paths.items()}
    expected_stage = artifacts.copy()
    if staged_native == "separate":
        del expected_stage["native_wheel"]
    staged_bytes = staged_report.read_bytes()
    staged = json.loads(staged_bytes)
    if (not isinstance(staged, dict) or staged.get("schema") != "quantbt-staged-wheel-verification-v1"
            or staged.get("source_hash_parity") is not True):
        raise ValueError("staged verification receipt is missing source parity")
    for role, path in paths.items():
        expected_name = path.name if role in expected_stage else None
        if staged.get(role) != expected_name:
            raise ValueError(f"staged verification receipt has the wrong {role} name or layout")
    recorded = staged.get("artifact_sha256")
    if not isinstance(recorded, dict) or recorded.keys() != expected_stage.keys():
        raise ValueError("staged verification receipt has the wrong artifact roles")
    for role, digest in expected_stage.items():
        if recorded[role] != digest:
            raise ValueError(f"{role} differs from its staged verification receipt")

    identity_bytes = native_identity.read_bytes()
    identity = json.loads(identity_bytes)
    if (not isinstance(identity, dict) or identity.get("schema") != "quantbt.ci.native_wheel_identity.v1"
            or not isinstance(identity.get("wheel"), str) or Path(identity["wheel"]).name != native_wheel.name
            or identity.get("wheel_sha256") != artifacts["native_wheel"]):
        raise ValueError("native_wheel differs from its installed identity receipt")
    with zipfile.ZipFile(native_wheel) as archive:
        if identity.get("extension_sha256") != native_extension_sha256(archive):
            raise ValueError("native extension differs from its installed identity receipt")
    return ({path: artifacts[role] for role, path in paths.items()}
            | {staged_report: sha256(staged_bytes).hexdigest(), native_identity: sha256(identity_bytes).hexdigest()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staged-native", required=True, choices=("included", "separate"))
    for name in ("core-wheel", "core-sdist", "native-wheel", "staged-report", "native-identity"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    try:
        digests = verify(**vars(parser.parse_args()))
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        print(f"CI artifact custody check failed: {error}", file=sys.stderr)
        return 1
    for path, digest in digests.items():
        print(f"{digest}  {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
