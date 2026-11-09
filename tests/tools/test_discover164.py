"""Pure/fake discovery guards: no network, account, optimizer or private data."""
import copy
import hashlib
from io import BytesIO
import json
from pathlib import Path

import pytest

from tools.q121_runtime.discover164 import DiscoveryProbe, validate
from tools.q121_runtime import discover164


@pytest.fixture
def plan():
    return json.loads((Path(__file__).resolve().parents[2]/
        "docs/upgrades/q121-16-4/discovery_plan.json").read_text())


class Reply:
    def __init__(self, body=b"{}", status=200, length="2"):
        self.stream, self.status, self.length = BytesIO(body), status, length

    def read(self, n):
        return self.stream.read(n)

    def getheader(self, key):
        return self.length if key == "Content-Length" else None


class Connection:
    def __init__(self, reply, calls, *, error=False):
        self.reply, self.calls, self.error = reply, calls, error

    def request(self, method, path, headers):
        self.calls.append((method, path, headers))
        if self.error:
            raise OSError("bounded fixture transport failure")

    def getresponse(self):
        return self.reply

    def close(self):
        pass


def probe(plan, reply, *, error=False):
    calls = []
    return DiscoveryProbe(plan, connection=lambda *a, **k: Connection(reply, calls, error=error)), calls


def test_registered_initial_objects_fit_the_aggregate_owner_cap(plan):
    validate(plan)
    assert len(plan["planned_objects"]) == 17
    assert sum(r["maximum_bytes"] for r in plan["planned_objects"]) == 11798528


@pytest.mark.parametrize("url", ["http://www.deribit.com/api/v2/public/get_instruments",
    "https://secret:credential@www.deribit.com/api/v2/public/get_instruments",
    "https://127.0.0.1/api/v2/public/get_instruments",
    "https://www.deribit.com/api/v2/private/buy",
    "https://www.deribit.com/api/v2/public/get_instruments?api_key=fixture",
    "https://www.okx.com/api/v5/trade/order", "https://www.okx.com:444/api/v5/public/instruments"])
def test_unregistered_credentials_hosts_protocols_and_write_routes_reject(plan, url):
    plan["planned_objects"][0]["url"] = url
    with pytest.raises(ValueError):
        validate(plan)


@pytest.mark.parametrize("key,value", [("maximum_http_requests_including_failed_and_redirects", 33),
    ("maximum_response_body_bytes_read", 16777217), ("per_request_timeout_seconds", 21),
    ("maximum_job_seconds", 601),
    ("maximum_http_requests_including_failed_and_redirects", True),
    ("automatic_redirects", 1), ("automatic_retries", 1), ("methods", ["POST"])])
def test_owner_limits_do_not_expand(plan, key, value):
    plan["limits"][key] = value
    with pytest.raises(ValueError):
        validate(plan)


def test_complete_response_has_clock_hash_and_one_request(plan):
    run, calls = probe(plan, Reply())
    record, body = run.fetch(plan["planned_objects"][0])
    assert body == b"{}" and record["status"] == "REQUEST_VERIFIED_COMPLETE_BODY"
    assert run.requests == len(calls) == 1 and run.body_bytes == 2
    assert record["historical_available_at"] is None
    assert record["request_started_at"] <= record["retrieved_at"]
    assert "Authorization" not in calls[0][2]


def test_redirect_does_not_make_a_second_request(plan):
    run, calls = probe(plan, Reply(status=302))
    record, _ = run.fetch(plan["planned_objects"][0])
    assert record["status"] == "REDIRECT_NOT_FOLLOWED"
    assert run.requests == len(calls) == 1


def test_unknown_length_is_bounded_and_not_certified_complete(plan):
    row = plan["planned_objects"][0]
    run, calls = probe(plan, Reply(body=b"x"*1024, length=None))
    record, body = run.fetch(row)
    assert len(body) == row["maximum_bytes"] == run.body_bytes == 512
    assert record["status"] == "BODY_TRUNCATED" and len(calls) == 1


def test_known_oversized_body_is_not_downloaded(plan):
    run, calls = probe(plan, Reply(body=b"x"*1024, length="1024"))
    record, body = run.fetch(plan["planned_objects"][0])
    assert body == b"" and run.body_bytes == 0 and len(calls) == 1
    assert record["status"] == "BODY_TOO_LARGE_NOT_READ"


def test_transport_failure_consumes_request_without_retry(plan):
    run, calls = probe(plan, Reply(), error=True)
    record, body = run.fetch(plan["planned_objects"][0])
    assert record["status"] == "TRANSPORT_FAILURE" and body == b""
    assert run.requests == len(calls) == 1


def test_foreign_object_and_exhausted_limits_reject_before_request(plan):
    run, calls = probe(plan, Reply())
    row = copy.deepcopy(plan["planned_objects"][0]); row["id"] = "unregistered"
    with pytest.raises(ValueError):
        run.fetch(row)
    run.requests = 32
    with pytest.raises(ValueError):
        run.fetch(plan["planned_objects"][0])
    run.requests = 0; run.body_bytes = 16777216
    with pytest.raises(ValueError):
        run.fetch(plan["planned_objects"][0])
    assert not calls


@pytest.mark.parametrize("change_source", [False, True])
def test_cli_exit_code_tracks_retained_source_disposition(plan, tmp_path, monkeypatch, change_source):
    root = tmp_path
    pred = root/plan["predecessor"]["receipt"]
    pred.parent.mkdir(parents=True)
    pred.write_text(json.dumps({"status": "LOCAL_SCOPE_COMPLETE"}))
    plan["predecessor"]["sha256"] = hashlib.sha256(pred.read_bytes()).hexdigest()
    plan["planned_objects"] = plan["planned_objects"][:1]
    plan["limits"]["planned_initial_requests"] = 1
    path = root/"docs/upgrades/q121-16-4/discovery_plan.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(plan))
    source = root/"tools/q121_runtime/discover164.py"
    source.parent.mkdir(parents=True)
    source.write_text("fixture-only-source")
    source.with_name("discovery_prior.py").write_text("fixture-only-prior-source")
    calls = []

    class FakeProbe(DiscoveryProbe):
        def __init__(self, value, **kwargs):
            super().__init__(value, connection=lambda *a, **k: Connection(Reply(), calls), **kwargs)

        def fetch(self, row):
            result = super().fetch(row)
            if change_source:
                source.write_text("changed-fixture-only-source")
            return result

    monkeypatch.setattr(discover164, "ROOT", root)
    monkeypatch.setattr(discover164, "__file__", str(source))
    monkeypatch.setattr(discover164, "DiscoveryProbe", FakeProbe)
    monkeypatch.setattr("sys.argv", ["discover164", "--plan", str(path)])
    code = discover164.main()
    receipt = json.loads((root/plan["output"]/"receipt.json").read_text())
    assert code == (1 if change_source else 0)
    assert receipt["source_unchanged"] is not change_source
    assert receipt["status"] == ("FAIL_RETAINED" if change_source else "DISCOVERY_COMPLETE_NOT_DATA_ADMITTED")
    assert len(calls) == receipt["request_count"] == 1
