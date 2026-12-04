"""Existing component fixtures keep identical authority behind the envelope."""
from dataclasses import replace
import importlib
from pathlib import Path
import sys

import numpy as np
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_transport import FinancialExecutionRequestV1


def fixtures(name):
    # Existing public synthetic fixtures only; preserve their relative imports.
    root=Path(__file__).resolve().parents[1]
    before=sys.path[:]
    try:
        sys.path[:0]=[str(root),str(root/name.split(".")[0])]
        return importlib.import_module(name)
    finally: sys.path[:]=before


def component(kind):
    if kind=="product":
        f=fixtures("products_q12106.test_public_product_runtime")
        return f.request((f.event(0,"definition",profile=f.profile()),f.fixing(),
                          f.event(2,"variation",(0,0,1001,1),10)))
    if kind=="carry":
        f=fixtures("carry_q12105.test_native_carry")
        return f.request((f.terms(),f.event(1,"accrue",(0,0,0),f.DAY)),as_of=f.DAY)
    if kind=="risk":
        return fixtures("risk_q12107.support").linear_request()
    if kind=="depth":
        f=fixtures("liquidity_q12109.test_public_depth")
        return f.request((f.book_event(1,1,levels=((-1,100,3),(-1,101,2))),),
                         (f.place(10,2,tif="fok"),))
    if kind=="algorithm":
        f=fixtures("algorithms_q12110.test_q12110_public")
        return f.request(f.task(f.AlgorithmBbo(reference=f.reference())),
                         books=(f.book(1,1),))
    if kind=="package": return fixtures("packages_q12111.test_public_packages").triangle()
    f=fixtures("packages_q12111.test_public_financial_packages")
    return f.financed_round_trip()


@pytest.mark.parametrize("kind",["product","carry","risk","depth","algorithm","package","financed_package"])
@pytest.mark.parametrize("retention",["score","compact","audit"])
def test_component_and_envelope_have_identical_account_postings_and_clocks(kind,retention):
    request=replace(component(kind),retention=retention)
    def run(value):
        endpoint=(QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1",report_level=retention)
                  if request.order_bundle is None else QuantBTEndpoint.event_driven(
                      input_mode="orders",backend="rust",accounting_backend="native_currency_v1",
                      profile={"score":"optimize","compact":"research","audit":"audit"}[retention]))
        return endpoint.simulate(financial_request=value)
    original=run(request)
    enveloped=run(FinancialExecutionRequestV1(financial=request))
    assert original.nav==enveloped.nav
    assert original.native.posting_count==enveloped.native.posting_count
    for name in ("balance_keys","balance_counts","position_keys","position_lots","position_basis",
                 "carry_trace","product_trace_metadata","product_pending_claims"):
        np.testing.assert_array_equal(getattr(original.native,name),getattr(enveloped.native,name))
    if request.order_bundle is not None:
        a,b=original.native.order_execution,enveloped.native.order_execution
        assert a.original_fill_count==b.original_fill_count
        assert a.original_fill_count>0
        for name,_dtype,_width,_columns in a.array_schema:
            x,y=getattr(a,name),getattr(b,name)
            assert (x is None)==(y is None)
            if x is not None: np.testing.assert_array_equal(x,y)
