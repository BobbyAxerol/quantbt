"""Static preparation checks; no financial execution, installation or build."""

import ast
from hashlib import sha256
from pathlib import Path
import subprocess
import zipfile

import pytest

from tools import check_endpoint_compatibility as api
from tools import generate_public_api_inventory as inventory
from tools import m5_12_release120_amendment as release120
from tools import portfolio_repair_source_guard as guard
from tools import public_inventory_source_amendment as amendment
from tools.check_release_artifacts import inspect_artifact


ROOT = Path(__file__).resolve().parents[1]


def args(source):
    return ast.parse("def method(" + source + "): pass").body[0].args


@pytest.mark.parametrize("old,new", [
    ("self, x=1", "self, x=1, *, reporting=None"),
    ("cls, strategy, **kwargs", "cls, strategy, execution_endpoint=None, **kwargs"),
])
def test_additive_optional_signatures(old, new):
    assert api.breaking_changes(args(old), args(new)) == []


@pytest.mark.parametrize("new", ["self", "self, x=2", "self, y, x=1", "self, *, x=1", "self, x=1, *, required"])
def test_signature_breaks_are_detected(new):
    assert api.breaking_changes(args("self, x=1"), args(new))


@pytest.mark.parametrize("before,after", [
    ("@classmethod\ndef method(cls): pass", "def method(cls): pass"),
    ("@staticmethod\ndef method(): pass", "def method(): pass"),
    ("def method(self): pass", "async def method(self): pass"),
])
def test_method_binding_and_async_breaks_are_detected(before, after):
    assert api.method_breaking_changes(ast.parse(before).body[0], ast.parse(after).body[0])


@pytest.mark.parametrize("baseline", ["v1.1.1", "8f7df9d"])
def test_endpoint_baselines_are_additive(baseline):
    result = api.audit(baseline)
    breaking = {name: delta["breaking"] for name, delta in result["changed_signatures"].items()
                if delta["breaking"]}
    assert result["breaking_signature_change"]
    assert breaking == {"prepare_execution_plan": ["removed or changed parameter: timing_contract"]}
    plan = result["changed_signatures"]["prepare_execution_plan"]
    before = api.parameters(args(plan["before"]))
    after = api.parameters(args(plan["after"]))
    assert before["timing_contract"] == ("keyword_only", ast.dump(ast.Constant("event_lifecycle_v3_next_open")))
    assert after["timing_contract"] == ("keyword_only", ast.dump(ast.Name(
        id="EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE", ctx=ast.Load())))
    assert not result["removed_methods"]
    assert not result["removed_exports"]
    added = {"alpha_portfolio", "event_driven_chronological", "intrabar_bracket_chronological"}
    if baseline == "v1.1.1":
        added.add("research_report")
    assert set(result["added_methods"]) == added

    # This reviewed source includes V3 retirement and the BAR1M market_inputs API.
    reviewed_commit = "92d78dafdfe89800bb27ce50560b4230314e7b23"
    reviewed_endpoint = subprocess.check_output(["git", "show", f"{reviewed_commit}:{api.ENDPOINT}"], cwd=ROOT)
    reviewed_exports = subprocess.check_output(["git", "show", f"{reviewed_commit}:{api.INIT}"], cwd=ROOT)
    reviewed_methods = api.methods(reviewed_endpoint)
    current_methods = api.methods((ROOT / api.ENDPOINT).read_bytes())
    assert len(reviewed_methods) == 50 and result["public_method_count"] == 51
    assert current_methods.keys() == reviewed_methods.keys() | {"alpha_portfolio"}
    mac = current_methods["alpha_portfolio"]
    assert ast.dump(mac.args) == ast.dump(args("cls, *, registry, market, seed: int = 0, **configuration"))
    assert api.callable_contract(mac) == api.callable_contract(ast.parse("@classmethod\ndef mac(cls): pass").body[0])
    for name, reviewed in reviewed_methods.items():
        method = current_methods[name]
        assert ast.dump(method.args) == ast.dump(reviewed.args), name
        assert api.callable_contract(method) == api.callable_contract(reviewed), name
    # R086 adds a typed specification, not an additional endpoint method.
    baseline = api.exports(reviewed_exports)
    assert "LinearPackageArbSpec" not in baseline
    current = (ROOT / api.INIT).read_bytes()
    assert api.exports(current) == baseline | {"LinearPackageArbSpec"}
    exported, = (ast.literal_eval(node.value) for node in ast.parse(current).body
                 if isinstance(node, ast.Assign)
                 and any(isinstance(target, ast.Name) and target.id == "__all__" for target in node.targets))
    assert len(exported) == len(set(exported))


def _release120_blob(name):
    digest = release120.manifest(guard)["sources"][name]["after_sha256"]
    return guard._blob(release120.SOURCE_COMMIT, name, digest)


