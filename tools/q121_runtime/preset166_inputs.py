"""Four explicit cold preset projections and finite, non-rendering page plans.

Sealing calls input_pins, never load: no quantbt import or native packet decode
is needed to pin the field adapter and structured native packet references.
These projections do not certify event/reactive execution or installed code.
"""
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace


ROLES = ("target", "event", "reactive", "replay")
CANVASES = ((1440, 1000), (720, 1100))
THEMES = ("light", "dark")
SOURCE_PATHS = (
    "tools/q121_runtime/preset166_inputs.py", "tools/q121_runtime/apf166_visual_inputs.py",
    "tools/q121_runtime/domains166_inputs.py", "tools/q121_runtime/visual166_inputs.py",
    "src/quantbt/viz/domain_views.py", "src/quantbt/viz/domain_account.py",
    "src/quantbt/viz/domain_retained.py", "src/quantbt/viz/domain_data.py",
    "src/quantbt/viz/domain_layout.py", "src/quantbt/viz/domain_financial_research.py",
)
ACCOUNT_KEYS = ("equity", "drawdown", "exposure:DEFAULT", "desired", "costs", "margin")
CANONICAL_ENTRY = "quantbt.viz.domain_api.plot_domain_result"
NATIVE_ENTRY = "quantbt.backends.financial_replay_adapter.NativeFinancialReplayResult.quick_plot"


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _account_source(root):
    from .apf166_visual_inputs import ACTUAL_SOURCES, ACCOUNT_TYPE, read_field_input

    path, sha = ACTUAL_SOURCES["account"]
    source = read_field_input(Path(root)/path, manifest_sha256=sha)
    _require(source.role == "account" and source.result_type == ACCOUNT_TYPE,
             "exact original N05 account field source required")
    _require_account(source.view_data)
    return source, sha


def _require_account(result):
    _require(type(result) is SimpleNamespace and not hasattr(result, "quick_plot"),
             "original SimpleNamespace cold adapter, not a fake result method, required")
    metadata = result.metadata
    _require(type(metadata) is dict, "original account metadata mapping required")
    _require(metadata.get("engine_id") == metadata.get("engine") == "close_target_v2",
             "original close_target_v2 engine identity required")
    _require(type(metadata.get("execution_contract")) is dict
             and metadata["execution_contract"].get("engine_id") == "close_target_v2"
             and metadata.get("target_intent_kind") == "pct_equity_transition",
             "original same-close target provenance required")
    _require(tuple(result.symbols) == ("DEFAULT",) and list(result.positions.columns) == ["Position_DEFAULT"],
             "original DEFAULT accepted-position identity required")
    _require(not metadata.get("financial_contract") and "walk_forward" not in metadata,
             "wrong financial/WFO dispatch source")


def _field_pins(root, source):
    return {str(Path(pin.path).relative_to(root)): pin.sha256 for pin in source.pins}


def _source_hashes(root):
    from . import qualify as q
    return {path: q.digest(Path(root)/path) for path in SOURCE_PATHS}


def input_pins(root):
    """Source-sealer-safe pins; deliberately never calls full native load."""
    from . import domains166_inputs as native

    root = Path(root).resolve()
    account, _sha = _account_source(root)
    return {**_field_pins(root, account), **native.input_pins(root), **_source_hashes(root)}


def _account_state(result):
    from .night168_consumer import full_value
    return full_value(dict(metadata=result.metadata, positions=result.positions, symbols=result.symbols))


def validate_account_view(view, result, preset):
    import numpy as np

    _require_account(result)
    _require(preset in ROLES[:3] and (view.domain, view.preset, view.scope) == ("account", preset, "auto"),
             "account projection domain/preset/scope drift")
    expected = ACCOUNT_KEYS + (() if preset == "target" else ("fills",)) + ("rejections",)
    if preset == "reactive":
        expected += ("policy",)
    _require(tuple(panel.key for panel in view.panels) == expected, "exact 7/8/9 account panel census required")
    panels = {panel.key: panel for panel in view.panels}
    identity = dict(view.metadata)
    _require(identity.get("engine_id") == identity.get("engine") == "close_target_v2",
             "preset selection must not rewrite producer identity")
    for key in ("equity", "costs", "margin"):
        _require(panels[key].unit == "account currency (unspecified)", "no guessed USD currency handoff")
    for key in ("desired", "fills", "policy"):
        if key in panels:
            panel = panels[key]
            _require(panel.status == "UNAVAILABLE" and not panel.series and bool(panel.reason),
                     "missing desired/fill/policy evidence must remain unavailable")
    exposure = panels["exposure:DEFAULT"]
    _require(len(exposure.series) == 1 and exposure.unit == "DEFAULT contract units", "accepted units must not become desired units")
    actual = exposure.series[0]
    try:
        np.testing.assert_array_equal(actual.y, result.positions["Position_DEFAULT"].to_numpy())
        np.testing.assert_array_equal(actual.valid, np.isfinite(result.positions["Position_DEFAULT"].to_numpy()))
        np.testing.assert_array_equal(actual.x, np.array([stamp.value for stamp in result.positions.index]))
    except AssertionError as exc:
        raise ValueError("accepted position values/masks/clocks changed") from exc
    view.validate_snapshot()
    return dict(status="PASS_COLD_PROJECTION_ONLY", panels=len(expected), producer_engine="close_target_v2")


