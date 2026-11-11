"""Harness-only boundaries, separate from the 24 domain ingress cases."""
import time

import pytest

from tools.q121_runtime.cold165 import guard
from tools.q121_runtime.cold165.catalog import CatalogProbe, content_length, read_body, validate


def plan():
    row = {"id": "index", "url": "https://data.binance.vision/", "maximum_bytes": 16,
           "purpose": "metadata"}
    return {"objects": [row], "maximum_requests": 1, "maximum_body_bytes": 16,
            "maximum_per_body_bytes": 16, "total_seconds": 300,
            "request_timeout_seconds": 20}


class Response:
    def __init__(self, code=200, body=b"abc", length="3"):
        self.status, self.body, self.length, self.reads = code, body, length, 0

    def getheader(self, name):
        return {"Content-Length": self.length, "Content-Type": "application/xml"}.get(name)

    def read(self, size):
        self.reads += 1
        value, self.body = self.body[:size], self.body[size:]
        return value


def test_native_name_guard():
    assert guard.forbidden_module("_quantbt_native")
    assert guard.forbidden_module("quantbt_native._quantbt_native")
    assert not guard.forbidden_module("quantbt.core.order_execution")
    record = type("FinancialExecutionRequestV1", (), {"__module__": "quantbt.core.financial_transport"})
    assert guard.forbidden_constructor("__init__", object.__new__(record))
    assert not guard.forbidden_constructor("__init__", object())


def test_catalog_allowlist():
    spec = plan()
    validate(spec["objects"][0], spec)
    with pytest.raises(ValueError, match="unregistered"):
        validate(dict(spec["objects"][0], url="https://unapproved.invalid/"), spec)
    spec["objects"][0]["url"] = "https://www.okx.com/api/v5/trade/order"
    with pytest.raises(ValueError, match="metadata routes"):
        validate(spec["objects"][0], spec)


def test_archive_denied():
    spec = plan()
    spec["objects"][0]["url"] = "https://data.binance.vision/archive.zip"
    with pytest.raises(ValueError, match="never archives"):
        validate(spec["objects"][0], spec)


def test_bad_body_length():
    for value in ("-1", "3x", " 3", "３"):
        with pytest.raises(ValueError, match="Content-Length"):
            content_length(value)
    assert content_length("3") == 3 and content_length(None) is None


def test_redirect_not_followed():
    response = Response(code=302)
    status, body, _ = read_body(response, 16, time.monotonic() + 1)
    assert status == "REDIRECT_NOT_FOLLOWED" and body == b"" and response.reads == 0


def test_declared_oversize_body_not_read():
    response = Response(length="17")
    status, body, _ = read_body(response, 16, time.monotonic() + 1)
    assert status == "BODY_TOO_LARGE_NOT_READ" and body == b"" and response.reads == 0


def test_short_body_charged():
    response = Response(body=b"ab", length="3")
    status, body, _ = read_body(response, 16, time.monotonic() + 1)
    assert status == "INCOMPLETE_RESPONSE" and body == b"ab"


def test_request_reservation_survives_failure(tmp_path):
    def failed_connection(*args, **kwargs):
        raise OSError(101, "synthetic no-network control")
    spec = plan()
    session = CatalogProbe(spec, tmp_path, connection=failed_connection)
    record, body = session.fetch(spec["objects"][0])
    assert record["status"] == "TRANSPORT_FAILURE" and body == b""
    assert session.requests == 1 and (tmp_path / "index.intent.json").is_file()
    with pytest.raises(ValueError, match="retry"):
        session.fetch(spec["objects"][0])
