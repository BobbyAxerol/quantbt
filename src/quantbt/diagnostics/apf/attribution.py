"""Reconcile supplied net attribution against canonical account boundary facts."""
from dataclasses import asdict
from decimal import Decimal, localcontext

from quantbt.mode5.dossier.records import Record

from .attribution_contracts import APFAccountAttribution, amount
from .errors import EvidenceError
from .research_inputs import series_map
from .results import APFResult


def _decimal(value):
    return format(value, "f")


def _boundary(panel, at):
    values = {amount(str(r["physical_equity"])) for r in panel["physical_path"] if r["time_ns"] == at}
    if len(values) != 1:
        raise EvidenceError("attribution needs one unambiguous canonical physical boundary")
    return values.pop()


def _fees(rows):
    result = []
    for row in rows:
        assigned = sum(r["count"] for r in row["allocations"])
        result.append(dict(row, allocated_count=assigned, unallocated_count=row["count"]-assigned,
            actual_native_amount=_decimal(amount(row["quantum"])*row["count"])))
    return result


def _resources(rows):
    result = []
    for row in rows:
        assigned = sum((amount(r["amount"]) for r in row["allocations"]), Decimal(0))
        result.append(dict(row, allocated_amount=_decimal(assigned),
            unallocated_amount=_decimal(amount(row["account_total"])-assigned)))
    return result


def _case(witness, case, panel, data):
    d = witness.record.data
    joint, plan = data["joint_replay"], data["plan"]
    if (d["run"] != asdict(case.run) or d["manifest_digest"] != case.manifest_digest
            or d["request_digest"] != case.request_digest):
        raise EvidenceError("attribution run/manifest/request binding differs from replay")
    if (d["start_ns"], d["end_ns"]) != (joint["recipe"]["evaluation_start_ns"], joint["recipe"]["evaluation_end_ns"]):
        raise EvidenceError("attribution evaluation window differs from replay")
    if d["available_at_ns"] > plan["asof_ns"] or d["currency"] != joint["reporting_currency"]:
        raise EvidenceError("attribution currency or information frontier differs from analysis")
    if amount(d["external_flow"]) != 0:
        raise EvidenceError("fixed common-capital attribution cannot add external flows")
    binding = dict(case=case.name, input_id=witness.identity, run=d["run"],
        manifest_digest=d["manifest_digest"], request_digest=d["request_digest"],
        rule_id=d["rule_id"], role=d["role"], source_refs=d["source_refs"],
        start_ns=d["start_ns"], end_ns=d["end_ns"], available_at_ns=d["available_at_ns"],
        currency=d["currency"])
    if joint["status"] == "BLOCKED":
        return dict(binding, status="BLOCKED_JOINT_PATH", account_pnl=None,
            assigned_net_pnl=None, unallocated_residual=None, components=[], fees=[], resources=[],
            effects=dict(netting="UNAVAILABLE_WITHOUT_MATCHED_COUNTERFACTUAL",
                collateral="UNAVAILABLE_WITHOUT_QUALIFIED_RESOURCE_OBSERVATIONS"))
    opening, closing = (_boundary(panel, d[key]) for key in ("start_ns", "end_ns"))
    tolerance = amount(d["tolerance"])
    if (abs(opening-amount(d["opening_equity"])) > tolerance
            or abs(closing-amount(d["closing_equity"])) > tolerance):
        raise EvidenceError("attribution monetary boundary differs from canonical account")
    pnl = closing-opening
    assigned = sum((amount(r["net_pnl"]) for r in d["components"]), Decimal(0))
    residual = pnl-assigned
    fees, resources = _fees(d["fees"]), _resources(d["resources"])
    return dict(binding, status="RECONCILED_WITHIN_TOLERANCE"
            if d["components"] and abs(residual) <= tolerance else "UNATTRIBUTED_RESIDUAL",
        opening_equity=_decimal(opening), closing_equity=_decimal(closing), external_flow="0",
        account_pnl=_decimal(pnl), assigned_net_pnl=_decimal(assigned),
        unallocated_residual=_decimal(residual), tolerance=d["tolerance"],
        components=d["components"], fees=fees, resources=resources,
        fee_allocation_status="NO_FEE_ROWS_SUPPLIED_NOT_PROOF_OF_ZERO" if not fees else
            "PARTIAL_NATIVE_FEE_ALLOCATION" if any(r["unallocated_count"] for r in fees) else "RECONCILED_NATIVE_FEE_COUNTS",
        effects=dict(netting="UNAVAILABLE_WITHOUT_MATCHED_COUNTERFACTUAL",
            fee_savings="UNAVAILABLE_ACTUAL_EXPENSES_ARE_NOT_SAVINGS",
            collateral="OBSERVED_RESOURCE_ALLOCATION_NOT_BENEFIT" if resources else "UNAVAILABLE_WITHOUT_QUALIFIED_RESOURCE_OBSERVATIONS"))


def reconcile_joint_attributions(result, *, replays, attributions):
    if (type(attributions) is not tuple or len(attributions) != len(replays)
            or any(not isinstance(r, APFAccountAttribution) for r in attributions)):
        raise TypeError("one immutable typed attribution per ordered joint replay required")
    data = result.record.data
    panels = series_map(result)
    with localcontext() as context:
        context.prec = 128
        cases = [_case(w, case, panels[case.run]["panel"], data)
                 for w, case in zip(attributions, replays, strict=True)]
    data["joint_replay"]["attribution"] = dict(schema="quantbt.apf_joint_attribution.v1",
        status="SUPPLIED_ATTRIBUTION_RECONCILIATION", cases=cases,
        provenance="CALLER_BOUND_FACTS_NOT_INDEPENDENT_EXECUTION_CERTIFICATION",
        pnl_basis="NET_AMOUNTS_AGAINST_CANONICAL_PHYSICAL_BOUNDARIES",
        fee_policy="ALREADY_INCLUDED_IN_NET_PNL_NOT_DEDUCTED_AGAIN",
        financial_execution=False, automatic_allocation=False,
        limitations=["Unallocated residual is explicit and never distributed by weights or clipped to zero.",
            "Native fee counts are not converted at terminal FX or deducted from net contributions twice.",
            "Shared-resource observations are not counterfactual collateral or netting savings.",
            "Retrospective explanation never changes earlier policy, outcomes or scientific verdicts."])
    return APFResult(Record.of(data), result.protected_roots)
