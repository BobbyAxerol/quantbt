"""Detached RI Quick presentation over the authorized numeric record."""

from dataclasses import asdict, dataclass, field
from hashlib import sha256

from quantbt import __version__
from quantbt.mode5.dossier.records import Record

from .apf.errors import EvidenceError
from .apf.exports import read_dossier_export, require_dossier_plot_destination, write_new_directory
from .research_render import cell


_SCHEMA = "quantbt.ri.quick_dossier.v1"
_EXPORT_SCHEMA = "quantbt.ri.quick_export.v1"
_FIELDS = {
    "QUALIFICATION": "qualification",
    "STATE_NET_PNL": "state_net_pnl",
    "STATE_PERIOD_RETURNS": "state_period_returns",
    "SELECTED_INTERVAL_GROWTH": "selected_interval_growth",
    "EPISODES": "episodes",
    "OCCUPANCY": "occupancy",
    "CONDITIONAL_RISK": "conditional_risk",
}


def _observed_status(values, output):
    if output == "STATE_NET_PNL":
        account, reconciliation = values["account"], values["reconciliation"]
        if account["net_pnl"] is None:
            return "UNAVAILABLE", [account["reason"]]
        reasons = []
        if account["missing_periods"]:
            reasons.append("MISSING_CANONICAL_NET_PNL")
        if reconciliation["status"] != "RECONCILED":
            reasons.append("STATE_PNL_RECONCILIATION_" + reconciliation["status"])
    elif output == "STATE_PERIOD_RETURNS":
        states = values["states"]
        if not any(row["eligible_periods"] for row in states):
            return "UNAVAILABLE", ["NO_OBSERVED_SIMPLE_RETURN"]
        reasons = sorted({row["volatility_reason"] for row in states if row["volatility_reason"]})
        if any(row["missing_periods"] for row in states):
            reasons.append("MISSING_CANONICAL_SIMPLE_RETURN")
    elif output == "SELECTED_INTERVAL_GROWTH":
        rows = [row for segment in values["segments"] for row in (segment["account"], *segment["states"])]
        reasons = {reason for row in (*rows, *values["capital_boundaries"]) for reason in row["reasons"]}
        if any(segment["log_reconciliation"]["status"] == "OUTSIDE_ROUNDING_TOLERANCE"
               for segment in values["segments"]):
            reasons.add("STATE_LOG_GROWTH_RECONCILIATION_OUTSIDE_ROUNDING_TOLERANCE")
        if not any(row["log_growth"] is not None for row in rows):
            return "UNAVAILABLE", sorted(reasons)
        reasons = sorted(reasons)
    elif output == "EPISODES":
        if not values["eligible_periods"]:
            return "UNAVAILABLE", ["NO_OBSERVED_KNOWN_STATE_EPISODES"]
        reasons = sorted({reason for row in values["episodes"]
                          for reason in (row["return_reason"], row["net_pnl"]["reason"]) if reason})
        if values["missing_periods"]:
            reasons.append("UNASSIGNED_OR_INVALID_EPISODE_PERIODS")
        if any(row["net_pnl"]["missing_periods"] for row in values["episodes"]):
            reasons.append("MISSING_EPISODE_NET_PNL")
    elif output == "CONDITIONAL_RISK":
        if not any(row["return_observations"] for row in values["states"]):
            return "UNAVAILABLE", ["NO_OBSERVED_SIMPLE_RETURN"]
        metrics = (metric for row in values["states"]
                   for metric in (*row["ratios"].values(), row["loss_es"], row["daily_pnl_pf"], row["campaign_pf"]))
        reasons = {metric["reason"] for metric in metrics if metric["reason"]}
        comparisons = (values["composition"], values["composition"].get("scenario"), values["ordered_control"])
        reasons.update(row["reason"] for row in comparisons if row and row.get("reason"))
        reasons = sorted(reasons)
    else:
        reasons = []
    return ("PARTIAL" if reasons else "COMPLETE"), reasons


def _coverage(analysis):
    views = []
    qualification = analysis["qualification"]
    inventory = qualification.get("mechanism", {}).get("inventory", {})
    for decision in qualification["outputs"]:
        output = decision["output"]
        name = _FIELDS.get(output)
        if decision["status"] != "compute_from_existing":
            status, reasons, reference, identity = "BLOCKED", [decision["reason"]], None, None
            if output in inventory:
                reference = f"/analysis/qualification/mechanism/inventory/{output}"
                identity = Record.of(inventory[output]).identity
        elif output == "DOSSIER":
            status, reasons, reference, identity = "COMPLETE", [], "", None
        else:
            values = analysis[name]
            status, reasons = _observed_status(values, output)
            reference, identity = f"/analysis/{name}", Record.of(values).identity
        views.append(dict(output=output, status=status, reasons=reasons,
                          data_ref=reference, data_id=identity))
    fulfilled = [view["output"] for view in views if view["status"] == "COMPLETE"]
    partial = [view["output"] for view in views if view["status"] == "PARTIAL"]
    blocked = [view["output"] for view in views if view["status"] in ("BLOCKED", "UNAVAILABLE")]
    return dict(status="COMPLETE" if not partial and not blocked else "PARTIAL" if fulfilled or partial else "BLOCKED",
                requested=[view["output"] for view in views], fulfilled=fulfilled,
                partial=partial, blocked=blocked, views=views)


