"""Read-only, source-scoped V5 route binding; never import or execute QuantBT."""
import ast
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import xml.etree.ElementTree as ET

REVISION = "00b3c5f92c8f8fb5ddf8be6becb1af3b0dd16dd5"
WITNESS_ROOT = ".maturin/q121-15/attempt-001/public-final-source-v5"
WITNESS_HASHES = {
    "receipt.json": "8317d703e2fd948eba928e65788547f3bbdc823eadae0743611f1dde8887ccd5",
    "source-pins.json": "fb88af231a012eea799268d2d7206c2d147840491e5d6f069105d0a33bfdfec2",
    "command.log": "c5818dcfb9bc91d6cf07b236741a42d9bbae176c825f3b6d886cd54a5fcbf90f",
    "junit.xml": "025063fed5bba6993c69ccfa9f09f08e373d46336831a91715fd473621193fcf",
}
HISTORICAL_FILES = tuple("src/quantbt/viz/" + name + ".py" for name in (
    "__init__ domain_account domain_apf domain_api domain_data domain_financial "
    "domain_financial_detail domain_layout domain_renderer domain_research domain_retained "
    "domain_types domain_views domain_wfo plots themes").split()) + (
    "src/quantbt/endpoint.py", "src/quantbt/core/results.py", "src/quantbt/core/types.py",
    "src/quantbt/core/orders.py", "src/quantbt/metrics/reporting/drawdown.py",
    "src/quantbt/metrics/reporting/snapshots.py", "tools/q121_runtime/public15_worker.py",
    "tests/conftest.py", "tools/q121_runtime/pytest_runner.py",
    "tests/q12115/test_actual_route_rendering.py", "tests/q12115/test_public_plots.py",
    "tests/q12115/test_domain_views.py",
)
GOLDEN_PATHS = HISTORICAL_FILES
ROUTE_DEPENDENCIES = (
    "src/quantbt/api/event_driven.py", "src/quantbt/backends/native_event.py",
    "src/quantbt/backends/_native_event_rust.py", "src/quantbt/core/native_result_v2.py",
    "src/quantbt/core/reactive.py", "src/quantbt/core/event_contracts.py",
    "src/quantbt/strategies/__init__.py",
)
CURRENT_FIXED_HASHES = {
    "src/quantbt/endpoint.py": "2ecdecf77cbf4e276795f256f31ee949e64fcaf0efcd808c70120ba084b60bd2",
    "src/quantbt/viz/domain_apf.py": "a724c235a8b3d6e611c2cbaec7cbe41ee2bd432e683a2747afad3fdd2813a8b0",
    "src/quantbt/viz/domain_geometry.py": "f8df2a62b6715e77be3c0f21dd9c7bcc65422c29e8c9b2581cf1bf873fe63a43",
    "src/quantbt/__init__.py": "e9a61266d8935cde3538754a60fca5292ee8a5bed54fac340b4d3dbbb042e25e",
}
ENDPOINT_METHODS = (
    "pct_equity", "event_driven", "native_event_strategy", "_run_single", "_run_orders",
    "_run_native_event_strategy", "_require_result", "quick_plot", "tearsheet",
)
ROUTES = ("pct", "generic", "commands", "reactive")
VIEW_DOC_OLD = """Project retained canonical data only; never run engines or full_report.

    Account drawdown uses initial capital, not the first retained mark. Native
    financial output remains a terminal snapshot without a canonical NAV path.
    Explicit WFO OOS/scoped views require a separate canonical scope handoff.
    """
VIEW_DOC_NEW = """Project retained canonical data only; never run engines or full_report.

    Account drawdown uses initial capital, not the first retained mark. Native
    financial defaults remain terminal snapshots; explicit research presets can
    expose retained native NAV/inventory, never inferred investment returns.
    Explicit WFO OOS/scoped views require a separate canonical scope handoff.
    """
