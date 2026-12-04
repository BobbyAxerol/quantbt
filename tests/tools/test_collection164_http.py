"""Pure collection guards with fake HTTP and tmp_path-only custody files."""
import hashlib
from http.client import IncompleteRead
from io import BytesIO
import json

import pytest

from tools.q121_runtime.collection164_http import (
    BODY_LIMIT,
    REQUEST_LIMIT,
    CollectionSession,
    validate_object,
)


URL = "https://www.deribit.com/api/v2/public/get_instrument?instrument_name=ETH-PERPETUAL"
OTHER_URL = URL.replace("ETH-PERPETUAL", "BTC-PERPETUAL")
ARCHIVE = "https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/1h/BTCUSDT-1h-2022-01.zip"


def object_row(**changes):
    row = dict(id="fixture-object", url=URL, maximum_bytes=64,
               purpose="bounded public source fixture")
    row.update(changes)
    return row


class Reply:
    def __init__(self, body=b"{}", *, status=200, length="2", headers=None,
                 read_error=None):
        self.stream = BytesIO(body)
        self.size = len(body)
        self.status = status
        self.headers = {"Content-Type": "application/json", "Content-Length": length}
        self.headers.update(headers or {})
        self.read_error = read_error
        self.read_sizes = []

    def getheader(self, name):
        return self.headers.get(name)

    def read(self, size):
        self.read_sizes.append(size)
        if self.read_error is not None and self.stream.tell() == self.size:
            raise self.read_error
        return self.stream.read(size)


class Connection:
    def __init__(self, network):
        self.network = network
        self.reply = network.reply
        self.closed = False
        self.response_calls = 0

    def request(self, method, path, headers):
        self.network.requests.append((method, path, headers))
        if self.network.error_stage == "request":
            raise ConnectionError("fixture connection failure")

    def getresponse(self):
        self.response_calls += 1
        if self.network.error_stage == "response":
            raise ConnectionError("fixture response failure")
        return self.reply

    def close(self):
        self.closed = True


class Network:
    def __init__(self):
        self.reply = Reply()
        self.error_stage = None
        self.factory_calls = []
        self.requests = []
        self.connections = []

    def __call__(self, host, *, timeout):
        self.factory_calls.append((host, timeout))
        connection = Connection(self)
        self.connections.append(connection)
        return connection


@pytest.fixture
def network():
    return Network()


@pytest.fixture
def run(tmp_path, network):
    return CollectionSession(tmp_path, connection=network)


def assert_no_io(run, network):
    assert network.factory_calls == network.requests == []
    assert not list(run.output.iterdir())
    assert not run.rows and not run.ids and not run.urls


def test_incremental_owner_limits_are_192_requests_and_32_mib():
    assert REQUEST_LIMIT == 192
    assert BODY_LIMIT == 32 * 1024**2


@pytest.mark.parametrize("url", [
    "http://www.deribit.com/api/v2/public/get_instrument",
    "https://user:secret@www.deribit.com/api/v2/public/get_instrument",
    "https://www.deribit.com.foreign.invalid/api/v2/public/get_instrument",
    "https://127.0.0.1/api/v2/public/get_instrument",
    "https://www.deribit.com/api/v2/private/buy",
    "https://www.okx.com/api/v5/trade/order",
    "https://www.deribit.com:444/api/v2/public/get_instrument",
    "https://www.deribit.com/api/v2/public/get_instrument#fragment",
    "https://www.deribit.com/api/v2/public/get_instrument?api_key=secret",
])
def test_unsafe_urls_reject_before_reservation_or_io(run, network, url):
    row = object_row(url=url)
    with pytest.raises(ValueError):
        validate_object(row)
    with pytest.raises(ValueError):
        run.fetch(row)
    assert (run.requests, run.body_bytes) == (0, 0)
    assert_no_io(run, network)


@pytest.mark.parametrize("suffix", ["", ".CHECKSUM"])
def test_btc_2022_archive_backreference_accepts_matching_symbol(suffix):
    validate_object(object_row(url=ARCHIVE + suffix))


def test_archive_backreference_rejects_a_different_filename_symbol(run, network):
    row = object_row(url=ARCHIVE.replace("/BTCUSDT-1h-", "/ETHBTC-1h-"))
    with pytest.raises(ValueError):
        run.fetch(row)
    assert (run.requests, run.body_bytes) == (0, 0)
    assert_no_io(run, network)


