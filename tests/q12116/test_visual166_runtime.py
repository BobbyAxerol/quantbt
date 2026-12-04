"""Bounded source-only controls: byte writers and fake frames, never Figures."""
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from quantbt.viz import domain_renderer
from tools.q121_runtime import visual166_runtime as runtime
from tools.q121_runtime.visual166_custody import FigureBudget, export_custody


FORBIDDEN_NAMES = (
    "simulate", "backtest", "optimize_params", "full_report", "reduce_account",
    "path_metrics", "expected_shortfall", "contrast_intervals", "normalize",
    "scan_drawdown", "scan_ordered_mark_depth", "derived_returns",
)
PAGE_ONE = "Page 1 size: 576 x 432 pts\n"
PAGE_TWO = "Page 2 size: 576 x 432 pts\n"


def test_geometry_uses_exact_pinned_draw_list_not_all_locator_candidates():
    from tools.q121_runtime.visual166_geometry import drawn_tick_labels
    def label(name, visible=True):
        return SimpleNamespace(name=name, get_visible=lambda:visible)
    first, hidden, second = label("drawn"), label("hidden", False), label("second")
    inactive = label("off-view candidate")
    ticks = [SimpleNamespace(label1=first, label2=hidden, get_visible=lambda:True),
             SimpleNamespace(label1=second, label2=hidden, get_visible=lambda:True),
             SimpleNamespace(label1=inactive, label2=hidden, get_visible=lambda:False)]
    axis = SimpleNamespace(_update_ticks=lambda:ticks)
    assert drawn_tick_labels(axis) == [first, second]


def test_constructor_intent_creates_parent_and_never_overwrites(tmp_path):
    from tools.q121_runtime.visual166_worker import record_allocation
    folder = tmp_path/"new"/"allocations"
    record_allocation(folder, 1, True, prior_source_figures=6)
    path = folder/"attempt-001.json"
    assert json.loads(path.read_bytes()) == dict(index=1, allowed=True, prior_source_figures=6)
    before = path.read_bytes()
    with pytest.raises(FileExistsError):
        record_allocation(folder, 1, False, prior_source_figures=99)
    assert path.read_bytes() == before


def test_figure_budget_checks_allowance_before_initializer_and_restores():
    events = []

    class FakeFigure:
        def __init__(self, label, *, marker):
            events.append(("init", label, marker))
            self.label = label

    original = FakeFigure.__init__
    budget = FigureBudget(2, target=FakeFigure,
                          on_attempt=lambda number, allowed: events.append(
                              ("attempt", number, allowed, budget.started, budget.completed)))
    with budget as entered:
        assert entered is budget
        assert FakeFigure("first", marker=1).label == "first"
        assert FakeFigure("second", marker=2).label == "second"
        with pytest.raises(ValueError, match="before initialization"):
            FakeFigure("blocked", marker=3)
        assert (budget.attempted, budget.started, budget.completed) == (3, 2, 2)
    assert FakeFigure.__init__ is original
    assert events == [
        ("attempt", 1, True, 0, 0), ("init", "first", 1),
        ("attempt", 2, True, 1, 1), ("init", "second", 2),
        ("attempt", 3, False, 2, 2),
    ]


def test_figure_budget_counts_failed_constructor_and_restores_after_exception():
    initialized, attempts = [], []
    failure = LookupError("constructor failed")

    class FakeFigure:
        def __init__(self, fail=False):
            initialized.append(fail)
            if fail:
                raise failure

    original = FakeFigure.__init__
    budget = FigureBudget(1, target=FakeFigure,
                          on_attempt=lambda number, allowed: attempts.append((number, allowed)))
    with pytest.raises(RuntimeError, match="context escape"):
        with budget:
            with pytest.raises(LookupError) as caught:
                FakeFigure(fail=True)
            assert caught.value is failure
            with pytest.raises(ValueError, match="allowance exhausted"):
                FakeFigure()
            assert (budget.attempted, budget.started, budget.completed) == (2, 1, 0)
            raise RuntimeError("context escape")
    assert FakeFigure.__init__ is original
    assert initialized == [True]
    assert attempts == [(1, True), (2, False)]
    FakeFigure()
    assert initialized == [True, False]
    assert (budget.attempted, budget.started, budget.completed) == (2, 1, 0)


