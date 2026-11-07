"""Current candidate scope must not silently absorb new financial changes."""
import pytest
import math

from tools.q121_runtime import source16


def test_version_envelope_preserves_historical_source():
    value = source16.verify()
    assert value["pair"] == {"core": "1.2.1", "native": "0.4.4"}
    assert value["historical_source_members_verified"] > 0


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
