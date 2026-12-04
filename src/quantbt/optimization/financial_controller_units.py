"""Explicit execution-range units from qualified native counter origins.

This is a cold reconciliation, not producer authentication, a NAV sample count,
an account runner or permission to restore an unsupported financial session.
"""
from dataclasses import asdict, dataclass, field, replace
import json

from .financial_controller_ledger import FinancialControllerWorkLedgerV3
from .financial_controller_work import NativeControllerWorkSnapshotV1, _COUNTERS, _IDENTITIES, _UNIT
from .financial_work_capture import NativeWorkBinding
from .native_work_snapshot import NativeWorkSnapshotV1
from .work_capture import _sha, _text
from .work_telemetry import CounterEvidence, SOURCES, _reduce_counter_evidence

UNIT = _UNIT
SCHEMA = "quantbt.actual_work.financial_ledger.v4"


def _need(value, reason):
    if not value:
        raise ValueError("financial controller unit: " + reason)


def validate_scoring_unit(value):
    if value is not None and (type(value) is not str or value != UNIT):
        raise ValueError("exact supported financial controller execution unit required")


@dataclass(frozen=True, slots=True)
class FinancialControllerExecutionOriginV1:
    """Supplied source-qualified origin; generation is a commit cursor."""
    run_id: str
    producer_revision: str
    invocation: int
    request_contract: str
    binding: NativeWorkBinding
    account_owner: int
    account_generation: int
    kind: str
    source_refs: tuple[str, ...]
    opening_native: NativeWorkSnapshotV1 | None = None
    opening_controller: NativeControllerWorkSnapshotV1 | None = None

    def __post_init__(self):
        _text(self.run_id, "run_id")
        for name in ("producer_revision", "request_contract"):
            _sha(getattr(self, name), name)
        _need(type(self.binding) is NativeWorkBinding, "exact original native binding required")
        for name, minimum in (("invocation", 1), ("account_owner", 1), ("account_generation", 0)):
            value = getattr(self, name)
            _need(type(value) is int and minimum <= value <= (1 << 64)-1, "exact origin " + name)
        _need(type(self.kind) is str and self.kind in ("fresh_public_bridge_v1", "observed_native_prefix_v1"), "known execution origin")
        _need(type(self.source_refs) is tuple and 0 < len(self.source_refs) <= 32, "immutable origin source references")
        for value in self.source_refs:
            _sha(value, "origin source reference")
        _need(len(set(self.source_refs)) == len(self.source_refs), "distinct origin source references")
        if self.kind == "fresh_public_bridge_v1":
            _need(self.opening_native is None and self.opening_controller is None,
                  "fresh constructor origin does not invent opening observations")
        else:
            _need(type(self.opening_native) is NativeWorkSnapshotV1, "observed native opening prefix required")
            _need(self.opening_controller is None or type(self.opening_controller) is NativeControllerWorkSnapshotV1,
                  "typed controller opening prefix required")


def _difference(after, before, name, reasons):
    if after is None or before is None:
        reasons.add("UNKNOWN_PREFIX_COUNTER:" + name)
        return None
    _need(after >= before, "prefix counter decreased: " + name)
    return after-before


