"""Hand-built source/receipt controls only; never import or execute QuantBT."""
from copy import deepcopy
import json
import xml.etree.ElementTree as ET

import pytest

from tools.q121_runtime import preset166_binding as subject


def witness():
    pins = json.dumps({"source.py": subject.digest(b"retained")})
    log = "128 passed in 133.29s (0:02:13)\n"
    receipt = dict(schema="quantbt.q12115.command.v1", status="PASS", exit_code=0,
        source_unchanged=True, stop_reason=None, publication="NOT_AUTHORIZED",
        log_sha256=subject.digest(log), source_pins_sha256=subject.digest(pins))
    root = ET.Element("testsuites")
    suite = ET.SubElement(root, "testsuite", tests="128", failures="0", errors="0", skipped="0")
    for route in subject.ROUTES:
        ET.SubElement(suite, "testcase", classname="tests.q12115.test_actual_route_rendering",
                      name=f"test_actual_public_route_to_canonical_artists[{route}]")
    for i in range(124):
        ET.SubElement(suite, "testcase", classname="handbuilt", name=f"control_{i}")
    return {"receipt.json": json.dumps(receipt), "source-pins.json": pins,
            "command.log": log, "junit.xml": ET.tostring(root)}


def anchors(files):
    return {name: subject.digest(value) for name, value in files.items()}


def dispatch():
    def source(doc, branch):
        return ("from .domain_account import account_panels\n"
                "PRESETS = frozenset({'target', 'event', 'reactive'})\n"
                "def build_domain_view(result, *, preset='account', scope='auto'):\n"
                f"    {doc!r}\n"
                "    metadata = metadata_of(result)\n"
                "    if metadata.get('financial_contract') == 'native_currency_v1':\n"
                "        if preset == 'apf':\n            raise TypeError('apf')\n"
                "        if scope != 'auto':\n            raise ValueError('scope')\n"
                + branch + "        return financial(result)\n"
                "    return account_panels(result)\n")
    branch = "".join("        " + line + "\n" for line in subject.RESEARCH_BRANCH.splitlines())
    return source(subject.VIEW_DOC_OLD, ""), source(subject.VIEW_DOC_NEW, branch)


def renderer():
    def source(predicate, geometry):
        return ("from .domain_types import DomainView\n"
                "def _panel(ax, tile, palette, theme, slot):\n"
                "    panel = tile.panel\n    " + predicate + "\n    return absolute_nav\n"
                "def _render_page(page, view):\n    figure = make_figure(page, view)\n"
                "    figure.canvas.draw()\n" + geometry + "    return figure\n"
                "def export_pages(figures, path):\n    return publish(figures, path)\n")
    geometry = "    from .domain_geometry import fit_ylabel_margins\n    fit_ylabel_margins(figure)\n"
    return source(subject.OLD_NAV, ""), source(subject.NEW_NAV, geometry)


def endpoint():
    def source(guard):
        methods = "".join(f"    def {name}(self, *, view=None):\n        return forward(view=view)\n"
                          for name in subject.ENDPOINT_METHODS)
        return ("from .core.results import BacktestResultV2\nclass QuantBTEndpoint:\n" + methods
                + "    def backtest(self, data):\n        mode = self.config.mode\n        "
                + guard + "\n        return dispatch(data, financial_orders)\n")
    return source(subject.OLD_GUARD), source(subject.NEW_GUARD)


def runner():
    phases = [f"q121-{i:02d}" for i in range(3, 16)]
    def source(values, condition):
        return ("from pathlib import Path\nPHASE = 'q121-15'\nif PHASE not in {"
                + ", ".join(repr(v) for v in values) + "}:\n    raise ValueError('phase')\n"
                "LIBRARIES = {}\nif " + condition + ":\n    LIBRARIES['cmaes'] = '0.12.0'\n"
                "def verify():\n    if " + condition + ":\n        target = Path('optional')\n"
                "    return LIBRARIES\n")
    return (source(phases, "PHASE == 'q121-15'"),
            source(phases + ["q121-16"], "PHASE in {'q121-15', 'q121-16'}"))


def test_exact_runner_phase_extension():
    old, new = runner()
    subject.check_runner_delta(old, new)


@pytest.mark.parametrize("fault", ("phase", "dependency", "import", "missing", "duplicate", "body"))
def test_runner_rejects_other_edits(fault):
    old, new = runner()
    changes = {
        "phase": ("'q121-16'", "'q121-17'"),
        "dependency": ("'0.12.0'", "'9.0.0'"),
        "import": ("from pathlib", "from foreign"),
        "missing": ("if PHASE in {'q121-15', 'q121-16'}:", "if True:"),
        "body": ("Path('optional')", "Path('foreign')"),
    }
    if fault == "duplicate":
        new += "if PHASE in {'q121-15', 'q121-16'}:\n    pass\n"
    else:
        before, after = changes[fault]
        assert before in new
        new = new.replace(before, after, 1)
    with pytest.raises(ValueError):
        subject.check_runner_delta(old, new)


