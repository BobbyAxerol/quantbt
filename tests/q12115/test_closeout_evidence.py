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


def test_latency_reanalysis_retains_original_gates_and_ignores_warmups(tmp_path, monkeypatch):
    from tools.q121_runtime import public15_closeout as report

    monkeypatch.setattr(report, "ROOT", tmp_path)
    rows = [dict(type="sample", workload=workload, arm=arm, repetition=i, warmup=warmup,
        status="MEASURED", wall_ns=100+i, rss_before_bytes=1000,
        rss_after_bytes=1000, peak_rss_bytes=1100, financial_sha256="finance",
        wfo_lineage_sha256="lineage", contract_sha256="contract", callbacks=0,
        fills=None, commands=1, retained_output_bytes=42 if workload == "example" else 999)
        for workload in ("example", "other") for warmup, count in ((True, 3), (False, 20))
        for i in range(count) for arm in ("B0", "B1", "B2")]
    (tmp_path / "samples.jsonl").write_text("\n".join(json.dumps(v) for v in rows))
    (tmp_path / "summary.json").write_text("{}")
    original = [dict(gate="INCONCLUSIVE_ACTUAL_COUNTERS_UNAVAILABLE")]
    evidence = dict(warm=dict(path="summary.json", comparisons=original))
    # The source hash is recorded without changing the report's temporary root.
    monkeypatch.setattr(report, "reference", lambda path: {"path": str(path), "sha256": digest(path)})
    report.disclose_latency(dict(example=evidence))
    assert evidence["warm"]["comparisons"] is original
    assert original == [dict(gate="INCONCLUSIVE_ACTUAL_COUNTERS_UNAVAILABLE")]
    result = evidence["warm"]["descriptive_reanalysis"]
    assert all(row["measured_pairs"] == 20 and row["ratio_intervals"] for row in result["comparisons"])
    assert all(row["gate"] == "INCONCLUSIVE_ACTUAL_COUNTERS_UNAVAILABLE" for row in result["comparisons"])
    memory = report.memory_samples(dict(example=evidence))["example"]
    assert memory["samples"] == 20 and memory["max_retained_output_bytes"] == 42
