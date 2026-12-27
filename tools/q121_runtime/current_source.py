"""Strict current-source qualification, not historical financial invariance."""
from __future__ import annotations

import argparse
from dataclasses import dataclass, replace
from functools import lru_cache
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import time
from types import MappingProxyType

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = "docs/upgrades/q121-16-2/transport_source_contract_v2.json"
MANIFEST_SHA256 = "a0bff182c4af46c49112e9819e34683052e711cffd86db3769657532c76d80e3"
SCOPES = ("src", "rust", "contracts", "pyproject.toml", "uv.lock", "MANIFEST.in")
B8_APPROVAL_COMMIT = "05f4128c599c1d0d8ddbcb32c6a951147c1e0713"
B8_SOURCE_COMMIT = "94c01229d167ce1313f89b67435cab2a511f1008"
B8_SOURCE_CHANGES = frozenset({
    "pyproject.toml",
    "src/quantbt/core/financial_transport.py",
    "src/quantbt/optimization/meta_selection/observer.py",
    "src/quantbt/preparation/native_intrabar_requests.py",
    "uv.lock",
})


NEXT_02_03_SOURCE_COMMIT = "15b8071f8eef2bb88a554e971f52e7050491db6f"
NEXT_RELEASE_SOURCE_CHANGES = frozenset({
    "rust/crates/quantbt-engine/src/account/carry/orders/control.rs",
    "rust/crates/quantbt-engine/src/account/carry/orders/dispatch.rs",
    "rust/crates/quantbt-engine/src/account/carry/orders/financial.rs",
    "rust/crates/quantbt-engine/src/account/carry/orders/liquidity.rs",
    "rust/crates/quantbt-engine/src/account/carry/orders/modeled_path_execution.rs",
    "rust/crates/quantbt-engine/src/account/carry/orders/modeled_path_maintenance.rs",
    "rust/crates/quantbt-engine/src/account/carry/orders/modeled_path_protection.rs",
    "rust/crates/quantbt-engine/src/account/carry/orders/modeled_path_suffix.rs",
    "rust/crates/quantbt-engine/src/account/carry/orders/packages/atomic.rs",
    "rust/crates/quantbt-engine/src/account/carry/orders/packages/atomic_helpers.rs",
    "rust/crates/quantbt-engine/src/account/carry/orders/packages/atomic_tests.rs",
    "rust/crates/quantbt-engine/src/account/carry/orders/packages/financial.rs",
    "rust/crates/quantbt-engine/src/account/carry/orders/risk/maintenance_ingress.rs",
    "rust/crates/quantbt-engine/src/account/carry/orders/stp.rs",
    "rust/crates/quantbt-engine/src/checkpoint_codec/labels.rs",
    "rust/crates/quantbt-engine/src/orders/execution_v1/effective_rules.rs",
    "rust/crates/quantbt-engine/src/orders/execution_v1/package_output.rs",
    "rust/crates/quantbt-engine/src/orders/execution_v1/types.rs",
    "rust/crates/quantbt-engine/src/orders/liquidity_v1/types.rs",
    "rust/crates/quantbt-engine/src/orders/packages_v1/types.rs",
    "rust/native_event/src/carry_request.rs",
    "rust/native_event/src/financial_transport.rs",
    "rust/native_event/src/order_output/liquidity.rs",
    "rust/native_event/src/order_output/packages.rs",
    "rust/native_event/src/order_request/guards.rs",
    "rust/native_event/src/order_request/liquidity.rs",
    "rust/native_event/src/order_request/mod.rs",
    "rust/native_event/src/order_request/package_contracts.rs",
    "rust/native_event/src/order_request/packages.rs",
    "rust/native_event/src/order_request/risk_observations.rs",
    "src/quantbt/backends/bar1m_stream_adapter.py",
    "src/quantbt/contracts/bar1m.py",
    "src/quantbt/core/financial_transport.py",
    "src/quantbt/core/liquidity_execution.py",
    "src/quantbt/core/order_business.py",
    "src/quantbt/core/order_contingent.py",
    "src/quantbt/core/order_execution.py",
    "src/quantbt/core/order_maintenance.py",
    "src/quantbt/core/package_execution.py",
    "src/quantbt/core/risk.py",
    "src/quantbt/planning/bar1m.py",
    "src/quantbt/planning/bar1m_active_maintenance.py",
    "src/quantbt/planning/bar1m_cross_margin.py",
    "src/quantbt/planning/point_risk.py",
})
RELEASE_SOURCE_COMMIT = "08d2aa943cfbeef4061eb7d3acd60a8d5482f600"
NEXT07_SOURCE_COMMIT = "ca2624644a473c69193d156249f298c28abaa164"
MAC_SOURCE_COMMIT = "4e817a94e4c3ab74454d2f8d361d7e8239e6e5a0"
P0_SOURCE_COMMIT = "55a5f04710658da9ee06e4526f059e526d30940a"
CURRENT_SOURCE_COMMIT = "e42d37b27d8275283d8db2e972d9ed533b20fba4"
RELEASE_150_DELTA = "docs/upgrades/p0/release-150-source-delta.json"
RELEASE_150_DELTA_SHA256 = "4c7bdf4d7c45ccbcb930bad205bfc247d8fa0ade083b04f32e6d7242d49b8a12"
P0_SOURCE_DELTA = "docs/upgrades/p0/current-source-delta.json"
P0_SOURCE_DELTA_SHA256 = "0595ce704bc463644b95364da09db058ad461a9874d792aea8ec5a1d01eccbcc"
CURRENT_PAIR = ("1.5.0", "0.4.7")
NEXT07_SOURCE_DELTA = "docs/upgrades/q121-16-2/next07_source_delta.json"
NEXT07_SOURCE_DELTA_SHA256 = "a143b7e0284ce86236f1d94a398c7f00679c66098edf085b198149c9cc8509ef"
MAC_SOURCE_DELTA = "docs/upgrades/mac-v0.5/current-source-delta.json"
MAC_SOURCE_DELTA_SHA256 = "4dbff62763e8e23eec1da6600f384c4d3d1931dce42ec0bdb3733d5457222a7a"
RELEASE_IDENTITY_CHANGES = frozenset({
    "contracts/generated_product_manifest.json",
    "contracts/generated_public_api_inventory.json",
    "contracts/native_event_product_registry.json",
    "pyproject.toml",
    "rust/Cargo.lock",
    "rust/crates/quantbt-domain/src/generated_product_contracts.rs",
    "rust/native_event/Cargo.toml",
    "rust/native_event/pyproject.toml",
    "rust/native_event/src/order_ambiguity.rs",
    "src/quantbt/__init__.py",
    "src/quantbt/core/generated_product_contracts.py",
    "src/quantbt/endpoint.py",
    "uv.lock",
})


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_file(root: Path, name: str) -> Path:
    relative = PurePosixPath(name)
    if not name or relative.is_absolute() or ".." in relative.parts or relative.as_posix() != name:
        raise ValueError("noncanonical source/evidence path")
    path = root / name
    if path.is_symlink() or path.resolve() != path or not path.is_file():
        raise ValueError(f"missing/non-file source: {name}")
    return path


