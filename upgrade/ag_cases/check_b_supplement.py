"""Validate supplemental AG receipts against their installed artifact pins."""

from hashlib import sha256
import json
from pathlib import Path
from xml.etree import ElementTree

from check_ready import PIN, require


# Regression labels are checked against the exact sealed test IDs.
CONTROLS = {
    589: (36, "h2_regression_market_replace_baseline", (2, 3)),
    592: (18, "h2_regression_unsplit_shrink", (401, 481)),
    596: (22, "h2_regression_depth0_no_funding_retries", (0, 7)),
    599: (22, "h2_regression_baseline_f1_3_f2_2", ("incremental", "cumulative")),
    567: (28, "h2_regression_deadline90_fills_all", (-1, 1)),
    571: (47, "", ()),
    574: (31, "h2_regression_baseline_lat4", ("amend", "cancel")),
    582: (32, "h2_regression_growth_moves_sale_behind_peer", ("shrink", "reject")),
    584: (
        30,
        "h2_inherited_quantity_authority_regression",
        ("WORKING-True", "REJECTED-False"),
    ),
}


def check(root: Path, number: int, manifest_hash: str):
    """The supplement has a distinct wire label and no runtime commit in origin.json."""
    label = f"AG{number}-B"
    root = root.resolve()
    directory = root / f".maturin/ag-audit/r{number}b/attempt-001"
    manifest = (directory / "sha256sums.txt").read_bytes()
    require(sha256(manifest).hexdigest() == manifest_hash, "supplement manifest")
    sealed = {}
    for line in manifest.decode().splitlines():
        expected, name = line.split(maxsplit=1)
        path = directory / name
        require(path.resolve().is_relative_to(directory) and name not in sealed, "path")
        content = path.read_bytes()
        require(sha256(content).hexdigest() == expected, name)
        sealed[name] = content
    pin = json.loads(PIN.read_bytes())["pin"]
    header, summary = (
        json.loads(sealed[f"{name}.json"]) for name in ("origin", "trace")
    )
    require(header["round"] == summary["round"] == label, "supplement ID")
    require(header["attempt"] == summary["attempt"] == 1, "attempt")
    (source,) = (root / "tests/q12116").glob(f"test_ag_r{number}b_*.py")
    code = source.read_bytes()
    digest = sha256(code).hexdigest()
    require(header["test_file_sha256"] == digest, "source")
    results = {}
    for role in ("direct", "rebuilt"):
        stem = header[f"{role}_stem"]
        row = summary[role]
        prefix = f"ag{number}b-a535-{role}-v"
        require(stem == row["stem"] and stem.removeprefix(prefix).isdigit(), "stem")
        require(row["test_sha256"] == digest, "summary source")
        require(sealed[f"test_copy/{stem}__{source.name}"] == code, "snapshot")
        status = json.loads(sealed[f"{stem}.exit"])
        origin = json.loads(sealed[f"runtime_origins-{stem}.json"])
        trace = json.loads(sealed[f"call_trace-{stem}.json"])
        for rec in (status, origin, trace):
            require((rec["stem"], rec["role"]) == (stem, role), "identity")
            require(
                rec["test_copy_sha256"] == rec["test_file_sha256"] == digest, "copy"
            )
        require(status["exit_code"] == 0 and origin["test_file"] == str(source), "exit")
        target = Path(origin["target_dir"])
        require(
            target.name == role
            and target.resolve().is_relative_to(directory.parents[1]),
            "target",
        )
        require(
            origin["quantbt_file"]
            == status["quantbt_file"]
            == str(target / "quantbt/__init__.py"),
            "core",
        )
        require(
            Path(origin["native_so_file"]).parent == target / "_quantbt_native",
            "native",
        )
        require(
            Path(status["native_file"]) == target / "_quantbt_native/__init__.py",
            "native module",
        )
        for key, original, final in (
            ("elf_sha256", "native_elf_sha256", "elf_sha256"),
            ("core_wheel_sha256", "expected_core_wheel_sha256", "core_whl_sha256"),
            (
                "native_wheel_sha256",
                "expected_native_wheel_sha256",
                "native_whl_sha256",
            ),
        ):
            require(pin[key] == origin[original] == status[final], key)
        require(
            trace["counts"] == status["call_counts"]
            and sum(trace["counts"].values()) == row["calls"],
            "calls",
        )
        cases = list(ElementTree.fromstring(sealed[f"{stem}.xml"]).iter("testcase"))
        ids = {
            t.get("classname").replace(".", "/") + ".py::" + t.get("name")
            for t in cases
        }
        require(cases and all(not len(t) for t in cases), "JUnit status")
        require(
            all(k.startswith(f"tests/q12116/{source.name}::") for k in ids),
            "JUnit source",
        )
        data = sealed[f"workload_receipts-{stem}.json"]
        records = json.loads(data)
        require(len(cases) == len(ids) == len(records) == row["count"], "case count")
        require({r["test_id"] for r in records} == ids, "workload IDs")
        regressions = set()
        if number in CONTROLS:
            size, case, params = CONTROLS[number]
            regressions = {
                f"tests/q12116/{source.name}::test_ag{number}b_{case}[{param}]"
                for param in params
            }
            require(len(records) == size and regressions <= ids, "supplement controls")
        require(
            all(
                r["round"] == label
                and r["kind"]
                == ("regression" if r["test_id"] in regressions else "new")
                for r in records
            ),
            "labels",
        )
        results[role] = data, trace["counts"]
    require(results["direct"] == results["rebuilt"], "role divergence")
    return (
        code,
        data,
        dict(
            round=label,
            source=source.name,
            source_sha256=digest,
            manifest=manifest_hash,
            workload=sha256(data).hexdigest(),
            entries=len(sealed),
            count=len(ids),
            calls=trace["counts"],
            stems=[summary[r]["stem"] for r in results],
        ),
    )


