"""Explain two failed AG attempts without importing tests or promoting their status."""

from ast import literal_eval
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_ready import PIN, require


def trailing(side, clip, move, sign, *, mark=100):
    # AG380 trial: mark and fixing reference are both 100. Observe in
    # distance from entry, so either side trails from the running maximum.
    peak = 0
    trigger = None
    for t, offset in (
        (5, 0),
        (6, 10),
        (7, 22),
        (8, 18),
        (9, move),
        (11, 23),
        (13, 19),
        (17, 20),
    ):
        peak = max(peak, offset)
        if peak - offset >= 5:
            trigger = t
            break
    fills = [[4, 7, 5, 100]]
    inventory = side * 5
    bill = -inventory * sign
    cash = 20_000 + bill
    for t, depth, offset in ((7, 5, 21), (14, clip, 12), (20, 5, -7)):
        if trigger is None or t <= trigger or not inventory:
            continue
        size = min(depth, abs(inventory))
        price = 100 + side * offset
        fills.append([t, t + 3, size, price])
        cash += size * (price - 100) * side
        inventory -= size * side
    nav = cash + inventory * (mark - fills[0][3])
    return dict(
        funding_amount=bill, fills=fills, nav_exact=str(nav), cold_matches_direct=True
    )


def inspect(root, number, role):
    folder = root / f".maturin/ag-audit/r{number}/attempt-001"
    stem = f"ag{number}-a535-{role}-v1"
    origin = json.loads((folder / f"runtime_origins-{stem}.json").read_bytes())
    trace = json.loads((folder / f"call_trace-{stem}.json").read_bytes())
    ex = json.loads((folder / f"{stem}.exit").read_bytes())
    require(ex["exit_code"] == 1, "original failure")
    (copy,) = (folder / "test_copy").glob(f"{stem}__*.py")
    source = sha256(copy.read_bytes()).hexdigest()
    for record in (origin, trace, ex):
        require(record["role"] == role and record["stem"] == stem, "identity")
        require(
            source == record["test_file_sha256"] == record["test_copy_sha256"],
            "test copy",
        )
    pin = json.loads(PIN.read_bytes())["pin"]
    for key, actual, expected in (
        ("elf_sha256", "native_elf_sha256", "elf_sha256"),
        ("core_wheel_sha256", "expected_core_wheel_sha256", "core_whl_sha256"),
        ("native_wheel_sha256", "expected_native_wheel_sha256", "native_whl_sha256"),
    ):
        require(origin[actual] == ex[expected] == pin[key], key)
    require(ex["call_counts"] == trace["counts"], "call trace")
    target = Path(origin["target_dir"])
    require(
        target.name == role
        and target.resolve().is_relative_to(root / ".maturin/ag-audit"),
        "target",
    )
    require(
        Path(origin["quantbt_file"]) == target / "quantbt/__init__.py", "core location"
    )
    require(
        Path(origin["native_so_file"]).parent == target / "_quantbt_native",
        "native location",
    )
    packet = (folder / f"workload_receipts-{stem}.json").read_bytes()
    rows = json.loads(packet)
    recorded = {row["test_id"]: row for row in rows}
    require(len(recorded) == len(rows), "duplicate workload")
    xml = (folder / f"{stem}.xml").read_bytes()
    tests = list(ET.fromstring(xml).iter("testcase"))
    observed = {}
    passed = set()
    ids = set()
    failed = set()
    for test in tests:
        name = test.get("name")
        node = test.get("classname").replace(".", "/") + ".py::" + name
        require(
            node not in ids
            and node.startswith("tests/q12116/" + copy.name.split("__", 1)[1] + "::"),
            "ID",
        )
        ids.add(node)
        if not len(test):
            passed.add(node)
            if number == 380 and "_h1_" in name:
                observed[name] = recorded[node]["got"]
            continue
        require(len(test) == 1 and test[0].tag == "failure", "status")
        failed.add(node)
        text = test[0].text
        if number == 378:
            require(
                "in _three_bar_case" in text
                and "fin.risk_request.frame" in text
                and "AttributeError: 'NoneType' object has no attribute 'frame'"
                in text,
                "spot",
            )
        else:
            require(
                "_h1_" in name and "where 'nav_exact' = _first_diff(" in text,
                "NAV diagnostic",
            )
            args = text.split("where 'nav_exact' = _first_diff(", 1)[1].strip()
            actual, expected = literal_eval("(" + args)
            require(
                expected == dict(actual, nav_exact=str(int(actual["nav_exact"]) + 100)),
                "mark-only delta",
            )
            observed[name] = actual
    require(recorded.keys() == passed, "workload correspondence")
    require(
        (len(failed), len(passed), trace["counts"]["simulate"])
        == ((18, 4, 4) if number == 378 else (16, 22, 38)),
        "case volume",
    )
    if number == 380:
        grid = {}
        for cut, clip, move, sign, side in product(
            (10, 13), (1, 4), (17, 18), (-1, 1), (-1, 1)
        ):
            rate = "0.01" if sign == 1 else "-0.01"
            name = f"test_ag380_h1_rate_sign_flip_and_post_fixing_restore[{cut}-{clip}-{move}-{rate}-{side}]"
            grid[name] = trailing(side, clip, move, sign)
            last = trailing(side, clip, move, sign, mark=100 + side * 20)
            require(
                int(last["nav_exact"]) - int(grid[name]["nav_exact"])
                == (100 if move == 18 else 0),
                "mark sensitivity",
            )
            require(
                any(test.endswith("::" + name) for test in failed) == (move == 18),
                "failed branch",
            )
        require(observed == grid, "full independent grid")
    return dict(
        source=source,
        junit=sha256(xml).hexdigest(),
        packet=sha256(packet).hexdigest(),
        failures=len(failed),
        passes=len(passed),
        reconstructed=len(observed),
    )


def main(root):
    out = {"status": "FAILED_ORIGINAL_ATTEMPTS_DIAGNOSTIC_ONLY", "rounds": {}}
    for n in (378, 380):
        roles = {r: inspect(root.resolve(), n, r) for r in ("direct", "rebuilt")}
        for key in ("source", "packet"):
            require(roles["direct"][key] == roles["rebuilt"][key], key)
        out["rounds"][str(n)] = roles
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
