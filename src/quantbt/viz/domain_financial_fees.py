"""Project original fee records without FX conversion or a second deduction."""
import json

import numpy as np

from .domain_data import unavailable
from .domain_types import DomainPanel


def financial_fee_panel(result):
    order = getattr(result.native,"order_execution",None)
    fields = (("report_fee_report_ids","uint64"),("report_fee_currencies","uint32"),("report_fee_counts","int64"))
    arrays = [getattr(order,name,None) for name,_ in fields]
    if any(array is None for array in arrays):
        return unavailable("native_fees", "Retained reported fees", "Original fee-record buffers were not retained")
    if any(type(array) is not np.ndarray or array.ndim != 1 or array.dtype != np.dtype(dtype)
           for array,(_,dtype) in zip(arrays,fields,strict=True)) or len({len(a) for a in arrays}) != 1:
        raise ValueError("aligned canonical native fee record arrays required")
    records = tuple((f"Retained fee record {i}",json.dumps(dict(report_id=int(identifier),currency=int(currency),
        signed_native_count=int(count)),sort_keys=True)) for i,(identifier,currency,count) in enumerate(zip(*arrays,strict=True)))
    return DomainPanel("native_fees", "Retained reported fees (not an extra deduction)",
        "separate native currency counts; signed producer values",
        facts=(("Record count",str(len(records))),
               ("Scope", "Original order fee records only; funding/borrow/lifecycle charges are separate"),
               ("Accounting", "Already present in native accounting; no extra charge, FX sum or leg attribution"),
               ("Clock provenance", "Original report IDs retained; detailed clocks remain in the original order buffers"))+records)