def _deltas(origin, record, observed):
    """Use actual counters, never an ID, requested bar count or metric sample."""
    native, work = record.native_work, observed.native_work
    reasons = set()
    before = origin.opening_native
    if before is not None:
        _need(before.account_owner == native.account_owner
              and before.account_generation <= native.account_generation, "opening native owner/commit cursor differs")
        _need((before.order_contract, before.bar_controller_contract) ==
              (native.order_contract, native.bar_controller_contract), "opening execution contract differs")
    fills = _difference(native.original_nonzero_fills, 0 if before is None else before.original_nonzero_fills,
                        "fills", reasons)
    commands = None
    if before is not None and native.order_contract:
        for name, value in native.command_subtotals:
            _difference(value, getattr(before, name), name, reasons)
        _difference(native.typed_callback_submissions, before.typed_callback_submissions,
                    "typed_callback_submissions", reasons)
    if native.command_status == "MEASURED":
        if before is not None and before.command_status != "MEASURED":
            reasons.add("OPENING_COMMAND_COUNTER_UNAVAILABLE")
        commands = _difference(native.submitted_commands, 0 if before is None else before.submitted_commands,
                               "commands", reasons)
    elif native.command_status != "NOT_APPLICABLE":
        reasons.add("COMMAND_COUNTER_UNAVAILABLE")
    changes = None
    if native.bar_controller_contract:
        opening = origin.opening_controller
        if work is None or before is not None and opening is None:
            reasons.add("CONTROLLER_OPENING_OR_CLOSING_PREFIX_MISSING")
        else:
            if opening is not None:
                _need((opening.account_owner, opening.account_generation) ==
                      (before.account_owner, before.account_generation), "opening controller/native identity differs")
                _need(opening.request_declares_controller, "opening controller execution contract differs")
                if not opening.capture_complete or opening.failed_event is not None:
                    reasons.add("OPENING_CONTROLLER_CUSTODY_INCOMPLETE")
                if opening.configured:
                    _need(tuple(getattr(opening, k) for k in _IDENTITIES) ==
                          tuple(getattr(work, k) for k in _IDENTITIES), "controller policy identity changed")
                else:
                    _need(all(getattr(opening, k) in (None, 0) for k in _COUNTERS),
                          "unconfigured opening is not an empty controller")
            changes = {k:_difference(getattr(work, k), 0 if opening is None else getattr(opening, k), k, reasons)
                       for k in _COUNTERS}
    else:
        _need(origin.opening_controller is None, "event-only account cannot borrow controller work")
    return dict(fills=fills, commands=commands,
                scored_bars=None if changes is None else changes["completed_range_phases"]), changes, reasons


def _counter(name, value, revision, *, status="MEASURED", reason=""):
    return CounterEvidence(name, status, value,
        SOURCES[name] if status == "MEASURED" else "missing_producer" if status == "UNAVAILABLE"
        else "execution_contract.not_applicable", revision, reason)


