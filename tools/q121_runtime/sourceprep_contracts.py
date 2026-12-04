"""Source-only acceptance contracts, not enabled public runtime telemetry."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path


SCHEMA = "quantbt.acceptance.actual_work.v1"
ROLES = frozenset({"candidate_is", "counterfactual_forward", "history_label",
                   "observer_forward", "deployment", "selected_replay"})
DEFINITIONS = {
    "strategy_evaluations": "strategy_evaluation_dispatches_v1",
    "callbacks": "user_event_callback_dispatches_v1",
    "fills": "committed_nonzero_execution_fill_events_v1",
    "commands": "submitted_execution_commands_including_rejected_v1",
    "native_boundary_calls": "execution_ffi_invocations_v1",
    "scored_bars": "actually_executed_scoring_bars_v1",
}
SOURCES = {
    "strategy_evaluations": "evaluation_dispatch.invocation_count",
    "callbacks": "strategy_dispatch.callback_count",
    "fills": "execution_owner.original_fill_count",
    "commands": "command_dispatch.submitted_count",
    "native_boundary_calls": "execution_bridge.invocation_count",
    "scored_bars": "execution_owner.scored_bars",
}


def _text(value, name):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"{name}: nonempty canonical text required")


def _sha(value):
    if (not isinstance(value, str) or len(value) != 64
            or any(c not in "0123456789abcdef" for c in value)):
        raise ValueError("producer_revision: exact SHA256 required")


@dataclass(frozen=True)
class CounterEvidence:
    name: str
    status: str
    value: int | None
    source: str
    producer_revision: str
    reason: str = ""

    def __post_init__(self):
        if self.name not in DEFINITIONS:
            raise ValueError("unknown counter definition")
        _sha(self.producer_revision)
        if self.status == "MEASURED":
            if type(self.value) is not int or self.value < 0:
                raise ValueError("measured count must be a nonnegative integer, never bool")
            if self.source != SOURCES[self.name] or self.reason:
                raise ValueError("measured count needs its declared execution authority")
        elif self.status in {"UNAVAILABLE", "NOT_APPLICABLE"}:
            if self.value is not None:
                raise ValueError("unavailable/not-applicable is null, never a guessed zero")
            _text(self.reason, "reason")
            expected = "missing_producer" if self.status == "UNAVAILABLE" else "execution_contract.not_applicable"
            if self.source != expected:
                raise ValueError("missing or not-applicable authority mismatch")
        else:
            raise ValueError("unknown counter evidence status")


@dataclass(frozen=True)
class InvocationWork:
    invocation_id: str
    role: str
    request_contract: str
    terminal: bool
    counters: tuple[CounterEvidence, ...]

    def __post_init__(self):
        _text(self.invocation_id, "invocation_id")
        _sha(self.request_contract)
        if self.role not in ROLES or self.terminal is not True:
            raise ValueError("terminal leaf execution and explicit WFO role required")
        if (type(self.counters) is not tuple
                or any(type(c) is not CounterEvidence for c in self.counters)
                or {c.name for c in self.counters} != DEFINITIONS.keys()
                or len(self.counters) != len(DEFINITIONS)):
            raise ValueError("one immutable evidence record per required counter")


def aggregate_work(records):
    """Aggregate only disjoint terminal leaves, never parent plus child totals."""
    if type(records) is not tuple or not records or any(type(r) is not InvocationWork for r in records):
        raise ValueError("nonempty immutable invocation roster required")
    if len({r.invocation_id for r in records}) != len(records):
        raise ValueError("duplicate invocation would double count execution")
    result = {}
    for name in DEFINITIONS:
        values = [next(c for c in r.counters if c.name == name) for r in records]
        missing = [r.invocation_id for r, c in zip(records, values, strict=True) if c.status == "UNAVAILABLE"]
        measured = [c.value for c in values if c.status == "MEASURED"]
        result[name] = dict(definition=DEFINITIONS[name],
            status="UNAVAILABLE" if missing else "MEASURED" if measured else "NOT_APPLICABLE",
            value=None if missing or not measured else sum(measured), missing_invocations=missing)
    return dict(schema=SCHEMA, scope="DISJOINT_TERMINAL_LEAVES_ONLY", invocations=len(records),
        roles=sorted({r.role for r in records}), counters=result,
        runtime_instrumentation_enabled=False, historical_timing_gates_changed=False)


def proposal_work(studies):
    """Sampler attempts remain a separate population from execution leaves."""
    if not studies:
        raise ValueError("explicit study attempt ledger required")
    ids = set()
    total = 0
    for study in studies:
        if set(study) != {"study_id", "attempts", "states"}:
            raise ValueError("exact sampler-work schema required")
        _text(study["study_id"], "study_id")
        if study["study_id"] in ids:
            raise ValueError("duplicate sampler study")
        ids.add(study["study_id"])
        attempts, states = study["attempts"], study["states"]
        if (type(attempts) is not int or attempts < 0 or not isinstance(states, dict)
                or not states or set(states) - {"COMPLETE", "PRUNED", "FAIL"}
                or any(type(v) is not int or v < 0 for v in states.values())
                or sum(states.values()) != attempts):
            raise ValueError("all attempted terminal proposals must reconcile")
        total += attempts
    return dict(population="SAMPLER_ATTEMPTS_NOT_ACCOUNT_EXECUTIONS", studies=len(ids), attempts=total)


def telemetry_plan():
    return dict(schema=SCHEMA, status="SOURCE_CONTRACT_ONLY_NOT_INSTRUMENTED",
        definitions=dict(DEFINITIONS), producer_bindings=dict(SOURCES), leaf_roles=sorted(ROLES),
        invariants=["Retained sequence length is not an actual-work counter",
            "Missing and not-applicable are null, not zero", "No parent/child double counting",
            "A zero requires an execution-owner observation", "Prepared subpath counters are not whole-run totals",
            "Source identities and lifecycle/retention contract accompany each observation",
            "Sampler attempts and financial invocations are separate populations"],
        future_hooks={"dispatcher": "spawn/reset/evaluate user strategy under the original cutoff",
            "execution": "capture cumulative owner counters before release/reset, subtract same-session opening baseline",
            "wfo": "record every candidate/label/observer/deployment/replay leaf, including failed work",
            "unsupported": "return UNAVAILABLE until that backend has a qualified producer"},
        public_metadata_activation=False, old_comparisons="UNCHANGED_6_PASS_28_INCONCLUSIVE")


def installed_roster(root):
    root = Path(root).resolve()
    source = root / ".maturin/q121-16-8/attempt-001/night-n05-03/core-artifacts.json"
    if source.is_symlink() or not source.is_file():
        raise ValueError("exact retained core artifact seal required")
    payload = source.read_bytes()
    seal = json.loads(payload)
    controls = (
        dict(id="I01", function="tools.q121_runtime.installed16_probe.mode5_consumer",
            fixture="examples/mode5_cross_mode_qualification.py", proposals=12, financial_invocation_ceiling=23,
            purpose="Mode5/winner/donor fresh evaluation plus canonical research/WFO exports"),
        dict(id="I02", function="tools.q121_runtime.installed16_probe.apf_consumer",
            fixture="docs/upgrades/q121-13/folder_and_frames_examples.py", proposals=0,
            financial_invocation_ceiling=0, purpose="Frame/folder/installed CLI equality and APF exports"),
    )
    artifacts = seal["artifacts"]
    if len(artifacts) != 3:
        raise ValueError("exact wheel/sdist/rebuilt-wheel roster required")
    wheels = [dict(v) for v in artifacts.values() if v["path"].endswith(".whl")]
    if len(wheels) != 2 or len({w["sha256"] for w in wheels}) != 1:
        raise ValueError("byte-identical current core wheels required")
    return dict(schema="quantbt.acceptance.installed_roster.v1", status="PREPARED_NOT_EXECUTED",
        producer=dict(path=str(source.relative_to(root)), sha256=hashlib.sha256(payload).hexdigest()),
        core_artifacts=artifacts, native_wheel_sha256="e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa",
        target_roster=["fresh-outside-checkout-wheel", "fresh-outside-checkout-sdist-wheel"], controls=controls,
        proposals_total=24, financial_invocations_upper=46,
        requirements=["Exact artifact/RECORD/member/native hash before import", "Loaded module origins outside checkout",
            "Save full result before assertions", "All work attempted before errors remains counted",
            "No repeat of six N05 financial controls", "No independent-OOS or economic-superiority claim",
            "Bind current fixture/dependency identities before execution"],
        runtime_authorized=False, build_required=False, old_installed_receipts="HISTORICAL_ONLY")
