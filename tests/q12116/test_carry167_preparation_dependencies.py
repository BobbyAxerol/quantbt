"""Authored exact-source reuse proofs, never execute any source under review."""
from types import SimpleNamespace as NS

import pytest

from tools.q121_runtime import campaign164_store as store
from tools.q121_runtime import carry167_preparation_dependencies as deps


def fixture(root):
    old, current = {}, {}
    def write(name, raw, *, previous=None):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        current[name] = store.digest(raw)
        old[name] = store.digest(raw if previous is None else previous)
    runtime = b"def runtime_grant(context, *, now=None):\n    return 1\n"
    grant_test = b"def grant_tree(root, patch):\n    return 'audited'\n"
    write(deps.RUNTIME, runtime.replace(b"return 1", b"return 2"), previous=runtime)
    write(deps.GRANT_TEST, grant_test.replace(b"audited", b"current"),
        previous=grant_test.replace(b"audited", b"original"))
    endpoint = "src/quantbt/endpoint.py"
    write(endpoint, b"def untouched_request_constructor():\n    return 'audited'\n",
        previous=b"def untouched_request_constructor():\n    return 'original'\n")
    write("src/provider.py", b"# pinned request builder, never executed\n")
    write(".deps/numeric.py", b"# exact original dependency bytes\n")
    source = {k:v for k,v in old.items() if not k.startswith(".deps/")}
    reviewed = dict(changed=[dict(path=deps.GRANT_TEST, historical_sha256=old[deps.GRANT_TEST],
        current_sha256=store.digest(grant_test)), dict(path=endpoint,
        historical_sha256=old[endpoint], current_sha256=current[endpoint])], added=[])
    current.pop(".deps/numeric.py")
    addition = "src/quantbt/optimization/source_work_plan.py"
    path = root / addition
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"# explicitly reviewed uncalled module\n")
    current[addition] = store.digest(path.read_bytes())
    reviewed["added"].append(dict(path=addition, current_sha256=current[addition]))
    new_tool = "tools/q121_runtime/carry167_complete_preparation.py"
    path = root / new_tool
    path.write_bytes(b"# explicitly current qualification tool\n")
    current[new_tool] = store.digest(path.read_bytes())
    return NS(root=root, historical_seal=dict(pins=old, source_pins=source), reviewed_source=reviewed,
        current_source_pins=current, runtime_preimage=runtime, grant_test_preimage=grant_test)


def verify(value, **changes):
    options = {key:getattr(value,key) for key in ("historical_seal", "reviewed_source", "current_source_pins",
        "runtime_preimage", "grant_test_preimage")}
    options.update(changes)
    return deps.verify_preparation_dependencies(value.root, **options)


def rewrite(value, name, raw, *, repin=False):
    path = value.root / name
    path.write_bytes(raw)
    if repin: value.current_source_pins[name] = store.digest(raw)


def test_exact_review_and_only_body_integration_keep_original_dependencies(tmp_path):
    value = fixture(tmp_path)
    before = {str(p):p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    result = verify(value)
    assert result["historical_pins"] == 5 and result["historical_source_files"] == 4
    assert len(result["exceptions"]) == 3
    assert result["request_builders_called"] == result["financial_invocations"] == 0
    assert result["current_qualification_tools"] == ["tools/q121_runtime/carry167_complete_preparation.py"]
    assert before == {str(p):p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    result["current_source_pins"].clear()
    assert value.current_source_pins


@pytest.mark.parametrize("name", ["src/provider.py", ".deps/numeric.py",
    "src/quantbt/endpoint.py", "src/quantbt/optimization/source_work_plan.py"])
def test_changed_request_or_schema_or_reviewed_source_cannot_be_redeclared(tmp_path, name):
    value = fixture(tmp_path)
    rewrite(value, name, b"import unknown_builder\n", repin=name in value.current_source_pins)
    with pytest.raises(ValueError): verify(value)


@pytest.mark.parametrize("kind", ["unknown_addition", "forged_reviewed_addition", "missing_addition",
    "missing_original", "unknown_exception", "wrong_old_hash", "wrong_current_declaration"])
def test_incomplete_or_forged_source_population_rejected(tmp_path, kind):
    value = fixture(tmp_path)
    if kind in {"unknown_addition", "forged_reviewed_addition"}:
        path = tmp_path / "src/evil.py"
        path.write_bytes(b"# unknown incoming import edge\n")
        value.current_source_pins["src/evil.py"] = store.digest(path.read_bytes())
        if kind == "forged_reviewed_addition":
            value.reviewed_source["added"].append(dict(path="src/evil.py", current_sha256=value.current_source_pins["src/evil.py"]))
    elif kind == "missing_addition":
        del value.current_source_pins["src/quantbt/optimization/source_work_plan.py"]
    elif kind == "missing_original":
        (tmp_path / "src/provider.py").unlink()
    elif kind == "unknown_exception":
        value.reviewed_source["changed"].append(dict(path="src/provider.py",
            historical_sha256=value.historical_seal["source_pins"]["src/provider.py"], current_sha256="b"*64))
    elif kind == "wrong_old_hash":
        value.reviewed_source["changed"][0]["historical_sha256"] = "b"*64
    else:
        value.current_source_pins["src/provider.py"] = "b"*64
    with pytest.raises((ValueError, OSError)): verify(value)


@pytest.mark.parametrize("change", [b"import new_edge\n", b"MAGIC = 2\n",
    b"def other():\n    return 3\n", b"@new_decorator\n"])
def test_runtime_integration_cannot_add_imports_globals_other_bodies_or_decorators(tmp_path, change):
    value = fixture(tmp_path)
    raw = change + (tmp_path / deps.RUNTIME).read_bytes()
    rewrite(value, deps.RUNTIME, raw, repin=True)
    with pytest.raises(ValueError, match="declared function body"): verify(value)


@pytest.mark.parametrize("field", ["runtime_preimage", "grant_test_preimage"])
def test_preimages_must_match_the_original_authority(tmp_path, field):
    value = fixture(tmp_path)
    with pytest.raises(ValueError, match="preimage"):
        verify(value, **{field:b"def forged():\n    pass\n"})


def test_runtime_and_test_integration_headers_are_not_body_exceptions(tmp_path):
    value = fixture(tmp_path)
    raw = (tmp_path / deps.RUNTIME).read_bytes().replace(b"now=None", b"now=7")
    rewrite(value, deps.RUNTIME, raw, repin=True)
    with pytest.raises(ValueError, match="declared function body"): verify(value)
    value = fixture(tmp_path / "second")
    raw = (value.root / deps.GRANT_TEST).read_bytes().replace(b"grant_tree(root, patch)", b"grant_tree(root)")
    rewrite(value, deps.GRANT_TEST, raw, repin=True)
    with pytest.raises(ValueError, match="declared function body"): verify(value)


def test_read_capacity_and_symlink_ownership_are_not_waived(tmp_path):
    value = fixture(tmp_path)
    with pytest.raises(ValueError, match="read/time budget"):
        verify(value, maximum_bytes=1)
    path = tmp_path / "src/provider.py"
    path.unlink()
    path.symlink_to(tmp_path / ".deps/numeric.py")
    with pytest.raises((ValueError, OSError)): verify(value)
