from hashlib import sha256
from pathlib import Path
import tomllib
import zipfile

import pytest
import yaml

from tools.ci_native_identity import verify


NATIVE_PROJECT = Path(__file__).resolve().parents[1] / "rust/native_event/pyproject.toml"
NATIVE_VERSION = tomllib.loads(NATIVE_PROJECT.read_text())["project"]["version"]


@pytest.fixture
def wheel(tmp_path):
    path = tmp_path / f"quantbt_native-{NATIVE_VERSION}-cp312-cp312-manylinux_2_17_x86_64.whl"
    payload = b"synthetic native fixture"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("_quantbt_native/_quantbt_native.cpython-312-x86_64-linux-gnu.so", payload)
        archive.writestr(f"quantbt_native-{NATIVE_VERSION}.dist-info/METADATA",
                         f"Name: quantbt-native\nVersion: {NATIVE_VERSION}\n")
    prefix = tmp_path / "env"
    loaded = prefix / "lib/python3.12/site-packages/_quantbt_native/native.so"
    loaded.parent.mkdir(parents=True)
    loaded.write_bytes(payload)
    return path, loaded, prefix, payload


def test_fresh_wheel_hash_not_a_tautology_of_loaded_extension(wheel):
    path, loaded, prefix, payload = wheel
    result = verify(path, loaded_path=loaded, loaded_version=NATIVE_VERSION, expected_version=NATIVE_VERSION,
                    prefix=prefix)
    assert result["extension_sha256"] == sha256(payload).hexdigest()
    assert result["wheel_sha256"] == sha256(path.read_bytes()).hexdigest()
    assert not result["publication"]
    loaded.write_bytes(b"stale same-version extension")
    with pytest.raises(ValueError, match="differs from workflow-built"):
        verify(path, loaded_path=loaded, loaded_version=NATIVE_VERSION, expected_version=NATIVE_VERSION, prefix=prefix)


@pytest.mark.parametrize("mutation", ("version", "declaration", "prefix", "metadata", "extension_count"))
def test_mismatched_or_unqualified_identity_fails_closed(wheel, mutation):
    path, loaded, prefix, _ = wheel
    version, declared = NATIVE_VERSION, NATIVE_VERSION
    if mutation == "version":
        version = "0.0.0"
    elif mutation == "declaration":
        declared = "0.0.0"
    elif mutation == "prefix":
        prefix = prefix / "different"
    else:
        with zipfile.ZipFile(path, "a") as archive:
            if mutation == "metadata":
                archive.writestr(f"quantbt_native-{NATIVE_VERSION}.dist-info/second.dist-info/METADATA",
                                 f"Version: {NATIVE_VERSION}")
            else:
                archive.writestr("_quantbt_native/_quantbt_native.extra.so", b"extra")
    with pytest.raises(ValueError):
        verify(path, loaded_path=loaded, loaded_version=version, expected_version=declared, prefix=prefix)


def test_workflow_builds_default_native_before_core_tests_and_pins_its_bytes():
    workflow = yaml.safe_load((Path(__file__).parents[1] / ".github/workflows/ci.yml").read_text())
    steps = workflow["jobs"]["package"]["steps"]
    names = [step.get("name") for step in steps]
    build = names.index("Build local native companion for dependency smoke")
    pin = names.index("Install and pin workflow-built native for core parity tests")
    assert build < pin < names.index("Test")
    assert names.count("Build local native companion for dependency smoke") == 1
    assert "--locked" in steps[build]["with"]["args"]
    assert "--features" not in steps[build]["with"]["args"]
    assert "tools.ci_native_identity" in steps[pin]["run"]
    assert "--export-u09" in steps[pin]["run"]
    test = steps[names.index("Test")]
    assert "if" not in test
    assert "GITHUB_EVENT_NAME" not in test["run"]
    assert "--v3-test-lane current --core-archive-current" in test["run"]
    assert test["shell"] == "bash"
    evidence = steps[names.index("Retain Core regression evidence")]
    assert evidence["with"]["path"] in test["run"]
    assert evidence["if"] == "always()"


@pytest.mark.parametrize("filename,job,test_name,build_name", [
    ("publish.yml", "test", "Test", "Build local native companion for release regression"),
    ("native-release.yml", "certify-native-pair", "Full source regression and certified workload benchmarks", "Build native wheel"),
])
def test_release_regression_keeps_fresh_native_and_host_custody_contract(filename, job, test_name, build_name):
    path = Path(__file__).parents[1] / ".github/workflows" / filename
    steps = yaml.safe_load(path.read_text())["jobs"][job]["steps"]
    names = [step.get("name") for step in steps]
    pin_name = "Install and pin workflow-built native for release regression"
    pin = names.index(pin_name)
    assert names.index(build_name) < pin < names.index(test_name)
    assert names.index("Build isolated QMS regression fixtures") < pin
    assert "--locked" in steps[names.index(build_name)]["with"]["args"]
    assert "--reinstall --no-deps" in steps[pin]["run"]
    assert "tools.ci_native_identity" in steps[pin]["run"]
    assert '--github-env "$GITHUB_ENV"' in steps[pin]["run"]
    assert "--export-u09" in steps[pin]["run"]
    test = steps[names.index(test_name)]
    assert "--sudo-host-tests" in test["run"]
    assert "--keep-going" in test["run"]
    assert "--v3-test-lane current --core-archive-current" in test["run"]
    assert test["env"]["JE_ARROW_MALLOC_CONF"] == "background_thread:false"
    assert test["env"]["Q121_CHRONOLOGY_CAPTURE_DIR"].endswith("/owner")
    assert test["env"]["Q121_CHRONOLOGY_PUBLIC_CAPTURE_DIR"].endswith("/public")
    assert any("--group apf-parquet-tests" in step.get("run", "") for step in steps)
    if filename == "native-release.yml":
        assert steps[pin]["if"] == test["if"]
        assert "--profile release " in test["run"]
        rust = steps[names.index("Rust format, lint, and workspace tests")]
        assert rust["working-directory"] == "rust"
        assert rust["env"]["PYO3_PYTHON"].endswith("/.venv/bin/python")
        assert 'PYTHONPATH="$("$PYO3_PYTHON"' in rust["run"]
        assert 'sysconfig.get_path("purelib")' in rust["run"]
        assert "cargo test --workspace --locked" in rust["run"]
    else:
        assert "--profile ci-core " in test["run"]


