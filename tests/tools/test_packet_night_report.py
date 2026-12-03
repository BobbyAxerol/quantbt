import json

import pytest

from tools.q121_runtime.packet_public import night_report as r


@pytest.fixture
def ledger_home(tmp_path, monkeypatch):
    monkeypatch.setattr(r, "ROOT", tmp_path)
    return tmp_path


def fixture(home, stage, number, outcomes):
    root = home/stage/("round-"+number)/"commands/pure"
    root.mkdir(parents=True)
    (root/"receipt.json").write_text(json.dumps(dict(stage=stage, status="PASS", kind="source",
        seconds=1.25, peak_owned_rss_bytes=1024)))
    rows = [dict(nodeid=node, when="call", outcome=outcome) for node, outcome in outcomes]
    (root/"nodes.jsonl").write_text("".join(json.dumps(x)+"\n" for x in rows))


def test_reconciliation_keeps_failure_and_corrected_distinct_pass_separate(ledger_home):
    (ledger_home/"baseline.json").write_text(json.dumps(dict(pins={"tests/old.py": "pinned"})))
    fixture(ledger_home, "N06", "01", (("tests/old.py::one", "passed"), ("tests/new.py::two", "failed")))
    fixture(ledger_home, "N06", "02", (("tests/new.py::two", "passed"),))
    row = r.test_ledger(ledger_home, authored_tests={"tests/new.py"})
    assert row["valid_distinct_pass"] == 2
    assert row["historical_failed_call_attempts"] == 1
    assert row["total_call_attempts"] == 3 and not row["currently_failed"]
    assert row["newly_authored_distinct_nodes"] == row["existing_regression_distinct_nodes"] == 1
    assert row["measured_command_seconds"] == 2.5
    assert [command["path"] for command in row["commands"]] == [
        "N06/round-01/commands/pure/receipt.json",
        "N06/round-02/commands/pure/receipt.json",
    ]


def test_duplicate_invocation_node_identity_is_not_double_counted(ledger_home):
    (ledger_home/"baseline.json").write_text('{"pins":{}}')
    fixture(ledger_home, "N07", "01", (("tests/new.py::one", "passed"), ("tests/new.py::one", "passed")))
    with pytest.raises(ValueError, match="duplicate call identity"):
        r.test_ledger(ledger_home)


def test_explicit_subtests_are_separate_from_unique_parent_calls(ledger_home):
    fixture(ledger_home, "N06", "01", (("tests/file.py::one", "passed"),))
    path = ledger_home/"N06/round-01/commands/pure/nodes.jsonl"
    with path.open("a") as stream:
        stream.write(json.dumps(dict(nodeid="tests/file.py::one", when="call", outcome="passed", subtest=True))+"\n")
    row = r.test_ledger(ledger_home)
    assert row["valid_distinct_pass"] == row["passed_call_attempts"] == row["subtest_call_records"] == 1


def test_historical_subtest_marker_bug_stays_ambiguous_not_a_second_pass(ledger_home):
    import hashlib
    node = "tests/old.py::Cases::test_one"
    fixture(ledger_home, "N06", "01", ((node, "passed"), (node, "passed")))
    lane = ledger_home/"N06/round-01"
    source = "class Cases(unittest.TestCase):\n def test_one(self):\n  with self.subTest(x=1): pass\n"
    name = hashlib.sha256(b"tests/old.py").hexdigest()+".json"
    (lane/"source").mkdir()
    (lane/"source"/name).write_text(json.dumps(dict(utf8=source)))
    (lane/"seal.json").write_text(json.dumps(dict(pins={"tests/old.py": hashlib.sha256(source.encode()).hexdigest()})))
    row = r.test_ledger(ledger_home)
    assert row["valid_distinct_pass"] == 1 and row["historical_ambiguous_unittest_records"] == 1
    assert row["subtest_call_records"] == 0


def test_all_fifteen_cold_codec_and_renderer_custody_rows_exist():
    rows = r.collect_sizes()
    assert len(rows["renderer"]) == len(rows["transport"]) == 15
    assert all(not x["native_measured"] for group in rows.values() for x in group)
    assert all(x["header_bytes"] <= 256*1024 and x["arrays"] <= 256
               for x in rows["transport"])


def test_cleaned_custody_archive_must_match_the_host_receipt(tmp_path, monkeypatch):
    from tools.q121_runtime.packet_public import night_archive as a
    monkeypatch.setattr(a, "ROOT", tmp_path)
    path = tmp_path/"N07/round-02/scratch-custody.tar.gz"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"corrupt archive")
    (tmp_path/"N09").mkdir()
    (tmp_path/"N09/cleanup.json").write_text(json.dumps(dict(custody=[dict(
        path=str(path.relative_to(tmp_path)), sha256="0"*64)])))
    with pytest.raises(ValueError, match="archive identity/hash"):
        a.size_records(tmp_path)
