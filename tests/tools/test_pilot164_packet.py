"""Lossless storage controls, not a financial execution or ledger oracle."""
from types import SimpleNamespace
import numpy as np
import pytest

from quantbt.backends.financial_observations import FinancialObservationHistory
from tools.q121_runtime.pilot164_packet import write, read, NATIVE_ARRAYS, NATIVE_FIELDS, ORDER_FIELDS


def result():
    native=SimpleNamespace(**{n:None for n in NATIVE_FIELDS})
    for n in NATIVE_ARRAYS:setattr(native,n,np.arange(2,dtype=np.int64))
    native.nav=20000.;native.status="VALID"
    order=SimpleNamespace(**{n:0 for n in ORDER_FIELDS})
    order.reports_available=True
    order.array_schema=(("report_codes","uint8",2,("kind","detail")),)
    order.report_codes=np.array([3,0],dtype=np.uint8)
    native.order_execution=order
    history=FinancialObservationHistory(buffers={"nav":np.array([20000.,np.nan]),"valid":np.array([True,False])},
        header={"schema_version":1,"complete":True,"issues":((),("MISSING_SOURCE",))})
    return SimpleNamespace(native=native,observation_history=history)


def test_roundtrip_preserves_dtype_missing_values_header_and_immutable_history(tmp_path):
    original=result();write(tmp_path,original);new=read(tmp_path)
    assert new.native.nav==20000. and new.native.order_execution.reports_available
    assert new.native.order_execution.report_codes.dtype==np.dtype('uint8')
    np.testing.assert_array_equal(new.native.order_execution.report_codes,original.native.order_execution.report_codes)
    assert np.isnan(new.observation_history.buffers['nav'][1])
    assert new.observation_history.header['issues']==((),('MISSING_SOURCE',))
    assert not new.observation_history.buffers['nav'].flags.writeable


def test_pickle_arrays_reject_before_archive_creation(tmp_path):
    value=result();value.native.position_basis=np.array([object()],dtype=object)
    with pytest.raises(TypeError,match='object arrays'):write(tmp_path,value)
    assert not (tmp_path/'buffers.npz').exists()


def test_package_facts_survive_without_inventing_a_completed_leg(tmp_path):
    value=result()
    p=SimpleNamespace(**{n:[] for n in ('policies','loci','reasons','adverse_status','leg_dispositions','leg_units','trace_kinds','trace_reasons')})
    p.schema_version=1;p.audit_available=True
    p.array_schema=(("trace_values","int64",2,("at","count")),)
    p.trace_values=np.array([10,1000],dtype=np.int64)
    value.native.order_execution.packages=p
    write(tmp_path,value);new=read(tmp_path)
    np.testing.assert_array_equal(new.native.order_execution.packages.trace_values,[10,1000])
    assert new.native.order_execution.packages.leg_dispositions==[]
