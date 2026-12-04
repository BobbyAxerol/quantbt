"""New metadata harness, without network or any QuantBT imports."""
from copy import deepcopy
from io import BytesIO
import json
import hashlib
from pathlib import Path
import tempfile
import unittest

from tools.q121_runtime.source165.metadata import MetadataGrant, probe_complete, read_body, validate_url

ROOT = Path(__file__).resolve().parents[2]
PLAN = json.loads((ROOT / "docs/upgrades/q121-16-5/source_metadata_plan.json").read_bytes())


class Response:
    status = 200

    def __init__(self, body=b"{}", headers=None):
        self.body = BytesIO(body)
        self.headers = {"Content-Length": str(len(body)), "Content-Type": "application/json", **(headers or {})}

    def getheader(self, name):
        return self.headers.get(name)

    def read(self, size):
        return self.body.read(size)


class SourceMetadataTests(unittest.TestCase):
    def schema(self, directory):
        bodies = {
            "sdk-public-source.body": "def get_market_data_history(self, module, instType, dateAggrType, begin, end, instIdList=None, instFamilyList=None):\n    params = {'module': module, 'instType': instType, 'dateAggrType': dateAggrType, 'begin': begin, 'end': end}\n    if instIdList is not None:\n        params['instIdList'] = instIdList\n    if instFamilyList is not None:\n        params['instFamilyList'] = instFamilyList\n    return self._request_with_params(GET, MARKET_DATA_HISTORY, params)\n",
            "sdk-route-constants.body": "GET = 'GET'\nMARKET_DATA_HISTORY = '/api/v5/public/market-data-history'",
            "sdk-project-metadata.body": '{"url":"https://github.com/okxapi/python-okx"}',
            "official-history-script.body": "e.ORDER_BOOK_400=`4`;e.ORDER_BOOK_5000=`5`;e.TRADE_HISTORY=`1`;e.DAILY=`daily`",
        }
        witness = {}
        for name, text in bodies.items():
            body = text.encode(); witness[name] = hashlib.sha256(body).hexdigest()
            (Path(directory) / name).write_bytes(body)
            (Path(directory) / name.replace(".body", ".json")).write_text(json.dumps({
                "status": "COMPLETE", "http_status": 200, "body_sha256": witness[name], "body_bytes": len(body)}))
        rows = json.loads((ROOT / "docs/upgrades/q121-16-5/source_catalog_query_seal.json").read_bytes())["objects"]
        return rows, witness

    def test_derived_scope_validates_hash_schema_instrument_and_dates_before_intent(self):
        with tempfile.TemporaryDirectory() as directory:
            rows, witness = self.schema(directory)
            for old, new in (("ETH-USDT", "BTC-USDT"), ("module=4", "module=6"),
                             ("1793750400000", "1793664000000"), ("SPOT", "SWAP")):
                mutated = deepcopy(rows); mutated[0]["url"] = mutated[0]["url"].replace(old, new)
                with self.subTest(mutation=new), self.assertRaises(ValueError):
                    MetadataGrant(PLAN, directory).register_derived(mutated, witness)
            self.assertFalse(list(Path(directory).glob("*.intent.json")))
            for suffix in ("&unexpected=", "&module=", "&module=4"):
                mutated = deepcopy(rows); mutated[0]["url"] += suffix
                with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                    MetadataGrant(PLAN, directory).register_derived(mutated, witness)

    def test_derived_missing_or_changed_primary_witness_is_denied(self):
        with tempfile.TemporaryDirectory() as directory:
            rows, witness = self.schema(directory)
            with self.assertRaises(ValueError):
                MetadataGrant(PLAN, directory).register_derived(rows, {"anything": "nonempty"})
            (Path(directory) / "sdk-public-source.body").write_text("changed")
            with self.assertRaises(ValueError):
                MetadataGrant(PLAN, directory).register_derived(rows, witness)

    def test_complete_schema_allows_registered_catalog_without_fetching(self):
        with tempfile.TemporaryDirectory() as directory:
            rows, witness = self.schema(directory)
            grant = MetadataGrant(PLAN, directory)
            grant.register_derived(rows, witness)
            self.assertEqual(len(grant.derived), 3)
            self.assertFalse(grant.intents)

    def test_probe_failure_incompleteness_and_skips_are_not_success(self):
        good = {"status": "COMPLETE", "http_status": 200}
        self.assertTrue(probe_complete([good], [], 1))
        self.assertFalse(probe_complete([], [], 1))
        self.assertFalse(probe_complete([good], [{"id": "missing"}], 1))
        for status in ("TRANSPORT_FAILURE", "BODY_INCOMPLETE_AT_CAP", "HTTP_FAILURE"):
            self.assertFalse(probe_complete([{**good, "status": status}], [], 1))

    def test_method_signature_alone_does_not_establish_get_route_binding(self):
        with tempfile.TemporaryDirectory() as directory:
            rows, witness = self.schema(directory)
            path = Path(directory) / "sdk-public-source.body"
            body = path.read_bytes().replace(b"_request_with_params(GET,", b"_request_with_params(POST,")
            path.write_bytes(body); witness[path.name] = hashlib.sha256(body).hexdigest()
            record = {"status": "COMPLETE", "http_status": 200, "body_sha256": witness[path.name], "body_bytes": len(body)}
            path.with_suffix(".json").write_text(json.dumps(record))
            with self.assertRaises(ValueError):
                MetadataGrant(PLAN, directory).register_derived(rows, witness)

    def test_missing_retention_inventory_is_not_zero_extra_bytes(self):
        from unittest.mock import patch
        from tools.q121_runtime.source165 import control
        with tempfile.TemporaryDirectory() as directory, patch.object(control, "LANE", Path(directory)):
            with self.assertRaises(RuntimeError):
                control.retained_preparation_bytes()

    def test_retention_counts_registered_files_outside_lane(self):
        from unittest.mock import patch
        from tools.q121_runtime.source165 import control
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); lane = root / "lane"; lane.mkdir()
            external = root / "trace.json"; external.write_bytes(b"x" * 8192)
            (lane / "retained-file-inventory.json").write_text(json.dumps({"paths": ["trace.json"]}))
            with patch.object(control, "ROOT", root), patch.object(control, "LANE", lane):
                self.assertGreaterEqual(control.retained_preparation_bytes(), external.stat().st_blocks * 512)

    def test_exact_allowlist_rejects_credentials_archive_redirect_host_and_query(self):
        for url in ("https://user:secret@www.okx.com/historical-data", "https://evil.invalid/a",
                    "https://www.okx.com/archive.zip", PLAN["objects"][0]["url"] + "?x=1"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                validate_url(url)

    def test_no_redirect_body_or_archive_is_read(self):
        import time
        redirect = Response(); redirect.status = 302
        for response in (redirect, Response(headers={"Content-Type": "application/zip"})):
            status, body, _ = read_body(response, 100, time.monotonic() + 10)
            self.assertEqual(body, b"")
            self.assertNotEqual(status, "COMPLETE")

    def test_oversized_declared_body_is_not_read(self):
        import time
        status, body, _ = read_body(Response(b"x" * 101), 100, time.monotonic() + 10)
        self.assertEqual((status, body), ("BODY_TOO_LARGE_NOT_READ", b""))

    def test_response_without_length_at_cap_is_not_called_complete(self):
        import time
        response = Response(b"x" * 10); response.headers.pop("Content-Length")
        self.assertEqual(read_body(response, 10, time.monotonic() + 10)[0], "BODY_INCOMPLETE_AT_CAP")

    def test_failed_dns_spends_slot_and_cannot_retry_in_new_session(self):
        def failed(_host, **_kwargs):
            raise OSError("injected transport failure, not real network")
        with tempfile.TemporaryDirectory() as directory:
            grant = MetadataGrant(PLAN, directory, connection=failed)
            record, _ = grant.fetch(PLAN["objects"][0])
            self.assertEqual(record["status"], "TRANSPORT_FAILURE")
            again = MetadataGrant(PLAN, directory, connection=failed)
            with self.assertRaises(ValueError):
                again.fetch(PLAN["objects"][0])
            self.assertEqual(len(list(Path(directory).glob("*.intent.json"))), 1)

    def test_unregistered_object_and_unwitnessed_derived_plan_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            grant = MetadataGrant(PLAN, directory)
            row = {"id": "guess", "url": "https://www.okx.com/api/v5/public/market-data-history?module=4", "maximum_bytes": 100}
            with self.assertRaises(ValueError):
                grant.fetch(row)
            with self.assertRaises(ValueError):
                grant.register_derived([row], None)

    def test_limits_cannot_be_increased(self):
        for key in ("maximum_requests", "maximum_body_bytes", "maximum_per_body_bytes", "total_seconds"):
            plan = deepcopy(PLAN); plan[key] += 1
            with tempfile.TemporaryDirectory() as directory, self.assertRaises(ValueError):
                MetadataGrant(plan, directory)

    def test_body_length_is_preserved_on_incomplete_http(self):
        import time
        response = Response(b"abc", headers={"Content-Length": "6"})
        status, body, _ = read_body(response, 20, time.monotonic() + 10)
        self.assertEqual((status, body), ("INCOMPLETE_RESPONSE", b"abc"))


if __name__ == "__main__":
    unittest.main()