def test_inventory_is_generated_and_refresh_is_metadata_only(tmp_path, monkeypatch):
    from tests.meta_selection.current_source_assertions import current_source_rejects_historical_certificate

    for path, value in inventory.generated_outputs().items():
        assert path.read_text() == value
    current_source_rejects_historical_certificate(guard.verify_current_source)

    for name in (amendment.NAME, amendment.EXPORT_NAME):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(_release120_blob(name))
    monkeypatch.setattr(inventory, "ROOT", tmp_path)
    monkeypatch.setattr(inventory, "PACKAGE_INIT", tmp_path / amendment.EXPORT_NAME)
    monkeypatch.setattr(inventory, "JSON_OUTPUT", tmp_path / amendment.NAME)
    updated, metadata_amendments = amendment.current_inventory_amendment(
        {amendment.NAME: amendment.BEFORE_SHA256}, tmp_path)
    assert updated == {amendment.NAME: amendment.AFTER_SHA256}
    assert metadata_amendments == [dict(
        path=amendment.NAME, before_sha256=amendment.BEFORE_SHA256,
        after_sha256=amendment.AFTER_SHA256, financial_source_changed=False)]


def test_inventory_normalization_rejects_unknown_source():
    name = amendment.NAME
    raw = _release120_blob(name)
    historical = release120.without_release120(raw, name, guard)
    assert sha256(historical).hexdigest() == amendment.AFTER_SHA256
    original = amendment.without_inventory_refresh(historical, name, guard)
    assert original == guard._blob(amendment.BASELINE_COMMIT, name, amendment.BEFORE_SHA256)

    current = (ROOT / name).read_bytes()
    assert current not in (raw, historical, original)
    assert release120.without_release120(current, name, guard) == current
    assert release120.without_release120(raw + b"\n", name, guard) == raw + b"\n"
    for other_name, value in [(name, current), (name, historical + b"\n"), (amendment.EXPORT_NAME, historical)]:
        assert amendment.without_inventory_refresh(value, other_name, guard) == value


def test_legacy_diagnostic_export_reconciliation_is_exact():
    name = amendment.EXPORT_NAME
    raw = _release120_blob(name)
    historical = release120.without_release120(raw, name, guard)
    assert historical == guard._blob(amendment.EXPORT_COMMIT, name, amendment.EXPORT_SHA256)
    before = amendment.without_diagnostic_root_exports(historical, name, guard)
    assert before == guard._blob(amendment.EXPORT_PARENT, name, amendment.EXPORT_PARENT_SHA256)

    current = (ROOT / name).read_bytes()
    assert current not in (raw, historical, before)
    assert release120.without_release120(current, name, guard) == current
    assert release120.without_release120(raw + b"\n", name, guard) == raw + b"\n"
    for other_name, value in [(name, current), (name, historical + b"\n"), ("unrelated.py", historical)]:
        assert amendment.without_diagnostic_root_exports(value, other_name, guard) == value


def test_inventory_current_admission_rejects_other_bytes(tmp_path):
    path = tmp_path / amendment.NAME
    path.parent.mkdir(parents=True)
    path.write_bytes((ROOT / amendment.NAME).read_bytes()+b"\n")
    with pytest.raises(AssertionError, match="unreviewed API inventory"):
        amendment.current_inventory_amendment({amendment.NAME: amendment.BEFORE_SHA256}, tmp_path)
    with pytest.raises(AssertionError, match="baseline differs"):
        amendment.current_inventory_amendment({amendment.NAME: "0"*64}, tmp_path)


def test_stale_inventory_is_not_current_source_qualification(tmp_path):
    path = tmp_path / amendment.NAME
    path.parent.mkdir(parents=True)
    path.write_bytes(guard._blob(amendment.BASELINE_COMMIT, amendment.NAME, amendment.BEFORE_SHA256))
    with pytest.raises(AssertionError, match="unreviewed API inventory"):
        amendment.current_inventory_amendment({amendment.NAME: amendment.BEFORE_SHA256}, tmp_path)


@pytest.mark.parametrize("name", ["upgrade/alphas/local.py", "upgrade/private/x.json", "upgrade/local/run.py",
                                   "upgrade/MODE5_INVARIANT_AND_ALPHA_PROFILING_SPEC_V1.md"])
def test_private_inputs_remain_ignored_and_untracked(name):
    assert subprocess.run(["git", "check-ignore", "-q", "--no-index", name], cwd=ROOT).returncode == 0
    assert subprocess.check_output(["git", "ls-files", "--", name], cwd=ROOT) == b""


@pytest.mark.parametrize("name", ["upgrade/implement.md", "docs/mode5/PUBLIC_CALIBRATION_V1.md", "tests/test_m5_12_preparation.py"])
def test_public_plan_and_tests_are_not_hidden(name):
    assert subprocess.run(["git", "check-ignore", "-q", "--no-index", name], cwd=ROOT).returncode == 1


def test_alias_of_private_source_is_rejected_in_synthetic_artifact(tmp_path):
    payload = b"# synthetic private strategy fixture; no real strategy content\n"
    artifact = tmp_path / "quantbt_engine-1.1.2-py3-none-any.whl"
    with zipfile.ZipFile(artifact, "w") as archive:
        archive.writestr("quantbt/renamed.py", payload)
        archive.writestr("quantbt_engine-1.1.2.dist-info/METADATA", "Name: quantbt-engine\nVersion: 1.1.2\n")
    findings = inspect_artifact(artifact, private_payload_hashes=frozenset([sha256(payload).hexdigest()]))
    assert any("private" in finding for finding in findings)


def test_sdist_manifest_explicitly_excludes_owner_inputs():
    text = (ROOT / "MANIFEST.in").read_text()
    assert "prune upgrade/alphas\n" in text
    assert "exclude upgrade/MODE5_INVARIANT_AND_ALPHA_PROFILING_SPEC_V1.md\n" in text
