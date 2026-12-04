"""Pure cumulative-custody and followup guards; no source I/O over HTTP."""
import hashlib
import json
from urllib.parse import parse_qs, urlsplit

import pytest

from tools.q121_runtime.collection164_followup import collect_conventions, collect_deribit, collect_okx, ms
from tools.q121_runtime.collection164_http import validate_object
from tools.q121_runtime.collection164_prior import prior_usage


@pytest.fixture
def prior(tmp_path):
    folder = tmp_path/".maturin/q121-16-4/attempt-001/collection-01"
    folder.mkdir(parents=True)
    source = tmp_path/"source.py";source.write_text("fixture-source")
    planned, rows = [], []
    for ordinal in range(1, 145):
        obj = dict(id=f"fixture-{ordinal}", url=f"https://fixture.invalid/{ordinal}", maximum_bytes=10, purpose="fixture")
        row = dict(obj, status="COMPLETE", collection_request_ordinal=ordinal,
            total_with_discovery_ordinal=32+ordinal, body_bytes=2, body_sha256=hashlib.sha256(b"{}").hexdigest())
        (folder/(obj["id"]+".body")).write_bytes(b"{}")
        (folder/(obj["id"]+".json")).write_text(json.dumps(row))
        planned.append(obj);rows.append(row)
    (folder/"entry.json").write_text(json.dumps(dict(source_pins={"source.py":hashlib.sha256(source.read_bytes()).hexdigest()}, prospective_objects=planned)))
    (folder/"collection.json").write_text(json.dumps(dict(status="COLLECTION_COMPLETE_NOT_FINANCIAL_ADMITTED",
        source_unchanged=True, collection_requests=144, collection_body_bytes=288,
        financial_executions=0, optimizer_attempts=0, objects=rows, archive_catalog=[{}]*72)))
    return tmp_path, folder


def test_prior_cost_and_all_source_body_records_are_pinned(prior):
    root, _ = prior
    result, pins = prior_usage(root)
    assert result["collection_requests"] == 144 and result["collection_body_bytes"] == 288
    assert len(pins) == 291


@pytest.mark.parametrize("member", ["fixture-1.body", "fixture-2.json", "source"])
def test_prior_tampering_fails_before_continuation(prior, member):
    root, folder = prior
    path = root/"source.py" if member == "source" else folder/member
    path.write_text("{}")
    if member == "fixture-1.body":
        path.write_text("changed")
    with pytest.raises(ValueError):
        prior_usage(root)


@pytest.mark.parametrize("change", [dict(collection_requests=143), dict(collection_body_bytes=0), dict(source_unchanged=False), dict(status="FAIL_RETAINED")])
def test_failed_or_inconsistent_cost_cannot_reset_the_budget(prior, change):
    root, folder = prior
    p=folder/"collection.json";value=json.loads(p.read_bytes());value.update(change);p.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        prior_usage(root)


class Session:
    def __init__(self, reply):
        self.reply, self.specs = reply, []

    def fetch(self, row):
        validate_object(row);self.specs.append(row)
        return self.reply(row)


def test_unlisted_far_and_near_do_not_get_price_requests():
    def reply(row):
        path=urlsplit(row["url"]).path
        query=parse_qs(urlsplit(row["url"]).query)
        if path.endswith("get_instrument"):
            data=dict(instrument_name=query["instrument_name"][0], creation_timestamp=ms("2027-01-01"),
                expiration_timestamp=ms("2027-06-01"), price_index="eth_usdc")
        elif path.endswith("get_delivery_prices"):
            data=dict(data=[], records_total=0)
        else:
            data=[] if "funding" in path else dict(ticks=[], status="no_data")
        return dict(status="COMPLETE"), json.dumps(dict(result=data)).encode()
    session=Session(reply);result=collect_deribit(session)
    ids={r["id"] for r in session.specs}
    assert len(result)==len(ids)==11
    assert not ids & {"far-dec-during-sep", "near-nov-overlap-chart", "far-nov-overlap-chart"}
    assert sum("funding" in r["id"] for r in session.specs)==3


@pytest.mark.parametrize("bad", ["duplicate", "no_progress", "unconfirmed", "non_utc"])
def test_okx_cursor_or_clock_ambiguity_stops_without_retry(bad):
    def reply(row):
        at=ms("2024-01-01") if bad=="no_progress" else ms("2023-12-31")+(1 if bad=="non_utc" else 0)
        values=[str(at), "1", "1", "1", "1", "0", "0", "0", "0" if bad=="unconfirmed" else "1"]
        return dict(status="COMPLETE"),json.dumps(dict(code="0",data=[values,values] if bad=="duplicate" else [values])).encode()
    session=Session(reply)
    with pytest.raises(ValueError):collect_okx(session)
    assert len(session.specs)==1


def test_failed_document_search_is_retained_not_retried():
    session=Session(lambda row:(dict(status="HTTP_FAILURE"),b""))
    result=collect_conventions(session)
    assert len(result)==len(session.specs)==2
    assert all(row["status"]=="HTTP_FAILURE" for row in result)


def test_november_alternative_uses_listing_clocks_before_any_price_query():
    def reply(row):
        path=urlsplit(row["url"]).path;query=parse_qs(urlsplit(row["url"]).query)
        if path.endswith("get_instrument"):
            near=query["instrument_name"][0]=="ETH_USDC-8NOV26"
            data=dict(instrument_name=query["instrument_name"][0],
                creation_timestamp=ms("2026-11-07T08:00:30") if near else ms("2026-05-01"),
                expiration_timestamp=ms("2026-11-08T08:00:00") if near else ms("2026-12-25T08:00:00"),price_index="eth_usdc")
        elif path.endswith("get_delivery_prices"):
            data=dict(data=[],records_total=0)
        else:
            data=[] if "funding" in path else dict(ticks=[],status="no_data")
        return dict(status="COMPLETE"),json.dumps(dict(result=data)).encode()
    session=Session(reply);collect_deribit(session)
    selected=[r for r in session.specs if "nov-overlap-chart" in r["id"]]
    assert len(selected)==2
    assert all(int(parse_qs(urlsplit(r["url"]).query)["start_timestamp"][0])==ms("2026-11-07T09:00:00") for r in selected)