@pytest.mark.parametrize("builder,check", ((dispatch, subject.check_dispatch_delta),
    (renderer, subject.check_renderer_delta), (endpoint, subject.check_endpoint_delta)))
def test_exact_permitted_ast_delta_and_location_only_changes(builder, check):
    old, new = builder()
    check(old.encode(), new)
    check("\n# location only\n" + old, "\n\n# another location\n" + new)


@pytest.mark.parametrize("before,after", (
    ('{"arbitrage", "portfolio", "replay"}', '{"target", "portfolio", "replay"}'),
    ("from .domain_account import account_panels", "from .foreign import account_panels"),
    ("scope='auto'", "scope='full'"),
    ("return account_panels(result)", "return account_panels(other)"),
    ("financial_research_panels(result)", "financial_research_panels(other)"),
))
def test_dispatch_predicate_forwarding_import_signature_and_account_drift(before, after):
    old, new = dispatch()
    assert before in new
    with pytest.raises(ValueError):
        subject.check_dispatch_delta(old, new.replace(before, after))


def test_dispatch_branch_at_wrong_position_or_duplicate_is_refused():
    old, new = dispatch()
    branch = "".join("        " + line + "\n" for line in subject.RESEARCH_BRANCH.splitlines())
    for changed in (new.replace(branch, branch + branch),
                    new.replace(branch, "").replace("        if scope", branch + "        if scope")):
        with pytest.raises(ValueError):
            subject.check_dispatch_delta(old, changed)


@pytest.mark.parametrize("before,after", (
    ("'native_history:nav'", "'drawdown'"),
    ("fit_ylabel_margins(figure)", "fit_ylabel_margins(other)"),
    ("from .domain_geometry", "from .foreign_geometry"),
    ("def _panel(ax,", "def _panel(other,"),
    ("publish(figures, path)", "publish(figures, other)"),
    ("fit_ylabel_margins(figure)\n", "fit_ylabel_margins(figure)\n    fit_ylabel_margins(figure)\n"),
))
def test_renderer_rejects_unlisted_or_duplicate_delta(before, after):
    old, new = renderer()
    assert before in new
    with pytest.raises(ValueError):
        subject.check_renderer_delta(old, new.replace(before, after))


@pytest.mark.parametrize("before,after", (
    ("mode != 'walk_forward'", "mode == 'walk_forward'"),
    ("from .core.results", "from .foreign.results"),
    ("def quick_plot(self, *, view=None)", "def quick_plot(self, *, view='canonical')"),
    ("return forward(view=view)", "return forward(view=None)"),
    ("return dispatch(data, financial_orders)", "return dispatch(other, financial_orders)"),
))
def test_endpoint_guard_forwarding_import_and_signature_drift(before, after):
    old, new = endpoint()
    assert before in new
    with pytest.raises(ValueError):
        subject.check_endpoint_delta(old, new.replace(before, after))


def test_endpoint_duplicate_method_or_guard_is_refused():
    old, new = endpoint()
    for changed in (new + "    def quick_plot(self):\n        pass\n",
                    new.replace(subject.NEW_GUARD, subject.NEW_GUARD + "\n        " + subject.NEW_GUARD)):
        with pytest.raises(ValueError):
            subject.check_endpoint_delta(old, changed)


def test_handbuilt_original_witness_has_four_distinct_successful_routes():
    files = witness()
    pins, nodes = subject.authenticate_witness(files, expected_hashes=anchors(files))
    assert pins == json.loads(files["source-pins.json"])
    assert len(nodes) == 4 and len({n["name"] for n in nodes}) == 4
    assert all(n["classname"] == "tests.q12115.test_actual_route_rendering" for n in nodes)
    with pytest.raises(ValueError, match="hash mismatch"):
        subject.authenticate_witness(files)


@pytest.mark.parametrize("fault", ("missing", "duplicate", "failure", "skip", "count", "extra_suite"))
def test_missing_or_unsuccessful_junit_witness_is_refused(fault):
    files = witness()
    root = ET.fromstring(files["junit.xml"])
    suite = root[0]
    if fault == "missing":
        suite[0].set("name", "not_a_route")
    elif fault == "duplicate":
        suite[1].attrib.update(suite[0].attrib)
    elif fault in ("failure", "skip"):
        ET.SubElement(suite[0], "failure" if fault == "failure" else "skipped")
    elif fault == "count":
        suite.set("tests", "127")
    else:
        ET.SubElement(root, "testsuite")
    files["junit.xml"] = ET.tostring(root)
    with pytest.raises(ValueError):
        subject.authenticate_witness(files, expected_hashes=anchors(files))


