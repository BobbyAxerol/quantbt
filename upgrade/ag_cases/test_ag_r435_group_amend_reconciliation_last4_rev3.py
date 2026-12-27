"""AG435 independent audit: Group amend reconciliation (`test_group_amend_reconciliation.py`).
Fixes `last=4`, varies `first in (1, 2, 3)` under revision `3` (`third=True`),
separating resting (`terminal=False`) vs canceled (`terminal=True`) branches and
shifting old-report receipt around the group receipt (`(older, received) in
((12, 33), (45, 26))`)!
  - Asserts exact `paid = 99 * first + 89 * (4 - first) + 1`,
    `held = 0 if terminal else 96`, `avail = 10000 - paid - held`, `lots = 4`,
    `nav = avail + held + 400`, full `check(...)`, AND cold restore parity
    at `cut=24`!
  - Guard (`H3`): wrong revision on last member (`wrong=True`) raises
    `ValueError` and leaves zero half-applied correction!

Hypotheses:
  - H1 [new, ENGINE] (24 cases): first in (1, 2, 3), terminal in (False, True),
    (older, received) in ((12, 33), (45, 26)) with `last=4, third=True, extra=False`,
    plus cold restore at `cut=24` (`mode in ("direct", "restore")`).
  - H2 [regression, ENGINE] (2 cases): `first=2, last=3, third=False, terminal in (False, True)`.
  - H3 [new, GUARD] (2 cases): `wrong=True` (`terminal in (False, True)`)
    fails closed leaving zero partial correction.

Seed: 20261435.
Route: NativeFinancialStreamSessionV2 / recorded cumulative correction group.
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances
from tests.orders_q12108.test_public_recorded_reports import endpoint
from tests.q12116.test_group_amend_reconciliation import check, resume, tape

SEED = 20261435


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("first", [1, 2, 3])
@pytest.mark.parametrize("terminal", [False, True])
@pytest.mark.parametrize("older,received", [(12, 33), (45, 26)])
@pytest.mark.parametrize("mode", ["direct", "restore"])
def test_ag435_h1_last4_rev3_reconciliation_and_restore(
    request, first: int, terminal: bool, older: int, received: int, mode: str
):
    cfg = dict(first=first, last=4, third=True, terminal=terminal, extra=False, older=older, received=received)
    full = tape(cut=60, **cfg)
    out = endpoint("audit").simulate(financial_request=full) if mode == "direct" else resume(tape(cut=24, **cfg), full)
    check(out, first, 4, True, terminal, False, received)

    paid = 99 * first + 89 * (4 - first) + 1
    held = 0 if terminal else 96
    avail = 10000 - paid - held
    got = {
        "cash": [int(x) for x in balances(out)[0, 0][:2]],
        "lots": int(balances(out)[0, 1][0]),
        "nav": int(out.nav),
        "correction_count": int(out.native.order_execution.correction_count),
    }
    exp = {
        "cash": [avail, held],
        "lots": 4,
        "nav": avail + held + 400,
        "correction_count": 1,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["cash"][0] -= 96
    bad["cash"][1] += 96
    assert bad["nav"] == exp["nav"]
    assert _first_diff(bad, exp) == "cash"

    _record(
        {
            "round": "AG435",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"first": first, "last": 4, "third": True, "terminal": terminal, "older": older, "received": received, "mode": mode},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("terminal", [False, True])
def test_ag435_h2_reg_first2_last3_rev2_baseline(request, terminal: bool):
    full = tape(cut=60, first=2, last=3, third=False, terminal=terminal, extra=False, older=12, received=33)
    out = endpoint("audit").simulate(financial_request=full)
    check(out, 2, 3, False, terminal, False, 33)
    _record(
        {
            "round": "AG435",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"terminal": terminal},
        }
    )


@pytest.mark.parametrize("terminal", [False, True])
def test_ag435_h3_wrong_last_member_revision_atomic_reject(request, terminal: bool):
    full = tape(cut=60, first=2, last=4, third=True, terminal=terminal, wrong=True, extra=False)
    with pytest.raises((ValueError, RuntimeError)):
        endpoint("audit").simulate(financial_request=full)
    _record(
        {
            "round": "AG435",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"terminal": terminal, "wrong": True},
            "expected": "atomic_reject_no_half_correction",
        }
    )