def working_names(root: Path, scopes) -> set[str]:
    raw = subprocess.check_output(["git", "ls-files", "--cached", "--others",
        "--exclude-standard", "-z", "--", *scopes], cwd=root)
    return {name.decode() for name in raw.split(b"\0") if name}


@dataclass(frozen=True)
class SourceProfile:
    root: Path
    source_commit: str
    members: MappingProxyType
    historical_inputs: MappingProxyType
    legacy_expectations: MappingProxyType
    pair: tuple[str, str] = ("1.2.1", "0.4.4")

    def assert_member(self, name: str, expected_legacy: str | None = None) -> bytes:
        if name not in self.members:
            raise AssertionError(f"unreviewed source path: {name}")
        if expected_legacy is not None and expected_legacy not in self.legacy_expectations.get(name, ()):
            raise AssertionError(f"unreviewed historical expectation: {name}")
        value = safe_file(self.root, name).read_bytes()
        if sha(value) != self.members[name]:
            raise AssertionError(f"unreviewed current source bytes: {name}")
        return value

    def verify(self) -> dict:
        started = time.perf_counter()
        names = working_names(self.root, SCOPES)
        if names != set(self.members):
            raise AssertionError(f"unreviewed/missing current source paths: {sorted(names ^ set(self.members))}")
        total = 0
        for name in sorted(names):
            total += len(self.assert_member(name))
        for name, digest in self.historical_inputs.items():
            if sha(safe_file(self.root, name).read_bytes()) != digest:
                raise AssertionError(f"historical input changed: {name}")
        return dict(schema="quantbt.q121162.source_qualification.v1",
            status="PASS_EXACT_CURRENT_SOURCE_ONLY", source_commit=self.source_commit,
            pair={"core": self.pair[0], "native": self.pair[1]}, members=len(names),
            source_bytes_checked=total, inventory_scans=1, seconds=time.perf_counter()-started,
            historical_inputs_checked=len(self.historical_inputs),
            historical_financial_invariance_claim_reissued=False,
            native_artifacts_qualified=False, publication="NOT_AUTHORIZED")


