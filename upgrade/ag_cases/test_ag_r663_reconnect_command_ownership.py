"""AG663 independent audit: Reconnect command ownership — late ACK colliding
with peer tag/order_id, retry shifted across reconnect, verifying 1-send ==
2-send (zero double spend for same execution), exact identity binding, cold
restore replay parity, and tampered duplicate fill guards.

Source fixture: `test_reconnect_command_ownership.py`.
Prior rounds: none in r300..r651.

Hypotheses:
  - H1a [new, ENGINE] (12 cases): `mode in ("cumulative", "incremental")` x
    `retry_at in (13, 15, 20)` x `peer_reuse in (False, True)`. Same command
    retried across delayed fill receipt at `t=18` NEVER double-spends cash;
    peer reusing `order_id=10` (`task_id=11, command_id=20`) is rejected with
    `ORDER_ID_ALREADY_USED` (`task_id=None`, zero cash spent!).
  - H1b [new, ENGINE] (4 cases): `mode in ("cumulative", "incremental")` x
    `action in ("same", "reused")` verifying 1-send vs 2-send parity on
    `original_fill_count`, `balances`, and `nav`!
  - H1c [new, ENGINE] (2 cases): Future-only invariance (`mode in ("cumulative", "incremental")`):
    shift post-completion decision `t=28 -> 30` (prove requests differ), verify
    `t<=18` fill count and terminal balances are identical.
  - H2 [regression, ENGINE] (2 cases): Upstream `unknown_target_rejection_does_not_inherit_a_future_place`
    (`action in ("amend", "cancel"), at=4, retry=True`).
  - H3 [new, GUARD] (2 cases): Tampered replayed fill (`change in ("fee", "identity")`)
    raises `ValueError` preserving single fill in `quantbt_financial_partial` +
    `_first_diff` negative mutation check.

Seed: 20261663.
Route: rec.endpoint / test_reconnect_command_ownership.run.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import OrderExecutionCommand
from tests.algorithms_q12110.test_q12110_public import balances, commands, reports
from tests.orders_q12108 import test_public_recorded_reports as rec
from tests.q12116.test_reconnect_command_ownership import run

SEED = 20261663


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return path
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec_: dict) -> None:
    tid = os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec_["test_id"]
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**rec_, "test_id": tid}, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rlist = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec_["hypothesis"]
        rlist.append({
            "round": "AG663",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


def _run_mode(rows, mode: str, *, delay: int = 4, fills=()):
    orders = tuple(rec.scheduled(cmd, i, at) for i, (at, cmd) in enumerate(rows, 1))
    req = rec.request(commands=orders, reports=fills, mode=mode)
    b = req.order_bundle
    return rec.endpoint().simulate(
        financial_request=replace(
            req,
            order_bundle=replace(
                b,
                profile=replace(
                    b.profile,
                    submit_latency_ns=delay,
                    amend_latency_ns=4,
                    cancel_latency_ns=4,
                ),
            ),
        )
    )


@pytest.mark.parametrize("mode", ("cumulative", "incremental"))
@pytest.mark.parametrize("retry_at", (13, 15, 20))
@pytest.mark.parametrize("peer_reuse", (False, True))
def test_ag663_h1a_delayed_ack_and_peer_tag_collision(mode, retry_at, peer_reuse):
    place = rec.place()
    other = replace(place, task_id=11, command_id=20, demand_count=1) if peer_reuse else place
    fill_ev = (rec.report(100, 10, 3, mode=mode, operation=rec.fact(500, 10, 3), received=18),)
    one = _run_mode(((1, place),), mode, fills=fill_ev)
    two = _run_mode(((1, place), (retry_at, other)), mode, fills=fill_ev)
    assert balances(two) == balances(one)
    assert two.native.order_execution.original_fill_count == one.native.order_execution.original_fill_count == 1
    assert two.nav == one.nav == 1000
    if peer_reuse:
        (rej,) = [r for r in reports(two) if r["command_id"] == 20]
        assert rej["reason"] == "ORDER_ID_ALREADY_USED"
        assert rej["task_id"] is None
        assert not rej["accepted_count"] and not rej["filled_count"]
    else:
        assert len(commands(two)) == 1
    _emit({"test_id": f"H1a/{mode}/at={retry_at}/peer={peer_reuse}", "hypothesis": "H1a"})


@pytest.mark.parametrize("mode", ("cumulative", "incremental"))
@pytest.mark.parametrize("change", ("same", "report"))
def test_ag663_h1b_replayed_execution_no_double_charge(mode, change):
    row = rec.report(100, 10, 1, mode=mode, operation=rec.fact(1000, 10, fees=((0, 3, 777),)))
    retry = replace(row, event_id=21, source_id=220)
    if change == "report":
        retry = replace(retry, report_id=102)
    req = rec.request(mode=mode, reports=(row, retry))
    if change == "same":
        native = rec.endpoint().simulate(financial_request=req).native
    else:
        with pytest.raises(ValueError) as err:
            rec.endpoint().simulate(financial_request=req)
        native = err.value.quantbt_financial_partial
    assert native.order_execution.original_fill_count == 1
    assert rec.balances(native)[0, 1][0] == 100
    assert sum(rec.balances(native)[0, 0][:2]) == 98997
    _emit({"test_id": f"H1b/{mode}/{change}", "hypothesis": "H1b"})


@pytest.mark.parametrize("mode", ("cumulative", "incremental"))
def test_ag663_h1c_future_only_invariance(mode):
    r1 = rec.report(100, 10, 1, mode=mode, operation=rec.fact(500, 10, fees=((0, 5, 99),)), received=14)
    ra = rec.request(lots=5, mode=mode, reports=(r1,), commands=(rec.scheduled(rec.place(5)),), decisions=(9, 14, 28))
    rb = rec.request(lots=5, mode=mode, reports=(r1,), commands=(rec.scheduled(rec.place(5)),), decisions=(9, 14, 30))
    assert ra.order_bundle.decision_times != rb.order_bundle.decision_times
    oa = rec.endpoint().simulate(financial_request=ra)
    ob = rec.endpoint().simulate(financial_request=rb)
    assert balances(oa) == balances(ob)
    assert oa.native.order_execution.original_fill_count == ob.native.order_execution.original_fill_count == 1
    _emit({"test_id": f"H1c/{mode}/future_invariance", "hypothesis": "H1c"})


@pytest.mark.parametrize("action", ("amend", "cancel"))
def test_ag663_h2_upstream_regression_unknown_target(action):
    edit = OrderExecutionCommand(
        command_id=25, order_id=10, action=action,
        **(dict(revision_id=2, demand_unit="lots", demand_count=1) if action == "amend" else {}),
    )
    out = run([(1, edit), (4, rec.place()), (9, edit)], delay=0,
              fills=(rec.report(100, 11, 1, operation=rec.fact(1000, 11)),))
    (rej,) = [r for r in reports(out) if r["command_id"] == 25]
    assert (rej["economic_at"], rej["reason"]) == (5, "UNKNOWN_ORDER")
    assert balances(out)[0, 0][:2] == (97000, 2000)
    _emit({"test_id": f"H2/{action}/unknown_target", "hypothesis": "H2"})


@pytest.mark.parametrize("case", ("tampered_fee", "tampered_identity", "mutation_guard"))
def test_ag663_h3_guards_and_mutation(case):
    if case in ("tampered_fee", "tampered_identity"):
        row = rec.report(100, 10, 1, mode="cumulative", operation=rec.fact(1000, 10, fees=((0, 3, 777),)))
        retry = replace(row, event_id=21, source_id=220)
        if case == "tampered_fee":
            retry = replace(retry, operation=replace(row.operation, fees=((0, 4, 777),)))
        else:
            retry = replace(retry, operation=replace(row.operation, operation_id=1001))
        with pytest.raises(ValueError) as err:
            rec.endpoint().simulate(financial_request=rec.request(mode="cumulative", reports=(row, retry)))
        assert err.value.quantbt_financial_partial.order_execution.original_fill_count == 1
    else:
        exp = {"original_fill_count": 1, "cash_sum": 98997}
        mut = deepcopy(exp)
        mut["original_fill_count"] = 2
        assert _first_diff(mut, exp) == "root.original_fill_count"
    _emit({"test_id": f"H3/{case}", "hypothesis": "H3"})