RESEARCH_BRANCH = """if preset in {"arbitrage", "portfolio", "replay"}:
    from .domain_financial_research import financial_research_panels
    return DomainView("financial", preset, scope, financial_research_panels(result), identity_metadata(result),
        ("Retained native account facts; no new TWR/DD or per-leg PnL; missing observations are not zero",))
"""
OLD_NAV = "absolute_nav = panel.key == 'equity' or panel.key.endswith((':unit', ':physical'))"
NEW_NAV = "absolute_nav = panel.key in {'equity', 'native_history:nav'} or panel.key.endswith((':unit', ':physical'))"
OLD_GUARD = "financial_orders = self.config.metadata.get('event_accounting_backend') == 'native_currency_v1'"
NEW_GUARD = "financial_orders = (mode != 'walk_forward' and self.config.metadata.get('event_accounting_backend') == 'native_currency_v1')"


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def source_bytes(value):
    _require(type(value) in (bytes, str), "source must be bytes or UTF-8 text")
    return value.encode("utf-8") if isinstance(value, str) else value


def digest(value):
    return sha256(source_bytes(value)).hexdigest()


def _dump(node):
    return ast.dump(node, include_attributes=False)


def _same(old, new, label):
    _require(_dump(old) == _dump(new), label + " has an unlisted AST change")


def _one(nodes, kind, name):
    found = [n for n in nodes if isinstance(n, kind) and getattr(n, "name", None) == name]
    _require(len(found) == 1, "exactly one " + name + " required")
    return found[0]


def _statement(source):
    body = ast.parse(source).body
    _require(len(body) == 1, "single AST statement required")
    return body[0]


def _rewrite_once(tree, current, historical):
    expected, replacement = _statement(current), _statement(historical)
    class Rewrite(ast.NodeTransformer):
        count = 0
        def generic_visit(self, node):
            if _dump(node) == _dump(expected):
                self.count += 1
                return deepcopy(replacement)
            return super().generic_visit(node)
    rewrite = Rewrite()
    rewrite.visit(tree)
    _require(rewrite.count == 1, "permitted AST delta must occur exactly once")


def check_dispatch_delta(historical, current):
    old, new = ast.parse(source_bytes(historical)), ast.parse(source_bytes(current))
    for tree, expected in ((old, VIEW_DOC_OLD), (new, VIEW_DOC_NEW)):
        function = _one(tree.body, ast.FunctionDef, "build_domain_view")
        _require(bool(function.body) and isinstance(function.body[0], ast.Expr)
                 and isinstance(function.body[0].value, ast.Constant)
                 and function.body[0].value.value == expected, "exact dispatcher docstring required")
        del function.body[0]
    function = _one(new.body, ast.FunctionDef, "build_domain_view")
    condition = _statement("if metadata.get('financial_contract') == 'native_currency_v1': pass").test
    parents = [n for n in function.body if isinstance(n, ast.If) and _dump(n.test) == _dump(condition)]
    _require(len(parents) == 1 and len(parents[0].body) > 2, "financial dispatcher parent required")
    _same(_statement(RESEARCH_BRANCH), parents[0].body[2], "native research branch at exact position")
    del parents[0].body[2]
    _same(old, new, "ordinary dispatcher and module dependencies")


def check_renderer_delta(historical, current):
    old, new = ast.parse(source_bytes(historical)), ast.parse(source_bytes(current))
    _rewrite_once(_one(new.body, ast.FunctionDef, "_panel"), NEW_NAV, OLD_NAV)
    page = _one(new.body, ast.FunctionDef, "_render_page")
    suffix = ast.parse("figure.canvas.draw()\nfrom .domain_geometry import fit_ylabel_margins\n"
                       "fit_ylabel_margins(figure)\nreturn figure").body
    _require(len(page.body) >= 4, "renderer geometry suffix required")
    for expected, observed in zip(suffix, page.body[-4:], strict=True):
        _same(expected, observed, "renderer geometry suffix")
    del page.body[-3:-1]
    _same(old, new, "renderer remainder including imports/exporters")