def review(label, records):
    """Calculate fill rows, holds and wallet balances from the fixture inputs."""
    cases = set()
    for row in records:
        p = row["params"]
        cases.add(tuple(sorted(p.items())))
        evidence = row["branch_evidence"]
        require(row["round"] == label and row["exits"] == [], "supplement scope")
        if label == "AG538-B":
            levels = [2, p["lvl2_vol"]]
            demand = p["fok_demand"]
            success = sum(levels) >= demand
            orders = [(10, 13), (12, 14)] if success else [(12, 14)]
            expected = []
            cash = 20000
            for order, at in orders:
                left = demand
                for j, px in enumerate((101, 102)):
                    q = min(levels[j], left)
                    if q:
                        expected.append([order, px, q, at])
                        levels[j] -= q
                        cash -= px * q
                        left -= q
            lots = sum(r[2] for r in expected)
            require(not any(levels), "IOC residual")
            require(
                row["got"]
                == dict(
                    fills=expected,
                    cash_avail=cash,
                    cash_res=0,
                    base_lots=lots,
                    nav=cash + 100 * lots,
                    term_reserve_posting=0,
                ),
                "depth accounting",
            )
            actual = [
                [
                    r["order_id"],
                    r["price_ticks"],
                    r["fill_delta_lots"],
                    r["economic_at"],
                ]
                for r in row["fills"]
            ]
            require(
                actual == expected
                and all(r["received_at"] == r["economic_at"] for r in row["fills"]),
                "fill rows",
            )
            cancels = [(r["order_id"], r["reason"]) for r in evidence["cancels"]]
            if not success:
                require(cancels == [(10, "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY")], "FOK")
            elif lots == demand:
                require(
                    cancels == [(12, "NO_ELIGIBLE_IMMEDIATE_LIQUIDITY")], "empty IOC"
                )
            else:
                require(not cancels, "residual IOC")
            hold = 102 * demand
            require(
                evidence["reserve_history"]
                == [
                    dict(econ=at, avail=at, before=b, after=a)
                    for at in (13, 14)
                    for b, a in ((0, hold), (hold, 0))
                ],
                "reserve transitions",
            )
        elif label == "AG543-B":
            require(
                row["fills"] == [["a", 10, 2], ["b", 20, -3]], "credit prerequisites"
            )
            require(
                [(r["net_sym0"], r["net_sym1"]) for r in evidence["net_trace"]]
                == [(2, 0), (2, -3)],
                "net inventory",
            )
            cash = p["credit"] + 1
            mark = 110 if p.get("ma", 24) < 25 else 100
            fx = 3 if p.get("fa", 24) < 25 else 2
            nav = cash + (67 + 2 * (mark - 100)) * fx
            first = 5 * (nav - 2) >= 2 * mark * fx + 500
            second = p.get("with_40", True) and 5 * (nav - 4) >= 2 * mark * fx + 700
            reduced = p.get("amend_at") == 32 and p["fx_refreshed"]
            held = 4 * first - 2 * reduced
            answer = dict(r30_first="Accepted" if first else "Rejected")
            if p.get("ma") != 26:
                answer["r40_first"] = (
                    ("Accepted" if second else "Rejected")
                    if p.get("with_40", True)
                    else "NONE"
                )
                held += 4 * second
            require(
                row["got"] == dict(answer, w00_res=held, w00_avail=cash - held),
                "credit and holds",
            )
        else:
            raise ValueError(label)
    require(
        len(cases) == len(records) == {"AG538-B": 3, "AG543-B": 48}[label],
        "unique inputs",
    )
    return len(cases)
