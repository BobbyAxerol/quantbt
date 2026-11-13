"""Opt-in source-review binding for seven fixed requests; never a run grant."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

from .combined_closure import plan_for
from .combined_requests import CASES, qualify_input
from .wire_schema import fingerprint, need

ROOT = Path(__file__).resolve().parents[3]
REVIEW = "docs/upgrades/q121-16-5/reason_source_review.json"
REVIEW_SHA256 = "18259b48e08114f3e7cced4c4156ffb3efab8e6e22be575ca426a94df456dc6b"
REGISTRATION = "docs/upgrades/q121-16-5/REASON_SOURCE_REVIEW_REGISTRATION.md"
REGISTRATION_SHA256 = "ce09a92359ae3f2e8cf433e8a5ebe2650f270ff2952860a8746ecae9f0d5f913"
SOURCE_SET_SHA256 = "35eb858bbb7e99ec7063936d9862fbe1637a8a49fe1ba2e77f3ab16c456d7df5"
ROSTER = "tools/q121_runtime/limited165/actual_roster.json"
ROSTER_SHA256 = "e233ceab6b24648d800fc13122366f0238dc4ed5f5be3baf56c380f825419faa"
PREFIXES = ("rust/crates/quantbt-engine/src/account", "rust/crates/quantbt-engine/src/orders",
            "rust/crates/quantbt-engine/src/session", "rust/crates/quantbt-domain/src")
WHEEL_SHA256 = "e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa"


def _digest(value):
    return hashlib.sha256(value).hexdigest()


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _read(root, relative):
    root = Path(root)
    path = root / relative
    need(not root.is_symlink() and not any(p.is_symlink() for p in
         (path, *path.parents) if p == root or root in p.parents), "reason source symlink")
    need(path.is_file(), "reason source file missing")
    return path.read_bytes()


def reviewed_sources(root=ROOT):
    """Recheck the complete reviewed superset, not a newly sampled reason list."""
    need(_digest(_read(root, REVIEW)) == REVIEW_SHA256, "reason review changed")
    need(_digest(_read(root, REGISTRATION)) == REGISTRATION_SHA256, "reason registration changed")
    need(_digest(_read(root, ROSTER)) == ROSTER_SHA256, "reason getter roster changed")
    pins = {str(p.relative_to(root)): _digest(_read(root, str(p.relative_to(root))))
            for prefix in PREFIXES for p in sorted((Path(root) / prefix).rglob("*.rs"))}
    need(len(pins) == 198 and _digest(_canonical(pins)) == SOURCE_SET_SHA256,
         "reason reviewed source-set changed")
    return pins


@dataclass(frozen=True)
class ReviewedClosure:
    case_id: str
    request_sha256: str
    capture_plan: object
    root: Path

    def certificate(self):
        reviewed_sources(self.root)
        # All other emitter, counter, codec and catch-boundary obligations remain
        # owned by the original proof, including unchanged default certificates.
        from .combined_requests import build
        proof = plan_for(build(self.case_id), case_id=self.case_id, root=self.root)
        old = proof.certificate()
        need(old["request_sha256"] == self.request_sha256, "reason request binding changed")
        need(not old["source_failures"] and old["declared_output_bound"]
             and old["successful_output_bound"], "reason complete-output premise missing")
        need(fingerprint(proof.capture_plan.root) == fingerprint(self.capture_plan.root)
             and proof.capture_plan.identity == self.capture_plan.identity,
             "reason capture layout changed")
        need(self.capture_plan.wheel_sha256 == WHEEL_SHA256, "reason artifact binding changed")
        return dict(old, schema="quantbt.q121165.reviewed_reason_closure.v1",
                    status="SOURCE_BOUND_COMPLETE_OUTPUT_DOMAIN",
                    actual_source_certified=True, complete_output_bound=True,
                    native_execution_authorized=False, native_conformance="NOT_EVALUATED",
                    source_set_sha256=SOURCE_SET_SHA256, review_sha256=REVIEW_SHA256,
                    getter_roster_sha256=ROSTER_SHA256, wheel_sha256=WHEEL_SHA256,
                    capture_identity=self.capture_plan.identity, unresolved=[],
                    meaning="STATIC_SOURCE_BOUND_NOT_NATIVE_CONFORMANCE_OR_RUNTIME_AUTHORITY")


def bind(request, *, case_id, root=ROOT):
    """Explicit request-specific opt-in; no monkeypatch or old guard relaxation."""
    need(type(case_id) is str and case_id in CASES, "reason case not admitted")
    qualified = qualify_input(case_id, request)
    reviewed_sources(root)
    proof = plan_for(request, case_id=case_id, root=root)
    result = ReviewedClosure(case_id, qualified["request_sha256"], proof.capture_plan, Path(root))
    result.certificate()
    return result
