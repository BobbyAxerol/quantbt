"""Stage 3 configuration of the serial pure owner, never a financial runner.

Importing this module leaves the shared Stage 2 runner untouched. Only a fresh
CLI process binds the Stage 3 lane, grant and custody hooks.
"""
import argparse
import signal
import sys

from . import stage2164_guard as runner
from . import stage2164_native_guard as predecessor
from .owner import runtime_owner

q = runner.q
shared = runner.shared
ROOT = q.ROOT
PARENT = ROOT / ".maturin/q121-16-4/attempt-001"
LANE = PARENT / "stage3-pure"
SCRATCH = PARENT / "scratch/stage3-pure-pytest"
DOCS = ROOT / "docs/upgrades/q121-16-4"
ADMISSION = DOCS / "stage3_pure_admission.json"
PROPOSAL = DOCS / "STAGE3_PURE_PROPOSAL.md"
INVENTORY = DOCS / "STAGE3_PURE_INVENTORY.md"
FAMILIES = ("calendar_spread", "portfolio")
ROLES = ("tests", "preflight")
CHILD_MODULE = "tools.q121_runtime.stage3164_pure"
OWNER_ENV = "Q121_STAGE3_PURE_OWNER"
PREFLIGHT_PASS = "PASS_STAGE3_PURE_REQUEST_SOURCE_ORACLE_PACKET"
LIMITS = dict(maximum_total_seconds=600, maximum_workers=1, numeric_threads=1,
    maximum_rss_bytes=2 * 1024**3, maximum_scratch_bytes=64 * 1024**2,
    maximum_entire_phase_retained_bytes=128 * 1024**2,
    incremental_retained_forecast_bytes=16 * 1024**2)


def validate_grant(grant):
    expected = dict(schema="quantbt.q121164.stage3_pure_admission.v1",
        status="OWNER_APPROVED_CODE_AND_PURE_GATES_ONLY", families=list(FAMILIES),
        allowed_roles=list(ROLES), evidence_root=str(LANE.relative_to(ROOT)),
        scratch_roots=[str(SCRATCH.relative_to(ROOT))])
    if any(grant.get(key) != value for key, value in expected.items()):
        raise ValueError("explicit Stage3 owner grant and exact pure scope required")
    for key, cap in LIMITS.items():
        if type(grant.get(key)) is not int or not 0 < grant[key] <= cap:
            raise ValueError("unapproved Stage3 pure ceiling: " + key)
    for key in ("maximum_native_sessions", "maximum_native_restorations",
                "maximum_network_requests", "maximum_builds"):
        if type(grant.get(key)) is not int or grant[key] != 0:
            raise ValueError("zero native/restore/network/build operations required")
    for key, floor in (("minimum_disk_reserve_bytes", 5 * 1024**3),
                       ("incremental_peak_forecast_bytes", 512 * 1024**2),
                       ("minimum_available_ram_bytes", 512 * 1024**2),
                       ("minimum_free_inodes", 10000)):
        if type(grant.get(key)) is not int or grant[key] < floor:
            raise ValueError("unapproved Stage3 pure resource floor: " + key)
    return grant


def roster():
    folder = shared.safe_path(ROOT / "tests/tools")
    paths = sorted(folder.glob("test_stage3164_*.py"))
    if not paths:
        raise ValueError("nonempty frozen Stage3 roster required")
    affected = folder / "test_stage2164_guard.py"
    if affected.exists() or affected.is_symlink():
        paths.append(affected)
    if any(shared.safe_path(path) != path or not path.is_file() for path in paths):
        raise ValueError("regular exact Stage3 test paths required")
    return sorted(str(path.relative_to(ROOT)) for path in paths)


def source_pins():
    pins = shared.source_pins()
    documents = (ADMISSION, PROPOSAL, INVENTORY,
        DOCS / "stage2_pure_admission.json", DOCS / "STAGE2_PURE_PROPOSAL.md",
        DOCS / "STAGE2_PURE_INVENTORY.md")
    pins.update({str(path.relative_to(ROOT)): q.digest(shared.safe_path(path))
                 for path in documents})
    return pins