def validate_replay_alias(replay, portfolio):
    from .visual166_inputs import view_digest

    _require((replay.domain, replay.preset, replay.scope) == ("financial", "replay", "auto"),
             "native research replay branch required")
    _require((portfolio.domain, portfolio.preset, portfolio.scope) == ("financial", "portfolio", "auto"),
             "accepted native portfolio comparison required")
    _require(view_digest(replace(replay, preset="portfolio")) == view_digest(portfolio),
             "replay panel/value/mask/fact identity differs from portfolio")


def load(root):
    """Load original fields and accepted shared native wrapper after isolation."""
    from quantbt.viz.domain_views import build_domain_view
    from . import domains166_inputs as native

    root = Path(root).resolve()
    account, account_sha = _account_source(root)
    hashes = _source_hashes(root)
    account_pins = _field_pins(root, account)
    before = _account_state(account.view_data)
    sources = {}
    for role in ROLES[:3]:
        view = build_domain_view(account.view_data, preset=role, scope="auto")
        validation = validate_account_view(view, account.view_data, role)
        _require(_account_state(account.view_data) == before, "projection mutated original metadata/positions")
        sources[role] = dict(result=account.view_data, view=view, preset=role, pins=account_pins,
            manifest_sha256=account_sha, source_hashes=hashes,
            entrypoint_kind="PUBLIC_CANONICAL_FUNCTION", entrypoint=CANONICAL_ENTRY,
            scope=("ACTUAL_TARGET_ACCOUNT_COLD_PROJECTION_NOT_RESTORED_PUBLIC_INSTANCE" if role == "target"
                   else "TARGET_ACCOUNT_PRESET_PROJECTION_AND_UNAVAILABLE_ONLY_NOT_EVENT_REACTIVE_EXECUTION"),
            validation=validation)
    native_sources, native_pins = native.load(root)
    shared = native_sources["shared"]
    result = shared["result"]
    portfolio = build_domain_view(result, preset="portfolio", scope="auto")
    replay = build_domain_view(result, preset="replay", scope="auto")
    native.validate_view(portfolio, result)
    validation = native.validate_view(replay, result)
    validate_replay_alias(replay, portfolio)
    sources["replay"] = dict(result=result, view=replay, preset="replay", pins=native_pins,
        manifest_sha256=shared["manifest_sha256"], source_hashes=hashes,
        entrypoint_kind="NATIVE_COLD_PUBLIC_METHOD", entrypoint=NATIVE_ENTRY,
        scope=shared["scope"], validation=validation)
    return sources, {**account_pins, **native_pins, **hashes}


def plan(sources):
    """Freeze all sixteen complete requests; never estimate or truncate pages."""
    from quantbt.viz.domain_layout import plan_pages
    from .visual166_inputs import batches, view_digest

    _require(set(sources) == set(ROLES), "exact four-preset source roster required")
    jobs = []
    for role in ROLES:
        source = sources[role]
        required = {"result", "view", "preset", "pins", "manifest_sha256", "source_hashes", "entrypoint_kind", "entrypoint", "scope"}
        _require(required <= set(source) and source["preset"] == role, "incomplete/wrong preset source")
        view = source["view"]
        if role != "replay":
            validate_account_view(view, source["result"], role)
        else:
            _require((view.domain, view.preset, view.scope) == ("financial", role, "auto"), "wrong replay view identity")
        expected_kind = "NATIVE_COLD_PUBLIC_METHOD" if role == "replay" else "PUBLIC_CANONICAL_FUNCTION"
        expected_entry = NATIVE_ENTRY if role == "replay" else CANONICAL_ENTRY
        _require(source["entrypoint_kind"] == expected_kind and source["entrypoint"] == expected_entry,
                 "wrong cold public entrypoint")
        digest = view_digest(view)
        for width, height in CANVASES:
            pages = plan_pages(view, (width/100, height/100))
            _require(1 <= len(pages) <= 32, "whole request exceeds finite 32-Figure admission")
            for theme in THEMES:
                jobs.append(dict(id=f"{role}-{theme}-{width}x{height}", role=role, preset=role, theme=theme,
                    width=width, height=height, pages=len(pages), view_digest=digest,
                    source_manifest_sha256=source["manifest_sha256"], source_hashes=dict(source["source_hashes"]),
                    entrypoint_kind=source["entrypoint_kind"], entrypoint=source["entrypoint"],
                    evidence_scope=source["scope"],
                    panel_keys=[panel.key for panel in view.panels],
                    tiles=[[[tile.source_key, len(tile.panel.series), len(tile.facts)] for tile in page.tiles] for page in pages],
                    expected_png_files=len(pages), expected_svg_files=len(pages), expected_pdf_files=1))
    total = sum(job["pages"] for job in jobs)
    _require(total <= 128, "total 128-Figure admission exceeded; explicit amendment required")
    return dict(schema="quantbt.q121166.preset_plan.v1", status="PLANNED_NOT_RENDERED", jobs=jobs,
        batches=batches(jobs, maximum=32), logical_requests=len(jobs), figure_instances=total,
        expected_export_files=2*total+len(jobs), format_page_equivalents=3*total,
        financial_invocations=0, source_inputs={role: dict(sources[role]["pins"]) for role in ROLES},
        limits=dict(per_batch_figures=32, total_figures=128), installed_proof=False,
        route_scope="COLD_PROJECTIONS_AND_NATIVE_REPLAY_ALIAS_NOT_NEW_EVENT_REACTIVE_ROUTE_PROOF")
