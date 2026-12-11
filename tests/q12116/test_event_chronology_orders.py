"""Synthetic DTO checks only: no native import or account execution."""
from copy import deepcopy
from dataclasses import FrozenInstanceError
import pickle

import pytest

from quantbt.backends.native_event_chronology_orders import (
    ORDER_VIEWS_SCHEMA, decode_chronological_order_views_v1,
)
from quantbt.core.generated_chronology_contracts import CHRONOLOGY_BUNDLE_FINGERPRINT

ID = 2**60 + 9


def payload():
    return dict(schema=ORDER_VIEWS_SCHEMA, bundle_fingerprint=CHRONOLOGY_BUNDLE_FINGERPRINT,
        bar_index=1, active_orders=((ID, 0, 1, 3, 1.0, 100.0, 105.0, 0, 1, -1, -1, -1, 0, 0),),
        command_dispositions=((0, 12, 0, ID, -1, True, 0, 0, 0, 1),))


def decode(value, **kwargs):
    options=dict(bar_index=1, n_symbols=1, legacy_event_count=2, command_count=1)
    options.update(kwargs)
    return decode_chronological_order_views_v1(value, **options)


def change(value, name, column, replacement):
    rows=list(value[name]); row=list(rows[0]); row[column]=replacement
    rows[0]=tuple(row); value[name]=tuple(rows)


def test_exact_units_immutable_snapshot_and_copy_pickle():
    raw=payload(); original=deepcopy(raw)
    result=decode(raw)
    assert type(result.active_orders[0][0]) is int and result.active_orders[0][0] == ID
    assert result.command_dispositions[0][3] == ID
    assert pickle.loads(pickle.dumps(result)) == deepcopy(result) == result
    raw["active_orders"]=()
    assert result.active_orders == original["active_orders"]
    with pytest.raises(FrozenInstanceError): result.bar_index=2


def test_requested_empty_is_not_missing_capture():
    raw=payload(); raw.update(active_orders=(), command_dispositions=())
    assert decode(raw, command_count=0).command_dispositions == ()
    raw.update(active_orders=None, command_dispositions=None)
    result=decode(raw, retain_active=False, capture_commands=False)
    assert result.active_orders is None and result.command_dispositions is None
    with pytest.raises(ValueError, match="retention identity"): decode(raw)


def test_opening_liquidation_is_an_explicit_unprocessed_reason():
    raw=payload(); raw.update(active_orders=(), command_dispositions=())
    with pytest.raises(ValueError, match="complete command"): decode(raw)
    assert decode(raw, unprocessed_due_liquidation=True).command_dispositions == ()


def test_rejected_and_empty_cancel_all_remain_command_not_fill_facts():
    raw=payload();raw["active_orders"]=()
    raw["command_dispositions"]=((0, 12, 4, ID, -1, True, 0, 0, 0, 1),)
    assert decode(raw).command_dispositions[0][7] == 0
    raw["command_dispositions"]=((0, 12, 1, ID, ID+1, False, 3, 0, 0, 1),)
    assert decode(raw).command_dispositions[0][5] is False


def test_unsupported_raw_action_keeps_its_identity_only_as_rejection():
    raw=payload();raw["active_orders"]=()
    raw["command_dispositions"]=((0,12,-9,ID,-1,False,6,0,0,1),)
    assert decode(raw).command_dispositions[0][2] == -9
    raw["command_dispositions"]=((0,12,-9,ID,-1,False,3,0,0,1),)
    with pytest.raises(ValueError,match="unsupported action"):decode(raw)


@pytest.mark.parametrize("name,value", [("schema","other"), ("bundle_fingerprint","0"*64),
    ("bar_index",True), ("bar_index",2), ("active_orders",[]), ("command_dispositions",[]),
    ("active_orders",None), ("command_dispositions",None)])
def test_field_versions_clock_and_retention_reject(name, value):
    raw=payload();raw[name]=value
    with pytest.raises(ValueError):decode(raw)


def test_unknown_field_and_duplicate_live_identity_reject():
    raw=payload();raw["extra"]=None
    with pytest.raises(ValueError,match="fields"):decode(raw)
    raw=payload();raw["active_orders"]*=2
    with pytest.raises(ValueError,match="unique"):decode(raw)


@pytest.mark.parametrize("column,value", [(0,float(ID)),(0,-1),(1,1),(2,True),(2,0),(3,4),
    (4,0.0),(4,float("nan")),(5,-1.0),(5,0.0),(6,0.0),(6,float("inf")),
    (7,4),(8,-1),(9,True),(10,-2),(11,float(ID)),(12,3),(13,2)])
def test_active_row_units_identity_prices_and_enum_values_reject(column, value):
    raw=payload();change(raw,"active_orders",column,value)
    with pytest.raises(ValueError):decode(raw)


@pytest.mark.parametrize("column,value", [(0,1),(0,True),(1,-2),(2,5),(3,float(ID)),
    (4,-2),(5,1),(6,1),(7,-1),(8,-1),(9,3),(8,2)])
def test_command_rows_are_not_coerced_or_repaired(column, value):
    raw=payload();change(raw,"command_dispositions",column,value)
    with pytest.raises(ValueError):decode(raw)


def test_missing_rows_and_crossed_command_spans_reject():
    raw=payload()
    with pytest.raises(ValueError,match="complete command"):decode(raw,command_count=2)
    raw["command_dispositions"]+=( (1,13,1,ID+1,ID,True,0,1,0,2), )
    with pytest.raises(ValueError,match="command spans"):decode(raw,command_count=2)


def test_replace_disposition_keeps_input_row_with_later_matching_evidence():
    raw = payload()
    raw["command_dispositions"] = (
        (0, 12, 2, ID + 1, ID, False, 15, 0, 2, 3),
        (1, 13, 0, ID + 2, -1, True, 0, 0, 0, 1),
    )
    result = decode(raw, command_count=2, legacy_event_count=3)
    assert result.command_dispositions == raw["command_dispositions"]
    change(raw, "command_dispositions", 8, 0)
    with pytest.raises(ValueError, match="non-overlapping command spans"):
        decode(raw, command_count=2, legacy_event_count=3)


@pytest.mark.parametrize("name",["active_orders","command_dispositions"])
def test_row_width_never_falls_back_to_legacy_float_rows(name):
    raw=payload();raw[name]=(raw[name][0][:-1],)
    with pytest.raises(ValueError,match="row"):decode(raw)


def test_order_view_budget_counts_all_fields_without_truncation():
    raw=payload(); template=raw["active_orders"][0]
    raw["active_orders"]=tuple((ID+i,*template[1:]) for i in range(6667))
    with pytest.raises(ValueError,match="cell budget"):decode(raw)


def test_processed_command_without_any_native_event_is_not_certified():
    raw=payload();change(raw,"command_dispositions",9,0)
    with pytest.raises(ValueError,match="command spans"):decode(raw)
