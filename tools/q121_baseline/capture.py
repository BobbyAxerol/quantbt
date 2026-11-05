"""Capture B0/B1 separately without installation, builds or runtime patches."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import time
import zipfile

from .catalogue import digest


ROOT = Path(__file__).resolve().parents[2]


def write(path: Path, value) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def source_inventory(root: Path) -> dict:
    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "src", "rust", "contracts", "pyproject.toml", "uv.lock"], cwd=root,
    ).decode().split("\0")
    return {path: digest(root / path) for path in paths if path and (root / path).is_file()}


def probe_command(python: str, root: Path, module: str, *, checkout=False, identity=False) -> list[str]:
    script = str(root / "tools/q121_baseline" / f"{module}.py")
    prefix = f"sys.path.insert(0,{str(root / 'src')!r});" if checkout else ""
    expression = ("import sys,runpy,json;" + prefix + f"ns=runpy.run_path({script!r});"
                  + "print(json.dumps(ns['" + ("probe" if identity else "run") + "'](),allow_nan=False,sort_keys=True))")
    return [python, "-I", "-B", "-c", expression]


def validate_wheel_members(wheel: zipfile.ZipFile) -> list[str]:
    infos = wheel.infolist()
    names = [info.filename for info in infos]
    if len(names) != len(set(names)):
        raise ValueError("duplicate wheel member")
    for info in infos:
        path = Path(info.filename)
        if path.is_absolute() or ".." in path.parts or "\\" in info.filename:
            raise ValueError("unsafe wheel member path")
        if stat.S_ISLNK(info.external_attr >> 16):
            raise ValueError("wheel symlink is not an allowed baseline input")
        if info.file_size > 32 * 1024**2:
            raise ValueError("wheel member exceeds baseline read budget")
    if sum(info.file_size for info in infos) > 128 * 1024**2:
        raise ValueError("wheel exceeds baseline read budget")
    members = [name for name in names if name.startswith(("quantbt/", "_quantbt_native/")) and not name.endswith("/")]
    if not members:
        raise ValueError("wheel contains no canonical core/native members")
    return members


def compare_wheel(path: Path, root: Path) -> dict:
    mismatches, source_changes, checked = [], [], 0
    with zipfile.ZipFile(path) as wheel:
        for name in validate_wheel_members(wheel):
            relative = Path(name)
            dist = metadata.distribution("quantbt-engine" if name.startswith("quantbt/") else "quantbt-native")
            actual = Path(dist.locate_file(relative)).resolve()
            if not actual.is_relative_to(Path(dist.locate_file("")).resolve()):
                raise ValueError("installed member resolves outside distribution root")
            if not actual.is_relative_to(Path(sys.prefix).resolve()):
                raise ValueError("baseline wheel comparison requires installed prefix, not checkout metadata")
            expected = hashlib.sha256(wheel.read(name)).hexdigest()
            checked += 1
            if not actual.is_file() or digest(actual) != expected:
                mismatches.append(name)
            source = root / "src" / relative
            if name.startswith("quantbt/") and source.is_file() and digest(source) != expected:
                source_changes.append(name)
    return {"filename": path.name, "sha256": digest(path), "installed_members_checked": checked,
            "installed_mismatches": mismatches, "source_differences": source_changes,
            "status": "LOCAL_RETAINED_ARTIFACT_MATCH" if not mismatches else "MISMATCH",
            "scope": "Retained local artifact comparison, not a fresh index/download/publication check"}


def capture(output: Path) -> dict:
    root = ROOT
    output = output.resolve()
    allowed = root / ".maturin/q121-01"
    if not output.is_relative_to(allowed) or output == allowed:
        raise ValueError("capture output must be a new lane below .maturin/q121-01")
    output.mkdir(parents=True, exist_ok=False)
    scratch = output.parent / "scratch"
    scratch.mkdir(exist_ok=True)
    env = dict(os.environ)
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
        env[key] = "1"
    env["NUMBA_CACHE_DIR"] = str(scratch / "numba")
    env["MPLCONFIGDIR"] = str(scratch / "matplotlib")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.pop("PYTHONPATH", None)
    commands = []

    def run(label: str, module: str, checkout: bool = False, identity: bool = False):
        script = str(root / "tools/q121_baseline" / f"{module}.py")
        script_sha = digest(Path(script))
        command = probe_command(sys.executable, root, module, checkout=checkout, identity=identity)
        start = time.perf_counter()
        try:
            completed = subprocess.run(command, cwd="/tmp", env=env, capture_output=True, text=True, timeout=60)
            exit_code, stdout, stderr = completed.returncode, completed.stdout, completed.stderr
        except subprocess.TimeoutExpired as error:
            exit_code, stdout, stderr = 124, str(error.stdout or ""), str(error.stderr or "")
        receipt = {"label": label, "command": command, "cwd": "/tmp", "exit_code": exit_code,
                   "elapsed_seconds": time.perf_counter() - start, "stdout": stdout, "stderr": stderr,
                   "script_sha256": script_sha, "script_unchanged": digest(Path(script)) == script_sha,
                   "source_path_injection": "EXPLICIT_B1_ONLY" if checkout else "NONE_INSTALLED_B0"}
        commands.append(receipt)
        write(output / f"{label}-command.json", receipt)
        if exit_code or not receipt["script_unchanged"]:
            raise RuntimeError(f"{label} failed; original command receipt retained")
        result = json.loads(stdout)
        write(output / f"{label}.json", result)
        return result

    before = source_inventory(root)
    b0 = run("b0-identity", "identity_probe", identity=True)
    b0_again = run("b0-identity-repeat", "identity_probe", identity=True)
    b1 = run("b1-identity", "identity_probe", checkout=True, identity=True)
    b1_again = run("b1-identity-repeat", "identity_probe", checkout=True, identity=True)
    for name, first, second in (("B0", b0, b0_again), ("B1", b1, b1_again)):
        first.pop("peak_rss_bytes", None)
        second.pop("peak_rss_bytes", None)
        if first != second:
            raise RuntimeError(f"{name} fresh-process identity drift; receipts retained")
    if b0["distributions"]["quantbt-engine"]["editable"]:
        raise RuntimeError("B0 must be an installed, non-editable core")
    if not b0["native"]["executable"] or not b1["native"]["executable"]:
        raise RuntimeError("current exact native baseline is unavailable/incompatible")
    observations0 = run("b0-observations", "repros")
    observations1 = run("b1-observations", "repros", checkout=True)
    def financial_rows(value):
        return [{key: item for key, item in row.items() if key != "elapsed_seconds"}
                for row in value["results"]]
    retained = root / ".maturin/release120-20261023"
    artifacts = [compare_wheel(retained / "public-core/quantbt_engine-1.2.0-py3-none-any.whl", root),
                 compare_wheel(retained / "public-native/quantbt_native-0.4.3-cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64.whl", root)]
    write(output / "artifact-comparison.json", artifacts)
    if any(row["status"] != "LOCAL_RETAINED_ARTIFACT_MATCH" for row in artifacts):
        raise RuntimeError("installed artifact mismatch; original comparison retained")
    if source_inventory(root) != before:
        raise RuntimeError("runtime source changed during baseline capture")
    summary = {"schema": "quantbt.q121.baseline_capture.v1", "created_utc": datetime.now(timezone.utc).isoformat(),
               "source_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root).decode().strip(),
               "b0": b0, "b1": b1, "candidate_b2": {"status": "NOT_BUILT_NOT_AUTHORIZED"},
               "artifacts": artifacts, "protected_runtime_source": before,
               "fresh_process_identity_repeated": True,
               "b0_b1_observations_equal": financial_rows(observations0) == financial_rows(observations1),
               "observations": observations1, "command_count": len(commands),
               "status": "BASELINE_CAPTURED_NO_CAPABILITY_PROMOTION"}
    write(output / "capture.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = capture(args.output)
    print(json.dumps({"status": result["status"], "b0_b1_observations_equal": result["b0_b1_observations_equal"],
                      "artifacts": result["artifacts"], "cases": result["observations"]["results"]}, indent=2))


if __name__ == "__main__":
    main()
