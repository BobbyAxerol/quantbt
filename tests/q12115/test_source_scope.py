"""Current source authority must be exact; historical locks remain historical."""

import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import pytest

from tests.meta_selection.current_source_assertions import verify_convergence_source
from tools.q121_runtime import public15_source as source


@pytest.fixture(scope="module")
def reviewed_source_tree(tmp_path_factory):
    verify_convergence_source()
    with pytest.raises(ValueError, match="unreviewed source scope"):
        source.verify()

    reviewed = "f708184ccf25e77b09859ffe0f2097180629cbed"
    repo = source.ROOT
    manifest_path = source.MANIFEST.relative_to(repo)
    assert source.MANIFEST.read_bytes() == subprocess.check_output(
        ["git", "show", f"{reviewed}:{manifest_path}"], cwd=repo,
    )
    paths = subprocess.check_output(
        ["git", "ls-tree", "-rz", "--name-only", reviewed, "--", "src", "rust"], cwd=repo,
    )
    git_dir = subprocess.check_output(
        ["git", "rev-parse", "--absolute-git-dir"], cwd=repo, text=True,
    ).strip()
    with TemporaryDirectory(dir=tmp_path_factory.getbasetemp()) as scratch:
        worktree = Path(scratch) / "source"
        worktree.mkdir()
        binding = {
            "GIT_DIR": git_dir,
            "GIT_INDEX_FILE": str(worktree.parent / "index"),
            "GIT_WORK_TREE": str(worktree),
        }
        env = {**os.environ, **binding}
        subprocess.run(["git", "read-tree", reviewed], cwd=worktree, env=env, check=True)
        subprocess.run(
            ["git", "checkout-index", "-z", "--stdin"], cwd=worktree, env=env,
            input=paths, check=True,
        )
        yield worktree, binding


@pytest.fixture
def reviewed_source_scope(reviewed_source_tree, monkeypatch):
    worktree, binding = reviewed_source_tree
    for name, value in binding.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(source, "ROOT", worktree)


def test_current_source_has_explicit_exact_disposition(reviewed_source_scope):
    value = source.verify()
    assert value["baseline"] == "cd508830ba370de7a36a4558e7e48f77d8cad7ac"
    assert value["historical_q12114_byte_lock"].startswith("NOT_APPLICABLE")


def test_forged_manifest_cannot_authorize_changed_bytes(reviewed_source_scope, tmp_path, monkeypatch):
    value = source.verify()
    name = next(iter(value["members"]))
    value["members"][name]["current_sha256"] = "0" * 64
    forged = tmp_path / "forged.json"
    forged.write_text(json.dumps(value))
    monkeypatch.setattr(source, "MANIFEST", forged)
    with pytest.raises(ValueError, match="differs"):
        source.verify()


def test_source_outside_explicit_scope_is_not_accepted(reviewed_source_scope, monkeypatch):
    source.verify()
    groups = dict(source.GROUPS)
    groups.pop("legacy_bartouch_compatibility_not_new_accounting")
    monkeypatch.setattr(source, "GROUPS", groups)
    with pytest.raises(ValueError, match="unreviewed source scope"):
        source.expected()