@lru_cache(maxsize=2)
def _decode_profile(root: Path, raw: bytes) -> SourceProfile:
    from tools.portfolio_repair_source_guard import _committed_source_hashes
    value = json.loads(raw)
    if (value["schema"] != "quantbt.q121162.current_source_contract.v1"
            or value["identity"] != "q121162-transport-owner-source-only-1.2.1-0.4.4"
            or value["pair"] != {"core": "1.2.1", "native": "0.4.4"}
            or tuple(value["scopes"]) != SCOPES):
        raise AssertionError("current source profile identity/schema differs")
    parent_name = "docs/upgrades/q121-16-2/transport_source_contract.json"
    parent_sha = "27666f967a91f30d31d146ea7ba87fd38c052b0213efba54d5a6d2c6bdb0cade"
    if value.get("parent_contract") != parent_name or value.get("parent_sha256") != parent_sha:
        raise AssertionError("source successor parent binding differs")
    raw_parent = safe_file(root, parent_name).read_bytes()
    if sha(raw_parent) != parent_sha:
        raise AssertionError("historical source contract changed")
    parent = json.loads(raw_parent)
    delta = {name for name in set(value["members"]) | set(parent["members"])
        if value["members"].get(name) != parent["members"].get(name)}
    if delta != set(value["approved_delta"]) or len(delta) != 3:
        raise AssertionError("unreviewed source successor delta")
    commit = value["source_commit"]
    if len(commit) != 40 or any(c not in "0123456789abcdef" for c in commit):
        raise AssertionError("current source commit identity differs")
    # Batch immutable Git blobs once; never cache acceptance of current files.
    if _committed_source_hashes(commit, list(SCOPES)) != value["members"]:
        raise AssertionError("current source manifest does not match committed blobs")
    expected = {}
    for name, digest in value["historical_inputs"].items():
        content = safe_file(root, name).read_bytes()
        if sha(content) != digest:
            raise AssertionError(f"historical input changed: {name}")
        old = json.loads(content)
        if "protected_sources" in old:
            for path, previous in old["protected_sources"].items():
                expected.setdefault(path, set()).add(previous)
        if name.endswith("met-source-amendment-v1.json"):
            for path, entry in old["sources"].items():
                expected.setdefault(path, set()).add(entry["baseline_sha256"])
    return SourceProfile(root, commit, MappingProxyType(dict(value["members"])),
        MappingProxyType(dict(value["historical_inputs"])),
        MappingProxyType({name: frozenset(hashes) for name, hashes in expected.items()}))


def profile() -> SourceProfile:
    raw = safe_file(ROOT, MANIFEST).read_bytes()
    if sha(raw) != MANIFEST_SHA256:
        raise AssertionError("current source contract digest differs")
    return _decode_profile(ROOT, raw)


def _verify_next07_delta(release_members, current_members) -> None:
    _verify_successor_delta(
        "NEXT-07", "quantbt.q121162.convergence_source_delta.v1",
        NEXT07_SOURCE_DELTA, NEXT07_SOURCE_DELTA_SHA256,
        RELEASE_SOURCE_COMMIT, NEXT07_SOURCE_COMMIT, release_members, current_members,
    )


def _verify_successor_delta(label, schema, path, digest, base, successor, before, after):
    raw = safe_file(ROOT, path).read_bytes()
    if sha(raw) != digest:
        raise AssertionError(f"{label} source delta digest differs")
    expected = {
        "schema": schema,
        "base_commit": base,
        "source_commit": successor,
        "scopes": list(SCOPES),
        "approved_delta": {
            name: [before.get(name), after.get(name)]
            for name in before.keys() | after.keys()
            if before.get(name) != after.get(name)
        },
    }
    if json.loads(raw) != expected:
        raise AssertionError(f"unreviewed or missing {label} source delta")


