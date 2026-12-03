"""Run explicitly selected V3 tests on the retained A090 core/native pair."""

from __future__ import annotations

import argparse
from hashlib import file_digest, sha256
from pathlib import Path
import sys
from xml.etree import ElementTree
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
CORE_SHA256 = "48bbd0152e33aac2ae14edc88c5adbf21b2dcf58153375d17df69ee72903aac5"
NATIVE_SHA256 = "007a54d564a8a138201278d1b3c51aeb92634d5fe374c2d264b8e426cba59647"


def require_installed_members(wheel: Path, digest: str, site: Path, package: str) -> None:
    with wheel.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError(f"historical wheel digest mismatch: {wheel}")
    with ZipFile(wheel) as archive:
        expected = {name: sha256(archive.read(name)).hexdigest()
                    for name in archive.namelist()
                    if name.startswith(f"{package}/") and not name.endswith("/")}
    installed = {path.relative_to(site).as_posix(): sha256(path.read_bytes()).hexdigest()
                 for path in (site / package).rglob("*") if path.is_file()}
    if not expected or installed != expected:
        raise ValueError(f"installed historical {package} members do not match {wheel.name}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("core-wheel", "native-wheel", "site", "selectors", "junitxml", "basetemp"):
        parser.add_argument(f"--{arg}", type=Path, required=True)
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 12) or not sys.flags.isolated or not sys.dont_write_bytecode:
        parser.error("use the pinned CPython 3.12 environment with -I -B")
    if args.basetemp.exists() or args.basetemp.is_symlink() or args.junitxml.exists():
        parser.error("basetemp and JUnit output must be new paths")

    site = args.site.resolve(strict=True)
    sys.path[:0] = [str(site), str(ROOT)]
    import pytest

    from tools.q121_runtime.runtime_installed import TargetOnlyFinder, verify_module_origins
    from tools import v3_test_roster

    rows = args.selectors.read_text().splitlines()
    supported = v3_test_roster.load_history(
        ROOT, groups=frozenset({"native_event", "numeric_visible_row", "hma_compact_feedback"})
    )
    if not rows or len(rows) != len(set(rows)) or not set(rows) <= supported:
        parser.error("selectors must name unique cases registered for the A090 artifact")
    require_installed_members(args.core_wheel, CORE_SHA256, site, "quantbt")
    require_installed_members(args.native_wheel, NATIVE_SHA256, site, "_quantbt_native")
    verify_module_origins(site)
    sys.meta_path.insert(0, TargetOnlyFinder(site))
    status = pytest.main(["-q", "-p", "no:cacheprovider",
                          "--v3-test-lane=historical", "--junitxml", str(args.junitxml),
                          "--basetemp", str(args.basetemp), *rows], plugins=[v3_test_roster])
    verify_module_origins(site)
    require_installed_members(args.core_wheel, CORE_SHA256, site, "quantbt")
    require_installed_members(args.native_wheel, NATIVE_SHA256, site, "_quantbt_native")
    if status == pytest.ExitCode.OK:
        cases = ElementTree.parse(args.junitxml).findall(".//testcase")
        if len(cases) != len(rows) or any(len(case) for case in cases):
            parser.error("A090 receipt must contain one passing JUnit case per selected node")
    return int(status)


if __name__ == "__main__":
    raise SystemExit(main())
