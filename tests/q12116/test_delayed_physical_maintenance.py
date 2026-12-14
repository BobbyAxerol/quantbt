"""A delayed maintenance IOC owns a physical leg, not the net position."""

from dataclasses import asdict, replace
import sys
from types import SimpleNamespace

import pytest
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import ContractError
from quantbt.core.financial_replay import native_financial_module
from tests.algorithms_q12110.test_q12110_public import fills, reports

from .test_hedge_cross_pool import pooled
from .test_hedge_funding_liquidation import _ledger, _maintenance_case, _risk
from .test_hedge_order_lifecycle import run_hedge
from .test_hedge_position_observers import _receive
from .test_modeled_immediate_match_frontier import _command, _event, _quote
from .test_order_funding_collisions import restart

CAP = "financial_physical_hedge_maintenance_latency_v1"


def delayed(side, horizon=40, *, recovery=False, manual=0, depth=2, early=False):
    sell = side == "long"
    direction, price = (-1, 65) if sell else (1, 55)
    cmds = (
        (_command(201, 13, 0, 1, manual, 60, tif="ioc", reduce_only=True),)
        if manual
        else ()
    )
    req = _maintenance_case(
        side,
        direction,
        price,
        60,
        horizon=horizon,
        feedback=3,
        commands=cmds,
        sides=((201, "short"),) if manual else (),
    )
    f = req.financial
    orders = f.order_bundle
    arrival = 14 if early else 16
    quotes = tuple(q for q in orders.opportunities if q.available_at < 14)
    if manual and horizon >= 15:
        quotes += (_quote(62, 15, 1, manual, 60),)
    if horizon >= arrival:
        quotes += (_quote(61, arrival, direction, depth, price),)
    if recovery and horizon >= 15:
        mark = _event(503, 15, "mark", (0, 1000), reference="105")
        f = replace(
            f,
            carry_bundle=replace(f.carry_bundle, events=(*f.carry_bundle.events, mark)),
        )
    profile = replace(orders.profile, submit_latency_ns=2)
    req = replace(
        req,
        handshake=None,
        financial=replace(
            f, order_bundle=replace(orders, profile=profile, opportunities=quotes)
        ),
    )
    # Recovery is a new carry fact. The immutable report policy must
    # remain identical across the prefix and suffix.
    if recovery:
        caps = (
            *req.handshake.required_capabilities,
            "financial_stream_committed_risk_report_v1",
        )
        req = replace(req, handshake=replace(req.handshake, required_capabilities=caps))
    return req


@pytest.mark.parametrize("cut", [13, 14, 15, 16, 18])
@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize(
    "case", ["normal", "recovery", "expired", "one", "reduced", "changed", "flat"]
)
def test_arrival_rechecks_own_side_before_feedback(side, case, cut):
    manual = {"reduced": 2, "changed": 3, "flat": 6}.get(case, 0)
    kwargs = dict(
        recovery=case == "recovery",
        manual=manual,
        depth=1 if case == "one" else 2,
        early=case == "expired",
    )
    full = delayed(side, **kwargs)
    out = run_hedge(full)
    denied = case == "recovery" or (side == "short" and manual > 2)
    n = 0 if denied or case == "expired" else kwargs["depth"]
    long_close, short_close = (n, 0) if side == "long" else (0, n)
    # Cents. Entry fees leave 9800. A manual buy at 60 realizes 50 per lot.
    cash = (
        9800
        + manual * 5000
        - 100 * int(manual > 0)
        - long_close * 3500
        + short_close * 5500
        - 100 * int(n > 0)
    )
    expected = {
        "long": (10 - long_close, 100.0, -3500 * long_close),
        "short": (
            -6 + manual + short_close,
            110.0 if manual < 6 else 0.0,
            5000 * manual + 5500 * short_close,
        ),
    }
    assert _ledger(out) == ((cash, 0, 0, 0), expected)
    mark = 105 if case == "recovery" else 60
    nav = (
        cash / 100
        + (10 - long_close) * (mark - 100)
        + (6 - manual - short_close) * (110 - mark)
    )
    gross = (16 - manual - n) * mark
    assert _risk(out) == pytest.approx(
        (nav, gross, 0.05 * gross, 0.01 * gross, max(0, 0.01 * gross - nav))
    )
    assert [
        (r["economic_at"], r["received_at"], r["fill_delta_lots"], r["side"])
        for r in fills(out)
        if r["order_id"] == 301
    ] == ([(16, 19, n, -1 if side == "long" else 1)] if n else [])
    assert (
        "MAINTENANCE_MANDATE_CHANGED" in out.native.order_execution.report_reasons
    ) == denied
    restored = restart(delayed(side, cut, **kwargs), full)
    assert reports(restored) == reports(out)
    assert _ledger(restored) == _ledger(out)
    assert _risk(restored) == _risk(out)
    for page in ("cash_postings", "position_postings", "fees"):
        actual = restored.financial_audit_page("account." + page, 0)
        direct = out.financial_audit_page("account." + page, 0)
        # A restored session has a different process-local owner handle.
        assert actual["rows"] == direct["rows"]


def test_pool_does_not_inherit_single_account_latency():
    req = delayed("short")
    with pytest.raises(ContractError, match="delayed hedge IOC"):
        replace(req, financial=pooled(req.financial, donor=100), handshake=None)


def test_only_delayed_hedge_needs_the_new_reader(monkeypatch):
    assert (
        CAP not in _maintenance_case("short", 1, 55, 60).handshake.required_capabilities
    )
    req = delayed("long")
    assert CAP in req.handshake.required_capabilities
    old = replace(
        req.handshake,
        required_capabilities=tuple(
            c for c in req.handshake.required_capabilities if c != CAP
        ),
    )
    monkeypatch.setitem(
        sys.modules,
        "_quantbt_native",
        SimpleNamespace(q121_boundary_descriptor=lambda: asdict(old)),
    )
    with pytest.raises(ContractError, match=f"MISSING_NATIVE_CAPABILITY.*{CAP}"):
        native_financial_module(req)


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("manual", [0, 2, 3, 6])
def test_feedback_never_publishes_the_physical_close_at_arrival(side, manual):
    req = delayed(side, manual=manual)
    with NativeFinancialStreamSessionV2(req) as session:
        observed = {at: counts for at, counts, _ in _receive(session)}
    assert observed[13] == (10, -6, 0)
    if manual:
        assert observed[18] == (10, -6 + manual, 0)
    long_close = 2 if side == "long" else 0
    short_close = 2 if side == "short" and manual <= 2 else 0
    assert observed[19] == (10 - long_close, -6 + manual + short_close, 0)


def test_native_refuses_omitted_side_delay_capability():
    from _quantbt_native import _quantbt_native as native

    req = delayed("long")
    stripped = replace(
        req.handshake,
        required_capabilities=tuple(
            c for c in req.handshake.required_capabilities if c != CAP
        ),
    )
    with pytest.raises(ContractError, match=f"MISSING_REQUIRED_CAPABILITY.*{CAP}"):
        replace(req, handshake=stripped)
    # Exercise the reader independently of dataclass construction.
    object.__setattr__(req, "handshake", stripped)
    with pytest.raises(ValueError, match=f"MISSING_REQUIRED_CAPABILITY.*{CAP}"):
        native.NativeFeedbackSessionCore.from_financial_request(req)
