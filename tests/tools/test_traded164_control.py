"""Pure intent/request and finite-grant guards; no financial native session."""
from types import SimpleNamespace as NS
import json

import numpy as np
import pytest

from tools.q121_runtime import traded164_execute as execution
from tools.q121_runtime.traded164_control import ForcedFinancingPolicy, make_control, Q
from tools.q121_runtime.traded164_guard import command_for, used_seconds
from tools.q121_runtime.pilot164_policy import START, ENTRY, EXIT, END, HOUR, BUDGET
from quantbt.contracts._shared import canonical_json


@pytest.fixture
def facts():
    rows = tuple((at, "100", "100") for at in (START-HOUR, START, ENTRY, EXIT-HOUR, EXIT))
    funding = tuple((START-i*HOUR, "0.0001") for i in (3, 2, 1))
    return NS(spot=rows, perpetual=rows, funding=funding, source_identity="test-only")


def context(at=ENTRY, *, base=0, position=0, principal=0):
    commands = []
    obs = NS(known_balance_keys=np.array([[0, 0], [0, 1]]), known_position_keys=np.array([[0, 0]]))
    return NS(received_at=at, observations=obs, commands=commands, submit=commands.append,
        known_balance_count=lambda _a, c, bucket=0: principal if bucket == 3 else (base if c == 1 else 20_000*Q),
        known_position_count=lambda _a, _i: position)


def test_waits_for_received_principal_not_opening_cash(facts):
    policy = ForcedFinancingPolicy(facts)
    ctx = context()
    policy.on_order_event(ctx)
    assert not ctx.commands
    ctx = context(principal=1000*Q)
    policy.on_order_event(ctx)
    assert len(ctx.commands) == 1
    assert ctx.commands[0].symbol == 0 and ctx.commands[0].demand_count == BUDGET


def test_hedge_uses_received_spot_not_requested_budget(facts):
    policy = ForcedFinancingPolicy(facts)
    ctx = context(base=123*10_000, principal=1000*Q)
    policy.on_order_event(ctx)
    assert len(ctx.commands) == 1
    order = ctx.commands[0]
    assert (order.symbol, order.side, order.demand_count) == (1, -1, 123)
    second = context(base=123*10_000, position=-123, principal=1000*Q)
    policy.on_order_event(second)
    assert not second.commands


def test_release_then_reduce_from_actual_surplus_and_no_retry(facts):
    policy = ForcedFinancingPolicy(facts)
    ctx = context(EXIT, base=123*10_000, position=-123)
    policy.on_order_event(ctx)
    assert [(c.symbol, c.side) for c in ctx.commands] == [(0, -1)]
    ctx = context(EXIT, base=23*10_000, position=-123)
    policy.on_order_event(ctx)
    assert [(c.symbol, c.side, c.demand_count, c.reduce_only) for c in ctx.commands] == [(1, 1, 100, True)]
    ctx.commands.clear()
    policy.on_order_event(ctx)
    assert not ctx.commands


@pytest.mark.parametrize("component", ["base", "principal", "position"])
def test_unrepresentable_received_inventory_never_becomes_zero(facts, component):
    ctx = context(**{component: None})
    with pytest.raises(ValueError, match="unrepresentable"):
        ForcedFinancingPolicy(facts).on_order_event(ctx)


def test_request_pair_keeps_law_account_source_and_v2_capture(facts):
    full, adverse = (make_control(facts, case) for case in ("full", "adverse"))
    assert full.carry_bundle == adverse.carry_bundle
    assert full.opening_balances == adverse.opening_balances
    assert full.order_bundle.maximum_events == full.carry_bundle.maximum_events == 4096
    obs = full.observation_plan
    assert (obs.schema_version, obs.maximum_snapshots, obs.maximum_cells) == (2, 5000, 40000)
    assert len(obs.grid_times) == 8
    assert 4096+len(obs.grid_times)+2 == 4106 and 4106*7 == 28742
    assert all(e.kind != "capital" for e in full.carry_bundle.events) and not full.operations
    assert not any(o.symbol == 1 and o.available_at == EXIT for o in adverse.order_bundle.opportunities)
    assert any(o.symbol == 0 and o.available_at == EXIT for o in adverse.order_bundle.opportunities)
    entry = [o for o in adverse.order_bundle.opportunities if o.available_at == ENTRY]
    assert all(o.lots == 100000 for o in entry)
    for request, budget in ((full, 2000), (adverse, 500)):
        nodes = request.order_bundle.package_bundle.plans[0].nodes
        assert nodes[0].event.payload == (0, 0, 1000*Q)
        assert nodes[1].event.payload == (0, 0, budget*Q, 1, 1)
        assert nodes[1].not_before == EXIT+1 < END
    assert canonical_json(full) == canonical_json(make_control(facts, "full"))
    assert full is not make_control(facts, "full")


