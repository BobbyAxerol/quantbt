"""Cold immutable provenance for the risk explanation, never an execution model."""
import json


def risk_configuration_json(request):
    risk = request.risk_request
    if risk is None:
        return None
    profiles = []
    for profile in risk.profiles:
        margin = profile.margin
        profiles.append({
            "account": int(profile.account), "profile_id": int(profile.profile_id),
            "revision": int(profile.revision), "method": str(profile.method),
            "effective_at": int(profile.effective_at), "available_at": int(profile.available_at),
            "maximum_age_ns": int(profile.maximum_age_ns),
            "margin": {key: float(getattr(margin, key)) for key in (
                "initial_rate", "maintenance_rate", "initial_floor", "maintenance_floor", "initial_addon", "maintenance_addon")},
            "collateral": [{"currency": int(row.currency), "mode": str(row.mode),
                "locked_eligible": bool(row.locked_eligible),
                "tiers": [{"upper_bound": None if tier.upper_bound is None else float(tier.upper_bound),
                           "factor": float(tier.factor)} for tier in row.tiers]}
                for row in profile.collateral],
        })
    planner = risk.planner
    actions = [] if planner is None else [{
        "action_id": int(row.action_id), "priority": int(row.priority), "kind": str(row.kind),
        "operation_ids": [int(op.operation_id) for op in row.operations],
        "capacities": [{"operation_id": int(c.operation_id), "maximum_abs_count": int(c.maximum_abs_count)} for c in row.capacities],
    } for row in planner.actions]
    return json.dumps({
        "schema_version": 1, "source_role": "SUPPLIED_MODEL_NOT_VENUE_CERTIFICATE",
        "risk_currency": int(risk.frame.risk_currency), "as_of": int(risk.frame.as_of),
        "currency_quantum": [str(currency.quantum) for currency in request.currencies],
        "profiles": profiles, "scenario_ids": [int(s.scenario_id) for s in risk.scenarios],
        "action_definitions": actions, "retry_budget": None if planner is None else int(planner.retry_budget),
        "ranking": ["priority ascending", "maintenance deficit reduction descending", "currency shortfall reduction descending", "actual fee cost ascending", "action ID ascending"],
        "actual_execution": "INTEGRATION_PENDING_Q121_08_11_12",
    }, sort_keys=True, allow_nan=False)