def test_zero_figure_budget_never_enters_initializer():
    attempts = []

    class FakeFigure:
        def __init__(self):
            pytest.fail("a zero allowance reached the constructor")

    original = FakeFigure.__init__
    with FigureBudget(0, target=FakeFigure,
                      on_attempt=lambda number, allowed: attempts.append((number, allowed))) as budget:
        with pytest.raises(ValueError, match="before initialization"):
            FakeFigure()
        assert (budget.attempted, budget.started, budget.completed) == (1, 0, 0)
    assert FakeFigure.__init__ is original
    assert attempts == [(1, False)]


@pytest.mark.parametrize("maximum", (-1, 1.0, True, None, "1"))
def test_invalid_figure_allowance_does_not_patch_target(maximum):
    class FakeFigure:
        def __init__(self):
            pass

    original = FakeFigure.__init__
    with pytest.raises(ValueError, match="finite nonnegative"):
        with FigureBudget(maximum, target=FakeFigure):
            pytest.fail("invalid Figure allowance entered")
    assert FakeFigure.__init__ is original


def assert_custody_record(root, row, payload, destination, stage, status):
    saved = root / "custody" / f"publication-01-stage-{stage:03d}{destination.suffix}"
    assert saved.read_bytes() == payload
    assert row == dict(
        path=str(saved), sha256=sha256(payload).hexdigest(), bytes=len(payload),
        destination=str(destination), status=status, publication=1, stage=stage,
        evidence="RENDER_OUTPUT_NOT_FINANCIAL_EXECUTION",
    )
    assert json.loads(Path(str(saved) + ".json").read_text()) == row


def test_export_custody_retains_complete_and_partial_writers_on_rollback(tmp_path):
    root = tmp_path.resolve() / "request"
    root.mkdir()
    destinations = (root / "first.png", root / "second.svg")
    payloads = (b"complete first writer\x00\xff", b"partial second writer\x00")
    called = []
    failure = RuntimeError("second byte writer failed")
    original = domain_renderer._publish

    def first(stream):
        called.append("first")
        stream.write(payloads[0])

    def second(stream):
        called.append("second")
        stream.write(payloads[1])
        raise failure

    with pytest.raises(RuntimeError, match="second byte writer failed") as caught:
        with export_custody(root) as records:
            assert domain_renderer._publish is not original
            domain_renderer._publish(destinations, (first, second))
    assert caught.value is failure
    assert domain_renderer._publish is original
    assert called == ["first", "second"]
    assert len(records) == 2
    for stage, (row, payload, destination, status) in enumerate(zip(
            records, payloads, destinations,
            ("COMPLETE_WRITER_STAGE", "PARTIAL_WRITER_FAILURE"), strict=True), 1):
        assert_custody_record(root, row, payload, destination, stage, status)
    assert all(not destination.exists() for destination in destinations)
    assert set(root.iterdir()) == {root / "custody"}
    assert {path.name for path in (root / "custody").iterdir()} == {
        "publication-01-stage-001.png", "publication-01-stage-001.png.json",
        "publication-01-stage-002.svg", "publication-01-stage-002.svg.json",
    }


def test_export_custody_preserves_normal_byte_publication(tmp_path):
    root = tmp_path.resolve() / "request"
    root.mkdir()
    destination = root / "export.pdf"
    payload = b"synthetic byte writer, not a rendered PDF"
    original = domain_renderer._publish
    with export_custody(root) as records:
        domain_renderer._publish((destination,), (lambda stream: stream.write(payload),))
        assert destination.read_bytes() == payload
        assert len(records) == 1
        assert_custody_record(root, records[0], payload, destination, 1, "COMPLETE_WRITER_STAGE")
    assert domain_renderer._publish is original
    assert set(root.iterdir()) == {destination, root / "custody"}


@pytest.mark.parametrize("location", ("nested", "sibling"))
def test_export_custody_rejects_nonexact_directory_before_any_writer(tmp_path, location):
    root = tmp_path.resolve() / "request"
    root.mkdir()
    outside = root / "nested" if location == "nested" else root.with_name("request-other")
    outside.mkdir()
    destinations = (root / "first.png", outside / "second.png")
    called = []
    original = domain_renderer._publish

    def writer(stream):
        called.append(True)
        stream.write(b"must not be written")

    with export_custody(root) as records:
        with pytest.raises(ValueError, match="exact owned request directory"):
            domain_renderer._publish(destinations, (writer, writer))
        assert records == []
    assert domain_renderer._publish is original
    assert called == []
    assert all(not destination.exists() for destination in destinations)
    assert list((root / "custody").iterdir()) == []
    assert list(outside.iterdir()) == []
    assert not list(root.glob(".*.tmp"))


