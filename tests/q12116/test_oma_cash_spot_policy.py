from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.adapters.venue_cash_spot import CashSpotBalanceEvidenceV1, CashSpotVenueBindingV1
from quantbt.adapters.venue_execution import VenueExecutionContextV1, VenueExecutionProfileV1
from quantbt.adapters.venue_policy import VenuePolicyRevisionV1, VenuePolicyScopeV1, resolve_venue_policy
from quantbt.contracts._shared import ContractError
from quantbt.contracts.numeric import DecimalQuantumV1
from quantbt.contracts.profiles import InstrumentDefinitionV1, ProductUnitsV1, ProfileRefV1, RevisionWindowV1
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.orders_q12108.test_public_recorded_reports import balances, endpoint, request as spot_request


def spot_binding(request, *, cutoff=None, evidence=True, account=0):
    venue = "synthetic_cash_spot"
    window = RevisionWindowV1(0, 0, cutoff)
    def_ref = tuple(ProfileRefV1(kind, kind + "-spot", "1")
                    for kind in ("product", "fee", "carry", "risk", "settlement"))
    definition = InstrumentDefinitionV1("ETH-USD", "spot-1", window,
        ProductUnitsV1("ETH", "USD", "USD", "base", "1", payoff="spot_exchange"),
        DecimalQuantumV1("0.01"), DecimalQuantumV1("1"), def_ref)
    scope = VenuePolicyScopeV1(venue, "synthetic", "fixture", "test-owner", "spot-a", "cash", "owned_cash",
        "wallet-a", "cash-a", "master-stp", "net", "cash", "ETH-USD", "ETHUSD", "USD", venue, "ordinary")
    policy = VenuePolicyRevisionV1(scope, "historical_as_of", sha256(b"fixture cash rules").hexdigest(),
        definition.fingerprint, 0, 0)
    proposal = VenueExecutionProfileV1(venue, "cash-1", window, ("https://example.invalid/cash-rules",), policy)
    resolved = resolve_venue_policy((proposal,), scope=scope, mode="historical_as_of", effective_at=0, known_at=0)
    context = VenueExecutionContextV1(resolved, definition, "ETHUSD", "spot-a", 0, 0, 1, "0", margin_mode="cash")
    raw = (CashSpotBalanceEvidenceV1(asset="ETH", custody_scope="wallet-a", available="0", reserved="0"),
           CashSpotBalanceEvidenceV1(asset="USD", custody_scope="wallet-a", available="1000.00", reserved="0"))
    return CashSpotVenueBindingV1(context=context, account=account, instrument=request.order_bundle.instruments[0],
        order_profile=request.order_bundle.profile, currencies=request.currencies, opening_evidence=raw if evidence else ())


def test_native_cash_spot_policy_binds_raw_units_and_keeps_committed_execution():
    request = spot_request()
    bundle = request.order_bundle
    first, *later = bundle.recorded_reports
    charged = replace(first, operation=replace(first.operation, fees=((0, 17, 3017),)))
    request = replace(request, order_bundle=replace(bundle, recorded_reports=(charged, *later)))
    binding = spot_binding(request)
    envelope = FinancialExecutionRequestV1(financial=request)
    default = endpoint().simulate(financial_request=envelope)
    bound = endpoint().simulate(financial_request=envelope, venue_binding=binding)
    metadata = bound.metadata["venue_cash_spot_binding_v1"]
    assert metadata["fingerprint"] == binding.fingerprint
    assert metadata["profile_fingerprint"] == binding.context.profile.fingerprint
    assert metadata["venue_policy_v1"]["scope"]["custody_scope"] == "wallet-a"
    assert metadata["native_order_profile_revision"] == 1
    assert [(row["asset"], row["currency"], row["available_count"], row["reserved_count"])
            for row in metadata["balance_evidence"]] == [("ETH", 1, 0, 0), ("USD", 0, 100000, 0)]
    assert balances(bound.native) == balances(default.native) == {
        (0, 0): (96983, 0, 0, 0, 0, 0, 0), (0, 1): (300, 0, 0, 0, 0, 0, 0),
    }
    assert bound.native.order_execution.original_fill_count == default.native.order_execution.original_fill_count == 3
    assert "venue_cash_spot_binding_v1" not in default.metadata


