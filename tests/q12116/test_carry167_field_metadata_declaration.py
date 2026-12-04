"""Tiny independent declarations and authenticated cold producer handoffs."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.q121_runtime.joint166_full_inputs import isolated_packages

isolated_packages(Path(__file__).resolve().parents[2])

from tests.q12116 import carry167_field_metadata_runner as runner
from tests.q12116.carry167_whole_metadata_cold import SCOPE, validate_public_declaration
from tools.q121_runtime import qualify as q


TABLES = (
    "trials", "candidates", "folds", "research_table_roster", "research_manifests",
    "public_wfo_metadata", "public_result_metadata", "public_wfo_fields", "public_result_references",
    "public_meta_records", "public_meta_tasks", "public_meta_snapshots", "public_meta_models",
    "public_meta_observed_revisions", "public_meta_metadata", "meta_snapshots", "meta_models",
    "meta_decisions", "meta_origins", "meta_runtime_metadata",
)
ORIGINS = {"meta_snapshots", "public_meta_snapshots", "meta_models", "meta_decisions", "meta_origins"}


def declaration():
    return dict(schema="quantbt.q121167.public_metadata_declaration.v1", scope=SCOPE,
        tables={name:[dict(rows=1, logical_digest=f"{i:064x}")
                      for i in range(28 if name in ORIGINS else 1)] for name in TABLES},
        population=dict(generations=4116, tasks=7701, spans=8233, accounts=4117),
        independent_of_writer=True, financial_invocations=0, optimizer_proposals=0, model_fits=0)


@pytest.fixture(autouse=True)
def tiny_disk_budget(tmp_path):
    yield
    files = [path.stat() for path in tmp_path.rglob("*") if path.is_file()]
    assert sum(info.st_size for info in files) < 1024**2
    assert sum(info.st_blocks * 512 for info in files) < 1024**2


def test_exact_fixture_declaration_is_preserved_without_copy_or_coercion():
    value = declaration()
    before = deepcopy(value)
    assert validate_public_declaration(value) is value
    assert value == before
    assert len(value["tables"]) == 20


@pytest.mark.parametrize("field,value", [
    ("schema", "wrong"), ("scope", "wrong"), ("independent_of_writer", 1),
    ("financial_invocations", 1), ("optimizer_proposals", 1), ("model_fits", 1),
    ("financial_invocations", False), ("optimizer_proposals", 0.0), ("model_fits", None),
    ("population", None), ("tables", []),
])
def test_declaration_rejects_wrong_authority_and_scalar_types(field, value):
    item = declaration()
    item[field] = value
    with pytest.raises(ValueError, match="independent public metadata declaration"):
        validate_public_declaration(item)


@pytest.mark.parametrize("change", ["missing_key", "extra_key", "missing_table", "extra_table",
    "missing_population", "extra_population", "changed_population", "float_population"])
def test_declaration_rejects_roster_or_population_changes(change):
    value = declaration()
    if change == "missing_key": del value["scope"]
    elif change == "extra_key": value["financial_authority"] = True
    elif change == "missing_table": del value["tables"]["folds"]
    elif change == "extra_table": value["tables"]["unknown"] = value["tables"]["folds"]
    elif change == "missing_population": del value["population"]["accounts"]
    elif change == "extra_population": value["population"]["unknown"] = 0
    elif change == "changed_population": value["population"]["accounts"] += 1
    else: value["population"]["accounts"] = 4117.0
    with pytest.raises(ValueError, match="independent public metadata declaration"):
        validate_public_declaration(value)


@pytest.mark.parametrize("row", [None, {}, dict(rows=1), dict(rows=1, logical_digest="a" * 64, extra=None),
    dict(rows=True, logical_digest="a" * 64), dict(rows=-1, logical_digest="a" * 64),
    dict(rows=1000001, logical_digest="a" * 64), dict(rows=1, logical_digest="A" * 64),
    dict(rows=1, logical_digest="a" * 63), dict(rows=1, logical_digest=None)])
def test_declaration_rejects_malformed_chunk_identity(row):
    value = declaration()
    value["tables"]["trials"] = [row]
    with pytest.raises(ValueError, match="metadata row/digest"):
        validate_public_declaration(value)


@pytest.mark.parametrize("rows", [None, (), [], [dict(rows=1, logical_digest="a" * 64)] * 4097])
def test_declaration_requires_finite_nonempty_chunk_roster(rows):
    value = declaration()
    value["tables"]["trials"] = rows
    with pytest.raises(ValueError, match="finite declared metadata chunk roster"):
        validate_public_declaration(value)


@pytest.mark.parametrize("table", sorted(ORIGINS))
@pytest.mark.parametrize("change", ["missing", "extra", "merged"])
def test_declaration_keeps_each_of_28_origin_chunks(table, change):
    value = declaration()
    rows = value["tables"][table]
    if change == "missing": rows.pop()
    elif change == "extra": rows.append(dict(rows=1, logical_digest="f" * 64))
    else: rows[0]["rows"] = 2
    with pytest.raises(ValueError, match="full28origin"):
        validate_public_declaration(value)


@pytest.mark.parametrize("table", ["public_wfo_metadata", "public_result_metadata"])
@pytest.mark.parametrize("change", ["grouped", "too_many"])
def test_declaration_requires_field_wise_public_metadata(table, change):
    value = declaration()
    if change == "grouped": value["tables"][table][0]["rows"] = 2
    else: value["tables"][table] *= 65
    with pytest.raises(ValueError, match="one public metadata field"):
        validate_public_declaration(value)


def producer(tmp_path, *, change=None):
    context = SimpleNamespace(root=tmp_path, lane=tmp_path / "lane")
    out = context.lane / "commands/public-declare"
    out.mkdir(parents=True)
    q.save(context.lane / "seal.json", dict(source="authored-source-and-input-pin"))
    value = declaration()
    if change == "invalid_declaration": value["tables"].pop("folds")
    q.save(out / "declaration.json", value)
    reference = dict(declaration_sha256=q.digest(out / "declaration.json"),
        source_seal_sha256=q.digest(context.lane / "seal.json"), input_manifest_sha256=runner.METADATA_SHA)
    if change == "wrong_declaration_hash": reference["declaration_sha256"] = "0" * 64
    if change == "wrong_source_hash": reference["source_seal_sha256"] = "0" * 64
    if change == "wrong_input_hash": reference["input_manifest_sha256"] = "0" * 64
    if change == "extra_reference_key": reference["unknown"] = None
    q.save(out / "declaration-reference.json", reference)
    receipt = dict(status="PASS", source_unchanged=True, python_financial_calls=0)
    if change == "failed_receipt": receipt["status"] = "FAIL_RETAINED"
    if change == "changed_source": receipt["source_unchanged"] = False
    if change == "financial_call": receipt["python_financial_calls"] = 1
    if change == "bool_financial_count": receipt["python_financial_calls"] = False
    q.save(out / "receipt.json", receipt)
    pin_name = str((out / "declaration-reference.json").relative_to(context.root))
    custody = dict(status="PASS", controller_receipt_sha256=q.digest(out / "receipt.json"),
        evidence_pins={pin_name:q.digest(out / "declaration-reference.json")})
    if change == "failed_custody": custody["status"] = "FAIL_RETAINED"
    if change == "wrong_receipt_hash": custody["controller_receipt_sha256"] = "0" * 64
    if change == "wrong_reference_pin": custody["evidence_pins"][pin_name] = "0" * 64
    if change == "missing_reference_pin": custody["evidence_pins"].clear()
    q.save(out / "custody.json", custody)
    if change == "missing_declaration": (out / "declaration.json").unlink()
    return context, value


def test_consumer_authenticates_producer_custody_source_and_input(tmp_path):
    context, value = producer(tmp_path)
    assert runner.checked_declaration(context) == value


@pytest.mark.parametrize("change", ["invalid_declaration", "wrong_declaration_hash", "wrong_source_hash",
    "wrong_input_hash", "extra_reference_key", "failed_receipt", "changed_source", "financial_call",
    "bool_financial_count", "failed_custody", "wrong_receipt_hash", "wrong_reference_pin",
    "missing_reference_pin", "missing_declaration"])
def test_consumer_rejects_unqualified_or_changed_declaration(tmp_path, change):
    context, _ = producer(tmp_path, change=change)
    with pytest.raises((ValueError, OSError)):
        runner.checked_declaration(context)
