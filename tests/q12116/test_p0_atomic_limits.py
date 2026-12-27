"""Independent gross, cost and inventory checks for the public multi-leg profile."""

from dataclasses import replace
from math import nextafter

import pandas as pd
import pytest

from quantbt import ArbitrageLeg, HedgePolicy

from .test_p0_linear_package import BACKENDS, IDX, LEGS, PRICES, package, run


def dynamic(legs=LEGS, **kw):
    return replace(
        package(legs, **kw),
        hedge_policy=HedgePolicy("signed_contracts", freeze_on_entry=False),
    )


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("reverse", [False, True])
def test_eight_legs_rotate_without_new_signal(backend, reverse):
    extra = tuple(ArbitrageLeg(s, q) for s, q in zip("EFGH", (1, -1, 1, -1)))
    legs = LEGS + extra
    spec = dynamic(
        legs[::-1] if reverse else legs, max_gross_notional=500, min_free_equity=9.4
    )
    # Gross 500. Replacing 1 B with 2 E releases 50 and consumes 50.
    # Cash after fees is 509.4. All legs have to clear together.
    ratios = {"B": pd.Series([-1], index=IDX[2:3]), "E": pd.Series([3], index=IDX[2:3])}
    prices = dict(PRICES, E=25, F=25, G=25, H=25)
    r = run(spec, backend, prices=prices, capital=510, hedge_ratios=ratios)
    assert r.positions.Position_E.tolist() == [0, 1, 3, 0, 0]
    assert r.positions.Position_B.tolist() == [0, -2, -1, 0, 0]
    assert r.equity.tolist() == pytest.approx([510, 509.5, 509.4, 508.9, 508.9])
    assert (
        r.metadata["linear_package_v1"]["ratio_policy"] == "signal_or_ratio_transition"
    )
    assert r.metadata["spread_report"].gross_notional.tolist() == [0, 500, 500, 0, 0]
    blocked = run(
        replace(spec, min_free_equity=nextafter(9.4, 10)),
        backend,
        prices=prices,
        capital=510,
        hedge_ratios=ratios,
    )
    assert blocked.positions.Position_E.tolist() == [0, 1, 1, 0, 0]
    assert blocked.positions.Position_B.tolist() == [0, -2, -2, 0, 0]
    assert blocked.equity.iloc[-1] == pytest.approx(509)
    assert blocked.metadata["package_rejection_report"].iloc[0].details[
        "violations"
    ] == ("min_free_equity",)


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("side", [1, -1])
def test_gross_limit_holds_after_ioc_rejection_but_allows_exit(backend, side):
    # New gross 450 is rejected even though the account can pay it.
    r = run(
        dynamic(max_gross_notional=400),
        backend,
        signal=[0, side, side, side, 0],
        hedge_ratios={"B": pd.Series([-3], index=IDX[2:3])},
    )
    assert r.positions.Position_B.tolist() == [0, -2 * side, -2 * side, -2 * side, 0]
    assert r.equity.iloc[-1] == pytest.approx(999.2)
    report = r.metadata["package_rejection_report"]
    assert report.timestamp.tolist() == [IDX[2]]
    assert report.iloc[0].details["gross_notional"] == 450
    assert report.iloc[0].details["violations"] == ("max_gross_notional",)


@pytest.mark.parametrize("backend", BACKENDS)
def test_funding_consumes_buffer_before_update_but_never_blocks_flat(backend):
    spec = dynamic(min_free_equity=9)
    # 460 - .4 - 2 funding - .05 fee - 450 IM = 7.55 free.
    r = run(
        spec,
        backend,
        capital=460,
        rate=0.01,
        hedge_ratios={"B": pd.Series([-3], index=IDX[2:3])},
    )
    assert r.metadata["package_rejection_report"].iloc[0].details[
        "free_after_im"
    ] == pytest.approx(7.55)
    assert r.positions.Position_B.tolist() == [0, -2, -2, 0, 0]
    assert r.equity.iloc[-1] == pytest.approx(457.2)


@pytest.mark.parametrize("backend", BACKENDS)
@pytest.mark.parametrize("latest", [-2, -3, -4])
def test_deferred_rotation_respects_superseding_decision(backend, latest):
    r = run(
        dynamic(),
        backend,
        signal=[0, 1, 1, 1, 0],
        prices=dict(PRICES, D=[40, 40, None, 40, 40]),
        hedge_ratios={"B": pd.Series([-3, latest], index=IDX[2:4])},
    )
    assert r.positions.Position_B.tolist() == [0, -2, -2, latest, 0]
    assert r.metadata["package_rejection_report"].reason.tolist() == [
        "missing_execution_close"
    ]
    assert r.equity.iloc[-1] == pytest.approx(999.2 - (abs(latest) - 2) * 0.1)


@pytest.mark.parametrize("field", ["min_free_equity", "max_gross_notional"])
@pytest.mark.parametrize("value", [True, -1, float("nan"), float("inf"), "1"])
def test_invalid_limit_is_not_an_implicit_default(field, value):
    with pytest.raises(ValueError, match=field):
        package(**{field: value})


@pytest.mark.parametrize("backend", BACKENDS)
def test_unexecutable_small_delta_blocks_the_other_leg(backend):
    # If the kernel cannot express A's tiny requested change, B must stay flat
    # relative to the previous book as well. No trading costs from a partial rotation.
    r = run(
        dynamic(),
        backend,
        hedge_ratios={
            "A": pd.Series([1.0000000000005], index=IDX[2:3]),
            "B": pd.Series([-3.0], index=IDX[2:3]),
        },
    )
    assert r.positions.Position_B.tolist() == [0, -2, -2, 0, 0]
    assert r.equity.iloc[-1] == pytest.approx(999.2)
    assert r.metadata["package_rejection_report"].timestamp.tolist() == [IDX[2]]


@pytest.mark.parametrize("backend", BACKENDS)
def test_denied_oversize_does_not_become_inventory_for_delta_check(backend):
    # The first decision marginally exceeds the gross limit. The second
    # decision starts from the flat account, not the previously denied size.
    r = run(
        dynamic(max_gross_notional=400),
        backend,
        hedge_ratios={"A": pd.Series([1.0000000000005, 1.0], index=IDX[1:3])},
    )
    assert r.positions.Position_A.tolist() == [0, 0, 1, 0, 0]
    assert r.metadata["package_rejection_report"].timestamp.tolist() == [IDX[1]]
