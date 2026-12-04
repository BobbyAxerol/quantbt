"""Public request construction and contract checks; no alternate runtime."""

from dataclasses import replace
import json
import math

from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.risk import (
    CollateralSchedule, CollateralTier, MarginParameters, RiskAction,
    RiskActionCapacity, RiskFrame, RiskProfile, RiskRequest, RiskScenario,
)

from .goldens import counts


AT = 10
ABS_TOL = 1e-8
REL_TOL = 1e-12


def price(value):
    if value is None or isinstance(value, FinancialPrice):
        return value
    return FinancialPrice(float(value), AT, AT, maximum_age_ns=100)


def balance(account=0, currency=0, available=100, reserved=0, locked=0,
            principal=0, interest=0, receivable=0, payable=0):
    return (account, currency, tuple(counts(value) for value in
        (available, reserved, locked, principal, interest, receivable, payable)))


def schedule(currency=0, factor=1, *, locked=False):
    return CollateralSchedule(currency, (CollateralTier(None, float(factor)),), locked_eligible=locked)


def profile(account=0, *, currencies=1, method="gross", collateral=None, margin=None, **changes):
    base = RiskProfile(account, 100 + account, 1, AT, AT, 100, method,
        tuple(schedule(currency) for currency in range(currencies)) if collateral is None else tuple(collateral),
        MarginParameters(0.2, 0.1) if margin is None else margin)
    return replace(base, **changes)


def request(*, accounts=(0,), fx=(1,), marks=(), instruments=(),
            opening_balances=None, opening_positions=(), profiles=None,
            scenarios=(), obligations=(), commitments=(), horizons=(), planner=None,
            currencies=None, risk_currency=0, as_of=AT, operations=(), **changes):
    fx_rows, mark_rows = tuple(map(price, fx)), tuple(map(price, marks))
    if currencies is None:
        currencies = tuple(FinancialCurrency("0.01", principal_limit=1_000_000) for _ in fx)
    if profiles is None:
        profiles = tuple(profile(account, currencies=len(currencies)) for account in accounts)
    risk = RiskRequest(RiskFrame(as_of, risk_currency, fx_rows, mark_rows), tuple(profiles),
        tuple(scenarios), tuple(obligations), tuple(horizons), tuple(commitments), planner)
    base = FinancialReplayRequest(tuple(accounts), tuple(currencies), tuple(operations), as_of,
        risk_currency, fx_rows, instruments=tuple(instruments),
        opening_balances=(balance(),) if opening_balances is None else tuple(opening_balances),
        opening_positions=tuple(opening_positions), marks=mark_rows, risk_request=risk, retention="audit")
    return replace(base, **changes)


def with_risk(req, **changes):
    return replace(req, risk_request=replace(req.risk_request, **changes))


def scenario(identifier, marks=(), fx=(1,), factors=None):
    frame = RiskFrame(AT, 0, tuple(map(price, fx)), tuple(map(price, marks)))
    return RiskScenario(identifier, frame, tuple(1.0 for _ in fx) if factors is None else tuple(factors))


def operation(identifier, kind, payload, *, price_value="0", **changes):
    return FinancialOperation(identifier, identifier, kind, tuple(payload), AT, AT,
                              price=str(price_value), **changes)


def fill(identifier, instrument, lots, *, account=0, at_price=100, **changes):
    return operation(identifier, "position_fill", (account, instrument, lots), price_value=at_price, **changes)


def action(identifier, operations, *, kind="reduce", priority=0, capacities=None):
    operations = tuple(operations)
    if capacities is None:
        capacities = tuple(RiskActionCapacity(row.operation_id, abs(row.payload[-1])) for row in operations)
    return RiskAction(identifier, priority, kind, operations, tuple(capacities))


def linear_request(*, cash=10, lots=2, margin=None, **changes):
    profiles = (profile(margin=margin),)
    base = request(instruments=(FinancialInstrument(0, "1"),), marks=(100,),
        opening_balances=(balance(available=cash),), opening_positions=((0, 0, lots, 100.0, 0),),
        profiles=profiles)
    return replace(base, **changes)


def endpoint():
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")


def public(req, owner=None):
    owner = endpoint() if owner is None else owner
    result = owner.simulate(financial_request=req)
    report = result.summary()
    assert result.metadata["backend"] == "rust"
    assert result.metadata["financial_contract"] == "native_currency_v1"
    assert result.metadata["retention"] == "audit"
    assert result.metadata["matching_certified"] is False
    assert owner.full_report() == report
    assert json.loads(json.dumps(report, allow_nan=False)) == report
    assert isinstance(report.get("risk"), dict), (
        "Q121-07 TESTS NEEDED: public result.summary()['risk'] is missing; "
        "wire the native risk bundle and human JSON report, without a fallback"
    )
    risk = report["risk"]
    assert all(type(risk[name]) is int for name in ("schema_version", "as_of", "risk_currency"))
    assert risk["schema_version"] == 1
    assert risk["as_of"] == req.risk_request.frame.as_of
    assert risk["risk_currency"] == req.risk_request.frame.risk_currency
    assert risk["execution_integration_pending"] is True
    assert {"actual", "projected", "adverse", "completion_paths", "planner"} <= risk.keys()
    assert [row["account"] for row in risk["actual"]["units"]] == list(req.accounts)
    for row in risk["actual"]["units"]:
        assert type(row["account"]) is int
        assert isinstance(row["status"], str) and isinstance(row["issues"], list)
        assert all(type(identifier) is int and type(lots) is int for identifier, lots in row["position_lots"])
        assert all(type(currency) is int for currency, _ in row["currency_exposures"])
    return result, risk


def unit(snapshot, account=0):
    rows = [row for row in snapshot["units"] if row["account"] == account]
    assert len(rows) == 1
    return rows[0]


def actual(risk, account=0):
    return unit(risk["actual"], account)


def liquidity(row, currency=0, horizon=AT):
    rows = [item for item in row["liquidity"] if (item["currency"], item["horizon"]) == (currency, horizon)]
    assert len(rows) == 1
    return rows[0]


def number(observed, expected):
    assert isinstance(observed, (float, int)) and not isinstance(observed, bool)
    assert math.isfinite(observed)
    expected = float(expected)
    assert abs(observed - expected) <= ABS_TOL + REL_TOL * abs(expected), (observed, expected)


def values(row, **expected):
    for name, value in expected.items():
        number(row[name], value)


def balances(native):
    return dict(zip(map(tuple, native.balance_keys.reshape(-1, 2).tolist()),
                    native.balance_counts.reshape(-1, 7).tolist(), strict=True))


def action_result(risk, identifier):
    rows = [row for row in risk["planner"]["actions"] if row["action_id"] == identifier]
    assert len(rows) == 1
    return rows[0]


def accounted_preview(req, candidate, preview):
    accounted = with_risk(replace(req, operations=req.operations + candidate.operations), planner=None)
    _, recomputed = public(accounted)
    assert preview == recomputed["actual"]
    return recomputed
