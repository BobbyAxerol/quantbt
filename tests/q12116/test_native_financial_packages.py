"""Original package/fee facts keep quantities, currencies and missingness apart."""
import json
from types import SimpleNamespace

import numpy as np
import pytest

from quantbt.viz.domain_financial_packages import financial_package_panels
from quantbt.viz.domain_financial_fees import financial_fee_panel


def result(order):
    return SimpleNamespace(native=SimpleNamespace(order_execution=order))


def test_missing_packages_are_not_a_zero_completion():
    panel, = financial_package_panels(result(None))
    assert panel.status == "UNAVAILABLE" and not panel.series and panel.reason


def package(monkeypatch, *, audit=False):
    from quantbt.viz.domain_package_schema import PACKAGE_V1
    from quantbt.backends import _package_reporting
    schema = tuple((name,dtype,len(columns.split()),tuple(columns.split())) for name,(dtype,columns) in PACKAGE_V1.items())
    output = SimpleNamespace(schema_version=1,audit_available=audit,array_schema=schema,
        policies=(),loci=(),reasons=(),adverse_status=(),leg_dispositions=(),leg_units=(),
        trace_kinds=() if audit else None,trace_reasons=() if audit else None)
    for name,dtype,_width,_columns in schema:
        setattr(output,name,np.empty(0,dtype=dtype))
    report = dict(detail_status="AVAILABLE" if audit else "OMITTED_BY_RETENTION",
        packages=[dict(package_id=2,target_units=10,actual_matched_units=4,known_matched_units=3,
            quantity_complete=False,lifecycle_complete=False,sweep_complete=False,sweep_specified=False,reason="RESIDUAL",trace_dropped=0)],
        legs=[dict(package_id=2,node_id=7,requested_count=2000,actual_filled_count=1000,actual_fill_lots=3,
            working_count=500,pending_count=500,terminal_count=0,attempts=2,allocated_resource_count=1200,
            actor_known_disposition="PARTIAL",demand_unit="quote_budget")])
    monkeypatch.setattr(_package_reporting,"package_summary",lambda value:report if value is output else pytest.fail("wrong package owner"))
    return output,report


def test_leg_fields_and_completion_stay_in_original_units_without_pnl(monkeypatch):
    output,original = package(monkeypatch)
    panels = {p.key:p for p in financial_package_panels(result(SimpleNamespace(packages=output)))}
    row = json.loads(next(v for k,v in panels["native_packages:legs"].facts if k.startswith("Package ")))
    assert row == original["legs"][0]
    assert row["requested_count"] != row["actual_fill_lots"]
    completion = json.loads(next(v for k,v in panels["native_packages:completion"].facts if k == "Package 2"))
    assert completion["actual_matched_units"] == 4 and completion["known_matched_units"] == 3
    assert not completion["lifecycle_complete"]
    assert completion["sweep_complete"] is False and completion["sweep_specified"] is False
    assert panels["native_packages:pnl"].status == "UNAVAILABLE"
    assert panels["native_packages:trace"].status == "UNAVAILABLE"
    assert panels["native_packages:legs"].status == "PARTIAL"


@pytest.mark.parametrize("fault", ("object","wrong-dtype","wrong-width","duplicate-schema","missing-audit"))
def test_malformed_declared_package_arrays_fail_before_reporting(monkeypatch,fault):
    output,_ = package(monkeypatch,audit=True)
    output.array_schema = (("trace_values","int64",2,("at","count")),)
    output.trace_values = np.array([10,1],dtype="int64")
    if fault == "object": output.trace_values = np.array([object(),object()],dtype=object)
    elif fault == "wrong-dtype": output.trace_values = output.trace_values.astype("float64")
    elif fault == "wrong-width": output.trace_values = np.array([10],dtype="int64")
    elif fault == "duplicate-schema": output.array_schema *= 2
    else: output.trace_values = None
    with pytest.raises(ValueError):
        financial_package_panels(result(SimpleNamespace(packages=output)))


def test_trace_keeps_utc_clock_raw_large_ids_validity_and_event_specific_count(monkeypatch):
    output,_ = package(monkeypatch,audit=True)
    output.trace_ids = np.array([2,7,2**63+1],dtype="uint64")
    output.trace_values = np.array([2**60,17],dtype="int64")
    output.trace_valid = np.array([True,True,False],dtype=bool)
    output.trace_kinds,output.trace_reasons = ("LEG_PROGRESS",),("PENDING_CANCEL",)
    panel = next(p for p in financial_package_panels(result(SimpleNamespace(packages=output))) if p.key == "native_packages:trace")
    row = json.loads(dict(panel.facts)["Retained event 0"])
    assert row["raw_ids"]["order_id"] == 2**63+1 and row["identity_valid"]["order_id"] is False
    assert row["at"] == 2**60 and row["count"] == 17 and row["kind"] == "LEG_PROGRESS"
    assert not panel.series