def _map(base, origins):
    _need(type(base) is FinancialControllerWorkLedgerV3, "original V3 source/controller ledger required")
    _need(type(origins) is tuple and all(type(o) is FinancialControllerExecutionOriginV1 for o in origins),
          "immutable typed execution origins required")
    by_id = {o.invocation:o for o in origins}
    _need(len(by_id) == len(origins), "duplicate execution origin")
    financial, controller = base.financial, base.controller
    actual = {} if financial is None else {r.invocation:r for r in financial.records}
    _need(set(by_id).issubset(actual), "foreign execution origin invocation")
    data = base.metadata()
    section = data["native_controller_work"]
    joined = {r["bridge_invocation"]:r for r in section["records"]}
    observed = {r.invocation:r for r in controller.records}
    legacy = set(section["legacy_counter_support_reasons"])
    cleared, reasons, units, records = set(), set(base.reasons), [], []
    for unit in base.units:
        if unit.kind != "financial_account":
            units.append(unit)
            continue
        record, note = actual[unit.bridge_invocation], joined[unit.bridge_invocation]
        origin = by_id.get(record.invocation)
        issues = set(note["support"]["reasons"])
        delta, changes = None, None
        if origin is None:
            issues.add("EXECUTION_ORIGIN_NOT_QUALIFIED")
        else:
            _need((origin.run_id, origin.producer_revision, origin.request_contract, origin.binding) ==
                  (base.lineage.run_id, base.lineage.producer_revision, record.request_contract, controller.binding),
                  "origin/source/request/native identity differs")
            if record.native_work is None:
                issues.add("NATIVE_PREFIX_MISSING")
            else:
                native = record.native_work
                _need((origin.account_owner, origin.account_generation) ==
                      (native.account_owner, native.account_generation), "origin/source/request/native identity differs")
                calls = dict(record.calls)
                _need((calls["batch"], calls["construct"]) == ((1, 0) if record.route == "static" else (0, 1)),
                      "one original factory invocation required")
                delta, changes, extra = _deltas(origin, record, observed[record.invocation])
                issues.update(extra)
        replacements = {}
        revision = controller.binding.native_source_sha256
        for name in ("fills", "commands", "scored_bars"):
            old = next(c for c in unit.counters if c.name == name)
            na = name == "scored_bars" and record.native_work is not None and not record.native_work.bar_controller_contract
            na = na or name == "commands" and record.native_work is not None and record.native_work.command_status == "NOT_APPLICABLE"
            replacements[name] = (_counter(name, None, revision, status="NOT_APPLICABLE", reason="EXPLICIT_EXECUTION_UNIT_NOT_APPLICABLE")
                if na else _counter(name, None, revision, status="UNAVAILABLE", reason=";".join(sorted(issues)))
                if issues else _counter(name, delta[name], revision))
        complete = (not issues and unit.terminal and
                    (unit.capture_complete or "work_capture_incomplete:"+unit.unit_id in legacy))
        mapped = replace(unit, counters=tuple(replacements.get(c.name, c) for c in unit.counters),
                         capture_complete=complete)
        units.append(mapped)
        if complete:
            cleared.update({"bridge_capture_incomplete:"+str(record.invocation), "work_capture_incomplete:"+unit.unit_id} & legacy)
        else:
            reasons.add("controller_execution_unit_unqualified:"+str(record.invocation))
        records.append(dict(bridge_invocation=record.invocation, unit_id=unit.unit_id,outcome=record.outcome,
            status="UNAVAILABLE" if issues else "QUALIFIED_EXECUTION_DELTA",
            reasons=sorted(issues), origin=None if origin is None else asdict(origin),
            native_deltas=delta, controller_counter_deltas=changes,
            origin_authentication="REQUIRES_SEPARATE_SOURCE_AND_ARTIFACT_QUALIFICATION"))
    reasons.difference_update(cleared)
    counters = _reduce_counter_evidence(enabled=True, expected_ids=tuple(u.unit_id for u in units),
        records={u.unit_id:u.counters for u in units},
        incomplete_ids=frozenset(u.unit_id for u in units if not u.terminal or not u.capture_complete))
    counters["scored_bars"]["definition"] = UNIT
    if reasons:
        counters = {k:{**v, "status":"UNAVAILABLE", "value":None, "qualification_reasons":sorted(reasons)} for k,v in counters.items()}
        if not base.reasons and units and all(next(c for c in u.counters if c.name == "scored_bars").status == "NOT_APPLICABLE" for u in units):
            counters["scored_bars"].update(status="NOT_APPLICABLE", missing_invocations=[])
    data.update(schema=SCHEMA, scoring_unit=UNIT, counters=counters, reasons=sorted(reasons),
        work_units=[asdict(u) for u in units], coverage_complete=not reasons and all(u.capture_complete for u in units),
        counters_available=not reasons and all(c["status"] != "UNAVAILABLE" for c in counters.values()),
        full_study_qualified=False, required_population_qualified=False,
        controller_execution_unit=dict(unit=UNIT, records=records, value=counters["scored_bars"]["value"],
            status=counters["scored_bars"]["status"], daily_nav_samples=None, sharpe_input_samples=None,
            scope="DECLARED_ORIGINAL_BRIDGE_EXECUTION_DELTAS_NOT_WHOLE_STUDY"))
    return tuple(units), tuple(sorted(reasons)), data


@dataclass(frozen=True, slots=True)
class FinancialControllerExecutionLedgerV4:
    base: FinancialControllerWorkLedgerV3
    origins: tuple[FinancialControllerExecutionOriginV1, ...]
    _units: tuple = field(init=False, repr=False)
    _reasons: tuple = field(init=False, repr=False)
    _json: str = field(init=False, repr=False)

    def __post_init__(self):
        units, reasons, data = _map(self.base, self.origins)
        object.__setattr__(self, "_units", units)
        object.__setattr__(self, "_reasons", reasons)
        object.__setattr__(self, "_json", json.dumps(data, sort_keys=True, allow_nan=False))

    @property
    def lineage(self):return self.base.lineage
    @property
    def financial(self):return self.base.financial
    @property
    def units(self):return self._units
    @property
    def reasons(self):return self._reasons
    def metadata(self):return json.loads(self._json)