@pytest.mark.parametrize("locale", ["", "en-us/"])
def test_public_zendesk_article_paths_allow_optional_english_locale(locale):
    for article in ("123456", "search"):
        validate_object(object_row(url=(
            "https://support.deribit.com/api/v2/help_center/"
            f"{locale}articles/{article}.json")))


@pytest.mark.parametrize("cap", [True, False, 0, -1, 2 * 1024**2 + 1])
def test_invalid_or_oversized_body_caps_reject_before_io(run, network, cap):
    row = object_row(maximum_bytes=cap)
    with pytest.raises(ValueError):
        validate_object(row)
    with pytest.raises(ValueError):
        run.fetch(row)
    assert (run.requests, run.body_bytes) == (0, 0)
    assert_no_io(run, network)


def test_success_persists_hash_ordinals_and_unauthenticated_get(run, network):
    row = object_row(derived_from="registered-parent")
    record, body = run.fetch(row)
    assert body == b"{}"
    assert record["status"] == "COMPLETE" and record["http_status"] == 200
    assert record["error"] is None
    assert record["body_sha256"] == hashlib.sha256(body).hexdigest()
    assert record["body_bytes"] == run.body_bytes == 2
    assert record["collection_request_ordinal"] == run.requests == 1
    assert record["total_with_discovery_ordinal"] == 33
    assert record["historical_available_at"] is None
    assert record["financial_admission"] == "NOT_GRANTED"
    assert record["request_started_at"] <= record["retrieved_at"]
    assert record["derived_from"] == "registered-parent"
    assert (run.output / "fixture-object.body").read_bytes() == body
    assert json.loads((run.output / "fixture-object.json").read_text()) == record
    intent = json.loads((run.output / "fixture-object.intent.json").read_text())
    assert intent["collection_request_ordinal"] == 1
    assert intent["total_with_discovery_ordinal"] == 33
    assert intent["maximum_bytes"] == row["maximum_bytes"]
    assert network.factory_calls == [("www.deribit.com", 20)]
    method, path, headers = network.requests[0]
    assert method == "GET"
    assert path == "/api/v2/public/get_instrument?instrument_name=ETH-PERPETUAL"
    assert set(name.lower() for name in headers) == {"user-agent", "accept-encoding"}
    assert headers["Accept-Encoding"] == "identity"
    assert network.connections[0].closed
    assert run.rows == [record]


def test_redirect_is_recorded_without_following_location(run, network):
    network.reply = Reply(status=302, headers={"Location": OTHER_URL})
    record, body = run.fetch(object_row())
    assert record["status"] == "REDIRECT_NOT_FOLLOWED"
    assert record["http_status"] == 302 and body == b"{}"
    assert run.requests == len(network.requests) == len(network.factory_calls) == 1
    assert run.body_bytes == 2
    assert network.connections[0].closed


def test_http_failure_is_counted_without_retry(run, network):
    network.reply = Reply(status=503)
    record, body = run.fetch(object_row())
    assert record["status"] == "HTTP_FAILURE"
    assert record["http_status"] == 503 and body == b"{}"
    assert run.requests == len(network.requests) == len(network.factory_calls) == 1
    assert run.body_bytes == 2


def test_factory_failure_is_reserved_counted_and_not_retried(tmp_path):
    calls = []
    row = object_row()

    def fail_factory(host, *, timeout):
        calls.append((host, timeout))
        assert run.requests == 1 and row["id"] in run.ids and row["url"] in run.urls
        intent = json.loads((tmp_path / "fixture-object.intent.json").read_text())
        assert intent["collection_request_ordinal"] == 1
        assert intent["total_with_discovery_ordinal"] == 33
        raise OSError("fixture factory failure")

    run = CollectionSession(tmp_path, connection=fail_factory)
    record, body = run.fetch(row)
    assert record["status"] == "TRANSPORT_FAILURE" and body == b""
    assert record["error"]["type"] == "OSError"
    assert record["http_status"] is None
    assert run.requests == len(calls) == 1 and run.body_bytes == 0
    assert json.loads((tmp_path / "fixture-object.json").read_text()) == record
    assert (tmp_path / "fixture-object.body").read_bytes() == b""
    with pytest.raises(ValueError, match="duplicate"):
        run.fetch(row)
    assert len(calls) == 1 and run.requests == 1


