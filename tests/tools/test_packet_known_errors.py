import pytest

from tools.q121_runtime.packet_public import known_errors as k


@pytest.mark.parametrize("message", (
    "Capacity; failed_operation=None",
    'InvalidInput("financial replay version"); failed_operation=None',
    'NumericContract("INVALID_NUMERIC_POLICY", "FeeCurrencyRole"); failed_operation=Some(7)',
))
def test_only_fixed_source_payloads_are_known_financial_errors(message):
    row, table = k.reason(message)
    assert row["message_bytes"] <= 168
    assert not table.unproved


@pytest.mark.parametrize("message", (
    'NumericContract("NUMERIC_OVERFLOW", "value"); failed_operation=None',
    'NumericContract("financial replay version", "financial replay version"); failed_operation=None',
    'InvalidInput("new unknown source"); failed_operation=None',
    "financial order session: Capacity; failed_operation=None",
    "InjectedPrecommit; failed_operation=None",
))
def test_other_variant_pair_prefix_or_injection_remains_uncertified(message):
    with pytest.raises(k.c.Uncertified):
        k.reason(message)
