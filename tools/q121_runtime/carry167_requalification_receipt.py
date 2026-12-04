"""Current preparation receipt consumption; no execution or implicit recovery."""
import math
from pathlib import PurePosixPath

from . import campaign164_store as store

SCHEMA = "quantbt.q121167.complete_preparation_requalification.v1"
STATUS = "PASS_CURRENT_114_PREPARATION_REQUALIFICATION_NO_FINANCE"
SOURCE_STATUS = "PASS_EXACT_PREPARATION_DEPENDENCIES_NOT_RUNTIME_OR_FINANCIAL_QUALIFICATION"


def _need(value, reason):
    store.require(value, "Carry current preparation receipt: " + reason)


def _sha(value):
    return type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _relative(value):
    _need(type(value) is str and value and value == value.strip(), "explicit relative evidence path required")
    path = PurePosixPath(value)
    _need(not path.is_absolute() and ".." not in path.parts and str(path) == value,
        "canonical repository-relative evidence path required")
    return path


def _read(root, name, digest, maximum=4 * 1024**2):
    _need(_sha(digest), "exact evidence SHA256 required")
    path = root / _relative(name)
    raw = store.read_file(path.parent, path.name, maximum)
    _need(store.digest(raw) == digest, "evidence changed: " + name)
    return raw


def validate_current_preparation(repository, reference, *, current_source_pins,
        historical_seal_sha256, historical_result_sha256):
    """Consume separately qualified custody, never rerun its source or builders."""
    root = store.absolute(repository)
    _need(root == root.resolve() and not root.is_symlink(), "canonical repository required")
    _need(type(reference) is dict and set(reference) == {"path", "sha256",
        "publisher_receipt_sha256", "publisher_custody_sha256"}, "pinned current receipt and publisher required")
    publisher = _relative(reference["path"]).parent
    published = store.json_object(_read(root, str(publisher / "receipt.json"), reference["publisher_receipt_sha256"]))
    publication = store.json_object(_read(root, str(publisher / "custody.json"), reference["publisher_custody_sha256"]))
    _need(published.get("status") == "PASS" and published.get("source_unchanged") is True
        and publication.get("status") == "PASS"
        and publication.get("controller_receipt_sha256") == reference["publisher_receipt_sha256"]
        and publication.get("evidence_pins", {}).get(reference["path"]) == reference["sha256"],
        "publisher did not complete custody for these exact receipt bytes")
    value = store.json_object(_read(root, reference["path"], reference["sha256"]))
    _need(value.get("schema") == SCHEMA and value.get("status") == STATUS,
        "separately qualified current receipt status required")
    _need(value.get("historical_seal_sha256") == historical_seal_sha256
        and value.get("historical_result_sha256") == historical_result_sha256,
        "historical preparation anchors differ")
    _need(type(current_source_pins) is dict and current_source_pins
        and value.get("current_source_pins") == current_source_pins,
        "current preparation source declaration drift")
    counts = dict(preparations=114, unique_request_objects=86, is_equal_pairs=28,
        new_preparations=0, financial_invocations=0, optimizer_proposals=0, raw_request_decodes=0)
    _need(all(type(value.get(k)) is int and value[k] == v for k, v in counts.items()),
        "complete original preparation census required")
    _need(value.get("original_lineage") == dict(preparation_02=17, preparation_03=93, current=4)
        and all(type(v) is int for v in value["original_lineage"].values()),
        "original preparation lineage differs")
    _need(value.get("dependency_status") == SOURCE_STATUS
        and value.get("decode_authority") == "AUTHENTICATED_PRIOR_COMPLETE_DECODE_WITH_IDENTICAL_ENCODED_BYTES",
        "current dependency and historical decode authority required")
    pins, producers = value.get("evidence_pins"), value.get("producer_commands")
    _need(type(pins) is dict and pins and all(type(k) is str and _sha(v) for k, v in pins.items()),
        "complete original and producer evidence pins required")
    _need(type(producers) is dict and set(producers) == {"pure", "architecture", "cold"},
        "three completed qualification commands required")
    for name, digest in pins.items():
        _read(root, name, digest, maximum=16 * 1024**2)
    seal_path, result_path = value.get("producer_seal"), value.get("cold_result")
    _need(type(seal_path) is str and seal_path in pins and type(result_path) is str and result_path in pins,
        "producer seal and cold result must be pinned")
    seal = store.json_object(_read(root, seal_path, pins[seal_path]))
    cold = store.json_object(_read(root, result_path, pins[result_path]))
    _need(seal.get("preparation_source_pins") == current_source_pins and seal.get("all_writers_done") is True,
        "producer seal is not the current closed-source declaration")
    _need(cold.get("status") == "PASS_CURRENT_COMPLETE_PREPARATION_COLD_PROOF"
        and all(cold.get(k) == value[k] and type(cold.get(k)) is int for k in counts)
        and cold.get("current_source_pins") == current_source_pins,
        "cold result and published census differ")
    for name, reference in producers.items():
        _need(type(reference) is str and reference in pins, "producer receipt must be independently pinned")
        row = store.json_object(_read(root, reference, pins[reference]))
        seconds = row.get("wall_seconds")
        _need(row.get("status") == "PASS" and row.get("source_unchanged") is True
            and type(seconds) in (int, float) and math.isfinite(seconds) and seconds >= 0
            and row.get("python_financial_calls") == 0 and type(row.get("python_financial_calls")) is int,
            "qualification command incomplete or financial: " + name)
        log = str(PurePosixPath(reference).with_name("command.log"))
        _need(log in pins and row.get("log_sha256") == pins[log], "producer log pin differs")
        custody_path = str(PurePosixPath(reference).with_name("custody.json"))
        _need(custody_path in pins, "complete producer custody required")
        custody = store.json_object(_read(root, custody_path, pins[custody_path]))
        _need(custody.get("status") == "PASS" and custody.get("controller_receipt_sha256") == pins[reference]
            and type(custody.get("wall_seconds")) in (int, float)
            and math.isfinite(custody["wall_seconds"]) and custody["wall_seconds"] >= seconds,
            "producer post-command custody is incomplete: " + name)
    return value