@pytest.mark.parametrize("stage", ["request", "response"])
def test_connection_failure_is_counted_not_retried_and_closed(run, network, stage):
    network.error_stage = stage
    record, body = run.fetch(object_row())
    assert record["status"] == "TRANSPORT_FAILURE" and body == b""
    assert record["error"]["type"] == "ConnectionError"
    assert record["http_status"] is None
    assert run.requests == len(network.requests) == len(network.factory_calls) == 1
    assert run.body_bytes == 0 and network.connections[0].closed
    assert network.connections[0].response_calls == (stage == "response")


@pytest.mark.parametrize("duplicate", ["id", "url"])
def test_duplicate_id_or_url_rejects_before_any_additional_io(run, network, duplicate):
    first = object_row()
    record, _ = run.fetch(first)
    second = object_row(id="second-object", url=OTHER_URL)
    second[duplicate] = first[duplicate]
    files = sorted(path.name for path in run.output.iterdir())
    with pytest.raises(ValueError, match="duplicate"):
        run.fetch(second)
    assert run.requests == len(network.requests) == len(network.factory_calls) == 1
    assert run.body_bytes == 2 and run.rows == [record]
    assert run.ids == {first["id"]} and run.urls == {first["url"]}
    assert sorted(path.name for path in run.output.iterdir()) == files


def test_request_192_is_last_and_193_rejects_before_precharge(run, network):
    run.requests = 191
    record, _ = run.fetch(object_row())
    assert record["collection_request_ordinal"] == run.requests == 192
    assert record["total_with_discovery_ordinal"] == 224
    files = sorted(path.name for path in run.output.iterdir())
    with pytest.raises(ValueError, match="budget"):
        run.fetch(object_row(id="over-budget", url=OTHER_URL))
    assert run.requests == 192 and run.body_bytes == 2
    assert len(network.factory_calls) == len(network.requests) == 1
    assert sorted(path.name for path in run.output.iterdir()) == files
    assert run.ids == {"fixture-object"} and run.urls == {URL}


def test_global_body_cap_checks_full_reservation_before_io(run, network):
    run.body_bytes = BODY_LIMIT - 3
    with pytest.raises(ValueError, match="budget"):
        run.fetch(object_row(maximum_bytes=4))
    assert run.requests == 0 and run.body_bytes == BODY_LIMIT - 3
    assert_no_io(run, network)


def test_only_actual_bytes_are_charged_and_exact_body_boundary_fits(run, network):
    run.body_bytes = BODY_LIMIT - 8
    run.fetch(object_row(maximum_bytes=8))
    assert run.body_bytes == BODY_LIMIT - 6
    network.reply = Reply(b"abcdef", length="6")
    record, body = run.fetch(object_row(id="boundary", url=OTHER_URL, maximum_bytes=6))
    assert record["status"] == "COMPLETE" and body == b"abcdef"
    assert run.body_bytes == BODY_LIMIT
    with pytest.raises(ValueError, match="budget"):
        run.fetch(object_row(id="over-budget", url=URL + "&page=2", maximum_bytes=1))
    assert run.requests == len(network.factory_calls) == len(network.requests) == 2
    assert run.body_bytes == BODY_LIMIT and "over-budget" not in run.ids
    assert not (run.output / "over-budget.intent.json").exists()


def test_known_oversized_response_is_never_read(run, network):
    network.reply = Reply(b"abcde", length="5")
    record, body = run.fetch(object_row(maximum_bytes=4))
    assert record["status"] == "BODY_TOO_LARGE_NOT_READ"
    assert body == b"" and run.body_bytes == record["body_bytes"] == 0
    assert network.reply.read_sizes == []
    assert run.requests == len(network.requests) == 1
    assert network.connections[0].closed


def test_unknown_length_response_stops_at_cap_without_extra_probe(run, network):
    network.reply = Reply(b"abcdefgh", length=None)
    record, body = run.fetch(object_row(maximum_bytes=4))
    assert record["status"] == "BODY_TRUNCATED"
    assert body == b"abcd" and run.body_bytes == record["body_bytes"] == 4
    assert network.reply.read_sizes == [4]
    assert network.reply.stream.tell() == 4
    assert run.requests == len(network.requests) == 1