def custody(*, require_absent_native_staging=True):
    if type(require_absent_native_staging) is not bool:
        raise ValueError("explicit boolean native staging custody policy required")
    result = predecessor.financial_custody()
    lane = PARENT / "stage2-native"
    paths = sorted((lane / "native-session-intents").glob("*.json"))
    if [path.name for path in paths] != [f"{i:02}.json" for i in range(1, 9)]:
        raise ValueError("eight previous Stage2 intents must remain intact")
    intents = {path.name: q.digest(shared.safe_path(path)) for path in paths}
    cold_path = lane / "commands/readback-final-01/cold.json"
    cold = shared.read_json(cold_path)
    receipt = shared.read_json(cold_path.with_name("receipt.json"))
    metadata_path = lane / "metadata-02/receipt.json"
    metadata = shared.read_json(metadata_path)
    if (cold.get("status") != predecessor.READBACK_PASS
        or receipt.get("status") != "PASS"
        or receipt.get("output_sha256", {}).get("cold.json") != q.digest(cold_path)
        or receipt.get("native_intents") != intents
        or metadata.get("status") != "PASS_BOUNDED_STAGE2_LOCAL_CLOSEOUT"
        or metadata.get("cold_witness_sha256") != q.digest(cold_path)
        or metadata.get("native_sessions_spent") != 8
        or metadata.get("full_cold_cases") != 8
        or metadata.get("cold_output_pins") != len(cold.get("pins", {}))):
        raise ValueError("passing Stage2 native cold witness and metadata02 required")
    for name, sha in cold["pins"].items():
        if q.digest(shared.safe_path(ROOT / name)) != sha:
            raise ValueError("previous Stage2 cold output changed: " + name)
    for name, sha in metadata.get("documents", {}).items():
        if q.digest(shared.safe_path(ROOT / name)) != sha:
            raise ValueError("previous Stage2 disposition changed: " + name)
    for name in ("stage2_native_recovery.json", "stage2_native_recovery_v2.json"):
        path = DOCS / name
        if str(path.relative_to(ROOT)) not in metadata.get("documents", {}):
            raise ValueError("sealed Stage2 recovery authority required")
        authority = shared.read_json(path)
        for field in ("protected_pins", "protected_prior_reconciliation_pins"):
            for relative, sha in authority.get(field, {}).items():
                if q.digest(shared.safe_path(ROOT / relative)) != sha:
                    raise ValueError("retained Stage2 failure changed: " + relative)
    # Preserve failed/reconciled commands as well as the successful cold packets.
    files = []
    for path in sorted(lane.rglob("*")):
        shared.safe_path(path)
        if path.is_file():
            files.append(path)
        elif not path.is_dir():
            raise ValueError("irregular predecessor evidence: " + str(path))
    result["stage2-native"] = {str(path.relative_to(ROOT)): q.digest(path) for path in files}
    result["stage2-native-output"] = cold["pins"]
    result["stage2-native-intents"] = {str(path.relative_to(ROOT)): intents[path.name] for path in paths}
    result["stage2-native-metadata02"] = {str(metadata_path.relative_to(ROOT)): q.digest(metadata_path)}
    for path in (PARENT / "scratch/observation-v2-import",
                 PARENT / "scratch/stage2-native-pytest",
                 ROOT / ".maturin/q121-16-3/attempt-001/scratch/native-import-v5"):
        if path == PARENT / "scratch/observation-v2-import" and not require_absent_native_staging:
            shared.safe_path(path)
            continue
        if path.exists() or path.is_symlink():
            raise ValueError("previous native staging must remain absent")
    return result


def bindings():
    return dict(ROOT=ROOT, PARENT=PARENT, LANE=LANE, SCRATCH=SCRATCH,
        ADMISSION=ADMISSION, PROPOSAL=PROPOSAL, INVENTORY=INVENTORY,
        ROLES=ROLES, LIMITS=LIMITS, CHILD_MODULE=CHILD_MODULE, OWNER_ENV=OWNER_ENV,
        PREFLIGHT_PASS=PREFLIGHT_PASS, validate_grant=validate_grant,
        roster=roster, source_pins=source_pins, custody=custody)


def configure():
    """Bind shared execution only in the fresh Stage 3 CLI process."""
    for name, value in bindings().items():
        setattr(runner, name, value)
    return runner


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--role", choices=ROLES, required=True)
    args = parser.parse_args()
    if not args.name.isascii() or not args.name.replace("-", "").isalnum():
        raise ValueError("safe fresh command name required")
    configure()
    def interrupted(_number, _frame):
        raise InterruptedError("Stage3 pure owner interrupted")
    previous = signal.signal(signal.SIGTERM, interrupted)
    try:
        with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock",
                phase="q121-16-4-stage3-pure", command=sys.argv, inherit_to_child=True) as owner:
            return runner.run(args, owner["lock_fd"])
    finally:
        signal.signal(signal.SIGTERM, previous)


if __name__ == "__main__":
    raise SystemExit(main())
