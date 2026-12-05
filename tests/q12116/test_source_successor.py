"""Current candidate scope must not silently absorb new financial changes."""
import pytest
import math

from tests.meta_selection.current_source_assertions import verify_convergence_source
from tools.q121_runtime import current_source, source16


def test_old_version_only_envelope_rejects_new_financial_source_and_requires_exact_successor():
    # NAV/transport are approved financial additions, not version-only changes.
    # Never expand source16.ALLOWED or reissue its historical invariance claim.
    with pytest.raises(ValueError, match="outside version envelope"):
        source16.verify()
    # profile() verifies the historical manifest against its complete Git source inventory.
    historical = current_source.profile()
    assert historical.source_commit == "952c0dd05feb0a1a69db15c7b2231021a74aa7a0"
    assert len(historical.members) == 777
    with pytest.raises(AssertionError, match="unreviewed/missing current source paths"):
        historical.verify()

    value = verify_convergence_source()
    assert value["pair"] == {"core": "1.3.0", "native": "0.4.5"}
    assert not value["historical_financial_invariance_claim_reissued"]


@pytest.mark.parametrize("changes", [set(), source16.ALLOWED | {"src/quantbt/core/engine.py"}, source16.ALLOWED - {"rust/Cargo.lock"}])
def test_unreviewed_source_and_missing_version_member_are_rejected(changes):
    with pytest.raises(ValueError, match="unreviewed"):
        source16.verify(changes)


def test_redeemed_positive_extreme_nav_keeps_finite_log():
    from quantbt.metrics.reporting.flow_units import exact_interval
    result = exact_interval(1., 1e200, 0., ((1e-200, 0., -1e-200),))
    assert result.log_return == math.log(1e-200) - math.log(1e200)
    assert result.log_reason is None
    assert result.terminal_reason == "FULL_REDEMPTION_SCOPE_END_REQUIRED"


@pytest.mark.parametrize("closing", [1e-100, 0.1, 1., 100., 1e100])
def test_ordinary_positive_interval_retains_original_log_bits(closing):
    from quantbt.metrics.reporting.flow_units import exact_interval
    result = exact_interval(1., 100., closing, ())
    assert result.log_return.hex() == math.log(closing / 100.).hex()
