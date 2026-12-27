"""A funding debit crosses a custom capital floor ahead of an atomic reduction."""

from dataclasses import replace

import pytest

from tests.q12116.test_p0_linear_package import BACKENDS, IDX, LEGS, package, run


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("reverse", (False, True))
@pytest.mark.parametrize("retry", (1, -1))
def test_partial_reduction_below_free_floor_cannot_finance_reentry(backend, reverse, retry):
    # Gross 400 at entry, 399.60 after reducing. Funding debits 2 before
    # the reduction. Even after it, free equity = 407.5996 - 399.60 < 9.
    legs = tuple(replace(leg, qty_step=0.001) for leg in LEGS)
    spec = package(legs[::-1] if reverse else legs, min_free_equity=9)
    result = run(
        spec,
        backend,
        capital=410,
        rate=0.01,
        signal=[0, 1, 0.999, retry, 0],
    )
    # Regrowth costs .0004. Reversal costs .7996. Neither changes the book.
    for leg in legs:
        assert result.positions["Position_" + leg.symbol].tolist() == pytest.approx(
            [0, leg.ratio, 0.999 * leg.ratio, 0.999 * leg.ratio, 0], abs=1e-12
        )
    assert result.equity.tolist() == pytest.approx(
        [410, 409.6, 407.5996, 407.5996, 407.2], abs=1e-10
    )
    rejection = result.metadata["package_rejection_report"]
    assert len(rejection) == 1
    assert rejection.timestamp.tolist() == [IDX[3]]
    assert rejection.reason.tolist() == ["atomic_risk_limit"]
    details = rejection.iloc[0].details
    assert details["violations"] == ("min_free_equity",)
    expected_free = 7.5992 if retry == 1 else 6.8
    assert details["free_after_im"] == pytest.approx(expected_free, abs=1e-10)
