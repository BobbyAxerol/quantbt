"""Follow a retained dossier disposition to its exact source witnesses."""

from quantbt.mode5.dossier.records import Record

from ..access import AccessWitness
from ..contracts import require_diagnostic_access
from ..quick_context import QuickSourceAccessV1
from ..quick_preflight import _authorize
from ..regime_catalog import require_regime_catalog_sources
from .contracts import APFPlan, EvidenceBundle, integer
from .errors import EvidenceError, ResourceLimit
from .normalization_inputs import validate_points
from .regime_dossier import _text


def review_quick_episode(dossier, index, *, bundle, plan, access, source_dependencies, max_marks):
    require_diagnostic_access(access)
    integer(index, "Quick episode index", minimum=0)
    integer(max_marks, "episode mark budget", minimum=1)
    if (type(bundle) is not EvidenceBundle or type(plan) is not APFPlan
            or type(source_dependencies) is not tuple
            or any(type(item) is not QuickSourceAccessV1 for item in source_dependencies)):
        raise EvidenceError("typed original account, plan and immutable source witnesses required")
    data = dossier.data
    binding = data["analysis"]["qualification"]["binding"]
    if (bundle.manifest.identity != binding["manifest_id"] or bundle.identity != binding["evidence_id"]
            or plan.identity != binding["plan_id"] or plan.asof_ns != data["asof_ns"]):
        raise EvidenceError("Quick episode review requires the exact original account and plan")
    if plan.asof_ns > access.cutoff_ns:
        raise PermissionError("Quick episode dossier is after the review cutoff")
    witnesses = _authorize(bundle.manifest, source_dependencies, plan, access)
    episodes = data["analysis"]["episodes"]
    if episodes is None or index >= len(episodes["episodes"]):
        raise EvidenceError("retained Quick episode is unavailable")
    episode = episodes["episodes"][index]
    account = bundle.record.data
    points = account["tables"]["economic_path"]
    validate_points(points, account["manifest"])
    marks = []
    for point in points:
        if not episode["start_ns"] <= point["time_ns"] <= episode["end_ns"]:
            continue
        if point["available_at_ns"] > plan.asof_ns:
            raise PermissionError("episode mark was unavailable at its original cutoff")
        if len(marks) == max_marks:
            raise ResourceLimit("episode exceeds the exact mark budget")
        source_pointer = [point["time_ns"], point["sequence"], point["segment_id"]]
        marks.append(dict(source_key=source_pointer, available_at_ns=point["available_at_ns"],
                          status=point["status"], equity=point["equity"] if point["status"] == "VALID" else None,
                          event_refs=point["event_refs"] if point["status"] == "VALID" else []))
    return Record.of(dict(schema="quantbt.ri.quick_episode_review.v1", dossier_id=dossier.identity,
        episode_pointer=f"/analysis/episodes/episodes/{index}", episode=episode, cutoff_ns=plan.asof_ns,
        mark_table=dict(name="economic_path", bundle_id=bundle.identity, manifest_id=bundle.manifest.identity),
        witness_ids=[witness.identity for witness in witnesses], marks=marks,
        event_ledger=dict(status="REFERENCED" if any(row["event_refs"] for row in marks) else "UNAVAILABLE",
                          reason=None if any(row["event_refs"] for row in marks) else "EVENT_REFS_NOT_RETAINED")))


