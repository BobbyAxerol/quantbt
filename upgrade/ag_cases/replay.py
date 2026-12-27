"""Check archived AG source integrity and opt in to explicit installed test runs."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def verified_sources() -> dict[str, Path]:
    records = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
    paths = {}
    for row in records:
        name = row["file"]
        path = HERE / name
        if path.parent != HERE or path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing or invalid test path {name}")
        if row["id"] in paths or path in paths.values():
            raise ValueError(f"Duplicate record {name}")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise ValueError(f"Changed source {name}")
        compile(data, str(path), "exec")
        paths[row["id"]] = path
    if not paths or set(paths.values()) != set(HERE.glob("test_ag_*.py")):
        raise ValueError("Source inventory mismatch")
    return paths


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("ids", nargs="*", help="Case IDs from sources.json, e.g. AG276")
    cli.add_argument(
        "--collect", action="store_true", help="Collect only, default all IDs"
    )
    cli.add_argument("--junit", type=Path, help="New JUnit file under .maturin")
    args = cli.parse_args()
    paths = verified_sources()
    print(f"Verified {len(paths)} AG source files", flush=True)
    if not args.ids and not args.collect:
        return 0
    for key in args.ids:
        if key not in paths:
            cli.error(f"Unknown case {key}")
    if len(set(args.ids)) != len(args.ids):
        cli.error("Duplicate ID")
    flags = [
        "-q",
        "--noconftest",
        "-p",
        "no:cacheprovider",
        "-p",
        "tests.options.conftest",
    ]
    if args.collect:
        flags.append("--collect-only")
    if args.junit:
        report = args.junit.resolve()
        if report.exists() or not report.is_relative_to(ROOT / ".maturin"):
            cli.error("Use a new JUnit path below .maturin")
        flags.append(f"--junitxml={report}")
    import pytest
    import quantbt
    from _quantbt_native import _quantbt_native as native

    for module in (quantbt, native):
        path = Path(module.__file__).resolve()
        if path.is_relative_to(ROOT / "src"):
            cli.error("Use an installed core/native pair")
        print(path, hashlib.sha256(path.read_bytes()).hexdigest(), flush=True)
    sys.path.insert(0, str(ROOT))
    import tests.q12116

    tests.q12116.__path__.append(str(HERE))
    os.environ["AG_CAND_TOOLS_DIR"] = str(ROOT)
    os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    for name in ("AG_WORKLOAD_RECEIPT_PATH", "AG_RETEST_OUT_DIR"):
        os.environ.pop(name, None)
    return pytest.main([*flags, *(str(paths[key]) for key in args.ids or paths)])


if __name__ == "__main__":
    raise SystemExit(main())