def check_endpoint_delta(historical, current):
    old, new = ast.parse(source_bytes(historical)), ast.parse(source_bytes(current))
    imports = lambda tree: ast.Module(body=[n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))], type_ignores=[])
    _same(imports(old), imports(new), "endpoint module imports")
    left, right = (_one(tree.body, ast.ClassDef, "QuantBTEndpoint") for tree in (old, new))
    headers = [deepcopy(c) for c in (left, right)]
    for header in headers:
        header.body = []
    _same(*headers, "endpoint class header")
    for name in ENDPOINT_METHODS:
        _same(_one(left.body, ast.FunctionDef, name), _one(right.body, ast.FunctionDef, name), name)
    backtest = _one(right.body, ast.FunctionDef, "backtest")
    _rewrite_once(backtest, NEW_GUARD, OLD_GUARD)
    _same(_one(left.body, ast.FunctionDef, "backtest"), backtest, "backtest remainder")


def check_runner_delta(historical, current):
    old, new = ast.parse(source_bytes(historical)), ast.parse(source_bytes(current))
    phases = [f"q121-{i:02d}" for i in range(3, 16)]
    def admitted(values):
        return ast.Compare(left=ast.Name(id="PHASE", ctx=ast.Load()), ops=[ast.NotIn()],
                           comparators=[ast.Set(elts=[ast.Constant(value=v) for v in values])])
    before, after = admitted(phases), admitted(phases + ["q121-16"])
    for tree, expected in ((old, before), (new, after)):
        found = [n for n in tree.body if isinstance(n, ast.If) and _dump(n.test) == _dump(expected)]
        _require(len(found) == 1, "exact runner phase admission required")
        if tree is new:
            found[0].test = deepcopy(before)
    expected = ast.parse("PHASE in {'q121-15', 'q121-16'}", mode="eval").body
    replacement = ast.parse("PHASE == 'q121-15'", mode="eval").body
    class Restore(ast.NodeTransformer):
        count = 0
        def visit_Compare(self, node):
            if _dump(node) == _dump(expected):
                self.count += 1
                return deepcopy(replacement)
            return self.generic_visit(node)
    restore = Restore()
    restore.visit(new)
    _require(restore.count == 2, "exactly two runner optional-dependency conditions required")
    _same(old, new, "runner remainder including dependencies and test invocation")


def authenticate_goldens(pins, historical_sources):
    _require(set(historical_sources) == set(HISTORICAL_FILES), "exact 28 historical sources required")
    for path in HISTORICAL_FILES:
        _require(path in pins and digest(historical_sources[path]) == pins[path], "untrusted historical golden: " + path)


def authenticate_witness(files, *, expected_hashes=None):
    anchors = WITNESS_HASHES if expected_hashes is None else expected_hashes
    _require(set(files) == set(anchors) == set(WITNESS_HASHES), "exact four witness files required")
    for name in anchors:
        _require(digest(files[name]) == anchors[name], "witness hash mismatch: " + name)
    receipt, pins = json.loads(files["receipt.json"]), json.loads(files["source-pins.json"])
    _require(receipt.get("schema") == "quantbt.q12115.command.v1" and receipt.get("status") == "PASS"
             and type(receipt.get("exit_code")) is int and receipt["exit_code"] == 0
             and receipt.get("source_unchanged") is True and receipt.get("stop_reason") is None
             and receipt.get("publication") == "NOT_AUTHORIZED", "invalid original receipt")
    _require(receipt.get("log_sha256") == digest(files["command.log"])
             and receipt.get("source_pins_sha256") == digest(files["source-pins.json"]), "receipt log/pins hash mismatch")
    _require(source_bytes(files["command.log"]).splitlines()[-1:] ==
             [b"128 passed in 133.29s (0:02:13)"], "original log count mismatch")
    root = ET.fromstring(files["junit.xml"])
    _require(root.tag == "testsuites" and len(root) == 1 and root[0].tag == "testsuite", "one JUnit suite required")
    suite, nodes = root[0], list(root[0])
    _require(all(suite.get(k) == v for k, v in {"tests": "128", "failures": "0", "errors": "0", "skipped": "0"}.items())
             and len(nodes) == 128 and all(n.tag == "testcase" and not list(n) for n in nodes), "JUnit must contain 128 successful cases")
    identities = [(n.get("classname"), n.get("name")) for n in nodes]
    _require(len(set(identities)) == len(identities), "duplicate JUnit node")
    witnesses = [("tests.q12115.test_actual_route_rendering", "test_actual_public_route_to_canonical_artists[" + route + "]") for route in ROUTES]
    _require(all(identities.count(key) == 1 for key in witnesses), "missing genuine route witness node")
    _require(isinstance(pins, dict), "source pins mapping required")
    return pins, [dict(classname=c, name=n) for c, n in witnesses]


