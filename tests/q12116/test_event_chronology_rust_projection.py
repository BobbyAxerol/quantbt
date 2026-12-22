"""Pure native DTO/projection witnesses; no account, native import, or JIT."""

from __future__ import annotations

import ast
import builtins
from copy import deepcopy
from dataclasses import FrozenInstanceError, dataclass
import importlib.util
from pathlib import Path
import pickle
import sys
from types import ModuleType, SimpleNamespace as NS

import numpy as np
import pandas as pd
import pytest


ROOT = Path(__file__).resolve().parents[2]
OPEN = (0, -1, 0.0)
PATH = (1, 0, 0.5)
CLOSE = (2, 2, 1.0)
LARGE_ID = 2**60 + 7


@pytest.fixture
def cold(monkeypatch):
    package = "_q12116_rust_projection_cold"

    def module(suffix, **values):
        result = ModuleType(package + suffix)
        result.__dict__.update(values)
        monkeypatch.setitem(sys.modules, result.__name__, result)
        return result

    # Honor the package under test in an installed run. Standalone cold
    # collection must still work without importing quantbt.__init__.
    origin = getattr(sys.modules.get("quantbt"), "__file__", None)
    core_root = Path(origin).resolve().parent if origin else ROOT / "src/quantbt"

    def load(suffix, relative):
        path = (core_root / relative.removeprefix("src/quantbt/")
                if relative.startswith("src/quantbt/") else ROOT / relative)
        spec = importlib.util.spec_from_file_location(package + suffix, path)
        result = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, spec.name, result)
        spec.loader.exec_module(result)
        return result

    for suffix in ("", ".core", ".contracts", ".backends", ".verification", ".metrics", ".metrics.reporting"):
        module(suffix, __path__=[])

    real_import = builtins.__import__
    allowed = {
        "quantbt.backends.native_event_chronology_wire",
        "quantbt.backends.native_event_chronology_orders",
        "quantbt.core.event_chronology_contract",
        "quantbt.core.generated_chronology_contracts",
    }

    def guarded_import(name, *args, **kwargs):
        assert name.split(".")[0] not in {
            "_quantbt_native", "quantbt_native", "numba", "optuna",
        }, f"unexpected native/JIT import: {name}"
        assert not name.startswith("quantbt") or name in allowed, name
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    schema = load(".core.schema", "src/quantbt/core/schema.py")
    load(".core.fill_group_policy", "src/quantbt/core/fill_group_policy.py")
    load(".core.owned_protection", "src/quantbt/core/owned_protection.py")
    orders = load(".core.orders", "src/quantbt/core/orders.py")
    load(".errors", "src/quantbt/errors.py")
    load(".core.context_snapshot", "src/quantbt/core/context_snapshot.py")
    reactive = load(".core.reactive", "src/quantbt/core/reactive.py")
    generated = load(".core.generated_chronology_contracts", "src/quantbt/core/generated_chronology_contracts.py")
    load(".core.ohlcv_observations", "src/quantbt/core/ohlcv_observations.py")
    load(".core.market_tape", "src/quantbt/core/market_tape.py")
    contract = load(".core.event_chronology_contract", "src/quantbt/core/event_chronology_contract.py")

    # V4 projection also resolves close-ingress, risk witness and fill helpers.
    for suffix in (
        ".contracts._shared", ".contracts.numeric", ".core.constraints", ".core.venue_command",
        ".core.generated_close_ingress_contracts", ".core.close_ingress",
        ".core.generated_native_event_contracts", ".core.event_contracts",
        ".core.portfolio_conditional", ".core.capacity_closeout", ".core.entry_basis",
        ".verification.canonical_trace_v2", ".core.outcome_source",
        ".metrics.report_contracts", ".metrics.reporting.snapshots",
        ".metrics.reporting.inputs", ".metrics.reporting.ledger_inputs",
        ".metrics.reporting.amounts", ".core.position_episodes", ".core.native_closeout_facts",
    ):
        load(suffix, "src/quantbt" + suffix.replace(".", "/") + ".py")
    wire = load(".backends.native_event_chronology_wire", "src/quantbt/backends/native_event_chronology_wire.py")
    views = load(".backends.native_event_chronology_orders", "src/quantbt/backends/native_event_chronology_orders.py")
    journal = load(".backends.native_event_chronology_journal", "src/quantbt/backends/native_event_chronology_journal.py")

    # Load the real state record without importing its financial owner module.
    state_module = module(".backends.native_event", dataclass=dataclass, ORDER_STATUS_PENDING=0)
    path = core_root / "backends/native_event.py"
    tree = ast.parse(path.read_bytes())
    state = next(node for node in tree.body
                 if isinstance(node, ast.ClassDef) and node.name == "_ReactiveOrderState")
    future = ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0)
    selected = ast.fix_missing_locations(ast.Module(body=[future, state], type_ignores=[]))
    exec(compile(selected, str(path), "exec"), state_module.__dict__)
    projection = load(".backends.native_event_chronological_rust", "src/quantbt/backends/native_event_chronological_rust.py")

    # Reuse existing typed fixtures through cold aliases, never quantbt.__init__.
    for suffix in ("", ".core", ".backends", ".core.event_chronology_contract",
                   ".core.generated_chronology_contracts", ".backends.native_event_chronology_wire",
                   ".backends.native_event_chronology_orders"):
        monkeypatch.setitem(sys.modules, "quantbt" + suffix, sys.modules[package + suffix])
    wire_fixtures = load(".wire_fixtures", "tests/q12116/test_event_chronology_wire.py")
    order_fixtures = load(".order_fixtures", "tests/q12116/test_event_chronology_orders.py")
    return NS(schema=schema, orders=orders, reactive=reactive, contract=contract,
              generated=generated, wire=wire, views=views, journal=journal,
              Projection=projection.RustChronologyProjection,
              wire_fixtures=wire_fixtures, order_fixtures=order_fixtures)


