"""Offline transport/container guards; synthetic files are not observed evidence."""
from copy import deepcopy
import gzip
import hashlib
from http.client import IncompleteRead
from io import BytesIO
import json
from pathlib import Path
import tarfile
import tempfile
import time
import unittest
import zipfile

from tools.q121_runtime.l2day165.acquire import ArchiveGrant, copy_response, validate_plan
from tools.q121_runtime.l2day165.archives import ArchiveError, DecodeBudget, lines, members, safe_name
from tools.q121_runtime.l2day165.inspect import inspect_archive

ROOT = Path(__file__).resolve().parents[2]
REGISTERED = json.loads((ROOT / "docs/upgrades/q121-16-5/one_day_acquisition_plan.json").read_bytes())


class Response:
    status = 200
    def __init__(self, body=b"hello", headers=None):
        self.body = BytesIO(body); self.reads = 0
        self.headers = {"Content-Length": str(len(body)), **(headers or {})}
    def getheader(self, name):
        return self.headers.get(name)
    def read(self, size):
        self.reads += 1
        return self.body.read(size)


def fixture_plan(root):
    plan = deepcopy(REGISTERED)
    witness = b"synthetic catalog witness, not provider data"
    (root / "witness.body").write_bytes(witness)
    sha = hashlib.sha256(witness).hexdigest()
    objects = []
    for row in plan["objects"]:
        row["catalog_body_sha256"] = sha
        objects.append({"kind": row["kind"], "filename": row["filename"], "url": row["url"], "catalog_body_sha256": sha})
    source = json.dumps({"data_objects": objects, "primary_response_pins": {"witness.body": sha}}).encode()
    (root / "catalog.json").write_bytes(source)
    plan["source_manifest"] = "catalog.json"; plan["source_manifest_sha256"] = hashlib.sha256(source).hexdigest()
    return plan


def tar_fixture(path, name="data.jsonl", body=b"one\ntwo\n", kind=tarfile.REGTYPE):
    with tarfile.open(path, "w:gz") as archive:
        info = tarfile.TarInfo(name); info.type = kind
        info.size = len(body) if kind == tarfile.REGTYPE else 0
        if kind == tarfile.SYMTYPE:
            info.linkname = "outside"
        archive.addfile(info, BytesIO(body) if info.size else None)