def bind_sources(pins, historical_sources, current_sources):
    authenticate_goldens(pins, historical_sources)
    checks = {
        "src/quantbt/viz/domain_views.py": check_dispatch_delta,
        "src/quantbt/viz/domain_renderer.py": check_renderer_delta,
        "src/quantbt/endpoint.py": check_endpoint_delta,
        "tools/q121_runtime/pytest_runner.py": check_runner_delta,
    }
    required = set(HISTORICAL_FILES) | set(ROUTE_DEPENDENCIES) | set(CURRENT_FIXED_HASHES)
    _require(set(current_sources) == required, "exact current dependency roster required")
    for path, expected in CURRENT_FIXED_HASHES.items():
        _require(digest(current_sources[path]) == expected, "qualified current source drift: " + path)
    records = {}
    for path in HISTORICAL_FILES + ROUTE_DEPENDENCIES:
        current = digest(current_sources[path])
        if path in checks:
            checks[path](historical_sources[path], current_sources[path])
            status = "EXACT_SCOPED_AST_DELTA"
        elif path == "src/quantbt/viz/domain_apf.py":
            status = "CHANGED_APF_OUTSIDE_FOUR_ROUTE_SCOPE"
        else:
            _require(current == pins.get(path), "unchanged dependency drift: " + path)
            status = "BYTE_IDENTICAL_TO_V5"
        records[path] = dict(historical_sha256=pins[path], current_sha256=current, status=status)
    return records


def verify(root, *, historical_sources: dict[str, bytes | str]):
    """Authenticate sealed UTF-8 goldens and current files, without subprocesses."""
    root = Path(root)
    files = {name: (root / WITNESS_ROOT / name).read_bytes() for name in WITNESS_HASHES}
    pins, nodes = authenticate_witness(files)
    paths = set(HISTORICAL_FILES) | set(ROUTE_DEPENDENCIES) | set(CURRENT_FIXED_HASHES)
    current = {path: (root / path).read_bytes() for path in sorted(paths)}
    sources = bind_sources(pins, historical_sources, current)
    return dict(schema="quantbt.q121166.preset_route_binding.v1", status="PASS_SCOPED_SOURCE_BINDING",
        historical_revision=REVISION, witness_hashes={name: digest(value) for name, value in files.items()},
        sources=sources, fixed_current_hashes=dict(CURRENT_FIXED_HASHES), endpoint_methods=list(ENDPOINT_METHODS),
        original_execution=dict(status="PASS_ORIGINAL_V5_EXECUTION_AND_RENDERING", nodes=nodes,
            themes=["light", "dark"], figsize_inches=[14, 9], current_execution=False),
        current_source=dict(status="PASS_SCOPED_DISPATCH_AND_DEPENDENCY_BINDING", whole_endpoint_unchanged=False,
            wfo_and_apf_requalified=False, backtest_delta="financial_orders adds mode != walk_forward"),
        current_cold=dict(status="SEPARATE_ARTIST_EXPORT_RECEIPTS_REQUIRED", authenticated_here=False,
            n05_provenance="close_target_v2 target account; not genuine event/reactive execution"),
        current_installed=dict(status="OPEN_Q121_16_8", authenticated_here=False),
        limitations=["Historical route geometry was not fully checked", "No current genuine-event/reactive rerender claim",
            "Desired-unit and wake/policy absence is not positive trace proof", "No new finance justified by this join"],
        financial_invocations=0, figures=0, installed_proof=False)


verifier = verify
