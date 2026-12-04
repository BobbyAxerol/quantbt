"""Admission and identity of the corrected public entry points; no accounts."""
from dataclasses import replace

import pytest

from quantbt import QuantBTEndpoint, ChronologicalOHLCV1
from quantbt.core.execution_contract import ExecutionContract


@pytest.mark.parametrize("backend", ["reference", "numba", "rust"])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
def test_bracket_selects_corrected_policy_without_forced_terminal_exit(backend, path):
    endpoint = QuantBTEndpoint.intrabar_bracket_chronological(path=path, backend=backend)
    contract = ExecutionContract.from_metadata(endpoint.config.metadata["execution_contract"])
    assert contract.engine_id == "intrabar_bracket_chronological_v1"
    assert contract.same_bar_policy.value == path.lower() + "_path"
    assert contract.entry_margin_policy.value == "post_entry_fee_v1"
    assert contract.close_on_last_bar is False
    assert endpoint.config.report_level == "audit"


@pytest.mark.parametrize("path", [None, "", "AUTO", "conservative", "ohlc", "TICKS"])
def test_bracket_never_guesses_an_observed_path(path):
    with pytest.raises(ValueError, match="explicitly"):
        QuantBTEndpoint.intrabar_bracket_chronological(path=path)


def test_bracket_rejects_contract_override_and_unsupported_backend():
    with pytest.raises(ValueError, match="owns execution_contract"):
        QuantBTEndpoint.intrabar_bracket_chronological(path="OHLC", execution_contract=ExecutionContract.intrabar_bracket())
    with pytest.raises(ValueError, match="backend"):
        QuantBTEndpoint.intrabar_bracket_chronological(path="OHLC", backend="auto")
    with pytest.raises(TypeError, match="boolean"):
        QuantBTEndpoint.intrabar_bracket_chronological(path="OHLC", close_on_last_bar="false")


def test_terminal_close_is_a_distinct_explicit_contract():
    a = QuantBTEndpoint.intrabar_bracket_chronological(path="OHLC")
    b = QuantBTEndpoint.intrabar_bracket_chronological(path="OHLC", close_on_last_bar=True)
    assert a.config.metadata["execution_contract"] != b.config.metadata["execution_contract"]


@pytest.mark.parametrize("mode", ["orders", "strategy"])
@pytest.mark.parametrize("backend", ["python", "rust"])
def test_event_selects_existing_v4_owner_and_audit_profile(mode, backend):
    request = ChronologicalOHLCV1((0, 10), "OHLC")
    endpoint = QuantBTEndpoint.event_driven_chronological(chronology=request, input_mode=mode, backend=backend)
    assert endpoint.config.execution_contract == request
    assert endpoint.config.native_backend == backend
    assert endpoint.config.report_level == "audit"
    assert endpoint.config.execution_contract.to_metadata()["observed_path"] is False


def test_event_does_not_let_financial_or_legacy_options_replace_its_clock():
    request = ChronologicalOHLCV1((0, 10), "OHLC")
    for extras in ({"execution_contract": "event_lifecycle_v3_next_open"},
                   {"accounting_backend": "native_currency_v1"}):
        with pytest.raises(ValueError, match="owns execution_contract"):
            QuantBTEndpoint.event_driven_chronological(chronology=request, **extras)
    with pytest.raises(TypeError, match="ChronologicalOHLCV1"):
        QuantBTEndpoint.event_driven_chronological(chronology=request.to_metadata())


def test_legacy_factory_contracts_are_still_explicitly_different():
    legacy = QuantBTEndpoint.intrabar_bracket_rust()
    current = QuantBTEndpoint.intrabar_bracket_chronological(path="OLHC")
    assert legacy.config.metadata["execution_contract_id"] == "intrabar_bracket_v1"
    assert current.config.metadata["execution_contract_id"] == "intrabar_bracket_chronological_v1"