class Owner:
    """Scalar-copy sink and output containers, deliberately not an account."""

    def __init__(self, cold, ids=("alpha", "beta"), *, retain=True, context=True):
        self.idx = pd.to_datetime([10, 20, 30, 40], unit="ns", utc=True)
        self.chronology = cold.contract.ChronologicalOHLCV1((0, 10, 20, 30), "OHLC")
        self.symbols = ("x",)
        self.contract_sizes = (1.0,)
        self._id_values = list(ids)
        self._commands_by_id = {}
        self.retain_terminal_orders = retain
        self.retain_fill_ledger = retain
        self.retain_event_ledger = retain
        self.emit_context_active_orders = context
        self.empty_active_orders = ()
        self._active_snapshot_cache = ()
        self._projection = NS()
        self.execution_counters = {"active_snapshot_materializations": 0}
        self.fills = []
        self.events = []
        self.fills_by_bar = {}
        self.events_by_bar = {}
        self.scalar_calls = []
        self.active_calls = []

    def _consume_legacy_step(self, bar, payload):
        assert payload["fills"] == payload["events"] == payload["active_orders"] == ()
        self.scalar_calls.append((bar, deepcopy(payload)))
        for name, value in payload.items():
            if name not in {"fills", "events", "active_orders"}:
                setattr(self._projection, name, deepcopy(value))

    def _decode_active_order_rows(self, rows):
        self.active_calls.append(rows)
        return tuple(rows)


def place(cold, order_id="alpha", **options):
    values = dict(timestamp=pd.Timestamp(20, unit="ns", tz="UTC"),
                  action=cold.orders.OrderAction.PLACE, symbol="x",
                  side=cold.schema.OrderSide.BUY, order_type=cold.schema.OrderType.MARKET,
                  qty=1.0, order_id=order_id, tag="entry",
                  metadata={"campaign_id": "campaign", "cycle_id": "cycle", "level_id": "level"})
    values.update(options)
    return cold.orders.OrderCommand(**values)


def action(cold, name, **options):
    return cold.orders.OrderCommand(timestamp=pd.Timestamp(20, unit="ns", tz="UTC"),
                                    action=cold.orders.OrderAction(name), **options)


def prepare(projection, commands, native_ids=None):
    codes = np.zeros((len(commands), 13), dtype=np.int64)
    codes[:, 6] = -1 if native_ids is None else native_ids
    values = np.zeros((len(commands), 3), dtype=np.float64)
    expiry = np.full(len(commands), -1, dtype=np.int64)
    projection.prepare(commands, codes, values, expiry)
    return codes, values, expiry


def test_scope_compiler_failure_keeps_owner_unsubmitted_and_projection_unchanged(cold, monkeypatch):
    owner = Owner(cold)
    projection = cold.Projection(owner)
    command = place(cold)
    cancel = action(cold, "cancel_all", tag="entry")
    function = cold.Projection.prepare
    monkeypatch.setitem(function.__globals__, "validate_native_scopes", lambda *args, **kwargs: True)
    name = function.__globals__["__package__"].rsplit(".", 1)[0] + ".core.chronological_cancel_scope"
    module = ModuleType(name)
    failure = ValueError("scope comparison budget exceeded")

    def reject(*args):
        raise failure

    module.compile_cancel_creator_scopes = reject
    monkeypatch.setitem(sys.modules, name, module)
    before = (projection.sequence, dict(projection.sources), dict(projection.creators),
              projection.commands, tuple(owner._id_values), dict(owner._commands_by_id))
    with pytest.raises(ValueError, match="scope comparison budget exceeded") as caught:
        prepare(projection, (command, cancel), (0, -1))
    assert caught.value is failure
    assert caught.value.quantbt_partial_owner is owner
    assert caught.value.quantbt_unsubmitted_commands == (command, cancel)
    assert projection.cancel_scope is None
    assert before == (projection.sequence, projection.sources, projection.creators,
                      projection.commands, tuple(owner._id_values), owner._commands_by_id)


def step_payload(cold, *, events=(), fills=(), records=None, bar=1, semantic=0,
                 event_begin=0, fill_begin=0, equity=731.125, fee=0.0, funding=0.0,
                 rejected=0, canceled=0, positions=(1.0,)):
    payload = cold.wire_fixtures.packet()
    base, wire = payload["base"], payload["chronology"]
    base.update(equity=equity, fee=fee, total_fee=fee, funding=funding, total_funding=funding,
                turnover=1234.5, total_turnover=4567.75, positions=list(positions),
                initial_margin=32.5, maintenance_margin=0.75,
                fill_count=len(fills), event_count=len(events), rejected_count=rejected,
                canceled_count=canceled, total_rejected=rejected, total_canceled=canceled,
                fill_begin=fill_begin, fill_end=fill_begin + len(fills),
                event_begin=event_begin, event_end=event_begin + len(events),
                order_delta_begin=event_begin, order_delta_end=event_begin + len(events))
    if records is None:
        records = ((0, *OPEN, bar * 10, (bar + 1) * 10, 0, len(events), 0, len(fills)),)
    extra_count = sum(row[0] != 0 for row in records)
    wire.update(bar_index=bar, fills=tuple(fills), events=tuple(events), records=tuple(records),
                legacy_event_count=len(events), semantic_extra_count=extra_count,
                semantic_event_count=len(events) + extra_count, semantic_event_begin=semantic,
                semantic_event_end=semantic + len(events) + extra_count)
    return payload


def views_payload(cold, commands=(), *, active=(), bar=1):
    payload = cold.order_fixtures.payload()
    payload.update(bar_index=bar, active_orders=tuple(active), command_dispositions=tuple(commands))
    return payload


