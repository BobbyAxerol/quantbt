"""Source-only binding controls, not accounts or actual native conformance."""
from dataclasses import replace
import subprocess

import pytest

from tools.q121_runtime.limited165 import reason_binding as binding
from tools.q121_runtime.limited165.combined_closure import plan_for
from tools.q121_runtime.limited165.combined_requests import CASES, build

from test_combined_closure import materialize_reviewed_source, reviewed_combined_pins


@pytest.fixture(scope="session")
def reviewed_reason_source_root(tmp_path_factory):
    """Restore the source set named by the original reason-closure proof."""
    commit = "a8d623863e9990c87bc732db35d922301a7b33ce"
    root = tmp_path_factory.mktemp("q121165-reviewed-reason-source")
    names = subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", commit, "--", *binding.PREFIXES],
        cwd=binding.ROOT,
        text=True,
    ).splitlines()
    rust_paths = {name for name in names if name.endswith(".rs")}
    pins = {
        **reviewed_combined_pins(),
        binding.REGISTRATION: binding.REGISTRATION_SHA256,
        binding.REVIEW: binding.REVIEW_SHA256,
        binding.ROSTER: binding.ROSTER_SHA256,
    }
    digests = materialize_reviewed_source(root, commit, rust_paths | pins.keys())
    for name, expected in pins.items():
        assert digests[name] == expected, name
    binding.reviewed_sources(root)
    return root


@pytest.mark.parametrize("case", CASES)
def test_explicit_binding_keeps_original_certificate_and_caps(case, reviewed_reason_source_root):
    request = build(case)
    old = plan_for(request, case_id=case, root=reviewed_reason_source_root).certificate()
    assert not old["actual_source_certified"] and not old["complete_output_bound"]
    proof = binding.bind(request, case_id=case, root=reviewed_reason_source_root)
    certificate = proof.certificate()
    assert certificate["actual_source_certified"] and certificate["complete_output_bound"]
    assert not certificate["native_execution_authorized"]
    assert certificate["native_conformance"] == "NOT_EVALUATED"
    assert certificate["wire"] == old["wire"]
    assert certificate["layout_sha256"] == old["layout_sha256"]
    assert certificate["wheel_sha256"] == binding.WHEEL_SHA256


@pytest.mark.parametrize("target", ("review", "roster", "source", "registration"))
def test_drift_is_rejected_before_binding(monkeypatch, target, reviewed_reason_source_root):
    read = binding._read
    names = {"review": binding.REVIEW, "roster": binding.ROSTER,
             "registration": binding.REGISTRATION}
    wanted = names.get(target, "rust/crates/quantbt-domain/src/quantity_contract.rs")
    messages = {"review": "reason review changed", "roster": "reason getter roster changed",
                "source": "reason reviewed source-set changed",
                "registration": "reason registration changed"}

    def changed(root, name):
        raw = read(root, name)
        return raw + b"\n" if name == wanted else raw

    monkeypatch.setattr(binding, "_read", changed)
    with pytest.raises(ValueError, match=messages[target]):
        binding.bind(build("D04"), case_id="D04", root=reviewed_reason_source_root)


def test_request_and_capture_mutation_cannot_reuse_binding(reviewed_reason_source_root):
    request = build("D04")
    proof = binding.bind(request, case_id="D04", root=reviewed_reason_source_root)
    altered = replace(request, financial=replace(request.financial, as_of=101))
    with pytest.raises(ValueError, match="COMBINED_REQUEST_IDENTITY_CHANGED"):
        binding.bind(altered, case_id="D04", root=reviewed_reason_source_root)
    altered_proof = replace(proof, request_sha256="0"*64)
    with pytest.raises(ValueError, match="reason request binding changed"):
        altered_proof.certificate()


def test_current_source_cannot_reuse_historical_reason_certificate():
    with pytest.raises(ValueError, match="reason reviewed source-set changed"):
        binding.bind(build("D04"), case_id="D04")


def test_symlink_and_missing_source_are_rejected(tmp_path):
    (tmp_path / "file").write_bytes(b"fixed")
    (tmp_path / "alias").symlink_to(tmp_path / "file")
    with pytest.raises(ValueError, match="reason source symlink"):
        binding._read(tmp_path, "alias")
    with pytest.raises(ValueError, match="reason source file missing"):
        binding._read(tmp_path, "missing")


def test_uncertified_case_is_not_silently_substituted():
    with pytest.raises(ValueError, match="reason case not admitted"):
        binding.bind(build("D04"), case_id="G01")