def assemble_quick_dossier(analysis, *, run, asof_ns, access_cutoff_ns, protected_roots):
    data = analysis.data
    coverage = _coverage(data)
    return QuickDossier(Record.of(dict(
        schema=_SCHEMA, preset="quick", run=asdict(run),
        asof_ns=asof_ns, access_cutoff_ns=access_cutoff_ns,
        analysis_id=analysis.identity, analysis=data, coverage=coverage,
        interpretation=dict(claim_scope="DESCRIPTIVE_OBSERVED_ACCOUNT",
                            status="ABSTAINED", reason="QUICK_DESCRIPTIVE_SCOPE",
                            hypotheses=[]),
    )), tuple(protected_roots))


def _number(value):
    return "unavailable" if value is None else format(value, ".6g")


def _label(value):
    return cell(value.replace("\\", "\\\\")).replace("[", r"\[")


@dataclass(frozen=True, slots=True)
class QuickDossier:
    """Immutable Quick result with read-only render and explicit new-root export."""

    record: Record
    protected_roots: tuple[str, ...] = field(default=(), compare=False, repr=False)

    def __post_init__(self):
        if not isinstance(self.record, Record) or self.record.data.get("schema") != _SCHEMA:
            raise TypeError("versioned immutable RI Quick dossier required")
        if type(self.protected_roots) is not tuple:
            raise TypeError("immutable protected source roots required")

    @property
    def identity(self):
        return self.record.identity

    @property
    def data(self):
        return self.record.data

    def to_json(self):
        return self.record.payload

    @classmethod
    def read_export(cls, output_root, *, max_bytes=64 * 1024**2, expected_manifest_sha256=None):
        """Reopen a caller-authorized Quick export and verify its committed members."""
        record, manifest, root = read_dossier_export(
            output_root, export_schema=_EXPORT_SCHEMA, dossier_schema=_SCHEMA, max_bytes=max_bytes,
            expected_manifest_sha256=expected_manifest_sha256)
        data = record.data
        if (type(data.get("analysis")) is not dict
                or Record.of(data["analysis"]).identity != data.get("analysis_id")
                or data.get("analysis_id") != manifest.get("analysis_id")):
            raise EvidenceError("Quick export identities differ from the committed manifest")
        return cls(record, (root,))

    def review_episode(self, index, *, bundle, plan, access, source_dependencies, max_marks=1024):
        """Join a retained episode to its original authorized account observations."""
        from .apf.dossier_review import review_quick_episode

        return review_quick_episode(self, index, bundle=bundle, plan=plan, access=access,
                                    source_dependencies=source_dependencies, max_marks=max_marks)

    def plot(self, *, theme="dark", figsize=(14, 9), export=None):
        """Return caller-owned, headless pages of the original Quick state tables."""
        require_dossier_plot_destination(export, self.protected_roots)
        from quantbt.viz.domain_renderer import render_domain_view
        from quantbt.viz.domain_ri_quick import quick_view

        return render_domain_view(quick_view(self), theme=theme, figsize=figsize, export=export)

    def markdown(self):
        data = self.data
        analysis, coverage = data["analysis"], data["coverage"]
        qualification = analysis["qualification"]
        binding = qualification["binding"]
        lines = [
            "# Regime Intelligence Quick dossier", "",
            f"**Coverage** {coverage['status']} · **Data role** {_label(qualification['account_role'])}",
            f"**Axis** {_label(binding['axis_id'])} · **Opening policy** START_ASOF",
            f"**Account manifest** `{binding['manifest_id']}` · **As of (ns)** {data['asof_ns']}", "",
            "Evidence pointers refer to [dossier.json](dossier.json).", "",
            "| Requested output | Coverage | Reason | Evidence pointer |",
            "| --- | --- | --- | --- |",
        ]
        for row in coverage["views"]:
            reference = row["data_ref"]
            pointer = "—" if reference is None else "`" + (reference or "/ (dossier root)") + "`"
            lines.append(f"| {_label(row['output'])} | {row['status']} | {', '.join(row['reasons']) or '—'} | {pointer} |")

        if (occupancy := analysis.get("occupancy")) is not None:
            lines += ["", "## Regime occupancy", "",
                      "| State | Periods | Duration (ns) |",
                      "| --- | ---: | ---: |"]
            for row in occupancy["states"]:
                lines.append(f"| {_label(row['label'])} | {row['periods']} | {row['duration_ns']} |")

        if (pnl := analysis["state_net_pnl"]) is not None:
            lines += ["", f"## Observed net PnL ({_label(pnl['currency'])})", "",
                      "| State | Net PnL | Observed / total periods |",
                      "| --- | ---: | ---: |"]
            for row in pnl["states"]:
                lines.append(f"| {_label(row['label'])} | {_number(row['net_pnl'])} | {row['eligible_periods']} / {row['periods']} |")

        if (returns := analysis["state_period_returns"]) is not None:
            lines += ["", "## Conditional simple returns per period", "",
                      "| State | Mean | Population volatility | Simple / log observations |",
                      "| --- | ---: | ---: | ---: |"]
            for row in returns["states"]:
                lines.append(f"| {_label(row['label'])} | {_number(row['mean'])} | {_number(row['volatility'])} | {row['eligible_periods']} / {row['log_eligible_periods']} |")

        if (growth := analysis.get("selected_interval_growth")) is not None:
            lines += ["", "## Selected-interval compounded growth", "",
                      "The table is descriptive. Each capital segment retains its own return basis.", "",
                      "| Capital segment | Scope | State | Compounded growth | Valid log / total periods |",
                      "| --- | --- | --- | ---: | ---: |"]
            for segment in growth["segments"]:
                segment_id = _label(segment["segment_id"])
                for row in (segment["account"], *segment["states"]):
                    label = _label(row["label"]) if "label" in row else "—"
                    scope = "Selected intervals" if "label" in row else "Account"
                    lines.append(f"| {segment_id} | {scope} | {label} | {_number(row['compounded_growth'])} | "
                                 f"{row['eligible_periods']} / {row['periods']} |")

        if (risk := analysis.get("conditional_risk")) is not None:
            lines += ["", "## Observed conditional risk per period", "",
                      "| State | Returns | Sharpe | Sortino | Omega | Return PF | Loss ES | Daily PnL PF |",
                      "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
            for state in risk["states"]:
                numbers = [_number(state["ratios"][key]["value"]) for key in ("sharpe", "sortino", "omega", "profit_factor")]
                numbers.extend(_number(state[key]["value"]) for key in ("loss_es", "daily_pnl_pf"))
                lines.append("| " + " | ".join((_label(state["label"]), str(state["return_observations"]), *numbers)) + " |")

        if (episodes := analysis["episodes"]) is not None:
            lines += ["", "## Observed known-state episodes", "",
                      "| State | Start–end (ns) | Periods | Simple return | Local / worst global drawdown | Boundaries |",
                      "| --- | --- | ---: | ---: | ---: | --- |"]
            for row in episodes["episodes"]:
                lines.append(f"| {_label(row['label'])} | {row['start_ns']}–{row['end_ns']} | {row['periods']} | "
                             f"{_number(row['simple_return'])} | {_number(row['local_max_drawdown'])} / "
                             f"{_number(row['worst_global_drawdown'])} | {row['left_boundary']} / {row['right_boundary']} |")
        lines += ["", "Interpretation is limited to the observed account. Hypothesis status is `ABSTAINED`.",
                  "The JSON retains exact values, null reasons, counts and episode censoring.", ""]
        return "\n".join(lines)

    def export(self, output_root, *, max_bytes=64 * 1024**2, chunk_bytes=64 * 1024):
        """Commit a strict JSON dossier, Markdown and a hash-bound manifest."""
        return self._export(output_root, max_bytes=max_bytes, chunk_bytes=chunk_bytes)

    def _export(self, output_root, *, max_bytes, chunk_bytes, expected_parent_identity=None):
        data = self.data
        analysis = data["analysis"]
        qualification = analysis["qualification"]
        binding = qualification["binding"]
        files = {"dossier.json": self.to_json().encode(), "report.md": self.markdown().encode()}
        manifest = Record.of(dict(
            schema=_EXPORT_SCHEMA, core_version=__version__,
            dossier_id=self.identity, dossier_schema=_SCHEMA,
            analysis_id=data["analysis_id"], analysis_schema=analysis["schema"],
            evidence_id=binding["evidence_id"], account_manifest_id=binding["manifest_id"],
            plan_id=binding["plan_id"], context_binding_id=qualification["content_id"],
            usage_id=qualification["usage_id"], dependency_ids=qualification["dependency_ids"],
            asof_ns=data["asof_ns"], status=data["coverage"]["status"],
            members={name: dict(bytes=len(value), sha256=sha256(value).hexdigest())
                     for name, value in files.items()},
        )).payload.encode()
        files["ri_manifest.json"] = manifest
        return write_new_directory(output_root, files, marker=sha256(manifest).hexdigest().encode(),
                                   protected_roots=self.protected_roots, max_bytes=max_bytes,
                                   chunk_bytes=chunk_bytes, expected_parent_identity=expected_parent_identity)
