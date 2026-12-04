"""Synthetic framing/ZIP metadata checks; no network or archive source fixture."""
from pathlib import Path
import struct
import tempfile
import unittest
import zipfile
import time

from tools.q121_runtime.l2day165.frame_guards import classic_zip_guard, framing_error


class FramingZipTests(unittest.TestCase):
    def test_conflicting_framing_is_rejected(self):
        self.assertEqual(framing_error({"Transfer-Encoding": "chunked", "Content-Length": "5"}),
                         "CONFLICTING_HTTP_BODY_FRAMING")
        self.assertIsNone(framing_error({"Transfer-Encoding": "chunked", "Content-Length": None}))
        self.assertIsNone(framing_error({"Content-Length": "5"}))

    def test_conflicting_response_is_rejected_before_read_and_retains_header(self):
        from tools.q121_runtime.l2day165.acquire import copy_response
        class Response:
            status = 200
            def getheader(self, key):
                return {"Transfer-Encoding": "chunked", "Content-Length": "5"}.get(key)
            def read(self, size):
                raise AssertionError("ambiguous body must not be read")
        with tempfile.TemporaryDirectory() as directory:
            status, count, _, headers = copy_response(Response(), Path(directory) / "payload", 100, time.monotonic() + 10)
            self.assertEqual((status, count), ("CONFLICTING_HTTP_BODY_FRAMING", 0))
            self.assertEqual(headers["Transfer-Encoding"], "chunked")

    def test_unknown_transfer_coding_is_not_silently_treated_as_archive(self):
        for transfer in ("gzip, chunked", "chunked, chunked", "identity", ""):
            self.assertEqual(framing_error({"Transfer-Encoding": transfer}), "UNSUPPORTED_HTTP_TRANSFER_ENCODING")

    def test_classic_zip_has_bounded_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("a.csv", "header\n")
            classic_zip_guard(path)

    def test_zip64_locator_is_rejected_even_with_normal_classic_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.zip"
            with zipfile.ZipFile(path, "w") as archive: archive.writestr("a", "x")
            payload = path.read_bytes(); pos = payload.rfind(b"PK\x05\x06")
            locator = struct.pack("<4sLQL", b"PK\x06\x07", 0, 0, 1)
            path.write_bytes(payload[:pos] + locator + payload[pos:])
            with self.assertRaisesRegex(ValueError, "ZIP64"):
                classic_zip_guard(path)

    def test_nested_valid_end_records_in_comment_are_ambiguous(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("a", "x")
                archive.comment = struct.pack("<4s4H2LH", b"PK\x05\x06", 0, 0, 0, 0, 0, 0, 0)
            with self.assertRaisesRegex(ValueError, "AMBIGUOUS"):
                classic_zip_guard(path)


if __name__ == "__main__":
    unittest.main()
