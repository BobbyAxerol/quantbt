"""Regression coverage for staged and installed CI artifact custody."""

import json
import os
from pathlib import Path
import subprocess
import zipfile

import pytest
import yaml

from tools import check_ci_gate_artifacts, verify_wheels
from tools.ci_native_identity import native_extension_sha256


ROOT = Path(__file__).resolve().parents[1]
CHECKOUT_ACTION = "./.github/actions/verify-ci-dispatch-checkout"
RETAIN_ACTION = "./.github/actions/retain-ci-gate-evidence"


def action_steps(action):
    return yaml.safe_load((ROOT / action / "action.yml").read_text())["runs"]["steps"]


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
    declaration = yaml.safe_load((ROOT / f".github/workflows/{workflow}.yml").read_text())
    dispatch = declaration[True]["workflow_dispatch"]["inputs"]
    steps = declaration["jobs"][job]["steps"]
    verifier, = [step for step in steps if "tools/verify_wheels.py" in step.get("run", "")]
    identity, = [step for step in steps if "tools.ci_native_identity" in step.get("run", "")]
    preflight, = [step for step in steps if step.get("uses") == CHECKOUT_ACTION]
    capture, = [step for step in steps if step.get("uses") == RETAIN_ACTION]
    assert steps[0]["uses"].startswith("actions/checkout@")
    assert steps[1] == preflight
    assert preflight["if"] == capture["if"] == "github.event_name == 'workflow_dispatch'"
    recheck, archive, _ = action_steps(RETAIN_ACTION)
    assert recheck["uses"] == CHECKOUT_ACTION
    for name in ("commit", "tree"):
        dispatch_key = f"expected_{name}"
        action_key = f"expected-{name}"
        workflow_input = "${{ inputs." + dispatch_key + " }}"
        action_input = "${{ inputs." + action_key + " }}"
        assert dispatch[dispatch_key]["type"] == "string"
        assert dispatch[dispatch_key]["required"] is True
        assert preflight["with"][action_key] == capture["with"][action_key] == workflow_input
        assert recheck["with"][action_key] == archive["env"][dispatch_key.upper()] == action_input
        assert f"{dispatch_key}=%s" in archive["run"]
    assert "sha256sum ci-gate-evidence/checkout.txt" in archive["run"]
    assert "--bind-artifacts" in verifier["run"]
    assert '--github-env "$GITHUB_ENV"' in identity["run"]
    assert capture["with"]["staged-native"] == staged_native
    assert capture["with"]["staged-verification"] in verifier["run"]
    assert capture["with"]["native-identity"] in identity["run"]


@pytest.mark.parametrize(("changed_input", "replacement", "error"), (
    (None, None, None),
    ("EXPECTED_COMMIT", "0" * 40, "dispatch event or approved commit"),
    ("EXPECTED_TREE", "0" * 40, "approved tree"),
    ("GITHUB_SHA", "0" * 40, "dispatch event or approved commit"),
    ("EXPECTED_COMMIT", "", "full lowercase commit and tree SHAs"),
    ("EXPECTED_TREE", "0" * 39, "full lowercase commit and tree SHAs"),
))
def test_dispatch_checks_both_approved_objects(tmp_path, changed_input, replacement, error):
    def git(*args):
        return subprocess.check_output(("git", *args), cwd=tmp_path, text=True).strip()

    git("init", "--quiet")
    tree = git("write-tree")
    commit = git("-c", "user.name=CI Fixture", "-c", "user.email=ci@example.test",
                 "-c", "commit.gpgSign=false", "commit-tree", tree, "-m", "CI fixture")
    git("update-ref", "HEAD", commit)
    env = dict(os.environ, EXPECTED_COMMIT=commit, EXPECTED_TREE=tree, GITHUB_SHA=commit)
    if changed_input is not None:
        env[changed_input] = replacement
    preflight, = action_steps(CHECKOUT_ACTION)
    result = subprocess.run(
        ("bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c", preflight["run"]),
        cwd=tmp_path, env=env, capture_output=True, text=True, check=False,
    )
    if error is None:
        assert result.returncode == 0, result.stderr
    else:
        assert result.returncode == 1
        assert error in result.stderr
