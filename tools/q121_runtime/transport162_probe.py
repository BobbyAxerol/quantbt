"""Bounded artifact/import and same-contract financial envelope measurements."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import time

import numpy as np
import _quantbt_native as native
from quantbt.core.financial_transport import FinancialExecutionRequestV1

from tools.q121_runtime.current_source import ROOT


def main():
    lane=ROOT/".maturin/q121-16-2/attempt-001"
    candidate=json.loads((lane/"native-candidate-v4.json").read_text())
    # Verify the loaded binary, not only the importable wheel on disk.
    import sys
    binary=sys.modules[native.run_financial_account_v1.__module__]
    extension=Path(binary.__file__).resolve()
    member=next(name for name in candidate["files"] if name.endswith(".so"))
    if extension!=lane/"scratch/native-import-v4"/member:
        raise AssertionError("native origin is not the selected isolated artifact")
    digest=hashlib.sha256(extension.read_bytes()).hexdigest()
    if digest!=candidate["files"][member] or digest!=os.environ["QUANTBT_REPAIR_NATIVE_SHA256"]:
        raise AssertionError("native extension hash differs")
    path=ROOT/"tests/orders_q12108/test_public_recorded_reports.py"
    spec=importlib.util.spec_from_file_location("recorded_public_fixture",path)
    fixtures=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixtures)
    timing={}
    financial={}
    for retention in ("score","compact","audit"):
        component=fixtures.request(retention)
        values={"component":component,"envelope":FinancialExecutionRequestV1(financial=component)}
        samples={key:[] for key in values}
        output={}
        for i in range(45):
            # Alternate ordering to avoid always favoring one warm arm.
            for key in (tuple(values) if i%2==0 else tuple(reversed(values))):
                started=time.perf_counter_ns()
                result=fixtures.endpoint(retention).simulate(financial_request=values[key])
                elapsed=time.perf_counter_ns()-started
                if i>=5: samples[key].append(elapsed)
                output[key]=result
        assert fixtures.balances(output["component"].native)==fixtures.balances(output["envelope"].native)
        for name,array in output["component"].observation_history.buffers.items():
            np.testing.assert_array_equal(array,output["envelope"].observation_history.buffers[name])
        timing[retention]={key:dict(repeats=len(v),p50_ns=float(np.quantile(v,.5)),
            p95_ns=float(np.quantile(v,.95))) for key,v in samples.items()}
        result=output["envelope"]
        financial[retention]=dict(nav=result.nav,original_fills=result.native.order_execution.original_fill_count,
            observation_rows=len(result.observation_history.buffers["nav"]),
            observation_owned_buffer_bytes=sum(a.nbytes for a in result.observation_history.buffers.values()),
            optional_reports_available=result.native.order_execution.reports_available)
    assert len({v["nav"] for v in financial.values()})==1
    assert len({v["observation_owned_buffer_bytes"] for v in financial.values()})==1
    out=dict(schema="quantbt.q121162.transport_probe.v1",status="PASS",
        native_origin=str(extension),extension_sha256=digest,wheel_sha256=candidate["wheel_sha256"],
        boundary_descriptor=native.q121_boundary_descriptor(),financial=financial,timing=timing,
        work=dict(static_execution_calls_per_run=1,cold_immutable_tree_walks_per_envelope=1,
                  python_per_event_matching_or_accounting=0,default_audit_replays=0),
        measurement_scope="SYNTHETIC_TINY_MATCHED_PUBLIC_ROUTE_NOT_WFO_OR_SPEEDUP_CERTIFICATE")
    with (lane/"transport_probe.json").open("x") as stream:
        json.dump(out,stream,sort_keys=True,indent=2,allow_nan=False)
        stream.write("\n")
    print(json.dumps(out,sort_keys=True,allow_nan=False))


if __name__=="__main__": main()
