"""Later adapters do not invalidate or weaken sealed scientific receipts."""

import subprocess

import pytest

from tools.qms_c03_source_guard import ALLOW, ENTRY, REVIEWED, ROOT, validate_changes, verify, without_c03_sampler


def test_c03_t08_exact_scope():
    from current_source_assertions import current_source_rejects_historical_certificate
    current_source_rejects_historical_certificate(verify)


@pytest.mark.parametrize("name", sorted(ALLOW))
def test_c03_t08_reviewed_adapter_cannot_hide_other_edits(name):
    # The WFO adapter also passes the exact later PRE04 normalization.
    revision = "d0cd95a6696a9a7721859735d1c9fbede394052a" if name == "src/quantbt/backends/reactive_wfo.py" else REVIEWED
    source = subprocess.check_output(["git", "show", f"{revision}:{name}"], cwd=ROOT)
    original = source if name == "src/quantbt/backends/reactive_wfo_sampling.py" else subprocess.check_output(
        ["git", "show", f"{ENTRY}:{name}"], cwd=ROOT)
    assert without_c03_sampler(source, name) == original
    with pytest.raises(AssertionError, match="unapproved C03"):
        without_c03_sampler(source + b"\n# unreviewed calculation\n", name)


@pytest.mark.parametrize("name", ["src/quantbt/walkforward.py", "src/quantbt/optimization/samplers.py",
    "src/quantbt/optimization/meta_selection/ridge.py", "rust/native_event/src/reactive_numeric.rs"])
def test_c03_t08_scope_expansion_rejected(name):
    with pytest.raises(AssertionError, match="unapproved C03"):
        validate_changes([name])
