"""Detached APF dossier and atomic strict-JSON/Markdown export."""
from dataclasses import dataclass, field
from hashlib import sha256
from html import escape

from quantbt import __version__
from quantbt.mode5.diagnostics.identity import digest
from quantbt.mode5.dossier.records import Record

from .errors import EvidenceError
from .exports import read_dossier_export, require_dossier_plot_destination, write_new_directory

SCHEMA = "quantbt.apf.regime_dossier.v1"
_EXPORT_SCHEMA = "quantbt.apf.regime_export.v1"


def _text(value):
    if value is None:
        return "Unavailable"
    return escape(str(value)).replace("|", "&#124;").replace("\r", " ").replace("\n", " ")


@dataclass(frozen=True, slots=True)
class APFRegimeDossier:
    record: Record
    protected_roots: tuple[str, ...] = field(default=(), compare=False, repr=False)

    def __post_init__(self):
        if type(self.record) is not Record or type(self.protected_roots) is not tuple:
            raise TypeError("immutable dossier and protected roots required")
        data = self.record.data
        if set(data) != {"schema", "comparison_id", "allocation_id", "comparison", "allocation"} or data["schema"] != SCHEMA:
            raise EvidenceError("exact versioned APF dossier required")
        left, right = data["comparison"], data["allocation"]
        if (type(left) is not dict or type(right) is not dict
                or left.get("schema") != "quantbt.apf.regime_comparison.v1"
                or right.get("schema") != "quantbt.apf.regime_allocation.v1"
                or digest(left) != data["comparison_id"] or digest(right) != data["allocation_id"]
                or right["comparison_id"] != data["comparison_id"] or right["baseline_id"] != left["baseline_id"]
                or right["decision_id"] != digest(right["plan"])):
            raise EvidenceError("dossier comparison, allocation and decision bindings must match")

    @classmethod
    def assemble(cls, comparison, allocation, protected_roots=()):
        if type(comparison) is not Record or type(allocation) is not Record:
            raise TypeError("sealed comparison and allocation records required")
        return cls(Record.of(dict(schema=SCHEMA, comparison_id=comparison.identity,
                                  allocation_id=allocation.identity, comparison=comparison.data,
                                  allocation=allocation.data)), protected_roots)

    @property
    def identity(self):
        return self.record.identity

    @property
    def data(self):
        return self.record.data

    def to_json(self):
        return self.record.payload

    @classmethod
    def read_export(cls, output_root, *, expected_id=None, max_bytes=64 * 1024**2):
        """Reopen a caller-authorized APF dossier without resolving portfolio sources."""
        record, manifest, root = read_dossier_export(output_root, export_schema=_EXPORT_SCHEMA,
            dossier_schema=SCHEMA, max_bytes=max_bytes, expected_id=expected_id)
        dossier = cls(record, (root,))
        data = dossier.data
        if any(data[name] != manifest.get(name) for name in ("comparison_id", "allocation_id")):
            raise EvidenceError("APF comparison and allocation differ from the committed export")
        return dossier

    def plot_dependence(self, *, state, theme="light", figsize=(9, 7), export=None):
        """Return a headless figure of the retained log-return Pearson cells."""
        require_dossier_plot_destination(export, self.protected_roots)
        from quantbt.viz.domain_ri_apf import dependence_figure

        return dependence_figure(self, state=state, theme=theme, figsize=figsize, export=export)

    def markdown(self):
        data = self.data
        comparison, allocation = data["comparison"], data["allocation"]
        context, cohort, covariance = (comparison[key] for key in ("context", "cohort", "covariance"))
        plan = allocation["plan"]
        native = comparison["risk"]["native"]
        lines = [
            "# Regime-aware APF dossier", "",
            f"Comparison `{data['comparison_id']}` · Allocation `{data['allocation_id']}`", "",
            f"Cohort **{_text(comparison['status'])}** · {_text(cohort['eligible'])} eligible · "
            f"{_text(cohort['excluded'])} excluded · {_text(cohort['unknown'])} unknown.",
            f"Axis **{_text(context['axis'])}** · {_text(context['vintage'])} · "
            f"context `{context['used_context_id']}` · snapshot `{comparison['snapshot_id']}`.",
            f"Population covariance **{_text(covariance['status'])}** · "
            f"baseline volatility {_text(covariance.get('volatility'))}.", "",
            "## Same-capital sleeve screen", "",
            f"Status **{_text(comparison['screen']['status'])}**.",
            f"Opening capital {_text(comparison['mandate']['initial_capital'])} {_text(cohort['currency'])} "
            f"under {_text(comparison['mandate']['funding_rule'])} funding.", "",
            "| Size | State | P0 PnL | Pcash PnL | Pnew PnL | Pnew minus Pcash |",
            "| ---: | --- | ---: | ---: | ---: | ---: |",
        ]
        for reason in comparison["screen"].get("reasons", ()):
            lines.append(f"| — | {_text(reason)} | — | — | — | — |")
        columns = ("p0_pnl", "pcash_pnl", "pnew_pnl", "new_minus_cash_pnl")
        for arm in comparison["screen"]["surface"]:
            for label, state in arm.get("state_contribution", {}).items():
                values = [_text(arm["size"]), _text(label), *(_text(state[key]) for key in columns)]
                lines.append("| " + " | ".join(values) + " |")
            if "reason" in arm:
                lines.append(f"| {_text(arm['size'])} | {_text(arm['reason'])} | — | — | — | — |")
        lines.extend(["", "## Causal allocation plan", "",
            f"Status **{_text(plan['status'])}** · Policy {_text(plan['policy'])} · "
            f"Cutoff {_text(plan['cutoff_ns'])} ns · Effective {_text(plan['effective_at_ns'])} ns.",
            f"Prefix `{plan['training_snapshot_id']}` · {_text(plan['training_support'])} intervals.",
            f"Sleeve weights {_text(plan['sleeve_weights'])} · Cash {_text(plan['cash_weight'])} · "
            f"Target turnover {_text(plan['target_turnover'])}.",
            f"Fallback {_text(plan['fallback'])} · Reason {_text(plan['reason'])}.", "",
            "## Coverage and evidence", "",
            f"Native risk **{_text(native['status'])}** · {_text(native['reason'])}.",
            f"Tail evidence **{_text(comparison['tails']['status'])}**.",
            f"Execution **{_text(allocation['execution']['status'])}** · "
            f"{_text(allocation['execution']['blocker'])}.", "",
            "| Run | Manifest | Evidence |",
            "| --- | --- | --- |",
            *(f"| {_text(item['run']['run_id'])} | `{item['manifest']}` | `{item['bundle']}` |"
              for item in comparison["evidence"]), "",
            "The JSON retains the requested grid, exclusions, separate tail support, and original evidence IDs.", ""])
        audit = comparison.get("cohort_audit")
        if audit is not None:
            lines.extend(["## Registered common sample", "",
                f"Coverage **{_text(audit['status'])}** · "
                f"{_text(audit['calendar']['states_unknown'])} unknown-state periods.", "",
                "| State | Scheduled | Matched returns | Excluded returns |",
                "| --- | ---: | ---: | ---: |",
                *(f"| {_text(label)} | {_text(row['scheduled'])} | {_text(row['matched_returns'])} | "
                  f"{_text(row['excluded_returns'])} |" for label, row in audit["by_state"].items()), "",
                f"Crisis inference **{_text(audit['crisis_inference']['status'])}** · "
                f"{_text(audit['crisis_inference']['reason'])}.", ""])
        return "\n".join(lines)

    def export(self, output_root, *, max_bytes=64 * 1024**2):
        files = {"dossier.json": self.to_json().encode(), "report.md": self.markdown().encode()}
        data = self.data
        manifest = Record.of(dict(schema=_EXPORT_SCHEMA, core_version=__version__,
            dossier_id=self.identity, dossier_schema=SCHEMA, comparison_id=data["comparison_id"],
            allocation_id=data["allocation_id"], snapshot_id=data["comparison"]["snapshot_id"],
            training_snapshot_id=data["allocation"]["plan"]["training_snapshot_id"],
            members={name:dict(bytes=len(value), sha256=sha256(value).hexdigest())
                     for name, value in files.items()})).payload.encode()
        files["ri_manifest.json"] = manifest
        return write_new_directory(output_root, files, marker=sha256(manifest).hexdigest().encode(),
                                   protected_roots=self.protected_roots, max_bytes=max_bytes)