def test_cash_spot_policy_preserves_the_full_native_account_id():
    account = 2**32 - 1
    request = spot_request()
    bundle = request.order_bundle
    commands = tuple(replace(row, command=replace(row.command, account=account)) for row in bundle.scheduled_commands)
    reports = tuple(replace(row, operation=replace(row.operation, payload=(account, *row.operation.payload[1:])))
                    if row.operation is not None else row for row in bundle.recorded_reports)
    opening = tuple((account, currency, counts) for _, currency, counts in request.opening_balances)
    request = replace(request, accounts=(account,), opening_balances=opening,
        order_bundle=replace(bundle, scheduled_commands=commands, recorded_reports=reports))
    binding = spot_binding(request, account=account)
    result = endpoint().simulate(financial_request=FinancialExecutionRequestV1(financial=request), venue_binding=binding)
    assert result.metadata["venue_cash_spot_binding_v1"]["native_account"] == account
    assert balances(result.native) == {(account, 0): (97000, 0, 0, 0, 0, 0, 0), (account, 1): (300, 0, 0, 0, 0, 0, 0)}


@pytest.mark.parametrize("value", [None, "", "0", "999.999"])
def test_unknown_zero_mismatch_and_sub_quantum_evidence_fail_before_execution(value, monkeypatch):
    request = spot_request()
    binding = spot_binding(request)
    other, quote = binding.opening_evidence
    binding = replace(binding, opening_evidence=(other, replace(quote, available=value)))
    import quantbt.backends.financial_order_adapter as adapter
    monkeypatch.setattr(adapter, "run_financial_replay", lambda request: pytest.fail("must stop before native execution"))
    with pytest.raises(ContractError) as error:
        endpoint().simulate(financial_request=request, venue_binding=binding)
    assert error.value.code == {None: "POLICY_BALANCE_MISSING", "": "POLICY_BALANCE_MISSING",
                                "0": "POLICY_BALANCE_MISMATCH", "999.999": "OFF_GRID"}[value]


@pytest.mark.parametrize("case,expected", [("account", "POLICY_SCOPE_MISMATCH"), ("order-revision", "POLICY_DEFINITION_MISMATCH"),
    ("fee", "POLICY_DEFINITION_MISMATCH"), ("lifetime", "POLICY_WINDOW_MISMATCH")])
def test_native_spot_binding_checks_declared_scope_before_execution(case, expected, monkeypatch):
    from quantbt.core.order_execution import OrderExecutionFee
    request = spot_request()
    binding = spot_binding(request, cutoff=50 if case == "lifetime" else None, evidence=False)
    if case == "account":
        request = replace(request, accounts=(1,))
    elif case == "order-revision":
        request = replace(request, order_bundle=replace(request.order_bundle, profile=replace(binding.order_profile, revision=2)))
    elif case == "fee":
        fee = OrderExecutionFee(currency=0, basis="quote_notional", rate="0.001", minimum_count=0)
        other = replace(binding.instrument, taker_fees=(fee,))
        request = replace(request, order_bundle=replace(request.order_bundle, instruments=(other,)))
    import quantbt.backends.financial_order_adapter as adapter
    monkeypatch.setattr(adapter, "run_financial_replay", lambda request: pytest.fail("must stop before native execution"))
    with pytest.raises(ContractError, match=expected):
        endpoint().simulate(financial_request=request, venue_binding=binding)


def test_declared_currency_evidence_excludes_duplicate_and_foreign_custody():
    binding = spot_binding(spot_request())
    base, quote = binding.opening_evidence
    for rows in ((base, base), (base, replace(quote, custody_scope="wallet-b"))):
        with pytest.raises(ContractError, match="POLICY_BALANCE_SCOPE"):
            replace(binding, opening_evidence=rows)
