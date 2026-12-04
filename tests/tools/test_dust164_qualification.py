"""No financial execution in tests of the source/artifact qualification owner."""
import json

import pytest

from tools.q121_runtime import dust164_candidate as candidate
from tools.q121_runtime import dust164_qualify as owner


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def test_budget_is_additive_including_failed_commands(tmp_path, monkeypatch):
    monkeypatch.setattr(owner, "LANE", tmp_path)
    for name, status, seconds in [("a", "PASS", 2.5), ("b", "FAIL_RETAINED", 7.25)]:
        folder = tmp_path / "commands" / name
        put(folder / "entry.json", {})
        put(folder / "receipt.json", dict(status=status, wall_seconds=seconds))
    assert owner.spent_seconds() == 9.75


def test_nonterminal_command_cannot_be_retried_as_a_fresh_budget(tmp_path, monkeypatch):
    monkeypatch.setattr(owner, "LANE", tmp_path)
    put(tmp_path / "commands/a/entry.json", {})
    with pytest.raises(ValueError, match="nonterminal"):
        owner.spent_seconds()


def build_fixture(tmp_path, monkeypatch):
    monkeypatch.setattr(candidate, "ROOT", tmp_path)
    monkeypatch.setattr(candidate, "WHEELS", tmp_path / "wheels")
    rust = {"rust/a.rs": "frozen"}
    monkeypatch.setattr(candidate.q, "pins", lambda **kwargs: rust)
    folder = tmp_path / "commands/build"
    put(folder / "rust-pins.json", rust)
    value = dict(status="PASS", source_unchanged=True,
                 rust_pins_sha256=candidate.q.digest(folder / "rust-pins.json"),
                 command=[owner.PYTHON, "-m", "maturin", "build", "--offline",
                          "--locked", "--release", "--manifest-path", "rust/native_event/Cargo.toml",
                          "--interpreter", owner.PYTHON, "--out", "wheels"])
    put(folder / "receipt.json", value)
    return folder / "receipt.json", value


def test_exact_build_source_identity_is_required(tmp_path, monkeypatch):
    path, value = build_fixture(tmp_path, monkeypatch)
    assert candidate.build_identity(path) == value
    put(path.parent / "rust-pins.json", {"rust/a.rs": "changed"})
    with pytest.raises(ValueError, match="build/source"):
        candidate.build_identity(path)


@pytest.mark.parametrize("field,new", [("status", "FAIL_RETAINED"), ("source_unchanged", False)])
def test_failed_or_mutated_build_never_becomes_candidate(tmp_path, monkeypatch, field, new):
    path, value = build_fixture(tmp_path, monkeypatch)
    value[field] = new
    put(path, value)
    with pytest.raises(ValueError, match="build/source"):
        candidate.build_identity(path)


@pytest.mark.parametrize("flag", ["--offline", "--locked", "--release"])
def test_required_build_flags_cannot_be_omitted(tmp_path, monkeypatch, flag):
    path, value = build_fixture(tmp_path, monkeypatch)
    value["command"].remove(flag)
    put(path, value)
    with pytest.raises(ValueError, match="build/source"):
        candidate.build_identity(path)


@pytest.mark.parametrize("flag", ["--features", "--all-features", "--features=runtime-profiling",
                                  "-F", "-Fruntime-profiling", "--no-default-features"])
def test_profile_feature_overrides_are_not_candidate_builds(tmp_path, monkeypatch, flag):
    path, value = build_fixture(tmp_path, monkeypatch)
    value["command"] += [flag, "runtime-profiling"]
    put(path, value)
    with pytest.raises(ValueError, match="build/source"):
        candidate.build_identity(path)


def test_missing_staged_member_cannot_fall_through_to_installed_module(tmp_path, monkeypatch):
    path, _ = build_fixture(tmp_path, monkeypatch)
    wheel = tmp_path / "wheel.whl"
    wheel.write_bytes(b"synthetic custody bytes, not a native artifact")
    receipt = tmp_path / "candidate.json"
    put(receipt, dict(build_receipt=str(path.relative_to(tmp_path)), wheel="wheel.whl",
                      wheel_sha256=candidate.q.digest(wheel), files={"_quantbt_native/a.so": "missing"}))
    monkeypatch.setattr(candidate, "RECEIPT", receipt)
    monkeypatch.setattr(candidate, "TARGET", tmp_path / "target")
    with pytest.raises(ValueError, match="no installed fallback"):
        candidate.verify_candidate()
