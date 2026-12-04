"""Synthetic planning/argv contracts only: no figures, accounts or PDF process."""

from collections import Counter
from dataclasses import dataclass, replace
from importlib import import_module
import json
import sys
from types import MappingProxyType, SimpleNamespace

import pytest


ROLES = ("triangle", "basket", "shared")
CANVASES = ((1440, 1000), (720, 1100))
THEMES = ("light", "dark")
PRESETS = dict(triangle="arbitrage", basket="arbitrage", shared="portfolio")
# These are mocked page counts, not pins or claims about actual retained inputs.
PAGE_COUNTS = dict(triangle=(18, 28), basket=(13, 18), shared=(8, 10))


@dataclass(frozen=True)
class FakeResult:
    key: str


@pytest.fixture(autouse=True)
def unchanged_matplotlib_inventory():
    def inventory():
        return frozenset(name for name in tuple(sys.modules)
                         if name == "matplotlib" or name.startswith("matplotlib."))

    before = inventory()
    yield
    assert inventory() == before, "pure planning must not import Matplotlib"


@pytest.fixture
def render_module(unchanged_matplotlib_inventory):
    return import_module("tools.q121_runtime.domains166_render")


@pytest.fixture
def planning(monkeypatch, render_module):
    from quantbt.viz.domain_types import DomainPanel, DomainView
    from tools.q121_runtime.visual166_inputs import view_digest

    sources = {
        role: MappingProxyType(dict(result=FakeResult(role), preset=PRESETS[role],
                                    manifest_sha256=str(index + 1) * 64))
        for index, role in enumerate(ROLES)
    }
    views = {
        role: DomainView("financial", PRESETS[role], "auto", (
            DomainPanel(role, "Retained " + role, "native counts",
                        facts=(("Source", role),)),
        ), metadata=(("result_key", role),))
        for role in ROLES
    }
    counts = {(role, (width / 100, height / 100)): PAGE_COUNTS[role][index]
              for role in ROLES for index, (width, height) in enumerate(CANVASES)}
    builds, layouts = [], []

    def build_domain_view(result, *, preset="account", scope="auto"):
        assert isinstance(result, FakeResult)
        assert result is sources[result.key]["result"], "source result was replaced"
        view = replace(views[result.key], preset=preset, scope=scope)
        builds.append((result, preset, view))
        return view

    def plan_pages(view, figsize):
        assert any(view is built for _, _, built in builds)
        key = (view.panels[0].key, tuple(figsize))
        layouts.append(key)
        return (None,) * counts[key]

    monkeypatch.setattr(render_module, "build_domain_view", build_domain_view)
    monkeypatch.setattr(render_module, "plan_pages", plan_pages)
    return SimpleNamespace(module=render_module, sources=sources, views=views,
                           counts=counts, builds=builds, layouts=layouts,
                           digest=view_digest)


def assert_whole_batches(plan):
    jobs = {job["id"]: job for job in plan["jobs"]}
    assert len(jobs) == len(plan["jobs"])
    assert type(plan["batches"]) is list
    flattened = []
    for batch in plan["batches"]:
        assert type(batch) is list
        assert 1 <= len(batch) <= 4
        assert all(job_id in jobs for job_id in batch)
        assert sum(jobs[job_id]["pages"] for job_id in batch) <= 32
        flattened.extend(batch)
    assert Counter(flattened) == Counter(jobs.keys())


