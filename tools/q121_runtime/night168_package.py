"""N05 local-only helpers; the caller owns admission, custody and cleanup.

Nothing runs on import. A qualified final-source gate and the guarded driver's
resource/owner lock are required before calling build_core() or install().
Partial outputs are immutable evidence, never candidates for an implicit retry.
"""
from __future__ import annotations

import base64
import csv
from email.parser import BytesParser
from email.policy import default
import hashlib
import importlib.metadata as metadata
import importlib.util
import io
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import tarfile
import time
import tomllib
import traceback
import zipfile

ROOT = Path(__file__).resolve().parents[2]
PHASE = ROOT / ".maturin/q121-16-8"
EXTERNAL = Path("/tmp/quantbt-q121-night-n05")
NATIVE = ROOT / (
    ".maturin/q121-16-5/attempt-001/native-wheel-fx-v1/"
    "quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl"
)
NATIVE_SHA256 = "e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa"
NATIVE_BUILD = ROOT / (
    ".maturin/q121-16-5/attempt-001/fx-native-qualification-01/commands/native-build/receipt.json"
)
NATIVE_RUST_PINS_SHA256 = "3da77a6b84b1fad7f7b607096357858b8500089449ce26fcf474401f614ee8bc"
METADATA_FILES = ("pyproject.toml", "MANIFEST.in", "README.md", "LICENSE", "CHANGELOG.md")
FIXTURES = (
    "tests/families_q12112/support.py",
    "tests/families_q12112/funding_calendar.py",
    "docs/upgrades/q121-15/public_example.py",
    "docs/upgrades/q121-13/folder_and_frames_examples.py",
)
TOOLS = (
    "tools/q121_runtime/apf_package.py", "tools/q121_runtime/package16.py",
    "tools/q121_runtime/installed16_probe.py", "tools/q121_runtime/night168_package.py",
    "tools/q121_runtime/night168_consumer.py", "tools/check_release_artifacts.py",
    "docs/upgrades/q121-16/NIGHT_EXECUTION_PACKAGE_2026_11_13.md",
)
ARCHIVE_LIMIT = 128 * 1024**2
OFFLINE_TOOLING_ROOTS = {
    "setuptools": Path("/root/bobby/pool_alpha/.venv/lib/python3.12/site-packages"),
    "wheel": Path("/root/bobby/pool_alpha/.venv/lib/python3.12/site-packages/setuptools/_vendor"),
}
OFFLINE_TOOLING_VERSIONS = {"setuptools": "82.0.1", "wheel": "0.46.3"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(path, *, exists=False):
    path = Path(path)
    require(path.is_absolute() and ".." not in path.parts, "absolute canonical path required")
    require(path.resolve(strict=exists) == path, f"symlink/noncanonical path: {path}")
    return path


def digest(path):
    value = hashlib.sha256()
    with canonical(path, exists=True).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024**2), b""):
            value.update(chunk)
    return value.hexdigest()


def save(path, payload):
    """Create-only durable JSON; failure never replaces an earlier receipt."""
    path = canonical(path)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def load_source(path, expected, *, module_name=None):
    """Load a pinned tooling file, never an ambiguous bare sibling import."""
    path = canonical(path, exists=True)
    payload = path.read_bytes()
    require(hashlib.sha256(payload).hexdigest() == expected, f"tool source pin changed: {path.name}")
    name = module_name or "_q121_n05_" + path.stem + "_" + expected
    if name in sys.modules:
        module = sys.modules[name]
        require(Path(module.__file__) == path, "tool module origin changed")
        return module
    spec = importlib.util.spec_from_file_location(name, path)
    require(spec is not None and spec.loader is not None, "tool loader unavailable")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        # Execute the pinned bytes, not a potentially stale adjacent pyc cache.
        exec(compile(payload, str(path), "exec"), module.__dict__)
        require(digest(path) == expected, "tool source changed during load")
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def source_inventory():
    apf_path = ROOT / "tools/q121_runtime/apf_package.py"
    apf = load_source(apf_path, digest(apf_path))
    files = apf.sources()
    for name, path in files.items():
        member_name(name)
        require(canonical(path, exists=True) == ROOT / "src" / name,
                "package source escaped its exact public inventory")
        require(name.startswith("quantbt/") and path.is_file(), "invalid core source member")
    package = {name: digest(path) for name, path in sorted(files.items())}
    names = {*METADATA_FILES, *TOOLS, *FIXTURES, *("src/" + n for n in package)}
    pins = {name: digest(ROOT / name) for name in sorted(names)}
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    require(project["project"]["name"] == "quantbt-engine"
            and project["project"]["version"] == "1.2.1", "frozen core version mismatch")
    require(project["build-system"]["build-backend"] == "setuptools.build_meta",
            "unregistered build backend")
    return apf, files, package, pins