def journal_payload(cold, records=(), *, bar=1):
    return dict(schema=cold.journal.JOURNAL_SCHEMA,
                bundle_fingerprint=cold.generated.CHRONOLOGY_BUNDLE_FINGERPRINT,
                bar_index=bar, records=None if records is None else tuple(records))


def fact(event, kind, code, *, status=0, source=0, fill=0, point=OPEN, qty=1.0,
         price=0.0, trigger=0.0, order_type=0, side=1, tif=0, flags=0,
         parent=-1, group=-1, oco=-1, activation=0, waiting=0, filled=0.0, reject=0):
    return (event, fill, *point, kind, status, code, 0, side, order_type, qty,
            price, trigger, tif, flags, parent, group, oco, activation, waiting,
            source, filled, reject)


def disposition(local, source, kind, code=-1, target=-1, *, accepted=True,
                reject=0, canceled=0, start=None, end=None):
    start = local if start is None else start
    end = start + 1 if end is None else end
    return (local, source, kind, code, target, accepted, reject, canceled, start, end)


def decode_step(cold, payload):
    bar = payload["chronology"]["bar_index"]
    return cold.wire.decode_chronological_step_v1(
        payload, bar_index=bar, path="OHLC", opening_ns=bar * 10,
        closing_ns=(bar + 1) * 10, n_symbols=1, require_details=True)


def decode_journal(cold, payload, step, **options):
    return cold.journal.decode_chronological_order_journal_v1(
        payload, step=step, n_symbols=1, **options)


def filled_fixture(cold, *, retain=True):
    owner = Owner(cold, retain=retain)
    projection = cold.Projection(owner)
    command = place(cold, qty=3.0, reduce_only=True)
    prepare(projection, (command,), (0,))
    fills = ((0, 0, 1, 1.0, 123.5, 0.375, 2, 1, 0),)
    packet = step_payload(cold, events=((0, 0, 0, -1, 0, 0), (4, 1, 0, -1, 0, 0)),
                          fills=fills, equity=731.125, fee=0.375, positions=(7.0,))
    views = views_payload(cold, (disposition(0, 0, 0, 0),))
    journal = journal_payload(cold, (
        fact(0, 0, 0, qty=3.0, flags=1),
        fact(1, 4, 0, status=1, qty=3.0, flags=1, filled=1.0),
    ))
    return NS(owner=owner, projection=projection, command=command,
              packet=packet, views=views, journal=journal)


def consume(fixture):
    return fixture.projection.consume(1, fixture.packet, fixture.views, fixture.journal)


def test_journal_exact_i64_f64_tuple24_detached_pickle_and_frozen(cold):
    packet = cold.wire_fixtures.packet()
    step = cold.wire_fixtures.decode(packet, require_details=True)
    rows = (
        fact(0, 0, LARGE_ID, source=LARGE_ID + 1, order_type=2, trigger=105.0),
        fact(1, 4, LARGE_ID, source=LARGE_ID + 1, point=PATH,
             status=1, order_type=2, trigger=105.0, filled=1.0),
    )
    payload = journal_payload(cold, rows)
    original = deepcopy(payload)
    result = decode_journal(cold, payload, step)
    assert payload == original and len(result.records[0]) == 24
    assert result.records[0][7] == LARGE_ID
    assert result.records[1][21] == LARGE_ID + 1
    for index, value in enumerate(result.records[1]):
        assert type(value) is (float if index in {4, 11, 12, 13, 22} else int)
    assert pickle.loads(pickle.dumps(result)) == deepcopy(result) == result
    payload["records"] = ()
    assert result.records == rows
    with pytest.raises(FrozenInstanceError):
        result.bar_index = 2


def test_journal_requested_empty_and_opt_out_are_not_missing_capture(cold):
    step = decode_step(cold, step_payload(cold))
    assert decode_journal(cold, journal_payload(cold), step).records == ()
    assert decode_journal(cold, journal_payload(cold, None), step, retained=False).records is None
    with pytest.raises(ValueError, match="retention"):
        decode_journal(cold, journal_payload(cold, None), step)
    with pytest.raises(ValueError, match="retention"):
        decode_journal(cold, journal_payload(cold), step, retained=False)
    with pytest.raises(ValueError):
        decode_journal(cold, journal_payload(cold), step, retained=1)


@pytest.mark.parametrize("name,value", [
    ("schema", "other"), ("bundle_fingerprint", "0" * 64),
    ("bar_index", True), ("bar_index", 2), ("records", []),
])
def test_journal_schema_clock_container_and_unknown_fields_fail_closed(cold, name, value):
    step = decode_step(cold, step_payload(cold))
    payload = journal_payload(cold)
    payload[name] = value
    with pytest.raises(ValueError):
        decode_journal(cold, payload, step)
    payload = journal_payload(cold)
    payload["unknown"] = None
    with pytest.raises(ValueError, match="fields"):
        decode_journal(cold, payload, step)


@pytest.mark.parametrize("column,value", [
    (0, -1), (0, 2), (1, 1), (2, True), (2, 3), (3, 0), (4, 0.5),
    (4, float("nan")), (5, 8), (6, 4), (7, float(LARGE_ID)), (8, 1),
    (9, True), (9, 0), (10, 4), (11, -1.0), (11, float("inf")),
    (12, -1.0), (13, float("nan")), (14, 4), (15, -1), (16, -2),
    (17, float(LARGE_ID)), (18, -2), (19, 3), (20, 2), (21, -2),
    (22, -0.1), (23, 9),
])
def test_journal_rejects_malformed_cell_units_without_coercion(cold, column, value):
    step = decode_step(cold, step_payload(cold, events=((0, 0, 0, -1, 0, 0),)))
    row = list(fact(0, 0, 0))
    row[column] = value
    with pytest.raises(ValueError):
        decode_journal(cold, journal_payload(cold, (tuple(row),)), step)


