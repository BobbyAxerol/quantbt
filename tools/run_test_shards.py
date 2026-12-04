#!/usr/bin/env python3
"""Run QuantBT tests in isolated pytest processes to bound peak RSS.

Numba, pandas, plotting, and optional backend imports retain memory for the
life of a pytest process. This release helper keeps test selection explicit but
starts a fresh interpreter after each bounded shard. It does not alter test
order inside a shard or production package behavior.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import Iterable


PROJECT_ROOT = Path(__file__).resolve().parents[1]
TEST_ROOT = PROJECT_ROOT / "tests"
REAL_DATA_TESTS = {"test_real.py", "test_real_endpoints.py"}
GRID_EXTERNAL_TESTS = {
    "test_phase47a_grid_adapter.py",
    "test_phase47c_grid_parity.py",
    "test_phase47d_grid_optimizer.py",
}
SINGLE_THREAD_PARENT_TESTS = {"meta_selection/test_pre04_public.py"}
HOST_PID_VIEW_TESTS = {"test_mode5_research_jobs.py"}
# These bounded capture suites require a fresh interpreter without Numba JIT.
CHRONOLOGY_CAPTURE_TESTS = {
    "q12116/test_event_chronology_owner.py",
    "q12116/test_event_chronology_public.py",
}
# These source-only suites change process-wide import state or policy.
SOURCE_NAMESPACE_TESTS = {
    # The sealed row-profile worker applies an irreversible process audit hook.
    "liquidity_q121165/test_row_order_frontier.py",
    "q12116/test_carry167_actual_public_types.py",
    "q12116/test_carry167_field_metadata_declaration.py",
    "q12116/test_carry167_full_preparation.py",
    "q12116/test_carry167_metadata_field_chunks.py",
    "q12116/test_carry167_native_reference.py",
    "q12116/test_carry167_preparation_recovery.py",
    "q12116/test_carry167_roles.py",
    "q12116/test_carry167_score_supplement.py",
    "q12116/test_carry167_study_capture.py",
    "q12116/test_carry167_study_provenance.py",
    "q12116/test_carry167_whole_metadata.py",
    "q12116/test_joint166_full_inputs.py",
    "q12116/test_joint_funding_inputs.py",
    "q12116/test_legacy167_target_public_controls.py",
}


def _chunks(values: list[Path], size: int) -> Iterable[list[Path]]:
    for start in range(0, len(values), size):
        yield values[start : start + size]


def _collect(profile: str) -> list[list[Path]]:
    files = sorted(TEST_ROOT.rglob("test_*.py"))
    files = [path for path in files if path.name not in REAL_DATA_TESTS]
    if profile == "ci-core":
        files = [
            path
            for path in files
            if "native_event" not in path.parts and path.name not in GRID_EXTERNAL_TESTS
        ]
    elif profile == "release":
        # These integration tests load a private, out-of-tree alpha fixture.
        # They belong to the local Grid validation workflow, not a wheel gate
        # that must be reproducible on a public GitHub runner.
        files = [path for path in files if path.name not in GRID_EXTERNAL_TESTS]
    elif profile == "native":
        files = [path for path in files if "native_event" in path.parts]
    else:  # pragma: no cover - argparse guards this
        raise ValueError(f"unsupported profile={profile!r}")

    grouped: dict[str, list[Path]] = {"core": [], "options": [], "native": []}
    for path in files:
        if "native_event" in path.parts:
            grouped["native"].append(path)
        elif "options" in path.parts:
            grouped["options"].append(path)
        else:
            grouped["core"].append(path)
    groups: list[list[Path]] = []
    singleton_tests = (
        SINGLE_THREAD_PARENT_TESTS | HOST_PID_VIEW_TESTS | SOURCE_NAMESPACE_TESTS | CHRONOLOGY_CAPTURE_TESTS
    )
    for name in ("core", "options", "native"):
        current: list[Path] = []
        for path in grouped[name]:
            if path.relative_to(TEST_ROOT).as_posix() in singleton_tests:
                if current:
                    groups.append(current)
                    current = []
                groups.append([path])
            else:
                current.append(path)
        if current:
            groups.append(current)
    return groups


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=("release", "ci-core", "native"), default="release")
    parser.add_argument("--max-files-per-shard", type=int, default=8)
    parser.add_argument("--list", action="store_true", help="print the commands without running pytest")
    parser.add_argument("--keep-going", action="store_true", help="run all shards and summarize failures")
    parser.add_argument("--v3-test-lane", choices=("current",),
                        help="Keep the named historical V3 cases apart from current candidate tests")
    parser.add_argument("--core-archive-current", action="store_true",
                        help="Route the reviewed Core archive IDs to the mandatory local gate")
    parser.add_argument("--sudo-host-tests", action="store_true",
                        help="use sudo -n only for the isolated fake-worker host PID-view integration suite")
    args = parser.parse_args(argv)
    if args.max_files_per_shard <= 0:
        parser.error("--max-files-per-shard must be > 0")
    if args.core_archive_current:
        if args.profile not in {"ci-core", "release"} or args.v3_test_lane != "current":
            parser.error("--core-archive-current requires the ci-core or release profile and current V3 lane")
        with TemporaryDirectory(prefix="quantbt-core-archive-") as directory:
            return _run_shards(args, archive_dir=Path(directory))
    return _run_shards(args)


def _verify_archive_collections(raw_manifest: bytes, receipts: list[Path]) -> None:
    digest = sha256(raw_manifest).hexdigest()
    manifest = json.loads(raw_manifest)
    if manifest["schema"] != "quantbt.test-core-archive.v1":
        raise ValueError("unknown Core archive roster schema")
    expected = {f"{path}::{node}" for path, entry in manifest["files"].items() for node in entry["nodes"]}
    observed: list[str] = []
    for path in receipts:
        receipt = json.loads(path.read_bytes())
        if receipt["manifest_sha256"] != digest:
            raise ValueError("Core archive roster changed between shards")
        observed.extend(receipt["nodes"])
    if (not expected or len(expected) != manifest["historical_count"] or len(observed) != len(expected)
            or set(observed) != expected):
        missing = sorted(expected.difference(observed))
        extra = sorted(set(observed).difference(expected))
        raise ValueError(f"Core archive collection mismatch: missing={missing}, extra={extra}, observed={len(observed)}")
    print(f"CORE_ARCHIVE_ROSTER_VERIFIED manifest_sha256={digest} local_cases={len(expected)}", flush=True)


def _run_shards(args: argparse.Namespace, *, archive_dir: Path | None = None) -> int:
    env = os.environ.copy()
    env.setdefault("MPLCONFIGDIR", "/tmp")
    archive_manifest = (
        (TEST_ROOT / "core_archive_roster.json").read_bytes() if archive_dir is not None else None
    )
    archive_receipts: list[Path] = []
    shard_number = 0
    failures: list[tuple[int, int, list[Path]]] = []
    for group in _collect(args.profile):
        for shard in _chunks(group, args.max_files_per_shard):
            shard_number += 1
            chronology_capture = any(
                path.relative_to(TEST_ROOT).as_posix() in CHRONOLOGY_CAPTURE_TESTS for path in shard
            )
            if chronology_capture and len(shard) != 1:
                raise ValueError("chronology capture tests must run in a dedicated singleton shard")
            runner = "tools.chronology_capture_pytest" if chronology_capture else "pytest"
            pytest_options = ["-q", "--maxfail=1"] if chronology_capture else ["-q"]
            if args.v3_test_lane:
                pytest_options.extend(("-p", "tools.v3_test_roster", f"--v3-test-lane={args.v3_test_lane}"))
            if archive_dir is not None:
                receipt = archive_dir / f"{shard_number}.json"
                pytest_options.extend(("--core-archive-collection", str(receipt)))
                archive_receipts.append(receipt)
            command = [sys.executable, "-m", runner, *pytest_options,
                       *[str(path.relative_to(PROJECT_ROOT)) for path in shard]]
            host_test = any(path.relative_to(TEST_ROOT).as_posix() in HOST_PID_VIEW_TESTS for path in shard)
            if host_test:
                if len(shard) != 1:
                    raise ValueError("host PID-view tests must run in a dedicated singleton shard")
                if args.sudo_host_tests and os.geteuid() != 0:
                    command = ["sudo", "-n", "--", *command]
            print(f"[{shard_number}] {' '.join(command)}", flush=True)
            if args.list:
                continue
            child_env = env
            if any(path.relative_to(TEST_ROOT).as_posix() in SINGLE_THREAD_PARENT_TESTS for path in shard):
                child_env = dict(env, OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
                                 OMP_NUM_THREADS="1", NUMBA_NUM_THREADS="1")
            if chronology_capture:
                child_env = dict(child_env, NUMBA_DISABLE_JIT="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
                                 OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
                                 OMP_NUM_THREADS="1", NUMBA_NUM_THREADS="1")
            completed = subprocess.run(command, cwd=PROJECT_ROOT, env=child_env, check=False)
            if completed.returncode:
                if not args.keep_going:
                    return completed.returncode
                failures.append((shard_number, completed.returncode, shard))
    print(f"completed {shard_number} isolated pytest shard(s)")
    if archive_manifest is not None and not args.list:
        try:
            _verify_archive_collections(archive_manifest, archive_receipts)
        except (OSError, ValueError, KeyError, TypeError) as error:
            print(f"Core archive roster verification failed: {error}", file=sys.stderr)
            return 1
    if failures:
        print(f"failed {len(failures)} of {shard_number} isolated pytest shard(s):", flush=True)
        for number, returncode, shard in failures:
            paths = " ".join(str(path.relative_to(PROJECT_ROOT)) for path in shard)
            print(f"[{number}] exit code {returncode}: {paths}", flush=True)
        returncode = failures[0][1]
        # subprocess uses negative signal numbers; expose a nonzero shell status.
        return returncode if returncode > 0 else 128 - returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
