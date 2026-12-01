"""Assess an original, registered activation trace without invoking a policy."""

from math import fsum

from quantbt.mode5.dossier.records import Record

from ..apf.contracts import EvidenceBudget, integer, number, text
from ..apf.errors import EvidenceError, ResourceLimit
from ..contracts import require_diagnostic_access
from ..regime_catalog import require_regime_catalog_sources


SCHEMA = "quantbt.ri.policy_migration_trace.v1"
_STATE = {"time_ns", "available_ns", "active", "position", "orders", "obligations", "fills",
          "status", "source", "replan_ref"}
_PLAN = {"origin", "deployment", "account", "scope", "currency", "mode", "route", "authority",
         "rule", "incumbent", "challenger", "regime", "regime_known_ns", "fit_ready_ns",
         "earliest_activation_ns", "decision_ns", "published_ns", "end_ns", "materiality"}
_OUTCOME = {"account", "terminal_ns", "terminal_net", "source", "status"}
_COST = {"basis", "benefit_floor", "amount", "available_ns", "source"}


def _fields(row, fields):
    if type(row) is not dict or row.keys() != fields:
        raise EvidenceError("unexpected policy migration evidence fields")


def _identities(value, name):
    if value is None:
        return
    if type(value) is not list or len(value) != len({text(item, name) for item in value}):
        raise EvidenceError(f"distinct live {name} identities required")


def _definition(plan, witness):
    _fields(plan, _PLAN)
    for name in ("origin", "deployment", "account", "scope", "currency", "route",
                 "incumbent", "challenger", "regime"):
        text(plan[name], name)
    if (plan["mode"] not in ("MODE4", "MODE5") or plan["rule"] not in ("WAIT_FLAT", "REPLAN")
            or plan["authority"] not in ("REACTIVE_POLICY", "FIXED_INTENT", "RESET_CALIBRATION", "CONTINUOUS_CALIBRATION")
            or plan["incumbent"] == plan["challenger"]):
        raise EvidenceError("explicit migration mode, rule, and challenger required")
    clocks = {name: integer(plan[name], name) for name in (
        "published_ns", "decision_ns", "regime_known_ns", "fit_ready_ns", "earliest_activation_ns", "end_ns")}
    if not (clocks["published_ns"] <= witness.start_ns <= clocks["regime_known_ns"] <= clocks["decision_ns"]
            <= clocks["earliest_activation_ns"] < clocks["end_ns"] == witness.end_ns
            and clocks["published_ns"] <= clocks["fit_ready_ns"] <= clocks["earliest_activation_ns"]):
        raise EvidenceError("migration decision, readiness and horizon must follow the registered clock")
    if number(plan["materiality"], "materiality") < 0:
        raise EvidenceError("migration materiality must be nonnegative")


def _cost(cost, plan):
    _fields(cost, _COST)
    text(cost["source"], "incremental cost source")
    amount = number(cost["amount"], "incremental cost")
    benefit = number(cost["benefit_floor"], "benefit floor")
    if (cost["basis"] not in ("EMBEDDED_IN_NET", "INCREMENTAL_ONLY") or amount < 0
            or (cost["basis"] == "EMBEDDED_IN_NET" and amount != 0)):
        raise EvidenceError("migration costs must be accounted for once")
    if integer(cost["available_ns"]) > plan["decision_ns"]:
        return dict(status="UNAVAILABLE", reason="COST_UNAVAILABLE_AT_DECISION")
    adjusted = fsum((benefit, -amount))
    return dict(status="CANDIDATE_READY" if adjusted > plan["materiality"] else "KEEP_INCUMBENT",
                benefit_after_cost=adjusted, materiality=plan["materiality"], currency=plan["currency"],
                source=cost["source"], basis=cost["basis"])


def _reason(row, plan):
    if row["time_ns"] < plan["earliest_activation_ns"]:
        return "BEFORE_REGISTERED_ACTIVATION"
    if any(row[name] is None for name in ("position", "orders", "obligations")):
        return "ACCOUNT_STATE_INCOMPLETE"
    if plan["rule"] == "REPLAN":
        return None if row["replan_ref"] else "NATIVE_REPLAN_WITNESS_REQUIRED"
    if row["position"] != 0 or row["orders"] or row["obligations"]:
        return "POSITION_ORDER_OR_DEBT_OPEN"
    return None