@pytest.mark.parametrize("workflow, job, test_name, profile, core_archive", [
    ("native-nightly.yml", "native-nightly", "Run deterministic native corpus and RSS smoke", "native", False),
    ("publish-testpypi.yml", "build", "Run regression", "ci-core", True),
])
def test_secondary_lanes_use_exact_current_roster(workflow, job, test_name, profile, core_archive):
    path = Path(__file__).parents[1] / ".github/workflows" / workflow
    payload = yaml.safe_load(path.read_text())
    steps = {step["name"]: step for step in payload["jobs"][job]["steps"]}
    names = list(steps)
    pin = "Install and pin the workflow-built native wheel"
    assert names.index(pin) < names.index(test_name)
    assert "tools.ci_native_identity" in steps[pin]["run"]
    run = steps[test_name]["run"]
    assert f"tools/run_test_shards.py --profile {profile}" in run
    assert "--v3-test-lane current" in run
    assert ("--core-archive-current" in run) is core_archive
    assert steps[test_name]["shell"] == "bash" and "| tee " in run
    assert "regression.log" in run
    if core_archive:
        assert steps["Checkout release candidate"]["with"]["fetch-depth"] == 0
        validation = "Validate installed core artifacts with the workflow-built native"
        assert steps[validation]["if"] == "inputs.validate_only"
        assert "tools.qms_installed_consumers" in steps[validation]["run"]
        assert steps["Verify TestPyPI release-channel provenance"]["if"] == "!inputs.validate_only"
        assert payload["jobs"]["publish"]["if"] == (
            "github.event_name == 'push' || (github.event_name == 'workflow_dispatch' && !inputs.validate_only)"
        )


def test_identity_cli_exports_only_verified_wheel_hash(wheel, tmp_path, monkeypatch):
    import sys
    from types import SimpleNamespace
    from tools import ci_native_identity as tool

    path, loaded, prefix, payload = wheel
    env, output = tmp_path / "github-env", tmp_path / "identity.json"
    monkeypatch.setitem(sys.modules, "_quantbt_native", SimpleNamespace(__file__=str(loaded)))
    monkeypatch.setattr(sys, "prefix", str(prefix))
    monkeypatch.setattr(tool.metadata, "version", lambda name: NATIVE_VERSION)
    monkeypatch.setattr(sys, "argv", ["ci_native_identity", "--wheel-dir", str(path.parent),
        "--github-env", str(env), "--output", str(output)])
    tool.main()
    assert env.read_text() == "QUANTBT_REPAIR_NATIVE_SHA256=" + sha256(payload).hexdigest() + "\n"
    import json
    assert json.loads(output.read_text())["extension_sha256"] == sha256(payload).hexdigest()
    with pytest.raises(FileExistsError):
        tool.main()


@pytest.mark.parametrize("stale_wrapper", [False, True])
def test_identity_cli_exports_u09_only_for_exact_loaded_package(wheel, tmp_path, monkeypatch, stale_wrapper):
    import json
    import sys
    from types import SimpleNamespace
    from tools import ci_native_identity as tool

    path, loaded, prefix, payload = wheel
    wrapper = loaded.with_name("__init__.py")
    source_bytes = b"from ._quantbt_native import *\n"
    with zipfile.ZipFile(path, "a") as archive:
        archive.writestr("_quantbt_native/__init__.py", source_bytes)
    wrapper.write_bytes(b"stale package" if stale_wrapper else source_bytes)
    env, output = tmp_path / "u09-env", tmp_path / "u09-identity.json"
    monkeypatch.setitem(sys.modules, "_quantbt_native", SimpleNamespace(__file__=str(wrapper)))
    monkeypatch.setitem(sys.modules, "_quantbt_native._quantbt_native", SimpleNamespace(__file__=str(loaded)))
    monkeypatch.setattr(sys, "prefix", str(prefix))
    monkeypatch.setattr(tool.metadata, "version", lambda name: NATIVE_VERSION)
    monkeypatch.setattr(sys, "argv", ["ci_native_identity", "--wheel-dir", str(path.parent),
        "--github-env", str(env), "--output", str(output), "--export-u09"])

    if stale_wrapper:
        with pytest.raises(ValueError, match="wrapper differs from workflow-built wheel"):
            tool.main()
        assert not env.exists() and not output.exists()
        return

    tool.main()
    extension_sha256 = sha256(payload).hexdigest()
    assert dict(line.split("=", 1) for line in env.read_text().splitlines()) == {
        "QUANTBT_REPAIR_NATIVE_SHA256": extension_sha256,
        "QUANTBT_U09_NATIVE_PACKAGE_ORIGIN": str(wrapper),
        "QUANTBT_U09_NATIVE_EXTENSION_ORIGIN": str(loaded),
        "QUANTBT_U09_NATIVE_EXTENSION_SHA256": extension_sha256,
    }
    assert json.loads(output.read_text())["package_sha256"] == sha256(source_bytes).hexdigest()