class OneDaySourceTests(unittest.TestCase):
    def test_exact_plan_and_current_catalog_pin_are_required(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); plan = fixture_plan(root); validate_plan(plan, root)
            plan["objects"][0]["url"] += "?unapproved=1"
            with self.assertRaises(ValueError): validate_plan(plan, root)

    def test_plan_cannot_change_limits_or_instrument(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); plan = fixture_plan(root)
            for key in ("maximum_requests", "maximum_body_bytes", "maximum_per_body_bytes", "download_seconds"):
                bad = deepcopy(plan); bad[key] += 1
                with self.subTest(key=key), self.assertRaises(ValueError): validate_plan(bad, root)
            (root / "catalog.json").write_bytes(b"changed")
            with self.assertRaises(ValueError): validate_plan(plan, root)

    def test_stream_complete_hash_matches_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "payload"
            status, count, sha, _ = copy_response(Response(), target, 100, time.monotonic() + 10)
            self.assertEqual((status, count), ("COMPLETE", 5))
            self.assertEqual(sha, hashlib.sha256(target.read_bytes()).hexdigest())

    def test_redirect_and_declared_oversize_do_not_read_body(self):
        with tempfile.TemporaryDirectory() as directory:
            redirect = Response(); redirect.status = 302
            for i, response in enumerate((redirect, Response(b"x" * 101))):
                status, count, _, _ = copy_response(response, Path(directory) / str(i), 100, time.monotonic() + 10)
                self.assertNotEqual(status, "COMPLETE"); self.assertEqual(count, 0); self.assertEqual(response.reads, 0)

    def test_unknown_length_at_exact_cap_remains_incomplete(self):
        response = Response(b"x" * 10); response.headers.pop("Content-Length")
        with tempfile.TemporaryDirectory() as directory:
            status, count, _, _ = copy_response(response, Path(directory) / "payload", 10, time.monotonic() + 10)
            self.assertEqual((status, count), ("BODY_AT_CAP_NOT_CERTIFIED_COMPLETE", 10))

    def test_partial_read_is_preserved_not_promoted(self):
        class Broken(Response):
            def read(self, size): raise IncompleteRead(b"ab", 3)
        with tempfile.TemporaryDirectory() as directory:
            status, count, _, _ = copy_response(Broken(), Path(directory) / "payload", 100, time.monotonic() + 10)
            self.assertEqual((status, count), ("INCOMPLETE_RESPONSE", 2))

    def test_deadline_and_encoding_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            for i, response in enumerate((Response(), Response(headers={"Content-Encoding": "gzip"}))):
                status, count, _, _ = copy_response(response, Path(directory) / str(i), 100, time.monotonic() - 1)
                self.assertNotEqual(status, "COMPLETE"); self.assertEqual(count, 0)

    def test_dns_failure_spends_slot_and_reentry_cannot_retry(self):
        def fail(*args, **kwargs): raise OSError("injected, no network")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); plan = fixture_plan(root); output = root / "out"; output.mkdir()
            record = ArchiveGrant(plan, root, output, connection=fail).fetch(plan["objects"][0])
            self.assertEqual(record["status"], "TRANSPORT_FAILURE")
            with self.assertRaises(ValueError): ArchiveGrant(plan, root, output, connection=fail).fetch(plan["objects"][0])
            with self.assertRaises(ValueError): ArchiveGrant(plan, root, output, connection=fail).fetch(plan["objects"][1])

    def test_unsafe_member_names_are_never_extracted(self):
        for name in ("../x", "/x", "a/../../x", "a\\x", "C:x", "bad\x00x"):
            with self.subTest(name=name), self.assertRaises(ArchiveError): safe_name(name)

    def test_tar_symlink_and_path_escape_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.tar.gz"
            for name, kind in (("link", tarfile.SYMTYPE), ("../x", tarfile.REGTYPE)):
                tar_fixture(path, name, kind=kind)
                with self.assertRaises(ArchiveError), members(path, "book400", DecodeBudget(100000)) as rows:
                    list(rows)

    def test_tar_prefix_is_not_claimed_full_integrity(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.tar.gz"; tar_fixture(path)
            result = inspect_archive(path, "book400")
            self.assertEqual(result["status"], "PREFIX_INSPECTED_NOT_ARCHIVE_INTEGRITY")
            self.assertEqual(len(result["members_sampled"][0]["first_lines"]), 2)

    def test_tar_metadata_size_is_rejected_before_payload_allocation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.tar.gz"
            header = tarfile.TarInfo("meta"); header.type = tarfile.XHDTYPE; header.size = 2**30
            path.write_bytes(gzip.compress(header.tobuf() + b"\0" * 1024))
            with self.assertRaisesRegex(ArchiveError, "TAR_METADATA_SIZE_EXCEEDED"):
                with members(path, "book400", DecodeBudget(100000)) as rows: list(rows)

    def test_small_valid_pax_metadata_is_supported_without_extraction(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.tar.gz"
            with tarfile.open(path, "w:gz", format=tarfile.PAX_FORMAT) as archive:
                info = tarfile.TarInfo("file.csv"); info.pax_headers = {"mtime": "1.5"}; info.size = 2
                archive.addfile(info, BytesIO(b"x\n"))
            with members(path, "book400", DecodeBudget(100000)) as rows:
                result = [(name, list(lines(stream))) for name, _, stream in rows]
            self.assertEqual(result, [("file.csv", [b"x\n"])])

    def test_gzip_crc_corruption_is_detected_on_full_read(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.tar.gz"; tar_fixture(path)
            data = bytearray(path.read_bytes()); data[-8] ^= 1; path.write_bytes(data)
            with self.assertRaises((gzip.BadGzipFile, EOFError)), members(path, "book400", DecodeBudget(100000)) as rows:
                for _, _, stream in rows: list(lines(stream))

    def test_zip_crc_and_complete_members_are_consumed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.zip"
            with zipfile.ZipFile(path, "w") as archive: archive.writestr("data.csv", b"a,b\n1,2\n")
            budget = DecodeBudget(1000)
            with members(path, "trades", budget) as rows:
                result = [(name, list(lines(stream))) for name, _, stream in rows]
            self.assertEqual(result, [("data.csv", [b"a,b\n", b"1,2\n"])])
            self.assertEqual(budget.used, 8)

    def test_zip_member_count_guard_precedes_large_directory_load(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.zip"
            with zipfile.ZipFile(path, "w") as archive:
                for i in range(129): archive.writestr(str(i), b"")
            with self.assertRaises(ArchiveError), members(path, "trades", DecodeBudget(1000)) as rows: list(rows)

    def test_decompression_and_line_caps_are_hard_limits(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.tar.gz"; tar_fixture(path, body=b"x" * 100000)
            budget = DecodeBudget(1000)
            with self.assertRaises(ArchiveError), members(path, "book400", budget) as rows: list(rows)
            self.assertLessEqual(budget.used, budget.limit)
        with self.assertRaises(ArchiveError): list(lines(BytesIO(b"x" * 10), maximum=9))


if __name__ == "__main__":
    unittest.main()