def require_source_pins(expected):
    apf, files, package, pins = source_inventory()
    require(pins == expected, "final source/fixture/tool inventory changed; N05 must HOLD")
    return apf, files, package


def roots(lane, scratch):
    lane, scratch = canonical(lane, exists=True), canonical(scratch, exists=True)
    require(lane.is_dir() and scratch.is_dir(), "guarded driver must provision both roots")
    require(lane.is_relative_to(PHASE) and scratch.is_relative_to(PHASE), "N05 roots required")
    require(not lane.is_relative_to(scratch) and not scratch.is_relative_to(lane),
            "retained and scratch roots must be disjoint")
    require(sys.implementation.name == "cpython" and sys.version_info[:2] == (3, 12),
            "N05 qualifies local CPython 3.12 only")
    return lane, scratch


def copy_file(source, destination):
    source, destination = canonical(source, exists=True), canonical(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as incoming, destination.open("xb") as outgoing:
        shutil.copyfileobj(incoming, outgoing)


def tree_files(root):
    root = canonical(root, exists=True)
    files = {}
    for path in sorted(root.rglob("*")):
        canonical(path, exists=True)
        require(path.is_dir() or path.is_file(), "nonregular tree member")
        if path.is_file():
            files[path.relative_to(root).as_posix()] = path
    return files


def environment(root):
    root = canonical(root)
    root.mkdir()
    for name in ("home", "tmp", "cache"):
        (root / name).mkdir()
    # Deliberately do not inherit credentials, proxies, Python roots or UV config.
    return dict(PATH=os.environ.get("PATH", os.defpath), LANG="C.UTF-8", LC_ALL="C.UTF-8",
                HOME=str(root / "home"), TMPDIR=str(root / "tmp"),
                XDG_CACHE_HOME=str(root / "cache"), UV_CACHE_DIR=str(root / "cache/uv"),
                UV_OFFLINE="1", UV_NO_CONFIG="1", UV_PYTHON_DOWNLOADS="never",
                UV_LINK_MODE="copy", UV_COMPILE_BYTECODE="0", UV_NO_PROGRESS="1",
                PIP_NO_INDEX="1", PIP_CONFIG_FILE=os.devnull, PYTHONDONTWRITEBYTECODE="1",
                OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
                NUMBA_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1", SOURCE_DATE_EPOCH="1794528000")


def logged(command, *, cwd, env, logs, name):
    command = [str(v) for v in command]
    save(logs / (name + "-intent.json"), dict(command=command, cwd=str(cwd), timeout_seconds=1800))
    started, code, error = time.monotonic(), None, None
    try:
        with (logs / (name + ".stdout.log")).open("xb") as out, \
                (logs / (name + ".stderr.log")).open("xb") as err:
            completed = subprocess.run(command, cwd=cwd, env=env, stdout=out, stderr=err,
                                       timeout=1800, check=False)
            code = completed.returncode
        require(code == 0, f"{name} failed with exit {code}; full logs retained")
    except BaseException:
        error = traceback.format_exc()
        raise
    finally:
        save(logs / (name + "-result.json"), dict(exit_code=code, error=error,
             seconds=time.monotonic() - started, status="PASS" if code == 0 and error is None else "FAIL_RETAINED"))


def offline_tooling_identity(stage):
    """Read-only preflight of exact admitted tooling; never import or run it."""
    from packaging.requirements import Requirement

    stage = canonical(stage, exists=True)
    project_path = canonical(stage / "pyproject.toml", exists=True)
    project_bytes = project_path.read_bytes()
    build = tomllib.loads(project_bytes.decode("utf-8"))["build-system"]
    require(build.get("build-backend") == "setuptools.build_meta" and "backend-path" not in build,
            "unregistered offline build backend")
    requirements = build.get("requires")
    require(isinstance(requirements, list) and len(requirements) == 2
            and all(isinstance(r, str) for r in requirements),
            "unregistered offline build requirement")
    parsed = {r.name.lower(): r for r in map(Requirement, requirements)}
    require(set(parsed) == {"setuptools", "wheel"},
            "unregistered offline build requirement")
    require(all(not r.url and not r.extras and r.marker is None for r in parsed.values()),
            "nonlocal build requirement")
    admitted = {n: canonical(p, exists=True) for n, p in OFFLINE_TOOLING_ROOTS.items()}
    require(admitted["wheel"] == admitted["setuptools"] / "setuptools/_vendor",
            "unregistered offline vendor root")
    origins, metadata_hashes = {}, {}
    for name, root in admitted.items():
        matches = [d for d in metadata.distributions(path=[str(root)])
                   if (d.metadata.get("Name") or "").lower() == name]
        require(len(matches) == 1, "missing or ambiguous offline distribution: " + name)
        distribution = matches[0]
        version = OFFLINE_TOOLING_VERSIONS[name]
        require(distribution.version == version, "unadmitted offline version: " + name)
        require(version in parsed[name].specifier, "unsatisfied offline requirement: " + name)
        require(canonical(distribution.locate_file(""), exists=True) == root,
                "foreign offline distribution origin: " + name)
        candidates = [p for p in distribution.files or () if str(p).endswith(".dist-info/METADATA")]
        expected = root / (name + "-" + version + ".dist-info") / "METADATA"
        require(len(candidates) == 1 and str(candidates[0]) == expected.relative_to(root).as_posix(),
                "build distribution metadata is missing, foreign or ambiguous: " + name)
        metadata_path = canonical(distribution.locate_file(candidates[0]), exists=True)
        require(metadata_path == expected, "foreign offline metadata origin: " + name)
        payload = metadata_path.read_bytes()
        headers = BytesParser(policy=default).parsebytes(payload)
        require(headers.get_all("Name") == [name] and headers.get_all("Version") == [version],
                "offline metadata identity mismatch: " + name)
        package_path = canonical(distribution.locate_file(name), exists=True)
        require(package_path == root / name and package_path.is_dir(),
                "foreign offline package origin: " + name)
        require((package_path / "__init__.py").is_file(), "missing offline package entry: " + name)
        origins[name] = dict(root=str(root), package=str(package_path), metadata=str(metadata_path))
        metadata_hashes[name] = hashlib.sha256(payload).hexdigest()
    site = admitted["setuptools"]
    require((site / "setuptools/build_meta.py").is_file()
            and (site / "_distutils_hack/__init__.py").is_file(), "missing offline backend entry")
    paths = [site / "setuptools", site / "_distutils_hack", admitted["wheel"] / "wheel",
             *(Path(origin["metadata"]).parent for origin in origins.values())]
    inputs, trees = {}, {}
    for source in paths:
        hashes = {}
        for name, path in tree_files(source).items():
            if "__pycache__" in path.parts or path.suffix in {".pyc", ".pyo"}:
                continue
            hashes[name] = inputs[str(path)] = digest(path)
        require(bool(hashes), "empty offline input tree: " + str(source))
        trees[str(source)] = dict(destination=source.name, sha256=hashlib.sha256(
            json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest())
    require(all(inputs[origin["metadata"]] == metadata_hashes[name] for name, origin in origins.items()),
            "offline metadata changed during preflight")
    project_sha256 = hashlib.sha256(project_bytes).hexdigest()
    require(digest(project_path) == project_sha256, "offline build requirements changed during preflight")
    return dict(schema="quantbt.night.n05.offline_tooling.v1", build_backend=build["build-backend"],
                requirements=requirements, pyproject=dict(path=str(project_path), sha256=project_sha256),
                admitted_roots={n: str(p) for n, p in admitted.items()},
                versions=dict(OFFLINE_TOOLING_VERSIONS), origins=origins, metadata_sha256=metadata_hashes,
                input_trees=trees, input_files=inputs, input_sha256=hashlib.sha256(
                    json.dumps(inputs, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest())


def offline_backend(stage, destination):
    """Copy preflighted tooling into owned scratch for -I -S hook children."""
    stage, destination = canonical(stage, exists=True), canonical(destination)
    require(destination.is_relative_to(PHASE) and destination.parent == stage.parent
            and destination != stage, "offline backend destination must be an owned scratch sibling")
    identity = offline_tooling_identity(stage)
    require(all(not destination.is_relative_to(Path(root)) for root in identity["admitted_roots"].values()),
            "offline backend destination overlaps an admitted environment")
    destination.mkdir()
    expected_staged = {}
    # Keep setuptools' vendor tree intact and also expose the selected wheel at top level.
    for source, tree in identity["input_trees"].items():
        source = Path(source)
        for filename, expected in identity["input_files"].items():
            path = Path(filename)
            if path.is_relative_to(source):
                target = tree["destination"] + "/" + path.relative_to(source).as_posix()
                require(target not in expected_staged, "ambiguous offline staging target")
                copy_file(path, destination / target)
                expected_staged[target] = expected
    staged = {n: digest(p) for n, p in tree_files(destination).items()}
    require(staged == expected_staged, "offline tooling changed while copying")
    require(offline_tooling_identity(stage) == identity, "offline tooling changed during staging")
    return dict(identity, staged_files=staged,
                method="EXISTING_REQUIREMENTS_COPIED_TO_ISOLATED_MINUS_I_MINUS_S_NO_FETCH")


def build_hook(stage, dist, backend, hook, env, logs, name):
    require(hook in {"build_wheel", "build_sdist"}, "unregistered build hook")
    script = ("import sys; sys.path.insert(0, sys.argv[1]); "
              "from setuptools import build_meta; "
              "getattr(build_meta, sys.argv[2])(sys.argv[3])")
    logged([sys.executable, "-I", "-S", "-B", "-c", script, backend, hook, dist],
           cwd=stage, env=env, logs=logs, name=name)


def member_name(name):
    require(isinstance(name, str) and bool(name) and "\\" not in name and ":" not in name,
            "unsafe archive/member spelling")
    path = PurePosixPath(name)
    require(path.parts and not path.is_absolute() and ".." not in path.parts
            and path.as_posix() == name.rstrip("/"), "noncanonical archive member: " + name)
    return name


def verify_record(members, record, *, exact=True):
    seen = set()
    for row in csv.reader(io.StringIO(members[record].decode("utf-8"))):
        require(len(row) == 3, "malformed RECORD row")
        name, hashed, length = row
        member_name(name)
        require(name in members and name not in seen, "RECORD missing/duplicate member")
        seen.add(name)
        if name == record:
            require(not hashed and not length, "RECORD must not hash itself")
        else:
            expected = base64.urlsafe_b64encode(hashlib.sha256(members[name]).digest()).decode().rstrip("=")
            require(hashed == "sha256=" + expected and length == str(len(members[name])),
                    "RECORD hash/size mismatch: " + name)
    require(record in seen and (not exact or seen == set(members)), "incomplete RECORD inventory")
    return seen


def wheel_members(path, distribution, version):
    with zipfile.ZipFile(canonical(path, exists=True)) as archive:
        entries = archive.infolist()
        require(len({i.filename for i in entries}) == len(entries), "duplicate wheel member")
        require(sum(i.file_size for i in entries) <= ARCHIVE_LIMIT, "wheel exceeds reserved inventory size")
        for info in entries:
            member_name(info.filename)
            mode = stat.S_IFMT(info.external_attr >> 16)
            require(mode in {0, stat.S_IFREG, stat.S_IFDIR}, "nonregular wheel member")
        members = {i.filename: archive.read(i) for i in entries if not i.is_dir()}
    prefix = distribution.replace("-", "_") + "-" + version + ".dist-info/"
    require([n for n in members if n.endswith(".dist-info/RECORD")] == [prefix + "RECORD"],
            "exact wheel distribution RECORD required")
    verify_record(members, prefix + "RECORD")
    message = BytesParser(policy=default).parsebytes(members[prefix + "METADATA"])
    names = [str(n).lower().replace("_", "-") for n in message.get_all("Name", [])]
    require(names == [distribution] and message.get_all("Version") == [version],
            "wheel distribution/version metadata mismatch")
    if distribution == "quantbt-engine":
        require(any(v.split(";")[0].replace(" ", "") == "quantbt-native==0.4.4"
                    for v in message.get_all("Requires-Dist", [])), "core/native dependency pair mismatch")
    return members


def sdist_members(path, package):
    with tarfile.open(canonical(path, exists=True)) as archive:
        entries = archive.getmembers()
        require(len({i.name for i in entries}) == len(entries), "duplicate sdist member")
        require(sum(i.size for i in entries) <= ARCHIVE_LIMIT, "sdist exceeds reserved inventory size")
        for info in entries:
            member_name(info.name)
            require(info.isfile() or info.isdir(), "sdist links/special files forbidden")
        prefixes = {i.name.split("/")[0] for i in entries}
        require(prefixes == {"quantbt_engine-1.2.1"}, "unexpected sdist root")
        prefix = "quantbt_engine-1.2.1/"
        members = {i.name.removeprefix(prefix): archive.extractfile(i).read()
                   for i in entries if i.isfile()}
    generated = {"PKG-INFO", "setup.cfg", *("src/quantbt_engine.egg-info/" + n for n in (
        "PKG-INFO", "SOURCES.txt", "dependency_links.txt", "requires.txt", "top_level.txt"))}
    require(set(members) == {*METADATA_FILES, *("src/" + n for n in package), *generated},
            "sdist differs from exact source/metadata allowlist")
    require(members["PKG-INFO"] == members["src/quantbt_engine.egg-info/PKG-INFO"],
            "sdist metadata copies differ")
    return members


def privacy(path, members, pins):
    name = "tools/check_release_artifacts.py"
    checker = load_source(ROOT / name, pins[name])
    require(not checker.inspect_artifact(path), "artifact allowlist/privacy gate failed: " + path.name)
    require(not any(checker.SECRET_CONTENT.search(v.decode("utf-8", errors="ignore"))
                    for v in members.values()), "credential-like artifact content; HOLD")


def failure(lane, name):
    save(lane / (name + "-failure.json"), dict(status="FAIL_RETAINED", error=traceback.format_exc(),
         retry="FORBIDDEN_WITHOUT_NEW_OWNER_ADMISSION", cleanup="PARENT_OWNS_REVIEW_NO_AUTOMATIC_DELETE"))


def native_provenance():
    """Require the frozen wheel's original Rust linkage; never rebuild or substitute."""
    build = json.loads(canonical(NATIVE_BUILD, exists=True).read_text())
    pins_path = NATIVE_BUILD.parent / "rust-pins.json"
    require(digest(pins_path) == NATIVE_RUST_PINS_SHA256 == build["rust_pins_sha256"],
            "native build-source receipt pin changed")
    expected = json.loads(pins_path.read_text())
    command = build["command"]
    require(build["status"] == "PASS" and build["exit_code"] == 0 and build["source_unchanged"] is True
            and command[1:4] == ["-m", "maturin", "build"]
            and command[4:] == ["--offline", "--locked", "--release", "--manifest-path",
                "rust/native_event/Cargo.toml", "--interpreter", command[0], "--out",
                str(NATIVE.parent.relative_to(ROOT))]
            and build["output_wheels"] == {str(NATIVE.relative_to(ROOT)): NATIVE_SHA256},
            "exact nonprofiling native build linkage required")
    raw = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard",
                                   "-z", "--", "rust"], cwd=ROOT)
    names = sorted(set(raw.decode().split("\0")) - {""})
    for name in names:
        member_name(name)
        require(name.startswith("rust/"), "non-Rust native source pin")
    actual = {name: digest(ROOT / name) for name in names if (ROOT / name).is_file()}
    require(actual == expected, "native Rust source invalidated; HOLD, no Rust build authorized here")
    require(digest(NATIVE) == NATIVE_SHA256, "frozen native wheel bytes changed")
    return dict(build_receipt=str(NATIVE_BUILD), build_receipt_sha256=digest(NATIVE_BUILD),
                rust_pins_sha256=NATIVE_RUST_PINS_SHA256, rust_sources=actual, native_builds=0)


def build_core(lane, scratch):
    """One wheel+sdist producer and exactly one wheel-only sdist rebuild."""
    lane, scratch = roots(lane, scratch)
    save(lane / "core-build-intent.json", dict(status="CLAIMED_NO_RETRY", financial_calls=0,
         hooks=["build_wheel", "build_sdist", "sdist:build_wheel"], native_builds=0,
         parent_gate="QUALIFIED_FINAL_SOURCE_AND_N05_ADMISSION_REQUIRED"))
    try:
        apf, sources, package, pins = source_inventory()
        save(lane / "core-source-freeze.json", dict(package_sources=package, source_pins=pins))
        stage, expanded, backend = (scratch / n for n in ("core-build", "sdist-source", "build-dependencies"))
        dist, rebuilt = lane / "artifacts-core", lane / "artifacts-sdist-wheel"
        logs = lane / "core-build-logs"
        for directory in (stage, expanded, dist, rebuilt, logs):
            canonical(directory).mkdir()
        for name in METADATA_FILES:
            copy_file(ROOT / name, stage / name)
        for name, path in sources.items():
            copy_file(path, stage / "src" / name)
        build_inputs = offline_backend(stage, backend)
        save(lane / "core-build-dependencies.json", build_inputs)
        env = environment(scratch / "core-build-environment")
        build_hook(stage, dist, backend, "build_wheel", env, logs, "wheel")
        build_hook(stage, dist, backend, "build_sdist", env, logs, "sdist")
        wheels, sdists = list(dist.glob("*.whl")), list(dist.glob("*.tar.gz"))
        require(len(wheels) == len(sdists) == 1 and len(list(dist.iterdir())) == 2,
                "exactly one producer wheel and sdist required")
        wheel, sdist = wheels[0], sdists[0]
        require(apf.verify_artifacts(wheel, sdist) == package, "producer source parity failed")
        original = wheel_members(wheel, "quantbt-engine", "1.2.1")
        unpacked = sdist_members(sdist, package)
        require(original["quantbt_engine-1.2.1.dist-info/METADATA"] == unpacked["PKG-INFO"],
                "wheel/sdist metadata differs")
        for name in METADATA_FILES:
            require(unpacked[name] == (ROOT / name).read_bytes(), "sdist input metadata changed")
        privacy(wheel, original, pins)
        privacy(sdist, unpacked, pins)
        source_root = expanded / "quantbt_engine-1.2.1"
        source_root.mkdir()
        for name, payload in unpacked.items():
            path = source_root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(payload)
        build_hook(source_root, rebuilt, backend, "build_wheel", env, logs, "wheel-from-sdist")
        rebuilt_wheels = list(rebuilt.glob("*.whl"))
        require(len(rebuilt_wheels) == 1 and len(list(rebuilt.iterdir())) == 1,
                "sdist rebuild must produce a wheel only")
        rebuilt_wheel = rebuilt_wheels[0]
        require(apf.verify_artifacts(rebuilt_wheel, sdist) == package, "sdist-wheel source parity failed")
        second = wheel_members(rebuilt_wheel, "quantbt-engine", "1.2.1")
        without_record = lambda values: {n: v for n, v in values.items() if not n.endswith(".dist-info/RECORD")}
        require(without_record(original) == without_record(second), "wheel member/metadata parity failed")
        privacy(rebuilt_wheel, second, pins)
        require_source_pins(pins)
        require(all(digest(Path(p)) == h for p, h in build_inputs["input_files"].items()),
                "offline build input changed")
        require({n: digest(p) for n, p in tree_files(backend).items()} == build_inputs["staged_files"],
                "isolated build dependency bytes changed")
        artifacts = {kind: dict(path=str(path), sha256=digest(path)) for kind, path in (
            ("wheel", wheel), ("sdist", sdist), ("sdist-wheel", rebuilt_wheel))}
        result = dict(schema="quantbt.night.n05.core_artifacts.v1", status="PASS_LOCAL_SOURCE_EXACT_ARTIFACTS",
            artifacts=artifacts, package_sources=package, source_pins=pins,
            member_seals={"wheel": {n: hashlib.sha256(v).hexdigest() for n, v in original.items()},
                          "sdist": {n: hashlib.sha256(v).hexdigest() for n, v in unpacked.items()},
                          "sdist-wheel": {n: hashlib.sha256(v).hexdigest() for n, v in second.items()}},
            records_verified=True, metadata_parity=True, privacy_allowlist=True, native_builds=0,
            build_dependencies_sha256=digest(lane / "core-build-dependencies.json"),
            final_source_qualification="PARENT_GATE_REQUIRED", publication="NOT_AUTHORIZED")
        save(lane / "core-artifacts.json", result)
        return result
    except BaseException:
        failure(lane, "core-build")
        raise


def verify_installed(receipt):
    require(receipt.get("schema") == "quantbt.night.n05.install.v1"
            and receipt.get("status") == "PASS_INSTALLED_BYTES", "qualified install receipt required")
    kind = receipt["kind"]
    require(kind in {"wheel", "sdist"}, "unknown installation kind")
    target = canonical(receipt["target"], exists=True)
    require(target == EXTERNAL / kind / "site", "exact outside-checkout installation required")
    actual = {n: digest(p) for n, p in tree_files(target).items()}
    require(actual == receipt["installed_members"], "installed member roster/hash changed")
    require_source_pins(receipt["source_pins"])
    require(native_provenance() == receipt["native_provenance"], "native source/build custody changed")
    return target


def install(lane, scratch, kind):
    """Install exactly two sealed wheels, offline/no-deps, into a fresh target."""
    lane, scratch = roots(lane, scratch)
    require(kind in {"wheel", "sdist"}, "kind must be wheel or sdist")
    save(lane / ("install-" + kind + "-intent.json"), dict(kind=kind, financial_calls=0,
         target=str(EXTERNAL / kind / "site"), native_wheel=str(NATIVE), native_sha256=NATIVE_SHA256))
    try:
        seal_path = canonical(lane / "core-artifacts.json", exists=True)
        seal_hash = digest(seal_path)
        seal = json.loads(seal_path.read_text())
        require(seal["status"] == "PASS_LOCAL_SOURCE_EXACT_ARTIFACTS", "unqualified core artifacts")
        apf, _, package = require_source_pins(seal["source_pins"])
        require(package == seal["package_sources"], "core source member seal mismatch")
        for entry in seal["artifacts"].values():
            path = canonical(entry["path"], exists=True)
            require(path.is_relative_to(lane) and digest(path) == entry["sha256"], "artifact seal changed")
        core = Path(seal["artifacts"]["wheel" if kind == "wheel" else "sdist-wheel"]["path"])
        sdist = Path(seal["artifacts"]["sdist"]["path"])
        require(apf.verify_artifacts(core, sdist) == package, "install source parity failed")
        native_source = native_provenance()
        core_members = wheel_members(core, "quantbt-engine", "1.2.1")
        native_members = wheel_members(NATIVE, "quantbt-native", "0.4.4")
        require(sum(n.startswith("_quantbt_native/") and n.endswith(".so") for n in native_members) == 1,
                "one exact native extension required")
        require(not set(core_members) & set(native_members), "overlapping distribution members")
        for path, members in ((core, core_members), (NATIVE, native_members)):
            privacy(path, members, seal["source_pins"])
        canonical(EXTERNAL).mkdir(exist_ok=True)
        work = EXTERNAL / kind
        work.mkdir()
        target = work / "site"
        target.mkdir()
        logs = lane / ("install-" + kind + "-logs")
        logs.mkdir()
        env = environment(scratch / ("install-" + kind + "-environment"))
        uv = Path(sys.executable).parent / "uv"
        if not uv.is_file():
            found = shutil.which("uv")
            require(found is not None, "existing uv required; no download fallback")
            uv = Path(found)
        uv = uv.resolve(strict=True)
        logged([uv, "--no-config", "pip", "install", "--python", sys.executable,
                "--offline", "--no-deps", "--no-index", "--link-mode", "copy",
                "--target", target, core, NATIVE], cwd=work, env=env, logs=logs, name="uv-install")
        installed = {n: p.read_bytes() for n, p in tree_files(target).items()}
        combined = {**core_members, **native_members}
        for name, payload in combined.items():
            if not name.endswith(".dist-info/RECORD"):
                require(installed.get(name) == payload, "installed wheel member differs: " + name)
        extra = set(installed) - set(combined)
        prefixes = ("quantbt_engine-1.2.1.dist-info/", "quantbt_native-0.4.4.dist-info/")
        allowed = {p + n for p in prefixes for n in ("INSTALLER", "REQUESTED", "direct_url.json", "uv_cache.json")}
        require(extra <= allowed, "unexpected installed files")
        recorded = set()
        for prefix in prefixes:
            entries = verify_record(installed, prefix + "RECORD", exact=False)
            require(not entries & recorded, "installed distribution RECORD overlap")
            recorded.update(entries)
        require(recorded == set(installed), "unrecorded installed file")
        require(digest(seal_path) == seal_hash and digest(NATIVE) == NATIVE_SHA256,
                "artifact inputs changed during installation")
        require(native_provenance() == native_source, "native source changed during installation")
        require_source_pins(seal["source_pins"])
        result = dict(schema="quantbt.night.n05.install.v1", status="PASS_INSTALLED_BYTES", kind=kind,
            target=str(target), core_wheel=str(core), core_sha256=digest(core), native_wheel=str(NATIVE),
            native_sha256=NATIVE_SHA256, core_seal=str(seal_path), core_seal_sha256=seal_hash,
            native_provenance=native_source,
            source_pins=seal["source_pins"], package_sources=package,
            installed_members={n: hashlib.sha256(v).hexdigest() for n, v in installed.items()},
            native_members={n: hashlib.sha256(v).hexdigest() for n, v in native_members.items()
                            if n.startswith("_quantbt_native/")},
            uv=dict(path=str(uv), sha256=digest(uv)), python=sys.executable,
            records_verified=True, financial_calls=0, consumer_execution="PENDING_SEPARATE_MINUS_I_MINUS_B_PROBE",
            dependency_resolution="NO_DEPS_OFFLINE_EXISTING_ENVIRONMENT_ONLY", publication="NOT_AUTHORIZED")
        save(lane / ("installed-" + kind + ".json"), result)
        return result
    except BaseException:
        failure(lane, "install-" + kind)
        raise
