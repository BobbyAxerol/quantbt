"""New exact source amendment must not weaken historical seals."""

from hashlib import sha256
import json
import subprocess

import pytest

from tools import qms_pre04_source_guard as guard
from tools.qms_pre05_source_guard import ENTRY as REVIEWED_PRE04, without_pre05


def test_pre04_scope_source_and_no_financial_or_scientific_change():
    from current_source_assertions import current_source_rejects_historical_certificate
    current_source_rejects_historical_certificate(guard.verify)
    assert len(guard.ALLOW) == 13


@pytest.mark.parametrize("name", sorted(guard.ALLOW))
def test_unreviewed_bytes_never_become_whole_file_exemptions(name):
    reviewed = subprocess.check_output(["git", "show", f"{REVIEWED_PRE04}:{name}"], cwd=guard.ROOT)
    assert sha256(reviewed).hexdigest() == json.loads(guard.MANIFEST.read_text())["source_sha256"][name]
    source = reviewed
    if name in {"src/quantbt/endpoint.py", "src/quantbt/walkforward.py"}:
        from tools.portfolio_repair_source_guard import _qualification_manifest

        # These files pass through the later Mode5 public-source gate first.
        revision = _qualification_manifest()["baseline_commit"]
        source = subprocess.check_output(["git", "show", f"{revision}:{name}"], cwd=guard.ROOT)
        assert without_pre05(source, name) == reviewed
    assert guard.without_pre04(source, name) == guard.baseline(name)
    with pytest.raises(AssertionError, match="unreviewed"):
        guard.without_pre04(source+b"\n# unreviewed mutation\n", name)


def test_original_pre03_receipt_and_source_manifest_are_immutable():
    names = ["benchmarks/optimization/meta_selection/qms_pre_e06_03_"+s+".json"
             for s in ("reviewed_source", "closure", "cost")]
    for name in names:
        archived = subprocess.check_output(["git", "show", f"{guard.ENTRY}:{name}"], cwd=guard.ROOT)
        assert (guard.ROOT/name).read_bytes() == archived


def test_existing_c04_original_receipt_normalization():
    from tools.qms_c04_source_guard import verify
    from current_source_assertions import current_source_rejects_historical_certificate
    from tools.qms_c04_source_guard import ALLOW
    current_source_rejects_historical_certificate(verify)
    assert len(ALLOW) == 4