def _timeline(rows, plan, witness, budget):
    if type(rows) is not list or not rows:
        raise EvidenceError("retained migration observations required")
    if len(rows) > budget.max_rows:
        raise ResourceLimit("migration row budget exceeded")
    active = plan["incumbent"]
    prior = witness.start_ns - 1, witness.start_ns - 1
    activation, failed = None, False
    source_ids, fill_ids = set(), set()
    output = []
    for row in rows:
        _fields(row, _STATE)
        when, available = integer(row["time_ns"]), integer(row["available_ns"])
        if not (prior[0] < when <= witness.end_ns and prior[1] <= available
                and witness.start_ns <= when <= available <= witness.ready_ns):
            raise EvidenceError("migration observations need ordered economic and readiness clocks")
        prior = when, available
        source = text(row["source"], "state source")
        if source in source_ids:
            raise EvidenceError("duplicate migration source observation")
        source_ids.add(source)
        number(row["position"], "position", nullable=True)
        for name in ("orders", "obligations", "fills"):
            _identities(row[name], name)
        for fill in row["fills"] or ():
            if fill in fill_ids:
                raise EvidenceError("duplicate fill in migration trace")
            fill_ids.add(fill)
        if row["replan_ref"] is not None:
            text(row["replan_ref"], "replan authority")
        reason = _reason(row, plan)
        status = row["status"]
        if status == "ACTIVATED":
            if (activation is not None or failed or row["active"] != plan["challenger"]
                    or reason is not None or available != when):
                raise EvidenceError("activation contradicts registered migration or live obligations")
            active, activation = plan["challenger"], when
        elif status not in ("OBSERVED", "WAIT", "FAILED") or row["active"] != active:
            raise EvidenceError("unattributed active policy change")
        elif status == "FAILED":
            if activation is not None or failed:
                raise EvidenceError("one terminal activation disposition required")
            failed = True
        output.append(dict(row, blocker=reason))
    return output, activation


def review_migration(*, catalog, evidence_ref, access, budget=None):
    require_diagnostic_access(access)
    budget = EvidenceBudget() if budget is None else budget
    if not isinstance(budget, EvidenceBudget):
        raise TypeError("migration evidence needs a typed budget")
    witness, = require_regime_catalog_sources(catalog, access, evidence_ref)
    sizes = [row["bytes"] for row in catalog.manifest.data["sources"]]
    if max(sizes) > budget.max_artifact_bytes or sum(sizes) > budget.max_total_bytes:
        raise ResourceLimit("migration evidence budget exceeded")
    catalog.verify_current()
    data = catalog.require_ref(evidence_ref)
    _fields(data, {"schema", "plan", "observations", "cost", "outcome"})
    if data["schema"] != SCHEMA:
        raise EvidenceError("unsupported policy migration evidence")
    plan, outcome = data["plan"], data["outcome"]
    _definition(plan, witness)
    _fields(outcome, _OUTCOME)
    if outcome["account"] != plan["account"] or integer(outcome["terminal_ns"]) != witness.end_ns:
        raise EvidenceError("migration outcome must preserve the original account and full horizon")
    status = outcome["status"]
    if status not in ("COMPLETE", "FAILED", "MISSING") or (status == "COMPLETE") != (outcome["terminal_net"] is not None):
        raise EvidenceError("explicit full-horizon result or missing disposition required")
    number(outcome["terminal_net"], "terminal net", nullable=True)
    text(outcome["source"], "original outcome source")
    rows, activation = _timeline(data["observations"], plan, witness, budget)
    result_class = {
        "FIXED_INTENT": "FIXED_INTENT_ONLY",
        "REACTIVE_POLICY": "REACTIVE_TRACE_RETAINED_ACTUAL_POLICY_COMPARISON_REQUIRED",
        "RESET_CALIBRATION": "INDEPENDENT_RESET_CALIBRATION",
        "CONTINUOUS_CALIBRATION": "CONTINUOUS_CALIBRATION_ONLY",
    }[plan["authority"]]
    return Record.of(dict(schema="quantbt.ri.policy_migration_report.v1", source_ref=evidence_ref,
        witness_id=witness.identity, role=witness.role, plan=plan, observations=rows, outcome=outcome,
        cost_decision=_cost(data["cost"], plan), execution_scope=result_class,
        activation_ns=activation, delay_ns=activation-plan["earliest_activation_ns"] if activation is not None else None,
        disposition="ACTIVATED" if activation is not None else "FAILED_ACTIVATION" if any(
            row["status"] == "FAILED" for row in rows) else "INCUMBENT_RETAINED",
        policy_value=None))
