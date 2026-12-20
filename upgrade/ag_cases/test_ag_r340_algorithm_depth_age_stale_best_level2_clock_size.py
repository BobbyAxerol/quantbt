"""AG340 independent audit: Algorithm depth age — level 1 (best) is stale
(`economic_at=3` vs `t=7`, `max_age=3`) while level 2 updates at `available_at=6`.
Changes ONLY unchosen level-1 size (`3` vs `9`) and chosen level-2 clock
(`level2_econ in (3, 6)`), across `side in (1, -1)`, `locus in (client, native)`,
and `received in (6, 8)`. Verifies exact `references`, `fills`, fees,
`algorithms.reasons`, and real-`got` mutation.

Hypotheses:
  - H1 [new, ENGINE] (32 cases): side in (1, -1), locus in (client, native),
    unchosen_size in (3, 9), level2_econ in (3, 6), received in (6, 8).
  - H2 [regression, ENGINE] (4 cases): `test_chase_partial_cancel_or_amend_at_reference_expiry`
    subset (observed in (3, 4), locus in (client, native), cut=8, received=6, cross=False).
  - H3 [new, GUARD] (2 cases): requesting `level=1` when level 1 is stale (`observed=3`)
    despite level 2 updating at `t=6` rejects with `REFERENCE_STALE_OR_UNAVAILABLE`
    (`locus in (client, native)`).

Seed: 20261340.
Route: native Q121 algorithms BBO/chase (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_algorithms import AlgorithmBbo
from tests.algorithms_q12110.test_q12110_public import book, reference, request as algo_request, run, task, template
from tests.liquidity_q12109.test_public_depth import book_event, fills
from tests.q12116.test_algorithm_depth_age import chasing, references
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import restart

SEED = 20261340


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "references", "reasons", "fee_counts"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("locus", ["client", "native"])
@pytest.mark.parametrize("unchosen_size", [3, 9])
@pytest.mark.parametrize("level2_econ", [3, 6])
@pytest.mark.parametrize("received", [6, 8])
def test_ag340_h1_stale_best_level2_clock_and_unchosen_size(
    request, side: int, locus: str, unchosen_size: int, level2_econ: int, received: int
):
    first = replace(
        book(
            1, 5,
            bids=((99, unchosen_size), (98, 3)),
            asks=((100, unchosen_size), (101, 3)),
        ),
        economic_at=3,
    )
    update = replace(
        book_event(
            2, 6, previous=1, kind="absolute",
            levels=((-1, 101, 4), (1, 98, 4)),
            received=received,
        ),
        economic_at=level2_econ,
    )
    spec = task(
        AlgorithmBbo(reference=reference(level=2, maximum_age_ns=3)),
        locus=locus, starts_at=7, submit_at=7,
        place=template(side=side, demand_count=1),
    )
    out = run(algo_request(spec, books=(first, update), base=2))
    renewed = (locus == "native" or received <= 7)
    eff_econ = level2_econ if renewed else 3
    age = 7 - eff_econ
    fresh = age <= 3
    best = 100 if side == 1 else 99
    exp_fills = [[100, best, 1]] if fresh else []
    exp_refs = [[7, best + side, 6 if renewed else 5, age]] if fresh else []
    exp_reasons = ["KNOWN_TARGET_FILLED"] if fresh else ["REFERENCE_STALE_OR_UNAVAILABLE"]
    got = {
        "fills": [list(x) for x in fills(out)],
        "references": [list(x) for x in references(out)],
        "reasons": list(out.native.order_execution.algorithms.reasons),
        "fee_counts": list(out.native.order_execution.report_fee_counts),
    }
    exp = {
        "fills": exp_fills,
        "references": exp_refs,
        "reasons": exp_reasons,
        "fee_counts": [],
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["reasons"] = ["MUTATED"]
    assert _first_diff(bad, exp) == "reasons"

    _record(
        {
            "round": "AG340",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "side": side,
                "locus": locus,
                "unchosen_size": unchosen_size,
                "level2_econ": level2_econ,
                "received": received,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("observed", [3, 4])
@pytest.mark.parametrize("locus", ["client", "native"])
def test_ag340_h2_reg_chase_partial_at_reference_expiry(request, observed: int, locus: str):
    raw = chasing(observed, locus, 6, False)
    full = _audited(raw, 15)
    warm = _simulate(full)
    cold = restart(_audited(raw, 8), full)
    client = locus == "client"
    amend = 7 - observed <= 3
    expected = [(100, 99, 1)]
    if client:
        expected.append((100, 99, 1))
    if amend:
        expected.append((100, 100, 1))
    assert fills(cold) == fills(warm) == expected
    _record(
        {
            "round": "AG340",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"observed": observed, "locus": locus},
        }
    )


@pytest.mark.parametrize("locus", ["client", "native"])
def test_ag340_h3_stale_level1_rejected_despite_fresh_level2(request, locus: str):
    first = replace(
        book(1, 5, bids=((99, 3), (98, 3)), asks=((100, 3), (101, 3))),
        economic_at=3,
    )
    update = book_event(
        2, 6, previous=1, kind="absolute",
        levels=((-1, 101, 4), (1, 98, 4)), received=6,
    )
    spec = task(
        AlgorithmBbo(reference=reference(level=1, maximum_age_ns=3)),
        locus=locus, starts_at=7, submit_at=7,
        place=template(side=1, demand_count=1),
    )
    out = run(algo_request(spec, books=(first, update), base=2))
    assert fills(out) == []
    assert list(out.native.order_execution.algorithms.reasons) == ["REFERENCE_STALE_OR_UNAVAILABLE"]
    _record(
        {
            "round": "AG340",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"locus": locus},
        }
    )
