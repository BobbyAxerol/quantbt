"""The canonical read-only diagnostics/APF service for all consumer wrappers."""
from collections import OrderedDict
from dataclasses import asdict

from quantbt.mode5.dossier.records import Record
from quantbt.mode5.diagnostics.identity import digest

from .contracts import APFPlan, EvidenceBudget, RunKey
from .baseline import baseline_guard
from .errors import EvidenceError, ResourceLimit
from .normalization import normalize
from .planner import comparability
from .results import APFResult


class QuantBTDiagnostics:
    """Normalize archived results, not strategies; never execute a simulation."""
    def __init__(self, source, *, budget=None):
        if not callable(getattr(source, "catalog", None)):
            raise TypeError("EvidenceSource.catalog required")
        self.source = source
        self.budget = budget or EvidenceBudget()
        if not isinstance(self.budget, EvidenceBudget):
            raise TypeError("typed EvidenceBudget required")
        self._cache, self._bytes = OrderedDict(), 0
        self.work = dict(normalizations=0, cache_hits=0, cache_evictions=0, financial_replays=0)

    def catalog(self, *, asof_ns, selection_mode="pinned_run_set"):
        return self.source.catalog(asof_ns=asof_ns, selection_mode=selection_mode)

    def _panel(self, bundle, plan):
        key = digest(dict(evidence=bundle.identity, plan=plan.identity, chart_view="canonical_apf.v1"))
        if key in self._cache:
            self.work["cache_hits"] += 1
            self._cache.move_to_end(key)
            return self._cache[key]
        panel = normalize(bundle, plan)
        self.work["normalizations"] += 1
        size = len(panel.payload.encode())
        if size <= self.budget.cache_bytes:
            while self._cache and self._bytes + size > self.budget.cache_bytes:
                _, removed = self._cache.popitem(last=False)
                self._bytes -= len(removed.payload.encode())
                self.work["cache_evictions"] += 1
            self._cache[key] = panel
            self._bytes += size
        return panel

    def prepare_returns(self, *, runs, plan, baseline=None, candidate=None, constituent_action=None):
        if not isinstance(plan, APFPlan) or type(runs) is not tuple or any(not isinstance(r, RunKey) for r in runs):
            raise TypeError("explicit immutable run-key tuple and APFPlan required")
        if not runs or len(runs) > self.budget.max_runs or len(set(runs)) != len(runs):
            raise ResourceLimit("bounded distinct run set required; no implicit truncation")
        catalog = self.catalog(asof_ns=plan.asof_ns, selection_mode=plan.selection_mode)
        bundles = catalog.snapshot(runs)
        if tuple(b.manifest.key for b in bundles) != runs:
            raise EvidenceError("source snapshot must preserve exact requested identities/order")
        total = 0
        for bundle in bundles:
            manifest = bundle.manifest.record.data
            if manifest["clock"]["available_at_ns"] > plan.asof_ns:
                raise EvidenceError("source revision not available at requested cutoff")
            total += len(bundle.record.payload.encode())
            if total > self.budget.max_total_bytes or any(len(v) > self.budget.max_rows for v in bundle.record.data["tables"].values()):
                raise ResourceLimit("source snapshot byte/row budget exceeded")
        panels = tuple(self._panel(bundle, plan) for bundle in bundles)
        compared = comparability(bundles, panels, plan)
        baseline_check = baseline_guard(baseline, candidate, bundles, plan, constituent_action)
        status = "QUALIFIED_LEVEL_R" if all(p.data["status"] == "SUPPORTED_RETURN" for p in panels) else "PARTIAL_EVIDENCE"
        roots = tuple(str(root) for root in getattr(self.source, "protected_roots", ()))
        return APFResult(Record.of(dict(schema="quantbt.apf_result.v1", status=status,
            plan=asdict(plan), plan_id=plan.identity,
            snapshot_id=digest([b.identity for b in bundles]),
            series=[dict(manifest=b.manifest.record.data, panel=p.data) for b, p in zip(bundles, panels)],
            input_inventory=[dict(run_key=b.manifest.record.data["key"],
                retained_tables=sorted(b.record.data["tables"]),
                runtime_metadata=b.manifest.record.data.get("runtime"),
                runtime_status="RETAINED_WITH_EXPLICIT_UNKNOWNS" if "runtime" in b.manifest.record.data else "UNAVAILABLE_NOT_INFERRED",
                exposure_status="RETURNED_OBSERVATIONS_ONLY_NOT_LEVEL_E_CERTIFICATION",
                parameter_schedule="DIGEST_ONLY" if b.manifest.record.data["alpha"]["parameter_binding"]["kind"] == "SCHEDULE"
                    and "parameter_activations" not in b.record.data["tables"] else "DECLARED_BINDING",
                next_inputs=["Supply engine/native/source/data/instrument provenance for implementation comparison."]
                    if "runtime" not in b.manifest.record.data else []) for b in bundles],
            comparability=compared.data,
            baseline_preflight=baseline_check,
            field_manifest=dict(version="canonical_apf.v1", return_basis=plan.normalization,
                interval="(period_start, period_end]", first_row="BASELINE_NOT_A_RETURN",
                drawdown_basis="FLOW_ADJUSTED_UNIT_NAV", physical_funds="SEPARATE_CAPITAL_FACT",
                chart_consumer="READ_CANONICAL_FIELDS_NO_FINANCIAL_RECOMPUTATION"),
            limitations=["Q121-13 qualifies evidence and returns only, not Q121-14 dependence/contribution/replay.",
                "Level E requires exposure evidence; Level X requires separate replay qualification.",
                "No score, alpha, account, allocation or source archive is mutated.",
                "Mode 5 full-sample calibration remains retrospective, not strict OOS.",
                "Source attestations establish declared provenance, not truth of external records."])), roots)

    def qualify(self, *, runs, plan, **options):
        return self.prepare_returns(runs=runs, plan=plan, **options)

    def apf(self, *, runs, plan, **options):
        """APF alias into the same service, not a second numerical implementation."""
        return self.prepare_returns(runs=runs, plan=plan, **options)

    @property
    def retained_cache_bytes(self):
        return self._bytes

    def clear(self):
        self._cache.clear()
        self._bytes = 0
