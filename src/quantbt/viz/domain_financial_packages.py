"""Canonical package completion in original distinct units, never leg PnL."""
import json

from .domain_data import unavailable
from .domain_package_schema import validate_package_layout
from .domain_types import DomainPanel


def financial_package_panels(result):
    order = getattr(result.native,"order_execution",None)
    output = getattr(order,"packages",None)
    if output is None:
        return (unavailable("native_packages", "Native package progress", "No retained package observations"),)
    validate_package_layout(output)
    from ..backends._package_reporting import package_summary
    report = package_summary(output)
    status = report["detail_status"]
    reason = "" if status == "AVAILABLE" else "Original package detail status: "+status
    state = "AVAILABLE" if not reason else "PARTIAL"
    fields = ("package_id","target_units","actual_matched_units","known_matched_units",
              "quantity_complete","lifecycle_complete","sweep_complete","sweep_specified","reason","trace_dropped")
    package_facts = tuple((f"Package {row['package_id']}", json.dumps({k:row[k] for k in fields if k in row},
                          sort_keys=True,allow_nan=False)) for row in report["packages"])
    leg_facts = tuple((f"Package {row['package_id']} / node {row['node_id']}",
                      json.dumps(row,sort_keys=True,allow_nan=False)) for row in report["legs"])
    panels = [DomainPanel("native_packages:completion", "Requested versus achieved native package completion",
        "declared package units; quantity and lifecycle are distinct", status=state,reason=reason,
        facts=(("Detail status",status),("Package count",str(len(report["packages"]))))+package_facts),
        DomainPanel("native_packages:legs", "Actual native leg progress and obligations",
        "per-leg demand units, native fill lots, resource counts and attempts are distinct", status=state,reason=reason,
        facts=(("Units", "requested/filled/working/pending/terminal counts use each leg's demand_unit; "
                "actual_fill_lots are native lots; allocated_resource_count is not PnL; attempts are dimensionless"),
               ("Leg count",str(len(report["legs"]))))+leg_facts),
        unavailable("native_packages:pnl", "Spread and per-leg profit attribution",
            "No independent spread/leg-PnL report in native package observations; quantities and position values are not PnL")]
    if not output.audit_available:
        panels.append(unavailable("native_packages:trace", "Native package event trace", "Omitted by producer retention"))
    else:
        schema = {name:(width,columns) for name,_dtype,width,columns in output.array_schema}
        def rows(name,conversion=int):
            width,columns = schema[name]
            return [dict(zip(columns,map(conversion,row),strict=True)) for row in getattr(output,name).reshape(-1,width)]
        ids,values,valid = rows("trace_ids"),rows("trace_values"),rows("trace_valid",bool)
        facts = []
        for i,(identity,value,mask,kind,why) in enumerate(zip(ids,values,valid,output.trace_kinds,output.trace_reasons,strict=True)):
            row = dict(raw_ids=identity,identity_valid=mask,**value,kind=kind,reason=why)
            facts.append((f"Retained event {i}",json.dumps(row,sort_keys=True,allow_nan=False)))
        panels.append(DomainPanel("native_packages:trace", "Native package event clocks and progress",
            "UTC ns and event-specific native counts; not summed across kinds",status=state,reason=reason,
            facts=(("Trace rows",str(len(facts))),)+tuple(facts)))
    return tuple(panels)
