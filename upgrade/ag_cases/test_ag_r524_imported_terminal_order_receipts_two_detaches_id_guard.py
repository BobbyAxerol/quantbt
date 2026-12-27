"""AG524. Reconcile imported terminal fills, funding and order identity across detachments."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_action_receipts import ImportedActionReceiptsV1
from tests.q12116.test_imported_terminal_order_receipts import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    _actions,
    _advance,
    _client_views,
    _delayed_cancel,
    _first_owner,
    _metrics,
    _restore,
    _rows,
    config,
    receipt_successor,
)

SEED = 20261524


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(a, b, path="root"):
    if type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__} ({a!r} vs {b!r})"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}: missing"
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


def _delayed_with_funding_recv(horizon: int, cross: bool, funding_recv: int):
    req, plan = _delayed_cancel(horizon, cross, funding=False)
    data = req.financial
    carries = CarryBundle(
        tuple(
            row
            for row in (
                CarryEvent(1100, "funding_entitlement", (0, 0, 2), 3, 3, 1100, 0, reference="100"),
                CarryEvent(
                    1101, "funding_payment", (1100,), 12, 12, 1101, 0,
                    rate="0.005", received_at=funding_recv, causes=(1100,),
                ),
            )
            if row.available_at <= horizon
        )
    )
    return replace(req, financial=replace(data, carry_bundle=carries)), plan


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("funding_recv", [20, 25])
def test_ag524_h1a_two_detachments_swap_funding_receipt(
    request, cross: bool, funding_recv: int
):
    req, plan = _delayed_with_funding_recv(13, cross, funding_recv)
    prior = _first_owner(req, plan).with_action_fx_basis((req,))
    opts = config(prior, plan)
    f_rcpt, = opts["imported_action_prefix"].cash_receipts()
    assert (int(f_rcpt.source_event), int(f_rcpt.received_at)) == (1101, funding_recv)
    first = receipt_successor(prior, req, opening=13, horizon=17)
    with NativeFinancialStreamSessionV2(first, **opts) as owner:
        first_views = _client_views(owner)
        middle = owner.result(finalize=True).with_action_fx_basis((first,))
    assert next(r for r in first_views[17][2] if r[1:4] == (10, "Canceled", 17))[-1] is None
    tail = receipt_successor(middle, req, opening=17, horizon=35)
    with NativeFinancialStreamSessionV2(tail, **config(middle, plan)) as owner:
        second_views = _client_views(owner)
        final = owner.result(finalize=True).with_action_fx_basis((tail,))
    assert next(r for r in second_views[23][2] if r[1:4] == (10, "Canceled", 17))[-1] == (2, 1, 0, 1, 1)

    whole, _ = _delayed_with_funding_recv(35, cross, funding_recv)
    with NativeFinancialStreamSessionV2(whole, execution_source="recorded_reports", outcome_plan=plan) as owner:
        assert _client_views(owner, after=13) == first_views | second_views
        cont = owner.result(finalize=True).with_action_fx_basis((whole,))
    got_metrics = _metrics(final.closed_outcomes()["closed_action"])
    assert got_metrics == _metrics(cont.closed_outcomes()["closed_action"]) == [2, 5, 6, 0.5]
    assert _rows(final, "account.operations") == []
    _record(
        {
            "round": "AG524",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"cross": cross, "funding_recv": funding_recv},
            "clock": {"cut1": 13, "cancel_at": 17, "fill_detail": 23, "funding_recv": funding_recv},
            "currency": "minor_units_int",
            "got": {"metrics": got_metrics, "funding_receipt_at": int(f_rcpt.received_at)},
            "exp": {"metrics": [2, 5, 6, 0.5], "funding_receipt_at": funding_recv},
        }
    )


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("with_funding", [False, True])
def test_ag524_h1b_restore_and_funding_input_divergence(
    request, cross: bool, with_funding: bool
):
    r_no, plan = _delayed_cancel(13, cross, funding=False)
    r_yes, _ = _delayed_cancel(13, cross, funding=True)
    assert r_no != r_yes
    req = r_yes if with_funding else r_no
    prior = _first_owner(req, plan).with_action_fx_basis((req,))
    opts = config(prior, plan)
    root, tail = (receipt_successor(prior, req, opening=13, horizon=at) for at in (13, 35))
    with NativeFinancialStreamSessionV2(root, **opts) as owner:
        assert _advance(owner) == []
        pkt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, pkt, opts) as owner:
        owner.append(tail, expected_generation=0)
        _client_views(owner)
        res = owner.result(finalize=True).with_action_fx_basis((root, tail))
    got_metrics = _metrics(res.closed_outcomes()["closed_action"])
    exp_metrics = [2, 5, 6, 0.5] if with_funding else [2, 6, 6, 0.5]
    assert got_metrics == exp_metrics
    mutated = deepcopy(got_metrics)
    mutated[1] += 1
    diff = _first_diff(mutated, got_metrics)
    assert diff and diff.startswith("root[1]:")
    _record(
        {
            "round": "AG524",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"cross": cross, "with_funding": with_funding},
            "clock": {"cut": 13, "horizon": 35},
            "currency": "minor_units_int",
            "got": {"metrics": got_metrics, "inputs_differ": True, "mutation_diff": diff},
            "exp": {"metrics": exp_metrics},
        }
    )


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
def test_ag524_h2_regression_single_detach_and_new_id(request, cross: bool):
    req, plan = _delayed_cancel(13, cross)
    prior = _first_owner(req, plan).with_action_fx_basis((req,))
    root = receipt_successor(prior, req, opening=13, horizon=35)
    data = root.financial
    orig = req.financial.order_bundle
    sched = orig.scheduled_commands[0]
    cmd = replace(sched.command, command_id=77, order_id=77, task_id=77, demand_count=1)
    sched = replace(sched, command=cmd, event_id=177, source_id=177, economic_at=26, available_at=26, received_at=26)
    tmpl = orig.recorded_reports[0]
    op = replace(tmpl.operation, operation_id=277, source_event_id=277, correlation_id=77, economic_at=28, available_at=28)
    fill = replace(tmpl, event_id=377, source_id=377, order_id=77, report_id=477, fill_id=477, economic_at=28, available_at=28, received_at=30, operation=op)
    opened = replace(req.financial.operations[0], operation_id=70, source_event_id=70, payload=(0, 0, 1), economic_at=25, available_at=25)
    cur = replace(root, financial=replace(data, operations=(opened,), order_bundle=replace(data.order_bundle, scheduled_commands=(sched,), recorded_reports=(fill,))))
    with NativeFinancialStreamSessionV2(cur, **config(prior, plan)) as owner:
        views = _client_views(owner)
        assert any(r[1:4] == (77, "Filled", 30) for r in views[30][2])
        res = owner.result(finalize=True).with_action_fx_basis((cur,))
    got_metrics = _metrics(res.closed_outcomes()["closed_action"])
    assert got_metrics == [2, 14, 8, 0.5]
    _record(
        {
            "round": "AG524",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"cross": cross, "new_order_id": 77},
            "clock": {"fill_recv": 30},
            "currency": "minor_units_int",
            "got": {"metrics": got_metrics},
            "exp": {"metrics": [2, 14, 8, 0.5]},
        }
    )


@pytest.mark.parametrize("guard", ["archived_order_id", "changed_price_quantum", "tampered_body"])
def test_ag524_h3_guard_identity_and_integrity(request, guard: str):
    req, plan = _delayed_cancel(13, False)
    prior = _first_owner(req, plan).with_action_fx_basis((req,))
    if guard == "archived_order_id":
        root = receipt_successor(prior, req, opening=13, horizon=35)
        data = root.financial
        sched = req.financial.order_bundle.scheduled_commands[0]
        sched = replace(sched, command=replace(sched.command, command_id=77, order_id=10, task_id=77, demand_count=1), event_id=177, source_id=177, economic_at=26, available_at=26, received_at=26)
        cur = replace(root, financial=replace(data, order_bundle=replace(data.order_bundle, scheduled_commands=(sched,))))
        with NativeFinancialStreamSessionV2(cur, **config(prior, plan)) as owner:
            with pytest.raises(ValueError, match="imported terminal order ID is already owned") as exc:
                _client_views(owner)
    elif guard == "changed_price_quantum":
        root = receipt_successor(prior, req, opening=13, horizon=35)
        bundle = root.financial.order_bundle
        inst, = bundle.instruments
        wrong = replace(root, financial=replace(root.financial, order_bundle=replace(bundle, instruments=(replace(inst, price_quantum="2"),))))
        with pytest.raises(ValueError, match="terminal order definitions changed") as exc:
            NativeFinancialStreamSessionV2(wrong, **config(prior, plan))
    else:
        prefix = prior.action_prefix_for_import()
        (ident, orig), = prefix.receipts.rows
        pkt = orig.terminal_order_feedback
        altered = replace(pkt, body=pkt.body[:-1] + bytes((pkt.body[-1] ^ 1,)))
        with pytest.raises(ValueError, match="original native segment") as exc:
            replace(prefix, receipts=ImportedActionReceiptsV1(rows=((ident, replace(orig, terminal_order_feedback=altered)),)))
    _record(
        {
            "round": "AG524",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "minor_units_int",
            "got": {"error": str(exc.value)},
            "exp": {"rejected": True},
        }
    )
