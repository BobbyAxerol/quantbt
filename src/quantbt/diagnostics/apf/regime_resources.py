"""Producer-bound collateral and venue disclosures for an existing APF cohort."""

from collections import defaultdict

from ..contracts import require_diagnostic_access
from ..regime_catalog import require_regime_catalog_sources
from .contracts import integer, text
from .errors import EvidenceError, ResourceLimit


SCHEMA = "quantbt.apf.regime_resource_evidence.v1"
_FIELDS = {"schema", "producer", "binding", "rows"}
_ROW = {"manifest", "bundle", "available_ns", "collateral", "venue"}


def _keys(value, expected):
    if type(value) is not dict or value.keys() != expected:
        raise EvidenceError("unexpected APF resource evidence fields")


def read_resource_evidence(*, catalog, resource_ref, access, plan, recipe, budget):
    require_diagnostic_access(access)
    witness, = require_regime_catalog_sources(catalog, access, resource_ref)
    if (witness.ready_ns > plan.asof_ns or (witness.start_ns, witness.end_ns) != (
        recipe.evaluation_start_ns, recipe.evaluation_end_ns,
    )):
        raise PermissionError("resource evidence must cover the exact authorized evaluation window and cutoff")
    manifests = catalog.manifest.data["sources"]
    if (sum(row["bytes"] for row in manifests) > budget.max_total_bytes
            or any(row["bytes"] > budget.max_artifact_bytes for row in manifests)):
        raise ResourceLimit("APF resource evidence exceeds the source byte budget")
    catalog.verify_current()
    return catalog.require_ref(resource_ref), witness


def _resource_groups(rows, key, candidate_column, *, max_rows):
    by_id = defaultdict(list)
    missing = []
    total = 0
    for column, row in enumerate(rows):
        names = row[key]
        if names is None:
            missing.append(column)
            continue
        if type(names) is not list:
            raise EvidenceError("explicit resource identity list or missing disposition required")
        total += len(names)
        if total > max_rows:
            raise ResourceLimit("APF resource identity row budget exceeded")
        if len({text(name, "resource identity") for name in names}) != len(names):
            raise EvidenceError("distinct APF resource identities required per account")
        for name in names:
            by_id[name].append(column)
    groups = [dict(resource_id=name, columns=columns) for name, columns in sorted(by_id.items()) if len(columns) > 1]
    shared = [group for group in groups if candidate_column in group["columns"]]
    if shared:
        status, reason = "SHARED_RESOURCE", "CANDIDATE_SHARES_RESOURCE_WITH_BASELINE"
    elif missing:
        status, reason = "UNAVAILABLE", "RESOURCE_COVERAGE_INCOMPLETE"
    else:
        status, reason = "NO_CANDIDATE_SHARING", None
    return dict(status=status, reason=reason, candidate_shared=shared, shared_groups=groups,
                missing_columns=missing, observed_account_count=len(rows)-len(missing))


def describe_resources(raw, witness, *, ref, report, candidate, budget):
    _keys(raw, _FIELDS)
    text(raw["producer"], "resource evidence producer")
    identity = dict(plan_id=report["plan_id"], recipe_id=report["recipe_id"], baseline_id=report["baseline_id"],
                    scope=report["context"]["scope"], evaluation=report["evaluation"],
                    initial_capital=report["mandate"]["initial_capital"], currency=report["cohort"]["currency"],
                    candidate=candidate)
    if raw["schema"] != SCHEMA or raw["binding"] != identity:
        raise EvidenceError("resource evidence must bind the exact APF portfolio, capital and evaluation scope")
    roster = report["evidence"]
    rows = raw["rows"]
    if type(rows) is not list or len(rows) != len(roster):
        raise EvidenceError("resource evidence must retain every registered account")
    for entry, item in zip(roster, rows, strict=True):
        _keys(item, _ROW)
        if any(item[key] != entry[key] for key in ("manifest", "bundle")):
            raise EvidenceError("resource evidence must bind the exact ordered account revisions")
        available = integer(item["available_ns"], "resource availability")
        if not witness.start_ns <= available <= witness.ready_ns:
            raise EvidenceError("resource observation is outside its source clock")
    candidate_column, = (i for i, row in enumerate(roster) if row["run"] == candidate)
    return dict(**{key:_resource_groups(rows, key, candidate_column, max_rows=budget.max_rows)
                   for key in ("collateral","venue")},
                resource_evidence=dict(ref=ref, witness_id=witness.identity, producer=raw["producer"],
                    scope="SOURCE_DECLARED_RESOURCE_MEMBERSHIP_WITHOUT_CAPACITY_OR_EXECUTION",
                    evaluation=identity["evaluation"], asof_ns=report["asof_ns"]))