@pytest.mark.parametrize("dimensions", ("576 x 432", "576.01 x 431.99"))
def test_pdf_info_parses_all_page_dimensions_from_text(dimensions):
    text = ("Title: synthetic metadata\nPages: 2\n"
            f"Page    2 size: {dimensions} pts (landscape)\n"
            f"Page    1 size: {dimensions} pts\nPage 1 rot: 0\n")
    result = runtime.pdf_info(text, 2, 800, 600)
    width, _, height = dimensions.split()
    assert result == dict(
        pages=2, page_sizes_points={"1": (float(width), float(height)),
                                   "2": (float(width), float(height))},
        parser="EXACT_PINNED_POPPLER_PDFINFO_NOT_RASTERIZED_PAGE_COMPARISON",
    )


@pytest.mark.parametrize("text", (
    pytest.param(PAGE_ONE + PAGE_TWO, id="missing-count"),
    pytest.param("Pages: 1\n" + PAGE_ONE + PAGE_TWO, id="wrong-count"),
    pytest.param("Pages: -2\n" + PAGE_ONE + PAGE_TWO, id="negative-count"),
    pytest.param("Pages: 2\nPages: 2\n" + PAGE_ONE + PAGE_TWO, id="duplicate-count"),
    pytest.param("Pages: two\n" + PAGE_ONE + PAGE_TWO, id="nonnumeric-count"),
    pytest.param("Pages: 2 extra\n" + PAGE_ONE + PAGE_TWO, id="ambiguous-count"),
    pytest.param("Pages: 2\n" + PAGE_TWO, id="missing-first-page"),
    pytest.param("Pages: 2\n" + PAGE_ONE, id="missing-second-page"),
    pytest.param("Pages: 2\n" + PAGE_ONE + PAGE_TWO + "Page 3 size: 576 x 432 pts\n",
                 id="extra-page"),
    pytest.param("Pages: 2\n" + PAGE_ONE + PAGE_TWO + PAGE_ONE, id="duplicate-dimensions"),
    pytest.param("Pages: 2\nPage 0 size: 576 x 432 pts\n" + PAGE_TWO, id="zero-page-index"),
    pytest.param("Pages: 2\nPage 1 size: 576 by 432 pts\n" + PAGE_TWO, id="wrong-separator"),
    pytest.param("Pages: 2\nPage 1 size: 576 x 432 px\n" + PAGE_TWO, id="wrong-unit"),
    pytest.param("Pages: 2\nPage 1 size: 576 x 432\n" + PAGE_TWO, id="missing-unit"),
    pytest.param("Pages: 2\nPage 1 size: wide x 432 pts\n" + PAGE_TWO, id="nonnumeric-width"),
    pytest.param("Pages: 2\nPage 1 size: -576 x 432 pts\n" + PAGE_TWO, id="negative-width"),
    pytest.param("Pages: 2\nPage 1 size: 576 x -432 pts\n" + PAGE_TWO, id="negative-height"),
    pytest.param("Pages: 2\nPage 1 size: 576.03 x 432 pts\n" + PAGE_TWO, id="wrong-width"),
    pytest.param("Pages: 2\nPage 1 size: 576 x 432.03 pts\n" + PAGE_TWO, id="wrong-height"),
    pytest.param("Pages: 2\nPage 1 size: nan x 432 pts\n" + PAGE_TWO, id="nan-width"),
    pytest.param("Pages: 2\nPage 1 size: 576 x inf pts\n" + PAGE_TWO, id="infinite-height"),
))
def test_pdf_info_rejects_page_count_and_dimension_mismatches(text):
    with pytest.raises(ValueError):
        runtime.pdf_info(text, 2, 800, 600)


@pytest.fixture
def owned_pdf(tmp_path):
    root = tmp_path.resolve() / "requests"
    path = root / "request-01" / "export.pdf"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"owned placeholder, not parsed or rendered")
    return root, path


def pdf_argv(path, pages="1"):
    return [str(runtime.PDFINFO), "-box", "-f", "1", "-l", pages, str(path)]


@pytest.mark.parametrize("container", (tuple, list))
@pytest.mark.parametrize("pages", ("1", "24"))
def test_permitted_pdf_argv_accepts_only_owned_exact_command(owned_pdf, container, pages):
    root, path = owned_pdf
    assert runtime.permitted_pdf_argv(container(pdf_argv(path, pages)), root) is True