def test_journal_tuple_width_phase_coverage_order_and_budget_are_not_repaired(cold):
    packet = step_payload(cold, events=((0, 0, 0, -1, 0, 0), (0, 0, 1, -1, 0, 0)))
    step = decode_step(cold, packet)
    malformed = (
        (fact(0, 0, 0)[:-1],),
        (list(fact(0, 0, 0)),),
        (fact(0, 0, 0, point=PATH),),
        (fact(1, 0, 1), fact(0, 0, 0)),
        (fact(0, 0, 0),) * 4000,
    )
    for rows in malformed:
        with pytest.raises(ValueError):
            decode_journal(cold, journal_payload(cold, rows), step)


@pytest.mark.parametrize("defect", ["missing", "duplicate", "order", "symbol", "side", "quantity", "event"])
def test_every_actual_fill_has_exactly_one_correct_pre_emission_fact(cold, defect):
    fixture = filled_fixture(cold)
    step = decode_step(cold, fixture.packet)
    rows = list(fixture.journal["records"])
    if defect == "missing":
        rows.pop()
    elif defect == "duplicate":
        rows.append(rows[-1])
    else:
        row = list(rows[-1])
        column, value = {
            "order": (7, 1), "symbol": (8, 1), "side": (9, -1),
            "quantity": (22, 2.0), "event": (0, 2),
        }[defect]
        row[column] = value
        rows[-1] = tuple(row)
    with pytest.raises(ValueError):
        decode_journal(cold, journal_payload(cold, rows), step)


def test_projection_keeps_native_equity_positions_costs_and_fill_metadata(cold):
    fixture = filled_fixture(cold)
    step = consume(fixture)
    owner = fixture.owner
    assert len(owner.scalar_calls) == 1
    scalar = owner.scalar_calls[0][1]
    for name in ("equity", "positions", "fee", "total_fee", "turnover", "total_turnover",
                 "funding", "initial_margin", "maintenance_margin"):
        assert getattr(owner._projection, name) == scalar[name] == step.base_values()[name]
    assert owner._projection.equity == 731.125
    assert owner._projection.positions == (7.0,)
    fill, = owner.fills
    assert (fill.qty, fill.price, fill.fee) == (1.0, 123.5, 0.375)
    assert (fill.order_id, fill.tag, fill.campaign_id, fill.cycle_id, fill.level_id) == (
        "alpha", "entry", "campaign", "cycle", "level")
    assert fill.metadata["fill_reason_code"] == 2
    assert fill.metadata["fill_ambiguity_code"] == 1
    assert fill.metadata["native_order_type_code"] == 0
    state, = owner.orders
    assert (state.working_qty, state.executed_qty, state.executed_price, state.executed_fee) == (
        3.0, 1.0, 123.5, 0.375)
    assert state.status == 1 and state.terminal_event == "fill"
    assert [event.event_name for event in owner.events] == ["place", "fill"]
    assert owner.execution_counters["native_legacy_event_count"] == 2
    assert owner.execution_counters["native_semantic_event_count"] == 2
    assert owner.execution_counters["public_chronological_event_count"] == 2
    assert owner.execution_counters["native_order_journal_rows"] == 2


def test_prepare_anonymous_ids_global_sources_and_exact_expiry_do_not_execute(cold):
    owner = Owner(cold, ids=("named",))
    projection = cold.Projection(owner)
    expires = pd.Timestamp(30, unit="ns", tz="UTC")
    anonymous = place(cold, None, expires_at=expires)
    named = place(cold, "named")
    codes, values, expiry = prepare(projection, (anonymous, named), (-1, 0))
    assert codes[:, 12].tolist() == [0, 1]
    assert codes[:, 6].tolist() == [1, 0]
    assert expiry.tolist() == [30, -1]
    assert np.count_nonzero(values) == 0
    assert projection.public_id(1) is None and projection.public_id(0) == "named"
    assert owner._id_values == ["named", None]
    assert owner._commands_by_id == {"named": named}
    cancel = action(cold, "cancel", target_order_id="named")
    later, _, later_expiry = prepare(projection, (cancel,))
    assert later[0, 12] == 2 and later_expiry.tolist() == [-1]
    assert projection.sources == {0: anonymous, 1: named, 2: cancel}
    assert owner.scalar_calls == [] and owner.fills == owner.events == []
    with pytest.raises(ValueError, match="intern table"):
        projection.public_id(9)


def test_anonymous_public_fill_identity_is_not_the_native_integer_code(cold):
    owner = Owner(cold, ids=())
    projection = cold.Projection(owner)
    command = place(cold, None)
    codes, _, _ = prepare(projection, (command,))
    assert codes[0, 6] == 0
    packet = step_payload(cold, events=((0, 0, 0, -1, 0, 0), (4, 1, 0, -1, 0, 0)),
                          fills=((0, 0, 1, 1.0, 100.0, 0.04, 0, 0, 0),), fee=0.04)
    projection.consume(1, packet, views_payload(cold, (disposition(0, 0, 0, 0),)),
                       journal_payload(cold, (fact(0, 0, 0), fact(1, 4, 0, status=1, filled=1.0))))
    assert owner.fills[0].order_id is None
    assert all(event.order_id is None and event.metadata["subject_order_id"] is None
               for event in owner.events)


