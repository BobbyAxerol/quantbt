"""Readonly mappings are complete report data, not unsupported objects."""
from types import MappingProxyType

import pytest

from tests.q12116.test_literal_metadata_domains import _full


def test_complete_report_encoder_accepts_readonly_nested_mapping():
    value=MappingProxyType({'metadata':MappingProxyType({'mode':'orders','rows':(1,2)})})
    assert _full(value)=={'metadata':{'mode':'orders','rows':[1,2]}}


def test_complete_report_encoder_still_rejects_unknown_objects():
    with pytest.raises(TypeError,match='unregistered complete-output type'):
        _full(MappingProxyType({'not_registered':object()}))