def test_permitted_pdf_argv_rejects_changed_executable_flags_and_page_limits(owned_pdf):
    root, path = owned_pdf
    changes = (
        (0, "pdfinfo"), (0, "/usr/bin/other"), (1, "-meta"), (2, "-l"),
        (3, "2"), (3, 1), (4, "-f"), (5, 1), (5, "0"), (5, "25"),
        (5, "-1"), (5, "1.0"), (5, " 1"), (5, ""),
    )
    for index, replacement in changes:
        argv = pdf_argv(path)
        argv[index] = replacement
        assert runtime.permitted_pdf_argv(argv, root) is False, (index, replacement)


def test_permitted_pdf_argv_rejects_wrong_container_and_arity(owned_pdf):
    root, path = owned_pdf
    argv = pdf_argv(path)
    for invalid in (None, " ".join(argv), {"argv": argv}, iter(argv), argv[:-1], argv + ["-extra"]):
        assert runtime.permitted_pdf_argv(invalid, root) is False


@pytest.mark.parametrize("location", (
    "relative", "outside", "prefix-sibling", "missing", "directory", "wrong-suffix",
    "uppercase-suffix", "parent-traversal",
))
def test_permitted_pdf_argv_rejects_nonowned_or_noncanonical_paths(owned_pdf, tmp_path, location):
    root, path = owned_pdf
    if location == "relative":
        candidate = Path("requests/request-01/export.pdf")
    elif location == "outside":
        candidate = tmp_path.resolve() / "outside.pdf"
        candidate.write_bytes(b"outside")
    elif location == "prefix-sibling":
        candidate = root.with_name("requests-other") / "export.pdf"
        candidate.parent.mkdir()
        candidate.write_bytes(b"outside prefix sibling")
    elif location == "missing":
        candidate = path.with_name("missing.pdf")
    elif location == "directory":
        candidate = path.with_name("directory.pdf")
        candidate.mkdir()
    elif location in ("wrong-suffix", "uppercase-suffix"):
        candidate = path.with_suffix(".txt" if location == "wrong-suffix" else ".PDF")
        candidate.write_bytes(b"wrong suffix")
    else:
        candidate = path.parent / ".." / path.parent.name / path.name
        assert candidate.resolve() == path
    assert runtime.permitted_pdf_argv(pdf_argv(candidate), root) is False


def test_permitted_pdf_argv_rejects_symlink_predicate_without_creating_links(owned_pdf, monkeypatch):
    root, path = owned_pdf
    original = Path.is_symlink
    monkeypatch.setattr(Path, "is_symlink", lambda candidate: candidate == path or original(candidate))
    assert runtime.permitted_pdf_argv(pdf_argv(path), root) is False


def fake_frame(name, module="quantbt.foo"):
    return SimpleNamespace(f_globals={"__name__": module}, f_code=SimpleNamespace(co_name=name))


def test_no_render_guard_includes_execution_drawdown_and_returns_names():
    assert runtime.FORBIDDEN == frozenset(FORBIDDEN_NAMES)


@pytest.mark.parametrize("name", FORBIDDEN_NAMES)
def test_no_render_guard_blocks_each_forbidden_call_without_executing_it(name):
    denied = []
    guard = runtime.no_render_calls(denied)
    with pytest.raises(ValueError, match="cannot execute or recompute financial metrics"):
        guard(fake_frame(name), "call", None)
    assert denied == [name]


@pytest.mark.parametrize("module", ("unrelated.module", "quantbt", "quantbtx.foo", ""))
def test_no_render_guard_allows_same_names_in_unrelated_modules(module):
    denied = []
    guard = runtime.no_render_calls(denied)
    for name in FORBIDDEN_NAMES:
        assert guard(fake_frame(name, module), "call", None) is None
    assert denied == []


def test_no_render_guard_ignores_noncall_events_and_unlisted_functions():
    denied = []
    guard = runtime.no_render_calls(denied)
    for event in ("line", "return", "exception", "c_call"):
        for name in FORBIDDEN_NAMES:
            assert guard(fake_frame(name), event, None) is None
    assert guard(fake_frame("paint_recorded_values"), "call", None) is None
    frame = SimpleNamespace(f_globals={}, f_code=SimpleNamespace(co_name="simulate"))
    assert guard(frame, "call", None) is None
    assert denied == []