def fees():
    return SimpleNamespace(report_fee_report_ids=np.array([2**63+1,9],dtype="uint64"),
        report_fee_currencies=np.array([0,1],dtype="uint32"),report_fee_counts=np.array([4,-1],dtype="int64"))


def test_reported_fees_preserve_currency_sign_large_ids_and_do_not_sum():
    panel = financial_fee_panel(result(fees()))
    rows = [json.loads(v) for k,v in panel.facts if k.startswith("Retained fee record ")]
    assert rows == [dict(report_id=2**63+1,currency=0,signed_native_count=4),
                    dict(report_id=9,currency=1,signed_native_count=-1)]
    assert not panel.series and "no extra charge" in dict(panel.facts)["Accounting"]


@pytest.mark.parametrize("field", ("report_fee_report_ids","report_fee_currencies","report_fee_counts"))
def test_missing_fee_records_are_unavailable_not_zero(field):
    order = fees(); delattr(order,field)
    assert financial_fee_panel(result(order)).status == "UNAVAILABLE"


@pytest.mark.parametrize("fault", ("dtype","shape","length"))
def test_fee_schema_mismatch_cannot_be_silently_cast_or_truncated(fault):
    order = fees()
    if fault == "dtype": order.report_fee_counts = order.report_fee_counts.astype("float64")
    elif fault == "shape": order.report_fee_counts = order.report_fee_counts.reshape(1,2)
    else: order.report_fee_counts = order.report_fee_counts[:1]
    with pytest.raises(ValueError): financial_fee_panel(result(order))


def test_retained_empty_fee_records_are_known_empty_not_missing():
    order = fees()
    for field in vars(order): setattr(order,field,getattr(order,field)[:0])
    panel = financial_fee_panel(result(order))
    assert panel.status == "AVAILABLE" and dict(panel.facts)["Record count"] == "0"


@pytest.mark.parametrize("field", ("package_values","leg_values","balance_counts","trace_values"))
def test_fixed_v1_integer_columns_cannot_be_redeclared_as_fractional_float(monkeypatch,field):
    output,_ = package(monkeypatch,audit=True)
    output.array_schema = tuple((name,"float64" if name == field else dtype,width,columns)
        for name,dtype,width,columns in output.array_schema)
    setattr(output,field,np.full(next(row[2] for row in output.array_schema if row[0] == field),.5))
    with pytest.raises(ValueError,match="fixed native V1"):
        financial_package_panels(result(SimpleNamespace(packages=output)))


@pytest.mark.parametrize("fault", ("rename-column","missing-field","unknown-field","reorder-columns","version","audit-type"))
def test_canonical_v1_layout_not_caller_supplied_schema_authority(monkeypatch,fault):
    output,_ = package(monkeypatch)
    if fault in {"rename-column","reorder-columns"}:
        changed = []
        for name,dtype,width,columns in output.array_schema:
            if name == "package_values":
                columns = tuple("hidden_target" if c == "target_units" else c for c in columns) if fault == "rename-column" else columns[::-1]
            changed.append((name,dtype,width,columns))
        output.array_schema = tuple(changed)
    elif fault == "missing-field": output.array_schema = output.array_schema[1:]
    elif fault == "unknown-field": output.array_schema += (("made_up","int64",1,("value",)),)
    elif fault == "version": output.schema_version = True
    else: output.audit_available = 1
    with pytest.raises(ValueError):
        financial_package_panels(result(SimpleNamespace(packages=output)))


@pytest.mark.parametrize("field", ("package_values","leg_values","balance_counts","trace_values","mandate_values","match_valid"))
def test_canonical_buffer_groups_cannot_have_unaligned_rows(monkeypatch,field):
    output,_ = package(monkeypatch,audit=True)
    _name,dtype,width,_columns = next(s for s in output.array_schema if s[0] == field)
    setattr(output,field,np.zeros(width,dtype=dtype))
    with pytest.raises(ValueError,match="unaligned"):
        financial_package_panels(result(SimpleNamespace(packages=output)))


def test_all_fixed_package_columns_match_authoritative_rust_v1_source():
    from pathlib import Path
    import re
    from quantbt.viz.domain_package_schema import PACKAGE_V1
    path = Path(__file__).resolve().parents[2]/"rust/native_event/src/order_output/packages.rs"
    source = path.read_text().split("fn array_schema(&self)",1)[1].split("#[getter]",1)[0]
    rows = re.findall(r'schema\(\s*"(\w+)"\s*,\s*"(\w+)"\s*,\s*&\[([^]]+)\]\s*,?\s*\)',source)
    actual = {name:(dtype," ".join(re.findall(r'"(\w+)"',columns))) for name,dtype,columns in rows}
    assert actual == PACKAGE_V1 and len(rows) == len(PACKAGE_V1)
