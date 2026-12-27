"""Reconcile sealed AG346–349 observations offline, independently of exp."""

from collections import Counter
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_ready import check, require


# Coverage comes from actual dimensions of the supplied H1 fixtures.
CANDLES = dict(clock=("V4", "V5"), backend=("python", "rust"), side=(-1, 1))
AXES = {
    346: dict(**CANDLES, edit=((3, "X"), (3, "Y"), (4, "X"))),
    347: dict(oco=("trigger", "fill"), late=(1, 2), feedback=(0, 2, 6), cut=(21, 26)),
    348: dict(runtime=("rust", "reference", "numba"), path=("OHLC", "OLHC"),
              side=(-1, 1), pre_extreme=(110, 114)),
    349: dict(**CANDLES, wave1=(1, 3, 5)),
}


def check_economics(number, params, got):
    if number == 347:
        # No fill sequence in this receipt. The declared exit pair is
        # +10/-10 per lot, with a fixed charge of one per actual fill.
        opened, tp, stopped = got["entry_lots"], got["tp_lots"], got["stop_lots"]
        require(opened == 10 + params["late"] and tp == 4, "parent/TP")
        require(tp + stopped == opened and got["base_held"] == 0, "inventory")
        require(4 <= got["fill_count"] <= 6, "fill count range")
        require(got["nav"] + got["fill_count"] == 20000 + 10 * (tp - stopped), "NAV")
        return

    side = params["side"]
    rows = got["fills"]
    if number == 348:
        early = params["pre_extreme"] - 5 >= 109
        close = 100 + (9 if early else 10) * side
        require(rows == [[4 * side, 100], [-4 * side, close],
                         [-2 * side, 100 + 10 * side], [2 * side, 100 + 10 * side]],
                "trailing reversal")
        require(got["positions"] == [0, 4 * side, 0 if early else 4 * side, -2 * side, 0],
                "trailing position path")
        signed = rows
    else:
        # These two captures store absolute quantities. Infer side only
        # from the predeclared entry/exit roles in these flat cycles.
        entries = 1 if number == 346 else 2
        require(rows[0] == ["base", 5, 100], "base entry")
        require(all(q > 0 and price > 0 for _, q, price in rows), "positive fills")
        if number == 346:
            revised = params["edit"] == (3, "X") and params["clock"] == "V4"
            require(len(rows) == 3 and rows[1][0].endswith("-tp"), "first exit")
            require(rows[1][1:] == [2, 100 + side * 10], "partial TP")
            require(rows[2][0].endswith("-tp" if revised else "-sl"), "exit role")
            require(rows[2][1:] == [3, 100 + (4 * side if revised else 0)], "exit fill")
        else:
            owners = got["owners"]
            require(rows[1] == ["peer", 2, 100] and owners[:2] == ["alpha", "beta"], "peer")
            require(rows[2][1:] == [1, 100 - 7 * side], "gap")
            require(all(px == 100 + 15 * side for _, _, px in rows[3:]), "recovery")
            held = {"alpha": 5, "beta": 2}
            for owner, (order, qty, _) in list(zip(owners, rows, strict=True))[2:]:
                require(owner in held, "unknown owner")
                require(order.endswith("-sl" if owner == "alpha" else "-tp"), "owner exit")
                require(owner == "alpha" or held["alpha"] == 0, "stop priority")
                held[owner] -= qty
                require(held[owner] >= 0, "owner overdraw")
            require(not any(held.values()), "owner residual")
            require(rows[3][1] == min(4, params["wave1"]), "first wave")
        require(got["final_pos"] == 0, "terminal position")
        signed = [(qty * (side if i < entries else -side), price)
                  for i, (_, qty, price) in enumerate(rows)]

    cash, lots, fees = Fraction(1000), Fraction(0), Fraction(0)
    for qty, price in signed:
        flow = Fraction(qty) * Fraction(price)
        lots += Fraction(qty)
        fees += abs(flow) / 256
        cash -= flow
    require(lots == 0, "lot conservation")
    require(fees == got["fees"], "fees")
    require(cash - fees == got["equity"], "terminal equity")


def negative_control(number, params, actual):
    """Corrupt one recorded field while preserving the other observations."""
    changed = deepcopy(actual)
    if number == 346:
        changed["fees"] += 1 / 256
    elif number == 347:
        changed["stop_lots"] -= 1
    elif number == 348:
        changed["positions"][2] = 0 if changed["positions"][2] else 4 * params["side"]
    else:
        changed["owners"][2] = "beta"
    try:
        check_economics(number, params, changed)
    except ValueError as error:
        expected = {346: "fees", 347: "inventory", 348: "trailing position path", 349: "owner exit"}
        require(str(error).endswith(": " + expected[number]), "unexpected mutation failure")
        return
    raise ValueError(f"Undetected mutation in AG{number}")


def reconcile(root, number, intake):
    captured = json.loads((intake / f"intake-{number}-{number}.json").read_bytes())
    row, = captured["rows"]
    require(row["round"] == f"AG{number}", "round")
    manifest, = captured["manifests"].values()
    receipt = check(root, number, historical=(manifest, row["test_sha256"]))
    directory = root / ".maturin/ag-audit" / f"r{number}/attempt-001"
    stem = receipt["stems"][0]
    path = directory / f"workload_receipts-{stem}.json"
    payload = path.read_bytes()
    seal = (directory / "sha256sums.txt").read_bytes()
    require(sha256(seal).hexdigest() == manifest, "manifest changed during review")
    digest = sha256(payload).hexdigest()
    require(digest + "  " + path.name in seal.decode().splitlines(),
            "workload digest")
    axes = AXES[number]
    observed = Counter()
    paired = {}
    for row in json.loads(payload):
        if row["kind"] != "new" or row["tag"] != "ENGINE":
            continue
        params = dict(row["params"])
        if number == 346:
            params["edit"] = params.pop("bar"), params.pop("symbol")
        require(params.keys() == axes.keys(), "dimensions")
        observed[tuple(params[k] for k in axes)] += 1
        check_economics(number, params, row["got"])
        negative_control(number, params, row["got"])
        # Backend, restore cut and modeled path should not change the
        # recorded economics of these particular fixtures.
        group = tuple(params[k] for k in axes if k not in {"backend", "cut", "runtime", "path"})
        require(paired.setdefault(group, row["got"]) == row["got"], "paired outcome")
    require(observed == Counter(product(*axes.values())), "incomplete or repeated matrix")
    return dict(
        status=receipt["status"],
        ids=receipt["count"],
        reconciled=len(observed),
        negative_controls=len(observed),
        compared_groups=len(paired),
        source_sha256=receipt["source_sha256"],
        manifest=receipt["manifest"],
        workload=digest,
        stems=receipt["stems"],
    )


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    intake = Path(sys.argv[2])
    results = {f"AG{i}": reconcile(root, i, intake) for i in AXES}
    print(json.dumps(results, indent=2))
