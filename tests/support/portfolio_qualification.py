"""Run the exact portfolio source guard against its reviewed Git inputs."""

from functools import cache
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import pytest

from support.historical_assets import GitSnapshot
from tests.meta_selection.current_source_assertions import verify_convergence_source
from tools import account_metrics_source_guard, generate_public_api_inventory
from tools import m5_12_ci_format_amendment, m5_12_ci_rust_amendment
from tools import m5_12_pct_alias_amendment, m5_12_pct_source_amendment
from tools import m5_12_release120_amendment, m5_12_snapshot_amendment, m5_12_source_guard
from tools import portfolio_repair_source_guard as guard


REVIEWED_QUALIFICATION = "77750d7f65904b0827c0c9e2c85697e666fe1e5d"
REVIEWED_SOURCE = "33f22c6473971d45c09026b5f242a40bd7fa13aa"
AMENDMENTS = (
    account_metrics_source_guard,
    m5_12_source_guard,
    m5_12_pct_source_amendment,
    m5_12_pct_alias_amendment,
    m5_12_snapshot_amendment,
    m5_12_release120_amendment,
    m5_12_ci_format_amendment,
    m5_12_ci_rust_amendment,
)


@cache
def _reviewed_snapshots():
    return GitSnapshot(REVIEWED_SOURCE), GitSnapshot(REVIEWED_QUALIFICATION)


def verify_historical_portfolio_source(tmp_path, monkeypatch):
    verify_convergence_source()
    with pytest.raises(AssertionError, match="unreviewed API inventory bytes"):
        guard.verify_current_source()

    source, authority = _reviewed_snapshots()
    repo = guard.ROOT
    manifest = guard.MANIFEST.relative_to(repo).as_posix()
    qualification = guard.QUALIFICATION.relative_to(repo).as_posix()
    rules = authority.read_json(qualification)
    scopes = rules["scopes"]
    expected_paths = subprocess.check_output(
        ["git", "ls-tree", "-rz", "--name-only", source.commit, "--", *scopes], cwd=repo,
    ).decode().split("\0")
    paths = set(expected_paths) - {""}
    assert len(paths) == 466
    receipts = {entry["path"] for entry in rules["historical_receipts"].values()}
    manifests = {module.MANIFEST_NAME for module in AMENDMENTS}
    manifests.update((manifest, qualification, account_metrics_source_guard.FIRST_NAME))
    assert not paths.intersection(receipts | manifests)

    certifiers = (
        guard, generate_public_api_inventory, *AMENDMENTS,
    )
    for module in certifiers:
        authority.assert_retained(Path(module.__file__).relative_to(repo).as_posix())
    authority.assert_retained("tools/public_inventory_source_amendment.py")
    authority.assert_retained("tools/m5_12_extraction_contract.py")

    git_dir = subprocess.check_output(
        ["git", "rev-parse", "--absolute-git-dir"], cwd=repo, text=True,
    ).strip()
    with TemporaryDirectory(dir=tmp_path) as scratch, monkeypatch.context() as binding:
        staged = Path(scratch) / "source"
        staged.mkdir()
        source.materialize(staged, paths)
        authority.materialize(staged, manifests | receipts)
        # An alternate index gives the unchanged guard a real Git inventory.
        binding.setenv("GIT_DIR", git_dir)
        binding.setenv("GIT_WORK_TREE", str(staged))
        binding.setenv("GIT_INDEX_FILE", str(staged.parent / "index"))
        subprocess.run(["git", "read-tree", source.commit], cwd=staged, check=True)
        binding.setattr(guard, "ROOT", staged)
        binding.setattr(guard, "MANIFEST", staged / manifest)
        binding.setattr(guard, "QUALIFICATION", staged / qualification)
        for name in ("ROOT", "PACKAGE_INIT", "JSON_OUTPUT", "DOC_OUTPUT"):
            path = getattr(generate_public_api_inventory, name)
            binding.setattr(generate_public_api_inventory, name, staged / path.relative_to(repo))
        return guard.verify_current_source()
