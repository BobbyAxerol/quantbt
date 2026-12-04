"""Unqualified autonomous/effective-rule tuples fail before native mutation."""
from dataclasses import replace

import pytest

from quantbt.core.financial_wfo_economics import financial_wfo_economics_identity
from .test_public_runtime import build,provider
from .test_economics_risk import request


@pytest.mark.parametrize("field",["fee_profiles","definition_events","algorithm_bundle",
    "package_bundle","liquidity_bundle"])
def test_unqualified_rule_and_autonomous_contract_has_no_silent_family(field):
    value = request()
    # Bypass only the input dataclass validator to isolate the nominal family
    # check; no malformed fixture is submitted to the native financial owner.
    bundle = replace(value.order_bundle)
    object.__setattr__(bundle,field,(object(),) if field.endswith("profiles") or field.endswith("events") else object())
    with pytest.raises(NotImplementedError,match="effective rules/algorithm"):
        financial_wfo_economics_identity(replace(value,order_bundle=bundle))
