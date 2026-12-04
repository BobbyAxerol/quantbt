"""Explicit current-source scope, not a rewrite of historical byte-lock tests."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
BASE = "cd508830ba370de7a36a4558e7e48f77d8cad7ac"
MANIFEST = ROOT / "docs/upgrades/q121-15/source_authority_changes_v4.json"
GROUPS = {
    "legacy_bartouch_compatibility_not_new_accounting": (
        "rust/crates/quantbt-engine/src/session.rs",
        "rust/crates/quantbt-engine/src/session/q121_order_semantics_tests.rs"),
    "step_dispatch_and_actual_counters": (
        "src/quantbt/backends/_native_event_rust.py", "src/quantbt/backends/native_event.py",
        "src/quantbt/backends/native_step_access.py"),
    "cold_public_views_and_explicit_unsupported_wfo": (
        "src/quantbt/backends/financial_replay_adapter.py", "src/quantbt/backtester.py",
        "src/quantbt/core/results.py", "src/quantbt/core/types.py", "src/quantbt/endpoint.py",
        "src/quantbt/portfolio.py", "src/quantbt/wfo_execution.py",
        "src/quantbt/diagnostics/decisions/report.py", "src/quantbt/diagnostics/apf/results.py",
        "src/quantbt/viz/__init__.py", "src/quantbt/viz/plots.py",
        *("src/quantbt/viz/" + name + ".py" for name in (
            "domain_account", "domain_apf", "domain_api", "domain_data", "domain_financial",
            "domain_layout", "domain_renderer", "domain_research", "domain_retained",
            "domain_types", "domain_views", "domain_wfo", "domain_financial_detail"))),
    "apf_validation_cache_and_identical_depth_recurrence": (
        "src/quantbt/diagnostics/apf/service.py", "src/quantbt/metrics/reporting/drawdown.py"),
}


def expected():
    allowed = {name: group for group, names in GROUPS.items() for name in names}
    changed = set(subprocess.check_output(["git", "diff", "--name-only", BASE, "--", "src", "rust"],
        cwd=ROOT, text=True).splitlines())
    untracked = subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard", "--", "src", "rust"],
        cwd=ROOT, text=True).splitlines()
    changed.update(untracked)
    if changed != set(allowed):
        raise ValueError(f"unreviewed source scope: extra={sorted(changed-set(allowed))}, missing={sorted(set(allowed)-changed)}")
    members = {}
    for name in sorted(changed):
        old = subprocess.run(["git", "show", BASE + ":" + name], cwd=ROOT, capture_output=True)
        current = ROOT / name
        if current.is_symlink() or not current.is_file():
            raise ValueError(f"source member missing or symlinked: {name}")
        members[name] = dict(responsibility=allowed[name],
            baseline_sha256=hashlib.sha256(old.stdout).hexdigest() if old.returncode == 0 else None,
            current_sha256=hashlib.sha256(current.read_bytes()).hexdigest())
    return dict(schema="quantbt.q12115.current_source_scope.v1", baseline=BASE, members=members,
        historical_q12114_byte_lock="NOT_APPLICABLE_TO_APPROVED_Q12115_CHANGES_NOT_RELABELLED_PASS",
        scope="SOURCE_BOUND_ONLY_NOT_INSTALLED_OR_RELEASE_CERTIFICATION",
        financial_claim="No blanket financial-unchanged claim; narrow BarTouch compatibility is tested independently.",
        publication="NOT_AUTHORIZED")


def verify():
    value = expected()
    if json.loads(MANIFEST.read_text()) != value:
        raise ValueError("current source differs from reviewed exact manifest")
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", action="store_true")
    args = parser.parse_args()
    if args.freeze:
        with MANIFEST.open("x") as stream:
            json.dump(expected(), stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n")
    value = verify()
    print(json.dumps(dict(status="PASS_EXACT_CURRENT_SCOPE", members=len(value["members"]),
        manifest_sha256=hashlib.sha256(MANIFEST.read_bytes()).hexdigest())))


if __name__ == "__main__":
    main()