def review_forward_origin(dossier, fold_id, *, catalog, access):
    require_diagnostic_access(access)
    forward = dossier.data["sections"]["forward"]
    if access.cutoff_ns < forward["cutoff_ns"]:
        raise PermissionError("Forward dossier is after the review cutoff")
    row_index, selected = next(((i, row) for i, row in enumerate(forward["origins"])
                                if row["fold_id"] == fold_id), (None, None))
    if selected is None:
        raise EvidenceError("Forward origin is absent from the exact retained roster")
    qualified = selected["qualified_origin"]
    references = {"roster": forward["roster_ref"]}
    if qualified is not None:
        references.update(qualified["refs"])
    witnesses = require_regime_catalog_sources(catalog, access, *references.values())
    data = {name: catalog.require_ref(ref) for name, ref in references.items()}
    catalog.verify_current()
    roster = data["roster"]
    if (Record.of(roster).identity != forward["cohort_id"] or roster["role"] != forward["contract"]["role"]
            or any(witness.role != roster["role"] for witness in witnesses)):
        raise EvidenceError("Forward review must bind the exact roster and original role")
    retained = next((row for row in roster["origins"] if row["fold_id"] == fold_id), None)
    if retained is None or any(selected.get(key) != value for key, value in retained.items()):
        raise EvidenceError("Forward dossier row differs from the registered origin")
    source_row = None
    if qualified is not None:
        original = data["evidence"]
        vintage = qualified["vintage"]
        if (original.get("schema") != "quantbt.ri.forward_origin_evidence.v1"
                or original["fold_id"] != fold_id or data["registration"]["fold_id"] != fold_id
                or original["revision_id"] != vintage["revision_id"] or original["decision_id"] != vintage["decision_id"]):
            raise EvidenceError("Forward origin ledger differs from its linked decision and revision")
        witness = AccessWitness(**original["witness"])
        access.require(witness)
        if (witness.role != roster["role"] or witness.ready_ns > forward["cutoff_ns"]
                or vintage["revision_available_ns"] > forward["cutoff_ns"]):
            raise PermissionError("Forward ledger was unavailable at its original cutoff")
        source_row = dict(ref=original["source_ref"], witness_id=witness.identity, vintage=vintage,
                          operands={key: qualified["comparison"][key] for key in ("anchor", "challenger")})
    return Record.of(dict(schema="quantbt.ri.forward_origin_review.v1", dossier_id=dossier.identity,
        origin_pointer=f"/sections/forward/origins/{row_index}", origin=retained, cutoff_ns=forward["cutoff_ns"],
        disposition=selected["status"], reason=selected["reason"], references=references,
        source_ledger=source_row, ledger_status="RETAINED" if source_row is not None else "NOT_AVAILABLE_AT_DOSSIER_CUTOFF"))


def render_dossier_review(review):
    """Project a detached, authorized review to the dossier's Markdown style."""
    if type(review) is not Record:
        raise TypeError("immutable dossier review required")
    data = review.data
    schema = data.get("schema")
    if schema == "quantbt.ri.quick_episode_review.v1":
        event_scope = data["event_ledger"]
        lines = ["## Episode evidence", "",
                 f"Episode `{_text(data['episode_pointer'])}` · cutoff {_text(data['cutoff_ns'])} ns.", "",
                 f"Economic path `{_text(data['mark_table']['bundle_id'])}` · "
                 f"event ledger **{_text(event_scope['status'])}** · {_text(event_scope['reason'])}.", "",
                 "| Original mark time (ns) | Sequence | Status | Equity | Event references |",
                 "| ---: | ---: | --- | ---: | --- |",
                 *(f"| {_text(row['source_key'][0])} | {_text(row['source_key'][1])} | "
                   f"{_text(row['status'])} | {_text(row['equity'])} | "
                   f"{_text(', '.join(row['event_refs']) or None)} |" for row in data["marks"])]
    elif schema == "quantbt.ri.forward_origin_review.v1":
        ledger = data["source_ledger"]
        lines = ["## Forward origin evidence", "",
                 f"Origin `{_text(data['origin_pointer'])}` · cutoff {_text(data['cutoff_ns'])} ns.",
                 f"**{_text(data['disposition'])}** · {_text(data['reason'])}.", "",
                 f"Roster `{_text(data['references']['roster']['sha256'])}`."]
        if ledger is not None:
            lines.extend(["", f"Decision `{_text(ledger['vintage']['decision_id'])}` · "
                          f"revision `{_text(ledger['vintage']['revision_id'])}`.",
                          *(f"- {_text(arm)} · {_text(row['status'])} · `{_text(row['output_ref'])}`"
                            for arm, row in ledger["operands"].items())])
    else:
        raise EvidenceError("unsupported dossier review schema")
    return "\n".join((*lines, ""))
