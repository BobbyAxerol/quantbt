"""Historical receipts and current C02 financial/scientific source scope."""

import subprocess

import pytest

from tools.qms_c02_source_guard import (
    ENTRY, REVIEWED, ROOT, TOKEN_GETTER, validate_changes, validate_rust_control, verify, without_c02_witness,
)


def test_c02_t08_current_source_guard():
    from current_source_assertions import verify_convergence_source
    from tools import portfolio_repair_source_guard as guard
    from tools.q121_runtime.current_source import convergence_profile

    verify_convergence_source()
    qualification = guard._qualification_manifest()
    historic = guard._historical_receipts(qualification)["c02"]
    assert historic["claim_scope"] == "historical_only" and historic["source"]["financial_rust_unchanged"] is True
    name = "rust/crates/quantbt-execution/src/target.rs"
    original = subprocess.check_output(["git", "show", f"{qualification['baseline_commit']}:{name}"], cwd=ROOT)
    assert convergence_profile().assert_member(name) != original
    with pytest.raises(AssertionError):
        verify()


@pytest.mark.parametrize("name", ["src/quantbt/walkforward.py", "src/quantbt/metrics/performance.py",
                                  "src/quantbt/optimization/meta_selection/ridge.py",
                                  "rust/crates/quantbt-engine/src/account.rs"])
def test_c02_t08_guard_rejects_scope_expansion(name):
    with pytest.raises(AssertionError, match="unapproved"):
        validate_changes([name])


def test_c02_t08_rust_getter_is_additive_only():
    from tools.m5_12_ci_format_amendment import SOURCE_COMMIT, manifest, without_ci_format
    from tools import portfolio_repair_source_guard as guard

    name = "rust/native_event/src/reactive_numeric.rs"
    original = subprocess.check_output(["git", "show", f"{ENTRY}:{name}"], cwd=ROOT)
    formatted = guard._blob(SOURCE_COMMIT, name, manifest(guard)["sources"][name]["after_sha256"])
    source = without_ci_format(formatted, name, guard)
    assert source != formatted
    with pytest.raises(AssertionError, match="unapproved"):
        validate_rust_control(formatted, original)
    validate_rust_control(source, original)
    for invalid in (source + b"\n// other change\n", source.replace(TOKEN_GETTER, b""),
                    source.replace(b".map(|candidate| candidate.core.cancellation_token(py))",
                                   b".map(|candidate| candidate.core.reset())")):
        with pytest.raises(AssertionError, match="unapproved"):
            validate_rust_control(invalid, original)


@pytest.mark.parametrize("name", ["src/quantbt/backends/native_event.py",
                                  "src/quantbt/backends/_native_event_rust.py",
                                  "src/quantbt/backends/reactive_wfo_workers.py",
                                  "src/quantbt/endpoint.py",
                                  "src/quantbt/optimization/meta_selection/observer.py"])
def test_c02_t08_cannot_hide_other_arithmetic_in_reviewed_adapter(name):
    revision = REVIEWED
    if name == "src/quantbt/endpoint.py":
        from tools import portfolio_repair_source_guard as guard

        # Exercise the later Mode5 public-source normalization before the C02 comparison.
        revision = guard._qualification_manifest()["baseline_commit"]
    elif name == "src/quantbt/optimization/meta_selection/observer.py":
        # This reviewed PRE04 snapshot includes the execution-route amendment.
        revision = "d0cd95a6696a9a7721859735d1c9fbede394052a"
    source = subprocess.check_output(["git", "show", f"{revision}:{name}"], cwd=ROOT)
    original = subprocess.check_output(["git", "show", f"{ENTRY}:{name}"], cwd=ROOT)
    assert without_c02_witness(source, name) == original
    with pytest.raises(AssertionError, match="unapproved"):
        without_c02_witness(source + b"\n# unreviewed accounting change\n", name)
