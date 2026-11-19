"""Actual example construction only, no native import or account execution."""
from fractions import Fraction

import pytest

from examples.venue_execution_profiles import build_example


@pytest.mark.parametrize("venue,payload_quantity,actual_quantity,multiplier",(
    ("binance_usdm","1.000",1.,1.),("okx_swap","10",10.,.1)))
def test_example_separates_payload_units_from_economic_exposure(venue,payload_quantity,actual_quantity,multiplier):
    mapping,endpoint,command=build_example(venue)
    field="quantity" if venue=="binance_usdm" else "sz"
    assert mapping.payload[field]==payload_quantity
    assert command.qty==actual_quantity
    assert endpoint.config.contract_size==multiplier
    assert Fraction(str(command.qty))*Fraction(str(multiplier))==1
    assert command.price==2000.
    assert mapping.context.allow_counterfactual is True
    assert mapping.to_metadata()["venue_execution_equivalence"] is False
    assert endpoint.result is None


def test_example_does_not_infer_venue_from_a_ticker():
    with pytest.raises(ValueError,match="explicit venue"):
        build_example("auto")
