"""Strict JSON transport for the public APF regime dossier workflow."""
from ..quick_cli import _array, decode_access, decode_context, decode_source_grants
from .baseline import PortfolioBaseline
from .contracts import APFPlan, RunKey
from .errors import EvidenceError
from .recipes import APFMandate, APFRecipe
from .regime_contracts import APFRegimeAllocationV1, APFRegimeComparisonV1, APFRegimeRunAccessV1
from .risk_contracts import APFRiskComparisonV1


def _recipe(value):
    config = dict(value)
    for name in ("lags","mi_bins"):
        if name in config:
            config[name] = _array(config[name])
    if "factor_runs" in config:
        config["factor_runs"] = tuple(RunKey(**row) for row in _array(config["factor_runs"]))
    return APFRecipe(**config)


def _grants(values):
    return tuple(APFRegimeRunAccessV1(RunKey(**row["run"]),decode_source_grants(row["sources"]))
                 for row in _array(values))


def dossier_from_config(service, *, config, plan, runs):
    required = {"schema","comparison","access","training_plan","training_access","allocation"}
    if (type(config) is not dict
            or not required <= config.keys() <= required | {"risk_comparison", "include_cohort_audit"}
            or config["schema"] != "quantbt.apf.regime_request.v1"):
        raise EvidenceError("exact versioned APF regime dossier request required")
    c = dict(config["comparison"])
    mandate = dict(c["mandate"])
    mandate["sizes"] = _array(mandate["sizes"])
    if mandate.get("replacement") is not None:
        mandate["replacement"] = RunKey(**mandate["replacement"])
    request = APFRegimeComparisonV1(**(c | dict(context=decode_context(c["context"]), clock_run=RunKey(**c["clock_run"]),
        grants=_grants(c["grants"]), baseline=PortfolioBaseline.from_dict(c["baseline"]), candidate=RunKey(**c["candidate"]),
        mandate=APFMandate(**mandate), recipe=_recipe(c["recipe"]))))
    if runs != tuple(grant.run for grant in request.grants):
        raise EvidenceError("CLI run order differs from the exact regime comparison roster")
    risk = config.get("risk_comparison")
    analysis = service.compare_regimes(plan=plan, comparison=request, access=decode_access(config["access"]),
        risk_comparison=APFRiskComparisonV1(**risk) if risk is not None else None,
        include_cohort_audit=config.get("include_cohort_audit", False))
    a = dict(config["allocation"])
    if a.get("comparison_id", analysis.identity) != analysis.identity:
        raise EvidenceError("configured allocation comparison identity differs from current evidence")
    allocation = APFRegimeAllocationV1(**(a | dict(comparison_id=analysis.identity,
        training_grants=_grants(a["training_grants"]), pretrade_weights=_array(a["pretrade_weights"]),
        recipe=_recipe(a["recipe"]))))
    source = dict(config["training_plan"])
    for name in ("allowed_roles", "allowed_stages"):
        source[name] = _array(source[name])
    decision = service.plan_regime_allocation(comparison=analysis, training_plan=APFPlan(**source),
        request=allocation, baseline=request.baseline, access=decode_access(config["training_access"]))
    return service.regime_dossier(comparison=analysis, allocation=decision)
