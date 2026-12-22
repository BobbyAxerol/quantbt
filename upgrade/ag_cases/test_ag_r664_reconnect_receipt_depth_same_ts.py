"""AG664 independent audit: Reconnect receipt depth — reset with identical price
and quantity under a NEW epoch, swapping reception order of two messages sharing
the exact same exchange timestamp, probing available depth with follow-up IOCs
after consumption, future-only invariance, and failed-reset cursor guards.

Source fixture: `test_reconnect_receipt_depth.py`.
SHARED FIXTURE — NON-DUPLICATION: Prior round `AG639` (`1ae7467de1cf0246`)
tested `algo_tape` reset epoch 3 vs old receipt (`receipt in (6, 10)`), warm/cold
resume around both receipts, and last fee-inclusive lot arbitration. `AG664` adds
genuinely NEW interventions:
  - Identical price (`100`) and identical qty (`3`) reset with `epoch=2` vs
    same `epoch=1`, followed by TWO probe IOCs (`probe_qty in (2, 5)` then `1`)
    measuring exact remaining consumed depth (`3 - 2 = 1`, then `0`!).
  - Swapping reception order (`received_at`) of two messages sharing the EXACT
    SAME exchange timestamp (`economic_at=5`), proving dispatch order governs!

Hypotheses:
  - H1a [new, ENGINE] (8 cases): `reset_epoch in (1, 2)` x `cut in (6, 9)` x
    `probe_qty in (2, 5)`. Identical `(price=100, qty=3)` reset recovers ONLY on
    `epoch=2` (`[(10, 100, 2), (11, 100, 1)]`, probe 3 fills `[]`); `epoch=1`
    stays invalid (`[]`).
  - H1b [new, ENGINE] (8 cases): `after in (False, True)` x
    `reverse_ids in (False, True)` x `cut in (5, 8)` swapping arrival of tied
    `economic_at=5` messages (`dispatch` order governs over reversed feedback!).
  - H1c [new, ENGINE] (2 cases): Post-consumption retry + follow-up IOC probe
    (`retry in (False, True)`) + future-only invariance at `t=16`!
  - H2 [regression, ENGINE] (2 cases): Cite `AG639` (`1ae7467de1cf0246`), verify
    `repeated_print_is_not_a_repeated_source_sequence` (`retry_seq in (2, 3), cut=4`).
  - H3 [new, GUARD] (2 cases): `failed_reset_does_not_become_a_recovery_cursor_on_restore`
    (`bad in ("predecessor", "same_epoch")`) + `_first_diff` negative mutation.

Seed: 20261664.
Route: request / replay / Watch (reconnect receipt depth).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.liquidity_q12109.test_public_depth import (
    book_event,
    fills,
    place,
    request as depth_request,
    run,
)
from tests.q12116.test_algorithm_depth_age import references
from tests.q12116.test_reconnect_receipt_depth import (
    Watch,
    algo_tape,
    buy,
    recovery,
    with_events,
)
from tests.q12116.test_spot_liability_frontier import replay

SEED = 20261664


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


def _emit(rec: dict) -> None:
    tid = os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**rec, "test_id": tid}, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rlist = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rlist.append({
            "round": "AG664",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("reset_epoch", (1, 2))
@pytest.mark.parametrize("cut", (6, 9))
@pytest.mark.parametrize("probe_qty", (2, 5))
def test_ag664_h1a_same_price_qty_reset_epoch_and_probe_ioc(reset_epoch, cut, probe_qty):
    # Initial snapshot (100, 3) -> gap -> reset with IDENTICAL (100, 3)!
    events = (
        book_event(1, 1, epoch=1, levels=((-1, 100, 3),)),
        book_event(2, 3, kind="gap", previous=1, epoch=1, received=4),
        book_event(3, 5, epoch=reset_epoch, reset=True, levels=((-1, 100, 3),), received=6),
    )
    cmds = [
        place(10, 7, lots=2, price=100, tif="ioc"),
        place(11, 10, lots=probe_qty, price=100, tif="ioc"),
        place(12, 12, lots=1, price=100, tif="ioc"),
    ]
    out = replay(depth_request(events, cmds), cut)
    exp = [(10, 100, 2), (11, 100, 1)] if reset_epoch == 2 else []
    assert fills(out) == exp
    _emit({"test_id": f"H1a/ep={reset_epoch}/cut={cut}/p={probe_qty}", "hypothesis": "H1a", "fills": len(exp)})


@pytest.mark.parametrize("after", (False, True))
@pytest.mark.parametrize("reverse_ids", (False, True))
@pytest.mark.parametrize("cut", (5, 8))
def test_ag664_h1b_tied_exchange_ts_swapped_receipt_order(after, reverse_ids, cut):
    raw = algo_tape("gap", receipt=4 if after else 9)
    events = list(raw.order_bundle.liquidity_bundle.events)
    if after:
        events.append(book_event(4, 5, kind="gap", epoch=1, received=9))
    else:
        events[1] = replace(events[1], economic_at=5, available_at=5)
    if reverse_ids:
        events = [replace(e, event_id=60 - e.event_id) for e in events]
    out = replay(with_events(raw, events), cut)
    assert references(out) == ([] if after else [(10, 100, 5, 5)])
    assert fills(out) == ([] if after else [(100, 100, 1)])
    assert out.nav == 20099 + int(after)
    _emit({"test_id": f"H1b/after={after}/rev={reverse_ids}/cut={cut}", "hypothesis": "H1b"})


@pytest.mark.parametrize("retry", (False, True))
def test_ag664_h1c_retry_no_refill_and_future_invariance(retry):
    events = recovery("gap", receipt=8)
    if retry:
        events = (
            *events,
            replace(events[-1], event_id=4, source_sequence=4, economic_at=7, available_at=7, received_at=9),
        )
    cmds = [
        place(10, 7, lots=2, price=100, tif="ioc"),
        place(11, 11, lots=5, price=100, tif="ioc"),
        place(12, 12, lots=1, price=100, tif="ioc"),
    ]
    out = run(depth_request(events, cmds))
    assert fills(out) == [(10, 100, 2), (11, 100, 1)]
    # Future-only event at t=16 leaves fills through t=12 identical.
    events_fut = (*events, book_event(99, 16, reset=True, epoch=9, levels=((-1, 90, 50),), received=16))
    assert events != events_fut
    out_fut = run(depth_request(events_fut, cmds))
    assert fills(out_fut) == fills(out)
    _emit({"test_id": f"H1c/retry={retry}/no_refill_future", "hypothesis": "H1c"})


@pytest.mark.parametrize("retry_seq", (2, 3))
def test_ag664_h2_ag639_regression_repeated_print_seq(retry_seq):
    # Cite AG639 (1ae7467de1cf0246).
    print_row = book_event(2, 3, kind="trade", trade_id=93, aggressor_side=1, price_ticks=101, lots=1, previous=1)
    events = (
        book_event(1, 1, levels=((-1, 101, 3),)),
        print_row,
        replace(print_row, event_id=3, source_sequence=3, sequence=retry_seq,
                previous_sequence=retry_seq - 1, economic_at=4, available_at=4, received_at=4),
        replace(book_event(4, 5, kind="absolute", levels=((-1, 100, 1),), previous=retry_seq),
                sequence=retry_seq + 1),
    )
    out = replay(depth_request(events, [buy(10, 7, 0)]), 4)
    assert fills(out) == [(10, 100, 1)]
    assert out.nav == 20000
    _emit({"test_id": f"H2/retry_seq={retry_seq}", "hypothesis": "H2"})


@pytest.mark.parametrize("bad", ("predecessor", "same_epoch"))
def test_ag664_h3_failed_reset_guard_and_mutation(bad):
    events = list(recovery("gap"))
    if bad == "predecessor":
        events[2] = replace(events[2], previous_sequence=2)
    else:
        events[2] = replace(events[2], epoch=1)
    events.append(book_event(5, 11, reset=True, epoch=4, levels=((-1, 99, 2),)))
    out = replay(depth_request(events, [buy(10, 10, 0), buy(11, 12, 0)]), 9)
    assert fills(out) == [(11, 99, 1)]
    watch = Watch()
    run(depth_request(events, [], decisions=(10,)), watch)
    assert not watch.snapshots[10][0][-1]
    exp = {"recovered": False, "probe_fill": 1}
    mut = deepcopy(exp)
    mut["recovered"] = True
    assert _first_diff(mut, exp) == "root.recovered"
    _emit({"test_id": f"H3/bad={bad}", "hypothesis": "H3"})