def test_known_mocked_census_is_stable_complete_and_json_primitive(planning):
    plan = planning.module.render_plan(planning.sources)
    assert plan == planning.module.render_plan(planning.sources)
    assert plan == planning.module.render_plan(dict(reversed(tuple(planning.sources.items()))))
    assert type(plan) is dict
    assert json.loads(json.dumps(plan, allow_nan=False, sort_keys=True)) == plan
    assert type(plan["jobs"]) is list
    assert len(plan["jobs"]) == plan["logical_requests"] == 12
    assert plan["figure_instances"] == 190
    assert plan["expected_export_files"] == 392

    combinations = Counter()
    required = {"id", "role", "preset", "theme", "width", "height", "pages",
                "view_digest", "source_manifest_sha256"}
    for job in plan["jobs"]:
        assert type(job) is dict and required <= job.keys()
        assert type(job["id"]) is str and job["id"]
        role = job["role"]
        assert role in ROLES
        source = planning.sources[role]
        assert job["preset"] == source["preset"]
        assert job["source_manifest_sha256"] == source["manifest_sha256"]
        assert job["view_digest"] == planning.digest(planning.views[role])
        assert type(job["width"]) is int and type(job["height"]) is int
        assert type(job["pages"]) is int and 1 <= job["pages"] <= 32
        dimensions = (job["width"], job["height"])
        assert dimensions in CANVASES and job["theme"] in THEMES
        assert job["pages"] == PAGE_COUNTS[role][CANVASES.index(dimensions)]
        combinations[(role, job["theme"], dimensions)] += 1
    assert combinations == Counter({(role, theme, size): 1
                                    for role in ROLES for theme in THEMES
                                    for size in CANVASES})
    assert Counter(job["role"] for job in plan["jobs"]) == Counter(dict.fromkeys(ROLES, 4))
    assert plan["figure_instances"] == sum(job["pages"] for job in plan["jobs"])
    assert plan["expected_export_files"] == sum(2 * job["pages"] + 1 for job in plan["jobs"])
    assert set(planning.layouts) == set(planning.counts)
    assert_whole_batches(plan)


@pytest.mark.parametrize("pages", (1, 32))
def test_inclusive_page_limits_and_four_job_batch_cap(planning, pages):
    planning.counts.update(dict.fromkeys(planning.counts, pages))
    plan = planning.module.render_plan(planning.sources)
    assert len(plan["jobs"]) == plan["logical_requests"] == 12
    assert all(job["pages"] == pages for job in plan["jobs"])
    assert plan["figure_instances"] == 12 * pages
    assert plan["expected_export_files"] == 12 * (2 * pages + 1)
    assert_whole_batches(plan)
    if pages == 32:
        assert all(len(batch) == 1 for batch in plan["batches"])


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("canvas", CANVASES)
@pytest.mark.parametrize("pages", (0, 33))
def test_invalid_whole_job_pages_are_rejected_not_truncated(planning, role, canvas, pages):
    dimensions = tuple(value / 100 for value in canvas)
    planning.counts[(role, dimensions)] = pages
    with pytest.raises(ValueError):
        planning.module.render_plan(planning.sources)
    assert (role, dimensions) in planning.layouts


@pytest.mark.parametrize("role", ROLES)
def test_missing_role_is_rejected(planning, role):
    sources = dict(planning.sources)
    del sources[role]
    with pytest.raises(ValueError):
        planning.module.render_plan(sources)


@pytest.mark.parametrize("replace_required_role", (False, True))
def test_unexpected_role_is_rejected_even_with_three_entries(planning, replace_required_role):
    sources = dict(planning.sources)
    sources["unexpected"] = sources["shared"]
    if replace_required_role:
        del sources["shared"]
    with pytest.raises(ValueError):
        planning.module.render_plan(sources)


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("key", ("result", "preset", "manifest_sha256"))
def test_missing_required_source_key_is_rejected(planning, role, key):
    sources = dict(planning.sources)
    incomplete = dict(sources[role])
    del incomplete[key]
    sources[role] = MappingProxyType(incomplete)
    with pytest.raises(ValueError):
        planning.module.render_plan(sources)


def test_presets_and_replay_alias_keep_source_identity_sha_and_immutable_refs(planning):
    refs = {role: source for role, source in planning.sources.items()}
    snapshots = {role: dict(source) for role, source in refs.items()}
    original_digests = {role: planning.digest(view) for role, view in planning.views.items()}
    original = planning.module.render_plan(planning.sources)
    aliases = {role: MappingProxyType({**source, "preset": "replay"})
               for role, source in planning.sources.items()}
    alias_plan = planning.module.render_plan(aliases)
    for job in alias_plan["jobs"]:
        role = job["role"]
        alias_view = replace(planning.views[role], preset="replay")
        assert job["preset"] == "replay"
        assert job["source_manifest_sha256"] == snapshots[role]["manifest_sha256"]
        # The digest includes the requested preset; aliases preserve panel identity.
        assert job["view_digest"] == planning.digest(alias_view)
        assert planning.digest(replace(alias_view, preset=PRESETS[role])) == original_digests[role]
    for role in ROLES:
        assert planning.sources[role] is refs[role]
        assert dict(planning.sources[role]) == snapshots[role]
        assert aliases[role]["result"] is snapshots[role]["result"]
        assert aliases[role]["preset"] == "replay"
        assert planning.digest(planning.views[role]) == original_digests[role]
        presets = {preset for result, preset, _ in planning.builds
                   if result is snapshots[role]["result"]}
        assert presets == {PRESETS[role], "replay"}
    assert alias_plan["figure_instances"] == original["figure_instances"]
    assert alias_plan["expected_export_files"] == original["expected_export_files"]
    assert_whole_batches(alias_plan)