def test_no_signal_or_future_price_is_consulted_for_forced_entry(facts):
    a = ForcedFinancingPolicy(facts)
    changed = NS(**(vars(facts) | {"perpetual": tuple((t, o, "999999") for t, o, c in facts.perpetual)}))
    b = ForcedFinancingPolicy(changed)
    for policy in (a, b):
        policy.on_order_event(context(principal=1000*Q))
    assert a.view == b.view and a.commands == b.commands


def test_unknown_case_rejected(facts):
    with pytest.raises(ValueError, match="unregistered"):
        make_control(facts, "find_positive_week")


@pytest.mark.parametrize("state", ["duplicate", "exhausted", "missing", "failed"])
def test_new_session_ledger_rejects_retry_or_unknown_prior(tmp_path, monkeypatch, state):
    monkeypatch.setattr(execution, "ROOT", tmp_path)
    ledger = tmp_path / "ledger"
    ledger.mkdir()
    count = 4 if state == "exhausted" else 1
    for i in range(count):
        folder = tmp_path / str(i)
        folder.mkdir()
        if state != "missing":
            (folder / "receipt.json").write_text(json.dumps(dict(status="FAIL_RETAINED" if state == "failed" else "PASS_BOUNDED_CONTROL")))
        (ledger / f"{i}.json").write_text(json.dumps(dict(key="full-family" if state == "duplicate" else str(i), output=str(i))))
    with pytest.raises(ValueError):
        execution.admit_session(ledger, "full-family")


def test_new_ledger_does_not_spend_old_pilot_and_command_roster_is_finite(tmp_path):
    assert execution.admit_session(tmp_path, "full-family") == 1
    assert command_for("restore", None, None, tmp_path)[-1] == "--restore"
    with pytest.raises(ValueError):
        command_for("finance", None, None, tmp_path)
    with pytest.raises(ValueError):
        command_for("build", None, None, tmp_path)


def test_cumulative_work_requires_terminal_prior_receipts(tmp_path, monkeypatch):
    from tools.q121_runtime import traded164_guard as guard
    monkeypatch.setattr(guard, "CONTROL", tmp_path)
    folder = tmp_path / "commands/a"
    folder.mkdir(parents=True)
    (folder / "entry.json").write_text("{}")
    with pytest.raises(ValueError, match="nonterminal"):
        used_seconds()
    (folder / "receipt.json").write_text(json.dumps(dict(wall_seconds=12.5)))
    assert used_seconds() == 120.
    (folder / "receipt.json").write_text(json.dumps(dict(wall_seconds=12.5,
        timing_scope="GUARD_PREPARATION_THROUGH_TERMINAL_CHECK")))
    assert used_seconds() == 12.5


def test_retained_budget_reserves_output_before_a_native_slot_is_spent():
    from tools.q121_runtime.traded164_guard import retained_headroom
    grant = dict(maximum_retained_bytes=64, incremental_peak_forecast_bytes=32)
    retained_headroom(grant, 32, forecast=True)
    retained_headroom(grant, 64, forecast=False)
    with pytest.raises(ValueError, match="headroom"):
        retained_headroom(grant, 33, forecast=True)


@pytest.mark.parametrize("state", ["missing", "failed", "changed", "pass"])
def test_financial_parent_failure_blocks_continuation_and_readback(tmp_path, monkeypatch, state):
    from tools.q121_runtime import traded164_guard as guard
    monkeypatch.setattr(guard, "CONTROL", tmp_path)
    folder = tmp_path / "commands/finance"
    folder.mkdir(parents=True)
    (folder / "entry.json").write_text(json.dumps(dict(role="finance")))
    if state != "missing":
        (folder / "receipt.json").write_text(json.dumps(dict(status="FAIL_RETAINED" if state == "failed" else "PASS",
            source_unchanged=state != "changed")))
    if state == "pass":
        guard.prior_financial_guards()
    else:
        with pytest.raises(ValueError):
            guard.prior_financial_guards()
