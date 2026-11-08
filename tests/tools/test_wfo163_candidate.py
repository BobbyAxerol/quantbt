"""Only explicitly registered native artifact lineages and feature roles are admitted."""
from types import SimpleNamespace

import pytest

from tools.q121_runtime.prepare_candidate import validate_build_features, validate_q121163


def args(**changes):
    return SimpleNamespace(**(dict(phase="q121-16-3", revision=1,
        reuse_q121162=True, reuse_q12111=False, reuse_q12112=False,
        build_receipt=None) | changes))


def test_original_exact_reuse_and_new_source_bound_candidate():
    validate_q121163(args())
    for revision in (2, 3, 4, 5):
        validate_q121163(args(revision=revision, reuse_q121162=False, build_receipt="build/receipt.json"))


@pytest.mark.parametrize("changes", [
    dict(revision=2), dict(revision=3), dict(reuse_q121162=False),
    dict(build_receipt="build/receipt.json"), dict(reuse_q12111=True),
    dict(reuse_q12112=True), dict(revision=2, reuse_q121162=False),
    dict(revision=6, reuse_q121162=False, build_receipt="build/receipt.json"),
])
def test_unregistered_or_mixed_candidate_lineage_rejects(changes):
    with pytest.raises(ValueError):
        validate_q121163(args(**changes))


def test_profile_and_default_artifacts_have_disjoint_feature_roles():
    validate_build_features(3, ["build", "--features", "runtime-profiling"])
    for revision in (2, 4, 5):
        validate_build_features(revision, ["build"])
        with pytest.raises(ValueError):
            validate_build_features(revision, ["build", "--features", "runtime-profiling"])
    with pytest.raises(ValueError):
        validate_build_features(3, ["build"])