@pytest.mark.parametrize("field", ("log_sha256", "source_pins_sha256", "exit_code", "source_unchanged", "status"))
def test_receipt_link_and_success_guards_are_independent_of_outer_hash(field):
    files = witness()
    receipt = json.loads(files["receipt.json"])
    receipt[field] = {"exit_code": True, "source_unchanged": False, "status": "FAIL"}.get(field, "0" * 64)
    files["receipt.json"] = json.dumps(receipt)
    with pytest.raises(ValueError):
        subject.authenticate_witness(files, expected_hashes=anchors(files))


def test_log_hash_drift_rejected_without_reanchoring():
    files = witness()
    expected = anchors(files)
    files["command.log"] += "changed\n"
    with pytest.raises(ValueError, match="hash mismatch: command.log"):
        subject.authenticate_witness(files, expected_hashes=expected)


def test_exact_28_golden_roster_and_pin_authentication():
    sources = {path: f"# handbuilt {i}\n" for i, path in enumerate(subject.HISTORICAL_FILES)}
    pins = {path: subject.digest(value) for path, value in sources.items()}
    assert len(sources) == 28
    subject.authenticate_goldens(pins, sources)
    changed = deepcopy(sources)
    changed[subject.HISTORICAL_FILES[0]] += "# drift\n"
    with pytest.raises(ValueError, match="untrusted historical golden"):
        subject.authenticate_goldens(pins, changed)
    for changed in ({}, dict(sources, foreign="extra")):
        with pytest.raises(ValueError, match="exact 28"):
            subject.authenticate_goldens(pins, changed)


def source_bundle():
    old = {path: f"# handbuilt source {i}\n" for i, path in enumerate(subject.HISTORICAL_FILES)}
    current = dict(old)
    for path, builder in (("src/quantbt/viz/domain_views.py", dispatch),
                          ("src/quantbt/viz/domain_renderer.py", renderer),
                          ("src/quantbt/endpoint.py", endpoint)):
        old[path], current[path] = builder()
    current["src/quantbt/viz/domain_apf.py"] = "# changed APF; no route qualification\n"
    for path in subject.ROUTE_DEPENDENCIES:
        current[path] = "# unchanged handbuilt route dependency\n"
    for path in subject.CURRENT_FIXED_HASHES:
        current.setdefault(path, "# handbuilt fixed current source\n")
    old["tools/q121_runtime/pytest_runner.py"], current["tools/q121_runtime/pytest_runner.py"] = runner()
    pins = {path: subject.digest(value) for path, value in old.items()}
    pins.update({path: subject.digest(current[path]) for path in subject.ROUTE_DEPENDENCIES})
    fixed = {path: subject.digest(current[path]) for path in subject.CURRENT_FIXED_HASHES}
    return pins, old, current, fixed


def test_handbuilt_binding_runs_real_ast_checks_and_marks_changed_apf(monkeypatch):
    pins, old, current, fixed = source_bundle()
    monkeypatch.setattr(subject, "CURRENT_FIXED_HASHES", fixed)
    records = subject.bind_sources(pins, old, current)
    assert json.loads(json.dumps(records, allow_nan=False)) == records
    assert records["src/quantbt/viz/domain_apf.py"]["status"] == "CHANGED_APF_OUTSIDE_FOUR_ROUTE_SCOPE"
    assert records["src/quantbt/endpoint.py"]["status"] == "EXACT_SCOPED_AST_DELTA"
    assert records["src/quantbt/viz/domain_wfo.py"]["status"] == "BYTE_IDENTICAL_TO_V5"


@pytest.mark.parametrize("fault", ("fixed_hash", "dependency", "missing", "extra", "forwarding"))
def test_current_fixed_hash_dependency_roster_and_ast_drift_are_refused(monkeypatch, fault):
    pins, old, current, fixed = source_bundle()
    monkeypatch.setattr(subject, "CURRENT_FIXED_HASHES", fixed)
    if fault == "fixed_hash":
        current["src/quantbt/viz/domain_geometry.py"] += "# drift\n"
    elif fault == "dependency":
        current["src/quantbt/viz/domain_account.py"] += "# drift\n"
    elif fault == "missing":
        del current[subject.ROUTE_DEPENDENCIES[0]]
    elif fault == "extra":
        current["foreign.py"] = "# extra\n"
    else:
        path = "src/quantbt/viz/domain_views.py"
        current[path] = current[path].replace("account_panels(result)", "account_panels(other)")
    with pytest.raises(ValueError):
        subject.bind_sources(pins, old, current)
