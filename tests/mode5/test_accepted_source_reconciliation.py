"""Exact already-approved source reconciliation; no engine/math amendment."""

import json

import pytest

from tests.meta_selection.current_source_assertions import current_source_rejects_historical_certificate
from tests.metrics.source_guard import assert_protected_bytes, committed_blob
from tools.mode5_accepted_source_guard import MANIFEST, ROOT, without_accepted_research_source
from tools.mode5_public_source_guard import without_continuous


MANIFEST_DATA = json.loads(MANIFEST.read_bytes())


@pytest.fixture(scope='module')
def accepted_blobs():
    commit = MANIFEST_DATA['owner_disposition']['commit']
    return {
        name: committed_blob(commit, name, item['accepted_sha256'])
        for name, item in MANIFEST_DATA['sources'].items()
    }


@pytest.mark.parametrize('name', tuple(MANIFEST_DATA['sources']))
def test_only_exact_owner_accepted_source_normalizes_to_its_known_parent(name, accepted_blobs):
    item = MANIFEST_DATA['sources'][name]
    accepted = accepted_blobs[name]
    parent = committed_blob(item['before_commit'], name, item['before_sha256'])
    assert without_accepted_research_source(accepted, name) == parent
    assert without_accepted_research_source(parent, name) == parent
    for invalid in (accepted + b'\n# unapproved\n', b'unrelated-source'):
        assert without_accepted_research_source(invalid, name) == invalid


def test_current_source_requires_the_convergence_profile():
    from tools.m5_12_source_guard import verify_current_source

    current_source_rejects_historical_certificate(verify_current_source)


@pytest.mark.parametrize('name', ('src/quantbt/endpoint.py', 'src/quantbt/walkforward.py'))
def test_original_mode5_guard_still_rejects_arbitrary_mutation(name, accepted_blobs):
    original = accepted_blobs[name]
    assert without_continuous(original, name) != original
    with pytest.raises(AssertionError, match='unreviewed Mode5 public bytes'):
        without_continuous(original + b'\n# unapproved\n', name)


def test_unknown_paths_are_not_a_whitelist():
    source = b'unknown-source'
    assert without_accepted_research_source(source, 'not-an-admitted-path') == source


def test_metrics_guards_preserve_all_four_original_accessor_owner_paths(accepted_blobs):
    baseline = json.loads((ROOT / 'docs/metrics/evidence/met01/baseline.json').read_bytes())
    for name, source in accepted_blobs.items():
        expected = baseline['protected_sources'][name]
        assert_protected_bytes(name, expected, source)
        with pytest.raises(AssertionError):
            assert_protected_bytes(name, expected, source + b'\n__unreviewed_source__ = True\n')
