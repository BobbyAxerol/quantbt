"""Compose source-derived normal domains without promoting unclosed errors."""
from dataclasses import asdict, replace

from .controller_bound_counts import derive
from .controller_bound_history import history_layout
from .controller_bound_schema import schema_layouts
from .controller_output_bounds import controller_layout, field_breakdown
from .controller_output_inventory import ROOT, inventory
from .controller_output_reports import metadata_values, report_source_predicate, declared_report_bounds
from .controller_controls_output import controller_binding
from .limited165.actual_domains import domain, fixed
from .limited165.combined_output import CombinedCounts, build_combined_layout
from .limited165.wire_capture import object_layout
from .limited165.wire_pretty import pretty_upper
from .limited165.wire_schema import Layout, need, validate_roster, wire_bounds


def provenance(case_id):
    need(case_id in {f"B{i:02d}" for i in range(1,12)}, "fixed provenance case")
    return dict(kind="actual_native", profile="Q121166_EXACT_STATIC_CONTROLLER_V1",
        case_id=case_id, fidelity="BOUNDED_MODELED_NOT_VENUE_CALIBRATED")


def manifest_upper(case_id, request, array_count):
    """Dense canonical array names; fewer optional rows/keys only reduce size.

    Exact producer binding/provenance below is part of this finite profile.
    Caller-added provenance fields are not certified by this manifest bound.
    """
    text = lambda size: Layout("str",maximum=size)
    integer = Layout("int",maximum=64)
    spec = object_layout(dtype=text(3), fortran_order=Layout("bool"),
        shape=Layout("list",maximum=2,item=integer))
    specs = object_layout(**{f"native__a{i:04d}":spec for i in range(array_count)})
    ref = object_layout(encoding=text(8),encoded_bytes=integer,raw_bytes=integer,
        encoded_sha256=text(64),raw_sha256=text(64))
    node = object_layout(schema=domain("quantbt.q121165.limited.full_output.v1"),
        binding=domain(controller_binding(request)), provenance=domain(provenance(case_id)),
        complete_output=Layout("bool"),intent_sha256=text(64),
        native_class=text(128),arrays=specs,payloads=object_layout(arrays=ref,header=ref))
    upper = pretty_upper(node)+1
    return dict(header_bytes=upper,fits=upper<=256*1024,
        provenance=provenance(case_id),scope="EXACT_BINDING_AND_PROFILE_NOT_ARBITRARY_CALLER_METADATA")


def normal_layout(case_id, envelope):
    work, induction = derive(case_id,envelope)
    nh, wh, hp = history_layout(envelope,dispatch_upper=work.dispatches)
    need(hp["snapshots_fit"] and hp["cells_fit"], "derived observation work fits declared capacities")
    r,b = envelope.financial,envelope.financial.order_bundle
    need(report_source_predicate()["valid"],"current metadata/report source predicate")
    c=CombinedCounts(work.children,work.children,work.fills,work.reports,work.operations,work.postings,
        0,0,0,0,0,0,len(r.currencies),len(b.instruments),len(r.instruments),hp["snapshots_upper"])
    metadata=domain(metadata_values(envelope))
    old=build_combined_layout(c,metadata=metadata,risk=Layout("null"))
    fields=dict(old.native.fields)
    orders=dict(fields["order_execution"].fields)
    orders["array_schema"],orders["enum_schema"]=schema_layouts()
    for name in ("algorithms","packages","liquidity","business_responses","report_frontiers"):
        orders[name]=Layout("null")
    fee_rules=sum(len(row.maker_fees)+len(row.taker_fees) for row in b.instruments)
    for name,width in (("instrument_fee_symbols",1),("instrument_fee_currencies",1),
        ("instrument_fee_codes",2),("instrument_fee_counts",2),("instrument_fee_counts_valid",2),
        ("instrument_fee_rate_scales",1)):
        orders[name]=replace(orders[name],shape=(fee_rules*width,))
    orders["fee_rate_exact"]=Layout("list",maximum=fee_rules,item=Layout("str",maximum=32))
    for name in ("report_fee_report_ids","report_fee_currencies","report_fee_counts"):
        orders[name]=replace(orders[name],shape=(work.reports*fee_rules,))
    for name,width in (("account_report_ids",2),("account_report_times",3),
        ("account_report_delivered",1)):
        orders[name]=replace(orders[name],shape=(work.account_reports*width,))
    orders["account_operation_ptr"]=replace(orders["account_operation_ptr"],shape=(work.account_reports+1,))
    orders["account_operation_ids"]=replace(orders["account_operation_ids"],shape=(work.account_operation_ids,))
    fields["order_execution"]=replace(fields["order_execution"],fields=tuple(sorted(orders.items())))
    fields["bar_controller"]=controller_layout(work.controller_audit if r.retention=="audit" else 0)
    fields["observation_history"]=nh
    # Only one conversion, no debt/claims/products, <=all currencies/instruments
    # and one reservation per child can contribute to normal finish_report.
    outstanding=Layout("list",maximum=len(r.currencies)+len(r.instruments)+1+work.children,
        item=Layout("str",maximum=256,text_domain="printable_ascii"))
    fields["carry_outstanding"]=outstanding
    for name,count,width in (("carry_trace",work.carry_trace,9),
        ("fx_validity_metadata",len(r.currencies)+len(r.instruments),5),
        ("fx_validity_ids",len(r.currencies)+len(r.instruments),4),
        ("risk_unit_keys",0,1),("risk_unit_values",0,1),("risk_unit_valid",0,1)):
        fields[name]=replace(fields[name],shape=(count*width,))
    native=replace(old.native,fields=tuple(sorted(fields.items())),nullable=False)
    inv=inventory()
    validate_roster(native,inv)
    validate_roster(wh,inv)
    root=object_layout(native=native,metadata=metadata,observation_history=wh,
        exception=Layout("null"),capture_errors=fixed(()))
    report=declared_report_bounds(fields["bar_controller"],outstanding=outstanding)
    return root,dict(work=asdict(work),work_induction=induction,history=hp,
        request_sha256=induction["request_sha256"],normal_report=report,
        normal_source_domains_authenticated=True,execution_completed=False)


def certificate(case_id,envelope):
    from .controller_bound_errors import error_certificate
    root,proof=normal_layout(case_id,envelope)
    wire=wire_bounds(root,header_mode="indent2_v1")
    manifest=manifest_upper(case_id,proof["request_sha256"],wire.get("array_count",0))
    errors=error_certificate(case_id,envelope)
    fits=wire["status"]=="DECLARED_WIRE_DOMAIN_FITS" and manifest["fits"]
    reports=proof["normal_report"]
    need(reports["declared_financial_json_fits"] and reports["declared_public_json_fits"],
         "complete normal financial/public JSON fits unchanged caps")
    return dict(schema="quantbt.controller_exact_bound.v1",case_id=case_id,
        status="NORMAL_SOURCE_DOMAIN_FITS_ERROR_ENVELOPE_HELD" if fits else "REJECT_NORMAL_OUTPUT_BOUND",
        normal_source_bound=fits,normal_wire=wire,normal_manifest=manifest,proof=proof,
        fields=field_breakdown(root),error_certificate=errors,
        actual_source_certified=False,complete_output_bound=False,native_execution_authorized=False,
        unresolved=["exact supported native error traceback and caller/capture binding",
            "whole error/partial envelope closure, not only finite error message fields"],
        actual_native_overflow_observed=False,all_errors_closed=False)