def test_cancel_all_keeps_each_actual_retired_order_and_one_aggregate_command(cold):
    owner = Owner(cold)
    projection = cold.Projection(owner)
    first = place(cold, "alpha", order_type=cold.schema.OrderType.LIMIT, price=50.0)
    second = place(cold, "beta", order_type=cold.schema.OrderType.LIMIT, price=150.0,
                   side=cold.schema.OrderSide.SELL)
    cancel = action(cold, "cancel_all")
    prepare(projection, (first, second, cancel), (0, 1, -1))
    packet = step_payload(cold, events=((0, 0, 0, -1, 0, 0), (0, 0, 1, -1, 0, 0),
                                       (1, 1, -1, -1, -1, 0)), canceled=2)
    commands = (disposition(0, 0, 0, 0), disposition(1, 1, 0, 1),
                disposition(2, 2, 4, canceled=2))
    facts = (fact(0, 0, 0, order_type=1, price=50.0),
             fact(1, 0, 1, source=1, order_type=1, price=150.0, side=-1),
             fact(2, 1, 0, status=2, order_type=1, price=50.0),
             fact(2, 1, 1, status=2, source=1, order_type=1, price=150.0, side=-1))
    projection.consume(1, packet, views_payload(cold, commands), journal_payload(cold, facts))
    cancellations = owner.events[2:]
    assert len(cancellations) == 3
    assert [event.metadata["subject_order_id"] for event in cancellations] == ["alpha", "beta", None]
    assert [event.metadata["lifecycle_order_status"] for event in cancellations] == [
        "CANCELED", "CANCELED", "COMMAND_ACCEPTED"]
    assert [event.target_order_id for event in cancellations] == ["alpha", "beta", None]
    assert all(event.tag is None and event.campaign_id is None for event in cancellations)
    assert [(state.command.order_id, state.status) for state in owner.orders] == [("alpha", 2), ("beta", 2)]
    assert owner.fills == []
    assert owner.execution_counters["native_legacy_event_count"] == 3
    assert owner.execution_counters["public_chronological_event_count"] == 5


def test_replace_projects_old_retirement_before_new_acceptance_at_one_offset(cold):
    owner = Owner(cold)
    projection = cold.Projection(owner)
    old = place(cold, "alpha", order_type=cold.schema.OrderType.LIMIT, price=50.0, qty=2.0)
    new = place(cold, "beta", action=cold.orders.OrderAction.REPLACE, target_order_id="alpha",
                order_type=cold.schema.OrderType.LIMIT, price=60.0, qty=3.0, tag="replacement")
    prepare(projection, (old, new), (0, 1))
    packet = step_payload(cold, events=((0, 0, 0, -1, 0, 0), (2, 0, 1, 0, 0, 0)))
    commands = (disposition(0, 0, 0, 0), disposition(1, 1, 2, 1, 0))
    facts = (fact(0, 0, 0, qty=2.0, order_type=1, price=50.0),
             fact(1, 2, 0, status=2, qty=2.0, order_type=1, price=50.0),
             fact(1, 2, 1, source=1, qty=3.0, order_type=1, price=60.0))
    active = ((1, 0, 1, 1, 3.0, 60.0, 0.0, 0, 0, -1, -1, -1, 0, 0),)
    projection.consume(1, packet, views_payload(cold, commands, active=active), journal_payload(cold, facts))
    retired, accepted = owner.events[1:]
    assert (retired.event_name, retired.status, retired.metadata["subject_order_id"]) == ("replace", 2, "alpha")
    assert (accepted.event_name, accepted.status, accepted.metadata["subject_order_id"]) == ("replace", 0, "beta")
    assert retired.order_id == accepted.order_id == "beta"
    assert retired.target_order_id == accepted.target_order_id == "alpha"
    assert retired.metadata["chronological_event_sequence"] < accepted.metadata["chronological_event_sequence"]
    assert [(state.status, state.working_qty, state.working_price) for state in owner.orders] == [
        (2, 2.0, 50.0), (0, 3.0, 60.0)]
    assert owner._active_snapshot_cache == active


@pytest.mark.parametrize("prior_terminal", (False, True))
def test_reused_native_id_requires_prior_terminal_and_creates_distinct_state(cold, prior_terminal):
    owner = Owner(cold, ids=("alpha",))
    projection = cold.Projection(owner)
    first = place(cold, order_type=cold.schema.OrderType.LIMIT, price=50.0, tag="first")
    prepare(projection, (first,), (0,))
    events = ((0, 0, 0, -1, 0, 0),)
    fills = ()
    facts = (fact(0, 0, 0, order_type=1, price=50.0),)
    active = ((0, 0, 1, 1, 1.0, 50.0, 0.0, 0, 0, -1, -1, -1, 0, 0),)
    if prior_terminal:
        events += ((4, 1, 0, -1, 0, 0),)
        fills = ((0, 0, 1, 1.0, 50.0, 0.02, 0, 0, 1),)
        facts += (fact(1, 4, 0, status=1, order_type=1, price=50.0, filled=1.0),)
        active = ()
    packet = step_payload(cold, events=events, fills=fills, fee=0.02 if prior_terminal else 0.0)
    projection.consume(1, packet, views_payload(cold, (disposition(0, 0, 0, 0),), active=active),
                       journal_payload(cold, facts))
    old_state = owner.orders[0]
    second = place(cold, order_type=cold.schema.OrderType.LIMIT, qty=2.0, price=60.0, tag="second")
    codes, _, _ = prepare(projection, (second,), (0,))
    assert codes[0, 12] == 1
    packet = step_payload(cold, bar=2, semantic=projection.native_cursor,
                          event_begin=len(events), fill_begin=len(fills),
                          events=((0, 0, 0, -1, 0, 0),))
    active = ((0, 0, 1, 1, 2.0, 60.0, 0.0, 0, 0, -1, -1, -1, 0, 0),)
    views = views_payload(cold, (disposition(0, 1, 0, 0),), active=active, bar=2)
    journal = journal_payload(cold, (fact(0, 0, 0, source=1, qty=2.0, order_type=1, price=60.0),), bar=2)
    if not prior_terminal:
        with pytest.raises(ValueError, match="prior order remained pending"):
            projection.consume(2, packet, views, journal)
        assert owner.orders == [old_state]
        return
    projection.consume(2, packet, views, journal)
    assert len(owner.orders) == 2 and owner.orders[0] is old_state
    new_state = owner.orders[1]
    assert new_state is projection.states[0] and new_state is not old_state
    assert old_state.command is first and new_state.command is second
    assert (old_state.status, old_state.executed_qty, old_state.command_index) == (1, 1.0, 0)
    assert (new_state.status, new_state.executed_qty, new_state.command_index) == (0, 0.0, 1)
    assert owner.events[-1].tag == "second" and owner.events[-1].bar == 2


