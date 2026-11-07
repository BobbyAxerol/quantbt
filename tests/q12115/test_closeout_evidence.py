"""Evidence counts and hashes cannot be replaced by a self-attested PASS."""

import json

import pytest

from tools.q121_runtime.public15_closeout import digest, junit_counts, receipt


def test_junit_counts_keep_failures_skips_and_errors_separate(tmp_path):
    path = tmp_path / "junit.xml"
    path.write_text("<testsuite><testcase/><testcase><failure/></testcase>"
                    "<testcase><error/></testcase><testcase><skipped/></testcase></testsuite>")
    assert junit_counts(path) == dict(passed=1, failed=1, errors=1, skipped=1)


@pytest.mark.parametrize("mutation", ("log", "pins", "exit", "source", "guard", "junit"))
def test_inconsistent_receipt_is_rejected(tmp_path, monkeypatch, mutation):
    from tools.q121_runtime import public15_closeout as report

    monkeypatch.setattr(report, "ROOT", tmp_path)
    log, pins = tmp_path / "command.log", tmp_path / "source-pins.json"
    log.write_text("retained command\n")
    pins.write_text("{}\n")
    value = dict(status="PASS", exit_code=0, source_unchanged=True, stop_reason=None,
                 log_sha256=digest(log), source_pins_sha256=digest(pins))
    if mutation in {"log", "pins"}:
        (log if mutation == "log" else pins).write_text("changed\n")
    elif mutation == "exit":
        value["exit_code"] = 1
    elif mutation == "source":
        value["source_unchanged"] = False
    elif mutation == "guard":
        value["stop_reason"] = "RESOURCE_GUARD"
    else:
        (tmp_path / "junit.xml").write_text("<testsuite><testcase><failure/></testcase></testsuite>")
    path = tmp_path / "receipt.json"
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        receipt(path)
