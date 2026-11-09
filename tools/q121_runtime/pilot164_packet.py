"""Lossless cold buffers for auditing completed runs without executing again."""
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from quantbt.backends.financial_observations import FinancialObservationHistory
from .collection164_http import save

NATIVE_ARRAYS = ("balance_keys","balance_counts","position_keys","position_lots","position_basis",
    "position_realized_counts","posting_metadata","posting_counts","carry_trace","transfer_claims","capital_flows")
NATIVE_FIELDS = ("nav","status","lifecycle_status","carry_pending_events","carry_rejected","carry_shortfalls","carry_outstanding")
ORDER_FIELDS = ("reports_available","original_fill_count","correction_count","order_count","report_count","rejected_count")


def write(output, result):
    output = Path(output)
    native, order, history = result.native, result.native.order_execution, result.observation_history
    arrays = {"native__"+n:getattr(native,n) for n in NATIVE_ARRAYS}
    arrays.update({"history__"+n:v for n,v in history.buffers.items()})
    missing = []
    for name, _dtype, _width, _columns in order.array_schema:
        value = getattr(order,name)
        if value is None:
            missing.append(name)
        else:
            arrays["orders__"+name] = value
    packages = getattr(order,"packages",None)
    package_header = None
    if packages is not None:
        fields = ("schema_version","audit_available","policies","loci","reasons","adverse_status",
            "leg_dispositions","leg_units","trace_kinds","trace_reasons")
        package_header = {n:getattr(packages,n) for n in fields}
        package_header["array_schema"] = packages.array_schema
        for name, _dtype, _width, _columns in packages.array_schema:
            value = getattr(packages,name)
            if value is not None:
                arrays["packages__"+name] = value
    if any(np.asarray(v).dtype.hasobject for v in arrays.values()):
        raise TypeError("pickle/object arrays are forbidden")
    with (output/"buffers.npz").open("xb") as stream:
        np.savez_compressed(stream,**arrays)
    save(output/"buffer-header.json",dict(native={n:getattr(native,n) for n in NATIVE_FIELDS},
        orders={n:getattr(order,n) for n in ORDER_FIELDS},order_array_schema=order.array_schema,
        missing_order_arrays=missing,packages=package_header,history_header=dict(history.header)))


def read(output):
    output = Path(output)
    header = json.loads((output/"buffer-header.json").read_bytes())
    with np.load(output/"buffers.npz",allow_pickle=False) as archive:
        arrays = {n:archive[n] for n in archive.files}
    native = SimpleNamespace(**header["native"])
    order = SimpleNamespace(**header["orders"],array_schema=header["order_array_schema"])
    packages = SimpleNamespace(**header["packages"]) if header.get("packages") is not None else None
    for n in header["missing_order_arrays"]:
        setattr(order,n,None)
    for name,value in arrays.items():
        group,field = name.split("__",1)
        if group in ("native","orders"):
            setattr(native if group == "native" else order,field,value)
        elif group == "packages":
            setattr(packages,field,value)
    order.packages = packages
    native.order_execution = order
    history = FinancialObservationHistory(buffers={n.split("__",1)[1]:v for n,v in arrays.items() if n.startswith("history__")},header=header["history_header"])
    return SimpleNamespace(native=native,observation_history=history)