def test_amend_uses_native_fields_not_unspecified_command_quantity(cold):
    owner = Owner(cold)
    projection = cold.Projection(owner)
    command = place(cold, order_type=cold.schema.OrderType.STOP_LIMIT, price=50.0,
                    trigger_price=105.0, qty=2.0)
    amend = action(cold, "amend", target_order_id="alpha", price=60.0, tag="amender")
    prepare(projection, (command, amend), (0, -1))
    packet = step_payload(cold, events=((0, 0, 0, -1, 0, 0), (3, 1, -1, 0, 0, 0)))
    facts = (fact(0, 0, 0, qty=2.0, order_type=3, price=50.0, trigger=105.0),
             fact(1, 3, 0, qty=2.0, order_type=3, price=60.0, trigger=105.0))
    active = ((0, 0, 1, 3, 2.0, 60.0, 105.0, 0, 0, -1, -1, -1, 0, 0),)
    projection.consume(1, packet, views_payload(cold, (disposition(0, 0, 0, 0),
                       disposition(1, 1, 3, target=0)), active=active), journal_payload(cold, facts))
    state, = owner.orders
    assert amend.qty is None and amend.trigger_price is None
    assert state.command is command
    assert (state.working_qty, state.working_price, state.working_trigger, state.status) == (2.0, 60.0, 105.0, 0)
    event = owner.events[-1]
    assert (event.event_name, event.status, event.target_order_id, event.tag) == ("amend", 1, "alpha", "amender")
    assert event.metadata["lifecycle_order_status"] == "ACTIVE"


@pytest.mark.parametrize("terminal", (False, True))
def test_reject_distinguishes_command_rejection_from_actual_order_terminal(cold, terminal):
    owner = Owner(cold)
    projection = cold.Projection(owner)
    if terminal:
        command = place(cold)
        prepare(projection, (command,), (0,))
        events = ((0, 0, 0, -1, 0, 0), (7, 3, 0, -1, 0, 8))
        facts = (fact(0, 0, 0), fact(1, 7, 0, status=3, reject=8))
        commands = (disposition(0, 0, 0, 0),)
    else:
        command = action(cold, "cancel", target_order_id="beta", tag="missing-target")
        prepare(projection, (command,))
        events, facts = ((7, 3, -1, 1, -1, 3),), ()
        commands = (disposition(0, 0, 1, target=1, accepted=False, reject=3),)
    packet = step_payload(cold, events=events, rejected=1)
    projection.consume(1, packet, views_payload(cold, commands), journal_payload(cold, facts))
    event = owner.events[-1]
    assert event.event_name == "reject" and event.status == 3
    assert event.metadata["lifecycle_order_status"] == ("REJECTED" if terminal else "COMMAND_REJECTED")
    assert event.metadata["reject_code"] == (8 if terminal else 3)
    if terminal:
        assert event.metadata["reject_reason"] == "MIN_NOTIONAL_AT_ELIGIBLE_FILL_PRICE"
        assert owner.orders[0].reject_code == 8 and owner.orders[0].status == 3
    else:
        assert event.order_id is None and event.target_order_id == "beta"
        assert owner.orders == []
    assert owner.fills == []


def test_oco_cancel_uses_native_target_as_initiator_not_retired_subject(cold):
    owner = Owner(cold)
    projection = cold.Projection(owner)
    first = place(cold, "alpha", oco_group_id="pair", tag="initiator")
    sibling = place(cold, "beta", order_type=cold.schema.OrderType.LIMIT,
                    price=50.0, oco_group_id="pair", tag="sibling")
    prepare(projection, (first, sibling), (0, 1))
    events = ((0, 0, 0, -1, 0, 0), (0, 0, 1, -1, 0, 0),
              (4, 1, 0, -1, 0, 0), (1, 2, 1, 0, 0, 0))
    packet = step_payload(cold, events=events,
                          fills=((0, 0, 1, 1.0, 100.0, 0.04, 0, 0, 0),), fee=0.04, canceled=1)
    facts = (fact(0, 0, 0, oco=9), fact(1, 0, 1, source=1, order_type=1, price=50.0, oco=9),
             fact(2, 4, 0, status=1, filled=1.0, oco=9),
             fact(3, 1, 1, status=2, fill=1, source=1, order_type=1, price=50.0, oco=9))
    projection.consume(1, packet, views_payload(cold, (disposition(0, 0, 0, 0),
                       disposition(1, 1, 0, 1))), journal_payload(cold, facts))
    event = owner.events[-1]
    assert (event.event_name, event.order_id, event.target_order_id, event.tag) == (
        "cancel", "alpha", "beta", "initiator")
    assert event.metadata["subject_order_id"] == "beta"
    assert owner.orders[1].terminal_event == "cancel" and owner.orders[1].status == 2