@lru_cache(maxsize=1)
def convergence_profile() -> SourceProfile:
    """Bind source checks through the release, NEXT-07, MAC and P0 successors."""
    from tools.portfolio_repair_source_guard import _committed_source_hashes

    historical = profile()
    for ancestor, descendant in (
        (historical.source_commit, B8_APPROVAL_COMMIT),
        (B8_APPROVAL_COMMIT, B8_SOURCE_COMMIT),
        (B8_SOURCE_COMMIT, NEXT_02_03_SOURCE_COMMIT),
        (NEXT_02_03_SOURCE_COMMIT, RELEASE_SOURCE_COMMIT),
        (RELEASE_SOURCE_COMMIT, NEXT07_SOURCE_COMMIT),
        (NEXT07_SOURCE_COMMIT, MAC_SOURCE_COMMIT),
        (MAC_SOURCE_COMMIT, P0_SOURCE_COMMIT),
        (P0_SOURCE_COMMIT, CURRENT_SOURCE_COMMIT),
        (CURRENT_SOURCE_COMMIT, "HEAD"),
    ):
        subprocess.run(["git", "merge-base", "--is-ancestor", ancestor, descendant], cwd=ROOT, check=True)
    approved = _committed_source_hashes(B8_APPROVAL_COMMIT, SCOPES)
    successor = _committed_source_hashes(B8_SOURCE_COMMIT, SCOPES)
    delta = {name for name in approved.keys() | successor.keys() if approved.get(name) != successor.get(name)}
    if delta != B8_SOURCE_CHANGES:
        raise AssertionError(f"unreviewed/missing Gate E source changes: {sorted(delta ^ B8_SOURCE_CHANGES)}")
    qualified = _committed_source_hashes(NEXT_02_03_SOURCE_COMMIT, SCOPES)
    delta = {name for name in successor.keys() | qualified.keys() if successor.get(name) != qualified.get(name)}
    if delta != NEXT_RELEASE_SOURCE_CHANGES:
        raise AssertionError(f"unreviewed/missing NEXT-02/03 source changes: {sorted(delta ^ NEXT_RELEASE_SOURCE_CHANGES)}")
    release = _committed_source_hashes(RELEASE_SOURCE_COMMIT, SCOPES)
    delta = {name for name in qualified.keys() | release.keys() if qualified.get(name) != release.get(name)}
    if delta != RELEASE_IDENTITY_CHANGES:
        raise AssertionError(f"unreviewed/missing release identity changes: {sorted(delta ^ RELEASE_IDENTITY_CHANGES)}")
    next07 = _committed_source_hashes(NEXT07_SOURCE_COMMIT, SCOPES)
    _verify_next07_delta(release, next07)
    mac = _committed_source_hashes(MAC_SOURCE_COMMIT, SCOPES)
    _verify_successor_delta(
        "MAC", "quantbt.mac.convergence_source_delta.v1",
        MAC_SOURCE_DELTA, MAC_SOURCE_DELTA_SHA256,
        NEXT07_SOURCE_COMMIT, MAC_SOURCE_COMMIT, next07, mac,
    )
    p0 = _committed_source_hashes(P0_SOURCE_COMMIT, SCOPES)
    _verify_successor_delta(
        "P0", "quantbt.p0.convergence_source_delta.v1",
        P0_SOURCE_DELTA, P0_SOURCE_DELTA_SHA256,
        MAC_SOURCE_COMMIT, P0_SOURCE_COMMIT, mac, p0,
    )
    current = _committed_source_hashes(CURRENT_SOURCE_COMMIT, SCOPES)
    _verify_successor_delta(
        "Release 1.5.0", "quantbt.release150.convergence_source_delta.v1",
        RELEASE_150_DELTA, RELEASE_150_DELTA_SHA256,
        P0_SOURCE_COMMIT, CURRENT_SOURCE_COMMIT, p0, current,
    )
    return replace(historical, source_commit=CURRENT_SOURCE_COMMIT, members=MappingProxyType(current), pair=CURRENT_PAIR)


def assert_reviewed_member(name: str, expected_legacy: str | None = None) -> bytes:
    return profile().assert_member(name, expected_legacy)


def verify() -> dict:
    return profile().verify()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", required=True)
    args = parser.parse_args()
    if args.check:
        print(json.dumps(verify(), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
