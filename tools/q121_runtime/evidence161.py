"""Content-bound retained pytest evidence; no suite-name-as-proof shortcut."""
from __future__ import annotations

import ast
from collections import Counter
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from tools.q121_runtime.current_source import safe_file, sha

# Standalone historical guards have reviewed successors, not reusable old cases.
# Imported dependencies are still checked even if they appear in this list.
NON_REUSED_TEST_DEFINITIONS = frozenset({
    "tests/apf_q12113/test_current_source.py", "tests/apf_q12114/test_source_contract.py",
    "tests/diagnostics/test_completed_research_reporting.py", "tests/metrics/test_boundaries.py",
    "tests/metrics/test_reporting_conformance.py", "tests/metrics/test_source_amendments.py",
    "tests/options/test_nautilus_options.py", "tests/q12116/test_installed_probe.py",
    "tests/q12116/test_historical_lock_scope.py", "tests/test_version_pair_120.py",
})


class EvidenceIndex:
    def __init__(self, root: Path, production: dict[str, str]):
        self.root = root
        self.production = production
        self.content = {}
        self.jsons = {}
        self.trees = {}
        self.cases = {}
        self.absent_conftests = set()
        self.counts = Counter()

    def read(self, name: str, digest: str | None = None) -> bytes:
        if name not in self.content:
            self.content[name] = safe_file(self.root, name).read_bytes()
            self.counts["unique_files_read"] += 1
        raw = self.content[name]
        if digest is not None and sha(raw) != digest:
            raise ValueError(f"evidence hash mismatch: {name}")
        return raw

    def document(self, name: str, digest: str | None = None):
        raw = self.read(name, digest)
        if name not in self.jsons:
            self.jsons[name] = json.loads(raw)
            self.counts["json_parses"] += 1
        return self.jsons[name]

    def add_group(self, group: dict, *, retained_non_pass=()):
        command, junit = group["command"], group["junit"]
        receipt = self.document(command["path"], command["sha256"])
        complete = receipt["status"] == "PASS" and receipt["exit_code"] == 0
        partial = (bool(retained_non_pass) and receipt["status"] == "FAIL_RETAINED"
            and receipt["exit_code"] == 1 and receipt["stop_reason"] is None)
        if (not (complete or partial) or receipt["source_unchanged"] is not True):
            raise ValueError("only a completed source-unchanged command can certify a new join")
        base = str(Path(command["path"]).parent)
        pins = self.document(base + "/source-pins.json", receipt["source_pins_sha256"])
        if any(pins.get(name) != digest for name, digest in self.production.items()):
            raise ValueError("retained command production source differs from current profile")
        for support, digest in pins.items():
            # Bind bare/dynamic fixture imports conservatively through the
            # whole retained test inventory, including test_* helper modules.
            if support.startswith("tests/") and support not in NON_REUSED_TEST_DEFINITIONS:
                self.read(support, digest)
        self.read(base + "/command.log", receipt["log_sha256"])
        # JUnit may be shared by several requirement rows; parse exactly once.
        name = junit["path"]
        if name in self.trees:
            raise ValueError("duplicate evidence group/JUnit registration")
        tree = ET.fromstring(self.read(name, junit["sha256"]))
        self.counts["junit_parses"] += 1
        non_pass, seen, staged = set(), set(), []
        for case in tree.iter("testcase"):
            key = case.attrib["classname"].replace(".", "/") + ".py::" + case.attrib["name"]
            if key in seen:
                raise ValueError("duplicate case identity within JUnit")
            seen.add(key)
            status = "NON_PASS" if any(case.find(tag) is not None for tag in ("failure", "error", "skipped")) else "PASS"
            if status == "NON_PASS":
                non_pass.add(key)
            staged.append((key, dict(status=status, junit=junit,
                command=command, command_status=receipt["status"],
                source_pins_sha256=receipt["source_pins_sha256"], pins=pins)))
        if not seen or non_pass != set(retained_non_pass):
            raise ValueError("empty selection or unknown non-PASS exclusions")
        self.trees[name] = tree
        for key, execution in staged:
            self.cases.setdefault(key, []).append(execution)

    def witness(self, node: str, *, required_cases=None) -> list[dict]:
        path, function = node.split("::", 1)
        name = function.split("[", 1)[0]
        raw = self.read(path)
        self.counts["live_definition_checks"] += 1
        if sha(safe_file(self.root, path).read_bytes()) != sha(raw):
            raise ValueError(f"test changed after source-bound index: {node}")
        if path not in self.trees:
            self.trees[path] = ast.parse(raw)
            self.counts["ast_parses"] += 1
        definitions = [n for n in self.trees[path].body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name]
        if len(definitions) != 1:
            raise ValueError(f"unknown/ambiguous test definition: {node}")
        fn = definitions[0]
        assertions = [n for n in ast.walk(fn) if isinstance(n, ast.Assert)]
        assertions += [n for n in ast.walk(fn) if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute) and n.func.attr in {"raises", "assert_allclose", "assert_array_equal"}]
        if not assertions:
            raise ValueError(f"definition has no direct assertion: {node}")
        selected = {key for key in self.cases if key == node or
            ("[" not in function and key.startswith(node + "["))}
        required = selected if required_cases is None else set(required_cases)
        if not required or not required <= selected:
            raise ValueError(f"missing required parameterized case: {node}")
        matches = []
        for key, executions in self.cases.items():
            if key != node and ("[" in function or not key.startswith(node + "[")):
                continue
            if key not in required:
                continue
            for execution in executions:
                if execution["status"] == "PASS" and execution["pins"].get(path) == sha(raw):
                    if path in NON_REUSED_TEST_DEFINITIONS:
                        continue
                    for parent in (Path(path).parent, *Path(path).parent.parents):
                        conftest = (parent / "conftest.py").as_posix()
                        if (self.root / conftest).exists():
                            self.read(conftest, execution["pins"].get(conftest, "MISSING_CONFTEST_PIN"))
                        else:
                            self.absent_conftests.add(conftest)
                    dependencies = self.check_imported_support(path, execution["pins"])
                    matches.append(dict(node=key, definition_sha256=sha(ast.get_source_segment(
                        raw.decode(), fn).encode()), test_file_sha256=sha(raw),
                        assertion_lines=sorted({n.lineno for n in assertions}),
                        imported_support=dependencies,
                        junit=execution["junit"], command=execution["command"],
                        original_command_status=execution["command_status"],
                        status="PASS_RETAINED_EXACT_SOURCE_SLICE"))
                    break
        if {row["node"] for row in matches} != required:
            raise ValueError(f"no exact source-bound PASS case: {node}")
        return sorted(matches, key=lambda row: row["node"])

    def check_imported_support(self, path, pins, visited=None):
        visited = set() if visited is None else visited
        if path in visited:
            return []
        visited.add(path)
        raw = self.read(path, pins.get(path, "MISSING_PIN"))
        if path not in self.trees:
            self.trees[path] = ast.parse(raw)
            self.counts["ast_parses"] += 1
        tree = self.trees[path]
        dependencies = set()
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [n.name for n in node.names]
            elif isinstance(node, ast.ImportFrom):
                prefix = list(Path(path).parent.parts)
                if node.level:
                    prefix = prefix[:len(prefix) - node.level + 1]
                    module = prefix + (node.module.split(".") if node.module else [])
                    names = [".".join(module)]
                else:
                    names = [node.module or ""]
                names += [name + "." + alias.name for name in list(names)
                    for alias in node.names if alias.name != "*"]
            for name in names:
                if name.split(".")[0] not in {"tests", "tools"}:
                    continue
                base = name.replace(".", "/")
                for candidate in (base + ".py", base + "/__init__.py"):
                    if candidate in pins:
                        dependencies.add(candidate)
                    elif (self.root / candidate).is_file():
                        raise ValueError(f"unbound imported support: {candidate}")
        for candidate in sorted(dependencies):
            self.check_imported_support(candidate, pins, visited)
        return sorted(visited - {path})

    def pins(self) -> dict:
        return {name: sha(raw) for name, raw in sorted(self.content.items())}

    def rust_witness(self, group: dict, source: str, symbol: str) -> dict:
        command = group["command"]
        receipt = self.document(command["path"], command["sha256"])
        if receipt["status"] != "PASS" or receipt["exit_code"] != 0 or not receipt["source_unchanged"]:
            raise ValueError("Rust receipt is not complete and source-unchanged")
        base = str(Path(command["path"]).parent)
        pins = self.document(base + "/source-pins.json", receipt["source_pins_sha256"])
        rust = {name: digest for name, digest in self.production.items() if name.startswith("rust/")}
        if not rust or any(pins.get(name) != digest for name, digest in rust.items()):
            raise ValueError("retained Rust source differs from current manifest")
        log = self.read(base + "/command.log", receipt["log_sha256"]).decode()
        if log.splitlines().count("test " + symbol + " ... ok") != 1:
            raise ValueError("exact Rust success line missing or duplicated")
        raw = self.read(source)
        name = symbol.split("::")[-1]
        if sha(raw) != pins.get(source) or raw.decode().count("fn " + name + "(") != 1:
            raise ValueError("Rust definition/source identity differs")
        return dict(node=source + "::" + symbol, test_file_sha256=sha(raw), command=command,
            original_command_status="PASS", status="PASS_RETAINED_EXACT_RUST_SOURCE_SLICE",
            limitation="Rust kernel oracle only, not Python/public/installed/venue qualification")

    def verify_unchanged(self):
        for name, raw in self.content.items():
            if sha(safe_file(self.root, name).read_bytes()) != sha(raw):
                raise ValueError(f"input mutated during evidence join: {name}")
        if any((self.root / name).exists() for name in self.absent_conftests):
            raise ValueError("implicit conftest inventory changed during evidence join")
