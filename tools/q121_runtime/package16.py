"""Offline exact core builds and outside-checkout installs for Q121-16."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tomllib
import zipfile

from apf_package import sources, verify_artifacts

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-16/attempt-001"
EXTERNAL = Path("/tmp/quantbt-q12116-attempt-001")
SUFFIX = ""


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, payload):
    with path.open("x") as stream:
        json.dump(payload, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def clean_env():
    env = dict(os.environ, UV_OFFLINE="1", PIP_NO_INDEX="1",
               UV_CACHE_DIR=str(LANE / "scratch/uv-cache"))
    env.pop("PYTHONPATH", None)
    return env


def invoke(command, cwd, env=None):
    subprocess.run([str(x) for x in command], cwd=cwd, env=env or clean_env(), check=True)


def build(stage, dist):
    dist.mkdir(parents=True, exist_ok=False)
    # Setuptools82 ships wheel0.46.3. Expose only its vendored build dependency,
    # not another environment or a silently downloaded build frontend.
    import setuptools
    vendor = Path(setuptools.__file__).parent / "_vendor"
    required = tomllib.loads((stage / "pyproject.toml").read_text())["build-system"]["requires"]
    from packaging.requirements import Requirement
    discovered = {d.metadata["Name"].lower(): d for d in metadata.distributions(path=[str(vendor)])}
    versions = {}
    for value in required:
        req = Requirement(value)
        version = discovered[req.name].version if req.name in discovered else metadata.version(req.name)
        if version not in req.specifier:
            raise ValueError("unsatisfied offline build requirement: " + value)
        versions[req.name] = version
    env = dict(clean_env(), PYTHONPATH=str(vendor))
    build_hooks(stage, dist, env)
    return versions, {str(p.relative_to(vendor)): digest(p) for p in vendor.rglob("*")
                      if p.is_file() and "__pycache__" not in p.parts and
                      (p.is_relative_to(vendor / "wheel") or p.is_relative_to(vendor / "wheel-0.46.3.dist-info"))}


def build_hooks(stage, dist, env):
    # Separate PEP517 hook processes prevent setuptools command-state leakage.
    for hook in ("build_wheel", "build_sdist"):
        script = "from setuptools import build_meta as b; import sys; b." + hook + "(sys.argv[1])"
        invoke([sys.executable, "-c", script, dist], stage, env)


def build_core(recover=False):
    stage = LANE / ("scratch/core-build" + SUFFIX)
    dist = LANE / ("artifacts-core" + SUFFIX)
    if recover:
        prior = json.loads((LANE / "core-build-v1/receipt.json").read_text())
        if prior["status"] != "FAIL_RETAINED" or not prior["source_unchanged"]:
            raise ValueError("only the retained source-exact wrapper failure can be recovered")
        for name in ("pyproject.toml", "MANIFEST.in", "README.md", "LICENSE", "CHANGELOG.md"):
            if (stage / name).read_bytes() != (ROOT / name).read_bytes():
                raise ValueError("staged metadata changed before recovery")
        misplaced = next((stage / "bdist_wheel").glob("*.tar.gz"))
        if (dist / misplaced.name).exists():
            raise ValueError("never overwrite an existing recovered artifact")
        shutil.copy2(misplaced, dist / misplaced.name)
        versions = {"setuptools": "82.0.1", "wheel": "0.46.3"}
        build_pins = {"recovery": "EXACT_RETAINED_SDIST_OUTPUT_NO_FINANCIAL_RERUN"}
    else:
        stage.mkdir(parents=True, exist_ok=False)
        for name in ("pyproject.toml", "MANIFEST.in", "README.md", "LICENSE", "CHANGELOG.md"):
            shutil.copy2(ROOT / name, stage / name)
        for name, path in sources().items():
            target = stage / "src" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
        versions, build_pins = build(stage, dist)
    wheel, sdist = next(dist.glob("*.whl")), next(dist.glob("*.tar.gz"))
    expected = verify_artifacts(wheel, sdist)
    rebuilt = LANE / ("scratch/sdist-build" + SUFFIX)
    rebuilt.mkdir(parents=True, exist_ok=False)
    with tarfile.open(sdist) as archive:
        archive.extractall(rebuilt, filter="data")
    root = next(rebuilt.iterdir())
    rebuilt_dist = LANE / ("artifacts-sdist-wheel" + SUFFIX)
    build(root, rebuilt_dist)
    rebuilt_wheel = next(rebuilt_dist.glob("*.whl"))
    # Metadata timestamps may differ; all installed package source/resources
    # must be byte-identical, and metadata is compared separately below.
    verify_artifacts(rebuilt_wheel, sdist)
    def members(path):
        with zipfile.ZipFile(path) as archive:
            return {n: archive.read(n) for n in archive.namelist() if not n.endswith("/RECORD")}
    if members(wheel) != members(rebuilt_wheel):
        raise ValueError("sdist-built wheel package/metadata differs")
    from tools.check_release_artifacts import inspect_artifact
    for artifact in (wheel, sdist, rebuilt_wheel):
        findings = inspect_artifact(artifact)
        if findings:
            raise ValueError(findings)
    save(LANE / ("core-artifacts" + SUFFIX + ".json"), dict(
        schema="quantbt.q12116.core_artifacts.v1", status="PASS",
        artifacts={str(p.relative_to(ROOT)): digest(p) for p in (wheel, sdist, rebuilt_wheel)},
        package_sources=expected, source_files=len(expected), build_requirements=versions,
        wheel_build_dependency_provenance="setuptools82_vendored_wheel0.46.3",
        vendored_build_dependency_files=build_pins, private_members=False,
        sdist_rebuilt_package_and_metadata_equal=True, publication="NOT_AUTHORIZED"))


def install(kind):
    work = EXTERNAL / ("consumer-" + kind + "-final")
    if work.is_symlink() or work.resolve() != work:
        raise ValueError("consumer work root must be an exact nonsymlink path")
    work.mkdir(parents=True, exist_ok=True)
    empty_target = work / "site"
    if list(work.iterdir()) == [empty_target] and empty_target.is_dir() and not any(empty_target.iterdir()):
        empty_target.rmdir()  # An interpreter preflight failed before any install.
    if any(work.iterdir()):
        raise ValueError("consumer work root is not empty; never reuse a partial install")
    target = work / "site"
    dist = LANE / (("artifacts-core" if kind == "wheel" else "artifacts-sdist-wheel") + SUFFIX)
    core = next(dist.glob("*.whl"))
    native = next((LANE / "artifacts-native").glob("*.whl"))
    uv = Path(sys.executable).parent / "uv"
    invoke([uv, "pip", "install", "--python", sys.executable, "--offline", "--no-deps", "--target", target, core, native], work)
    expected = json.loads((LANE / ("core-artifacts" + SUFFIX + ".json")).read_text())["package_sources"]
    for name, value in expected.items():
        if digest(target / name) != value:
            raise ValueError("installed member hash differs: " + name)
    with zipfile.ZipFile(native) as archive:
        native_members = {n: hashlib.sha256(archive.read(n)).hexdigest() for n in archive.namelist()
                          if n.startswith("_quantbt_native/") and not n.endswith("/")}
    if sum(n.endswith(".so") for n in native_members) != 1:
        raise ValueError("expected exactly one extension")
    for name, value in native_members.items():
        if digest(target / name) != value:
            raise ValueError("native installed member differs")
    save(LANE / ("installed-" + kind + ".json"), dict(
        schema="quantbt.q12116.install.v1", status="PASS_INSTALLED_BYTES",
        target=str(target), core_wheel=str(core.relative_to(ROOT)), core_sha256=digest(core),
        native_wheel=str(native.relative_to(ROOT)), native_sha256=digest(native),
        native_members=native_members, source_members_checked=len(expected),
        dependency_resolution="NO_DEPS_OFFLINE_EXISTING_DEPENDENCIES_NOT_PUBLIC_PYPI_PROOF",
        consumer_execution="PENDING_SEPARATE_PROBE", publication="NOT_AUTHORIZED"))
    # Reconstruct a source-test import only from this exact selected native wheel.
    if kind == "wheel":
        destination = LANE / "scratch/native-import"
        destination.mkdir(exist_ok=False)
        for name in native_members:
            path = destination / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target / name, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build-core", "recover-core", "install-wheel", "install-sdist"))
    parser.add_argument("--revision", choices=("v1", "v3"), default="v1")
    args = parser.parse_args()
    global SUFFIX
    SUFFIX = "" if args.revision == "v1" else "-" + args.revision
    if args.action in {"build-core", "recover-core"}:
        # Only tooling imports need the repo root; installed consumers use -I.
        sys.path.insert(0, str(ROOT))
        build_core(recover=args.action == "recover-core")
    else:
        install(args.action.removeprefix("install-"))


if __name__ == "__main__":
    main()