def test_trigger_and_funding_merge_at_native_phase_offsets_without_pnl_reduction(cold):
    owner = Owner(cold)
    projection = cold.Projection(owner)
    command = place(cold, order_type=cold.schema.OrderType.STOP_MARKET, trigger_price=105.0)
    prepare(projection, (command,), (0,))
    records = ((0, *OPEN, 10, 20, 0, 1, 0, 0),
               (1, *PATH, 10, 20, 1, 0, 0),
               (0, *PATH, 10, 20, 1, 2, 0, 1),
               (2, *CLOSE, 10, 20, 2, 1, 7.25, [1.0], [100.0]),
               (0, *CLOSE, 10, 20, 2, 2, 1, 1))
    packet = step_payload(cold, events=((0, 0, 0, -1, 0, 0), (4, 1, 0, -1, 0, 0)),
                          fills=((0, 0, 1, 1.0, 105.0, 0.125, 2, 0, 2),), records=records,
                          fee=0.125, funding=7.25, equity=456.875)
    facts = (fact(0, 0, 0, order_type=2, trigger=105.0),
             fact(1, 4, 0, status=1, point=PATH, order_type=2, trigger=105.0, filled=1.0))
    projection.consume(1, packet, views_payload(cold, (disposition(0, 0, 0, 0),)),
                       journal_payload(cold, facts))
    assert [event.event_name for event in owner.events] == ["place", "trigger", "fill", "funding_settlement"]
    assert [event.metadata["phase"] for event in owner.events] == ["OPEN", "PATH", "PATH", "CLOSE"]
    assert [event.metadata["chronological_event_sequence"] for event in owner.events] == list(range(4))
    assert owner.orders[0].trigger_armed
    assert owner.events[-1].metadata["amount"] == 7.25
    assert owner.events[-1].metadata["entitlement_positions"] == (1.0,)
    assert owner._projection.equity == 456.875 and owner._projection.funding == 7.25
    assert owner.execution_counters["native_legacy_event_count"] == 2
    assert owner.execution_counters["native_semantic_event_count"] == 4


@pytest.mark.parametrize("defect", ("place_fact", "origin", "source", "active", "details", "journal", "cursor"))
def test_projection_rejects_incomplete_or_unsupported_evidence_without_execution(cold, defect):
    fixture = filled_fixture(cold)
    if defect == "place_fact":
        fixture.journal["records"] = fixture.journal["records"][1:]
    elif defect == "origin":
        fixture.projection.sources.clear()
        fixture.projection.creators.clear()
        fixture.owner.retain_terminal_orders = False
    elif defect == "source":
        row = list(fixture.views["command_dispositions"][0])
        row[1] = 999
        fixture.views["command_dispositions"] = (tuple(row),)
    elif defect == "active":
        fixture.views["active_orders"] = ((1, 0, 1, 1, 1.0, 50.0, 0.0, 0, 0, -1, -1, -1, 0, 0),)
    elif defect == "details":
        fixture.packet["chronology"]["fills"] = None
    elif defect == "journal":
        fixture.journal["records"] = None
    else:
        fixture.packet["chronology"].update(semantic_event_begin=1, semantic_event_end=3)
    original = deepcopy((fixture.packet, fixture.views, fixture.journal))
    with pytest.raises(ValueError):
        consume(fixture)
    assert (fixture.packet, fixture.views, fixture.journal) == original
    assert len(fixture.owner.scalar_calls) <= 1


@pytest.mark.parametrize("retain", (False, True))
def test_retention_keeps_current_feedback_without_inventing_unrequested_history(cold, retain):
    fixture = filled_fixture(cold, retain=retain)
    fixture.owner.emit_context_active_orders = False
    consume(fixture)
    owner, projection = fixture.owner, fixture.projection
    assert len(owner.fills_by_bar[1]) == 1 and len(owner.events_by_bar[1]) == 2
    assert len(owner.fills) == int(retain) and len(owner.events) == 2 * int(retain)
    assert len(owner.orders) == int(retain)
    assert owner._active_snapshot_cache == () and owner.active_calls == []
    if not retain:
        assert projection.states == projection.sources == projection.creators == {}
        assert owner._chronology_command_outcomes == []
    else:
        assert owner._chronology_command_outcomes == [(fixture.command, 1, True, 0)]
    assert projection.materialize_active() == ()
    assert owner.execution_counters["active_snapshot_materializations"] == 1


def test_reset_releases_projection_lineage_cursors_orders_and_retry_identity(cold):
    fixture = filled_fixture(cold)
    consume(fixture)
    projection, owner = fixture.projection, fixture.owner
    before = deepcopy((owner.scalar_calls, owner.fills, owner.events))
    owner.expired_count = 3
    projection.reset()
    assert owner.expired_count == 0
    assert projection.native_cursor == projection.public_cursor == projection.sequence == 0
    assert projection.sources == projection.creators == projection.states == {}
    assert projection.anonymous == set() and projection.commands == projection.raw_active == ()
    assert owner.orders == owner._chronology_source_commands == owner._chronology_dropped_commands == []
    assert owner._chronology_command_outcomes == [] and owner._chronology_liquidation is None
    assert (owner.scalar_calls, owner.fills, owner.events) == before
    codes, _, expiry = prepare(projection, (fixture.command,), (0,))
    assert codes[0, 12] == 0 and expiry.tolist() == [-1]
    assert owner.scalar_calls == before[0]


@pytest.mark.parametrize("retain", (False, True))
def test_expiry_count_comes_from_actual_native_terminal_fact_even_without_audit(cold, retain):
    owner = Owner(cold, retain=retain)
    projection = cold.Projection(owner)
    command = place(cold, order_type=cold.schema.OrderType.LIMIT, price=50.0,
        tif=cold.schema.TimeInForce.GTD, expires_at=owner.idx[1])
    prepare(projection, (command,), (0,))
    packet = step_payload(cold, events=((0, 0, 0, -1, 0, 0), (5, 2, 0, -1, 0, 0)),
        records=((0, *OPEN, 10, 20, 0, 1, 0, 0), (0, *CLOSE, 10, 20, 1, 2, 0, 0)),
        canceled=1, positions=(0.0,))
    facts = (fact(0, 0, 0, order_type=1, price=50.0, tif=3),
             fact(1, 5, 0, status=2, order_type=1, price=50.0, tif=3, point=CLOSE))
    projection.consume(1, packet, views_payload(cold, (disposition(0, 0, 0, 0),)), journal_payload(cold, facts))
    assert owner.expired_count == 1 and owner.fills == []
    assert [event.event_name for event in owner.events_by_bar[1]] == ["place", "expire"]
    assert len(owner.events) == 2 * int(retain)


