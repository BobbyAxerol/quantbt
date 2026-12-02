"""Regression coverage for staged and installed CI artifact custody."""

import json
from pathlib import Path
import zipfile

import pytest
import yaml

from tools import check_ci_gate_artifacts, verify_wheels
from tools.ci_native_identity import native_extension_sha256


@pytest.fixture
def distributions(tmp_path):
    core = tmp_path / "quantbt_engine-1.2.1-py3-none-any.whl"
    sdist = tmp_path / "quantbt_engine-1.2.1.tar.gz"
    native = tmp_path / "quantbt_native-0.4.4-cp312-cp312-linux_x86_64.whl"
    core.write_bytes(b"core fixture")
    sdist.write_bytes(b"sdist fixture")
    with zipfile.ZipFile(native, "w") as archive:
        archive.writestr("_quantbt_native/_quantbt_native.so", b"native extension fixture")
    return dict(core_wheel=core, core_sdist=sdist, native_wheel=native)


@pytest.mark.parametrize("staged_native", ("separate", "included"))
def test_capture_checks_distributions_and_native_identity(distributions, staged_native, tmp_path):
    staged_path = tmp_path / "staged.json"
    identity_path = tmp_path / "identity.json"
    names = {role: path.name for role, path in distributions.items()}
    digests = {role: verify_wheels.sha256_file(path) for role, path in distributions.items()}
    staged_hashes = digests.copy()
    if staged_native == "separate":
        names["native_wheel"] = None
        del staged_hashes["native_wheel"]
    staged_path.write_text(json.dumps(dict(
        schema="quantbt-staged-wheel-verification-v1", source_hash_parity=True,
        artifact_sha256=staged_hashes, **names,
    )))
    native = distributions["native_wheel"]
    with zipfile.ZipFile(native) as archive:
        identity = dict(
            schema="quantbt.ci.native_wheel_identity.v1", wheel=str(native),
            wheel_sha256=digests["native_wheel"], extension_sha256=native_extension_sha256(archive),
        )
    identity_path.write_text(json.dumps(identity))
    args = distributions | dict(staged_report=staged_path, native_identity=identity_path, staged_native=staged_native)
    actual = check_ci_gate_artifacts.verify(**args)
    assert actual == {path: verify_wheels.sha256_file(path) for path in (
        *distributions.values(), staged_path, identity_path,
    )}
    for role, path in distributions.items():
        original = path.read_bytes()
        path.write_bytes(original + b"changed after checks")
        with pytest.raises(ValueError, match=role):
            check_ci_gate_artifacts.verify(**args)
        path.write_bytes(original)
    identity_path.write_text(json.dumps(identity | dict(extension_sha256="0" * 64)))
    with pytest.raises(ValueError, match="native extension"):
        check_ci_gate_artifacts.verify(**args)


def test_staged_binding_checks_bytes_before_and_after_verification(distributions, tmp_path, monkeypatch):
    monkeypatch.setattr(verify_wheels, "core_wheel_source_differences", lambda _: {})
    report = verify_wheels.verify_staged_wheels(tmp_path, require_native=True, install=False, bind_artifacts=True)
    assert report["artifact_sha256"] == {role: verify_wheels.sha256_file(path) for role, path in distributions.items()}
    assert report["core_sdist"] == distributions["core_sdist"].name

    def mutate_core(path):
        path.write_bytes(path.read_bytes() + b"changed during verification")
        return {}

    monkeypatch.setattr(verify_wheels, "core_wheel_source_differences", mutate_core)
    with pytest.raises(RuntimeError, match="core_wheel changed during staged verification"):
        verify_wheels.verify_staged_wheels(tmp_path, require_native=True, install=False, bind_artifacts=True)


@pytest.mark.parametrize("workflow,job,staged_native", (
    ("ci", "package", "separate"), ("native", "native-event-api-04", "included"),
))
def test_workflow_retention_uses_bound_receipts(workflow, job, staged_native):
    root = Path(__file__).resolve().parents[1]
    steps = yaml.safe_load((root / f".github/workflows/{workflow}.yml").read_text())["jobs"][job]["steps"]
    verifier, = [step for step in steps if "tools/verify_wheels.py" in step.get("run", "")]
    identity, = [step for step in steps if "tools.ci_native_identity" in step.get("run", "")]
    capture, = [step for step in steps if step.get("uses") == "./.github/actions/retain-ci-gate-evidence"]
    assert "--bind-artifacts" in verifier["run"]
    assert '--github-env "$GITHUB_ENV"' in identity["run"]
    assert capture["with"]["staged-native"] == staged_native
    assert capture["with"]["staged-verification"] in verifier["run"]
    assert capture["with"]["native-identity"] in identity["run"]