def test_unknown_length_short_response_is_complete_only_after_eof(run, network):
    network.reply = Reply(b"abcd", length=None)
    record, body = run.fetch(object_row(maximum_bytes=8))
    assert record["status"] == "COMPLETE" and body == b"abcd"
    assert run.body_bytes == 4 and network.reply.read_sizes == [8, 4]


def test_short_body_against_declared_length_is_truncated(run, network):
    network.reply = Reply(b"abc", length="6")
    record, body = run.fetch(object_row(maximum_bytes=8))
    assert record["status"] == "BODY_TRUNCATED"
    assert body == b"abc" and run.body_bytes == record["body_bytes"] == 3
    assert run.requests == len(network.requests) == 1


def test_incomplete_read_retains_and_charges_partial_bytes(run, network):
    network.reply = Reply(b"ab", length="8", read_error=IncompleteRead(b"cd", 4))
    record, body = run.fetch(object_row(maximum_bytes=8))
    assert record["status"] == "TRANSPORT_FAILURE"
    assert record["http_status"] == 200 and record["error"]["type"] == "IncompleteRead"
    assert body == b"abcd" and run.body_bytes == record["body_bytes"] == 4
    assert record["body_sha256"] == hashlib.sha256(body).hexdigest()
    assert (run.output / "fixture-object.body").read_bytes() == body
    assert json.loads((run.output / "fixture-object.json").read_text()) == record
    assert run.requests == len(network.requests) == len(network.factory_calls) == 1
    assert network.connections[0].closed


def test_printed_global_ordinals_keep_the_initial_32_discovery_requests(run, network, capsys):
    run.fetch(object_row())
    network.error_stage = "request"
    run.fetch(object_row(id="failed-second", url=OTHER_URL))
    printed = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [row["collection_request_ordinal"] for row in printed] == [1, 2]
    assert [row["total_with_discovery_ordinal"] for row in printed] == [33, 34]
    assert [row["status"] for row in printed] == ["COMPLETE", "TRANSPORT_FAILURE"]


def test_prior_collection_cost_and_duplicate_identity_are_not_reset(tmp_path, network):
    prior = dict(object_row(id="prior-object", url=OTHER_URL), body_bytes=7)
    run = CollectionSession(tmp_path, connection=network, prior_requests=1,
                            prior_body_bytes=7, prior_objects=(prior,))
    assert (run.requests, run.body_bytes) == (1, 7)
    with pytest.raises(ValueError, match="duplicate"):
        run.fetch(object_row(id="prior-object"))
    with pytest.raises(ValueError, match="duplicate"):
        run.fetch(object_row(url=OTHER_URL))
    assert network.factory_calls == [] and not list(tmp_path.iterdir())
    record, _ = run.fetch(object_row())
    assert record["collection_request_ordinal"] == run.requests == 2
    assert record["total_with_discovery_ordinal"] == 34
    assert run.body_bytes == 9 and len(network.requests) == 1
    assert run.ids == {"prior-object", "fixture-object"}
    assert run.urls == {URL, OTHER_URL}
    intent = json.loads((tmp_path / "fixture-object.intent.json").read_text())
    assert intent["collection_request_ordinal"] == 2
    assert intent["total_with_discovery_ordinal"] == 34


def test_inconsistent_prior_request_count_rejects_without_io(tmp_path, network):
    prior = dict(object_row(id="prior-object", url=OTHER_URL), body_bytes=7)
    with pytest.raises(ValueError, match="prior"):
        CollectionSession(tmp_path, connection=network, prior_requests=2,
                          prior_body_bytes=7, prior_objects=(prior,))
    assert network.factory_calls == network.requests == []
    assert not list(tmp_path.iterdir())


def test_whole_job_deadline_runtime_error_propagates_without_retry(tmp_path):
    class DeadlineExceeded(RuntimeError):
        pass

    calls = []

    def expired_factory(host, *, timeout):
        calls.append((host, timeout))
        raise DeadlineExceeded("fixture whole-job deadline")

    run = CollectionSession(tmp_path, connection=expired_factory)
    with pytest.raises(DeadlineExceeded, match="whole-job deadline"):
        run.fetch(object_row())
    assert run.requests == len(calls) == 1 and run.body_bytes == 0
    assert len(run.rows) == 1
    assert (tmp_path / "fixture-object.intent.json").exists()
    assert (tmp_path / "fixture-object.body").read_bytes() == b""