@pytest.mark.parametrize("kind,status", [(0, 1), (1, 0), (2, 1), (3, 2), (4, 3), (5, 0), (6, 2), (7, 0)])
def test_journal_impossible_transition_status_rejects(cold, kind, status):
    step = decode_step(cold, step_payload(cold, events=((0, 0, 0, -1, 0, 0),)))
    with pytest.raises(ValueError, match="transition/status"):
        decode_journal(cold, journal_payload(cold, (fact(0, kind, 0, status=status),)), step)


@pytest.mark.parametrize("replacement", [False, True])
def test_aggregate_or_replacement_cannot_hide_missing_actual_retirement(cold, replacement):
    owner = Owner(cold)
    projection = cold.Projection(owner)
    first = place(cold, "alpha", order_type=cold.schema.OrderType.LIMIT, price=50.0)
    second = (place(cold, "beta", action=cold.orders.OrderAction.REPLACE, target_order_id="alpha",
                    order_type=cold.schema.OrderType.LIMIT, price=60.0) if replacement else
              action(cold, "cancel_all"))
    prepare(projection, (first, second), (0, 1 if replacement else -1))
    raw = ((0, 0, 0, -1, 0, 0), (2, 0, 1, 0, 0, 0) if replacement else (1, 1, -1, -1, -1, 0))
    packet = step_payload(cold, events=raw, canceled=0 if replacement else 1)
    commands = (disposition(0, 0, 0, 0), disposition(1, 1, 2 if replacement else 4,
                 1 if replacement else -1, 0 if replacement else -1, canceled=0 if replacement else 1))
    facts = (fact(0, 0, 0, order_type=1, price=50.0),)
    if replacement:
        facts += (fact(1, 2, 1, source=1, order_type=1, price=60.0),)
    with pytest.raises(ValueError, match="retirement"):
        projection.consume(1, packet, views_payload(cold, commands), journal_payload(cold, facts))
    assert owner.scalar_calls == []


@pytest.mark.parametrize("failure", ["views", "journal", None])
def test_committed_payload_is_retained_before_each_projection_getter(cold, failure):
    owner = Owner(cold)
    projection = cold.Projection(owner)
    payload, views, journal = object(), object(), object()
    calls = []
    class Core:
        def step_chronological_v1(self, *args):
            calls.append("step")
            return payload
        def chronological_order_views_v1(self, retain):
            assert retain is True and owner._chronology_last_payload == (payload, None, None)
            calls.append("views")
            if failure == "views":
                raise RuntimeError("views failed")
            return views
        def chronological_order_journal_v1(self):
            assert owner._chronology_last_payload == (payload, views, None)
            calls.append("journal")
            if failure == "journal":
                raise RuntimeError("journal failed")
            return journal
    if failure:
        with pytest.raises(RuntimeError, match=failure + " failed"):
            projection.step_native(Core(), 1, (), (), ())
        assert owner._chronology_last_payload == (payload, None if failure == "views" else views, None)
    else:
        assert projection.step_native(Core(), 1, (), (), ()) == (payload, views, journal)
    assert calls == ["step", "views"] + ([] if failure == "views" else ["journal"])


def test_anonymous_place_rejection_is_not_mislabeled_command_rejection(cold):
    owner = Owner(cold, ids=())
    projection = cold.Projection(owner)
    command = place(cold, None)
    prepare(projection, (command,), (-1,))
    packet = step_payload(cold, events=((7, 3, 0, -1, 0, 5),), rejected=1)
    commands = (disposition(0, 0, 0, 0, accepted=False, reject=5),)
    projection.consume(1, packet, views_payload(cold, commands), journal_payload(cold))
    assert owner.events[0].metadata["lifecycle_order_status"] == "REJECTED"
    assert owner.events[0].order_id is None and owner.orders == owner.fills == []


def test_projection_trace_carries_exact_opening_and_closing_clock_for_audit(cold):
    fixture = filled_fixture(cold)
    consume(fixture)
    for event in (*fixture.owner.events, *fixture.owner.fills):
        assert event.metadata["opening_timestamp_ns"] == 10
        assert event.metadata["close_timestamp_ns"] == 20
        assert event.metadata["path"] == "OHLC"
        assert event.metadata["timestamp_semantics"] == "bar_close_label_with_modeled_phase"


def test_batch_compaction_keeps_later_command_sources_until_all_rows_project(cold):
    owner = Owner(cold, ids=("alpha", "beta"), retain=False)
    projection = cold.Projection(owner)
    first, second = place(cold, "alpha"), place(cold, "beta")
    prepare(projection, (first, second), (0, 1))
    projection.defer_compaction = True
    for bar, command, code in ((1, first, 0), (2, second, 1)):
        projection.commands = (command,)
        packet = step_payload(cold, bar=bar, semantic=projection.native_cursor,
            event_begin=(bar-1)*2, fill_begin=bar-1,
            events=((0,0,code,-1,0,0),(4,1,code,-1,0,0)),
            fills=((code,0,1,1.0,100.0,0.0,0,0,0),))
        facts = (fact(0,0,code,source=code),fact(1,4,code,status=1,source=code,filled=1.0))
        projection.consume(bar,packet,views_payload(cold,(disposition(0,code,0,code),),bar=bar),
            journal_payload(cold,facts,bar=bar))
        assert projection.sources[1] is second
    projection.defer_compaction = False
    projection._compact()
    assert projection.sources == projection.states == projection.creators == {}
    assert owner.orders == owner.fills == owner.events == []
