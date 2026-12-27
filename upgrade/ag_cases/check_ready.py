"""Check a rolling AG handoff against a sealed attempt without importing the supplied code."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import xml.etree.ElementTree as etree

PIN = Path(__file__).with_name("verification-291-295.json")


def require(condition, label):
    if not condition:
        raise ValueError(f"AG evidence mismatch: {label}")


def check_summary_count(summary, expected, junit_digest):
    """Bind both AG trace formats to independently verified workload IDs."""
    declared = [summary[k] for k in ("count", "receipt_count") if k in summary]
    require(
        declared and all(type(n) is int and n == expected for n in declared),
        "summary count",
    )
    if "junit_sha256" in summary:
        require(summary["junit_sha256"] == junit_digest, "summary JUnit digest")
    if "junit" in summary:
        totals = summary["junit"]
        require(
            all(
                type(totals.get(key)) is int and totals[key] == value
                for key, value in (
                    ("tests", expected), ("passed", expected),
                    ("failures", 0), ("errors", 0), ("skipped", 0),
                )
            ) and not totals.get("failed_ids"),
            "summary JUnit totals",
        )


def check_role(directory, source, number, role, version, pin, source_digest):
    stem = f"ag{number}-a535-{role}-v{version}"
    files = {}

    def read(name):
        content = (directory / name).read_bytes()
        files[name] = sha256(content).hexdigest()
        return content

    exit_record = json.loads(read(f"{stem}.exit"))
    require(exit_record["exit_code"] == 0, stem)
    origin = json.loads(read(f"runtime_origins-{stem}.json"))
    trace = json.loads(read(f"call_trace-{stem}.json"))
    digest = sha256(read(f"test_copy/{stem}__{source.name}")).hexdigest()
    require(digest == source_digest, "current source or archived copy")
    for record in (exit_record, origin, trace):
        require((record["stem"], record["role"]) == (stem, role), "stem/role")
    for record in (origin, trace, exit_record):
        require(
            record["test_copy_sha256"] == record["test_file_sha256"] == digest, "source"
        )
    require(origin["test_file"] == str(source), "source path")
    target = Path(origin["target_dir"])
    require(
        target.name == role and target.resolve().is_relative_to(directory.parents[1]),
        "target",
    )
    require(
        Path(origin["quantbt_file"]) == target / "quantbt/__init__.py", "core origin"
    )
    require(
        Path(origin["native_so_file"]).parent == target / "_quantbt_native",
        "native origin",
    )
    for key, original, final in (
        ("elf_sha256", "native_elf_sha256", "elf_sha256"),
        ("core_wheel_sha256", "expected_core_wheel_sha256", "core_whl_sha256"),
        ("native_wheel_sha256", "expected_native_wheel_sha256", "native_whl_sha256"),
    ):
        require(pin[key] == origin[original] == exit_record[final], key)
    require(exit_record["call_counts"] == trace["counts"], "call counts")
    require(exit_record["quantbt_file"] == origin["quantbt_file"], "exit core")
    require(
        exit_record["native_file"] == str(target / "_quantbt_native/__init__.py"),
        "exit native",
    )
    suite = etree.fromstring(read(f"{stem}.xml"))
    tests = list(suite.iter("testcase"))
    require(tests and all(not len(t) for t in tests), "empty, skipped or failed test")
    ids = [
        t.attrib["classname"].replace(".", "/") + ".py::" + t.attrib["name"]
        for t in tests
    ]
    require(
        all(node.startswith(f"tests/q12116/{source.name}::") for node in ids),
        "JUnit module",
    )
    require(len(set(ids)) == len(ids), "duplicate ID")
    rows = json.loads(read(f"workload_receipts-{stem}.json"))
    require(all(r["round"] == f"AG{number}" for r in rows), "round")
    require(Counter(ids) == Counter(r["test_id"] for r in rows), "workload/JUnit IDs")
    return files, (digest, trace["counts"], {r["test_id"]: r for r in rows})


def check(root, number, *, attempt=1, historical=None):
    """By default, bind to the live test. Historical reads require both intake hashes."""
    require(type(attempt) is int and attempt > 0, "attempt")
    root = root.resolve()
    directory = root / f".maturin/ag-audit/r{number}/attempt-{attempt:03d}"
    (source,) = (root / "tests/q12116").glob(f"test_ag_r{number}_*.py")
    manifest = (directory / "sha256sums.txt").read_bytes()
    if historical is None:
        source_digest = sha256(source.read_bytes()).hexdigest()
    else:
        expected_manifest, source_digest = historical
        require(sha256(manifest).hexdigest() == expected_manifest, "historical manifest")
    pin = json.loads(PIN.read_bytes())["pin"]
    header = (directory / "origin.json").read_bytes()
    summary = (directory / "trace.json").read_bytes()
    origin = json.loads(header)
    trace = json.loads(summary)
    require(origin["round"] == trace["round"] == f"AG{number}", "summary round")
    for key in (
        "commit",
        "tree",
        "tools_commit",
        "tools_base",
        "elf_sha256",
        "core_wheel_sha256",
        "native_wheel_sha256",
    ):
        field = "runtime_" + key if key in ("commit", "tree") else key
        require(origin[field] == pin[key], field)
    results = []
    digests = {
        "origin.json": sha256(header).hexdigest(),
        "trace.json": sha256(summary).hexdigest(),
    }
    for role in ("direct", "rebuilt"):
        stem = origin[f"{role}_stem"]
        require(trace[role]["stem"] == stem, "summary stem")
        files, data = check_role(
            directory, source, number, role, int(stem.rsplit("-v", 1)[1]), pin, source_digest
        )
        digest, counts, work = data
        require(
            digest == trace[role]["test_sha256"] == origin["test_file_sha256"],
            "summary source",
        )
        check_summary_count(trace[role], len(work), files[f"{stem}.xml"])
        require(
            counts == trace[role]["call_counts"]
            and sum(counts.values()) == trace[role]["calls"],
            "summary calls",
        )
        kinds = Counter(row["kind"] for row in work.values())
        for kind, count in kinds.items():
            require(trace[role][kind + "_cases"] == count, "summary kinds")
        results.append(data)
        digests.update(files)
    if historical is None:
        require(sha256(source.read_bytes()).hexdigest() == source_digest, "source changed during review")
    a, b = results
    require(a == b, "direct/rebuilt source, trace or workload")
    sealed = {}
    for entry in manifest.decode().splitlines():
        expected, name = entry.split(maxsplit=1)
        path = directory / name
        require(
            path.resolve().is_relative_to(directory) and name not in sealed, "seal path"
        )
        sealed[name] = sha256(path.read_bytes()).hexdigest()
        require(expected == sealed[name], "seal digest")
    require(digests.items() <= sealed.items(), "unsealed inputs")
    return dict(
        status="PRELIMINARY" if historical is None else "HISTORICAL_ONLY",
        round=f"AG{number}",
        source=source.name,
        source_sha256=a[0],
        calls=a[1],
        count=len(a[2]),
        kinds=Counter(row["kind"] for row in a[2].values()),
        manifest=sha256(manifest).hexdigest(),
        entries=len(sealed),
        stems=[origin["direct_stem"], origin["rebuilt_stem"]],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("number", type=int)
    parser.add_argument(
        "--attempt", type=int, default=1, help="sealed attempt number (default 1)"
    )
    print(json.dumps(check(**vars(parser.parse_args())), indent=2))