@pytest.fixture
def owned_pdf(tmp_path):
    root = tmp_path.resolve() / "exports"
    path = root / "triangle" / "view.pdf"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"placeholder only; no PDF parser or renderer is invoked")
    return root, path


def pdf_command(path, pages="28"):
    return ["/usr/bin/pdfinfo", "-box", "-f", "1", "-l", pages, str(path)]


@pytest.mark.parametrize("container", (list, tuple))
@pytest.mark.parametrize("pages", ("1", "28", "32"))
def test_pdf_argv_accepts_pinned_owned_command_including_28_pages(render_module, owned_pdf, container, pages):
    root, path = owned_pdf
    argv = container(pdf_command(path, pages))
    before = list(argv)
    assert render_module.pdf_argv(argv, root) is True
    assert list(argv) == before


@pytest.mark.parametrize("index,value", (
    (0, "pdfinfo"), (0, "/usr/local/bin/pdfinfo"),
    (1, "-meta"), (2, "-l"), (3, "2"), (4, "-f"),
    (5, "0"), (5, "33"), (5, "-1"), (5, "1.0"), (5, 28),
))
def test_pdf_argv_rejects_changed_executable_flags_and_page_limits(render_module, owned_pdf, index, value):
    root, path = owned_pdf
    argv = pdf_command(path)
    argv[index] = value
    assert render_module.pdf_argv(argv, root) is False


@pytest.mark.parametrize("extra", ("-meta", "another.pdf"))
def test_pdf_argv_rejects_extra_arguments(render_module, owned_pdf, extra):
    root, path = owned_pdf
    assert render_module.pdf_argv(pdf_command(path) + [extra], root) is False


@pytest.mark.parametrize("location", (
    "relative", "outside", "prefix-sibling", "escape", "missing", "directory", "wrong-suffix",
))
def test_pdf_argv_rejects_nonlocal_nonowned_or_nonregular_paths(render_module, owned_pdf, tmp_path, location):
    root, path = owned_pdf
    if location == "relative":
        candidate = path.relative_to(tmp_path)
    elif location in {"outside", "escape"}:
        outside = tmp_path.resolve() / "outside.pdf"
        outside.write_bytes(b"outside placeholder")
        candidate = outside if location == "outside" else root / ".." / outside.name
    elif location == "prefix-sibling":
        candidate = root.with_name(root.name + "-other") / "view.pdf"
        candidate.parent.mkdir()
        candidate.write_bytes(b"sibling placeholder")
    elif location == "missing":
        candidate = path.with_name("missing.pdf")
    elif location == "directory":
        candidate = path.with_name("directory.pdf")
        candidate.mkdir()
    else:
        candidate = path.with_suffix(".txt")
        candidate.write_bytes(b"wrong suffix placeholder")
    assert render_module.pdf_argv(pdf_command(candidate), root) is False


@pytest.mark.parametrize("link_kind", ("file", "parent"))
def test_pdf_argv_rejects_symlink_files_and_parent_directories(render_module, owned_pdf, link_kind):
    root, path = owned_pdf
    if link_kind == "file":
        candidate = path.with_name("linked.pdf")
        candidate.symlink_to(path)
    else:
        link = root / "linked-directory"
        link.symlink_to(path.parent, target_is_directory=True)
        candidate = link / path.name
    assert candidate.is_file()
    assert render_module.pdf_argv(pdf_command(candidate), root) is False
