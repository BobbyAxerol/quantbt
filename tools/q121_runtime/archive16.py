"""Retain exact synthetic consumer outputs before registered scratch cleanup."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import tarfile

from qualify import retained_bytes

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-16/attempt-001"
BASE = Path("/tmp/quantbt-q12116-attempt-001")
WORK = ("consumer-wheel-final/probe-v2", "consumer-wheel-final/probe-v3",
        "consumer-wheel-final/mode5-admission", "consumer-wheel-final/probe-final",
        "consumer-sdist-final/probe-final")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    output = LANE / "synthetic-consumer-outputs.tar.gz"
    receipt = LANE / "synthetic-output-archive.json"
    if output.exists() or receipt.exists():
        raise ValueError("never replace retained output custody")
    paths = sorted(p for name in WORK for p in (BASE / name).rglob("*") if p.is_file())
    if not paths or any(p.is_symlink() or not p.resolve().is_relative_to(BASE) for p in paths):
        raise ValueError("unsafe or empty output archive")
    records = {str(p.relative_to(BASE)): dict(original=str(p), size=p.stat().st_size, sha256=sha(p)) for p in paths}
    preview = LANE / "scratch/pytest/synthetic-consumer-outputs.tar.gz"
    seen = {}
    with tarfile.open(preview, "x:gz", compresslevel=6) as archive:
        for p in paths:
            name = str(p.relative_to(BASE))
            fingerprint = records[name]["sha256"]
            if fingerprint in seen:
                member = tarfile.TarInfo(name)
                member.type = tarfile.LNKTYPE
                member.linkname = seen[fingerprint]
                archive.addfile(member)
            else:
                archive.add(p, arcname=name, recursive=False)
                seen[fingerprint] = name
    with tarfile.open(preview, "r:gz") as archive:
        if {m.name for m in archive.getmembers()} != set(records):
            raise ValueError("archive membership differs from inventory")
        for name, row in records.items():
            data = archive.extractfile(name).read()
            if len(data) != row["size"] or hashlib.sha256(data).hexdigest() != row["sha256"]:
                raise ValueError("archive bytes changed")
    retained = retained_bytes(LANE)
    if retained + preview.stat().st_size + 2 * 1024**2 > 64 * 1024**2:
        raise ValueError("archive plus gallery/receipt would exceed unchanged retained budget")
    if os.statvfs(ROOT).f_bavail * os.statvfs(ROOT).f_frsize < 5 * 1024**3:
        raise ValueError("disk reserve unavailable before retaining archive")
    preview.rename(output)
    gallery = LANE / "visual-gallery"
    gallery.mkdir(exist_ok=False)
    for name in ("account-dark.png", "apf-dark.png", "mode5-report-light.page-001.png",
                 "financed_carry-light.page-001.png"):
        source = BASE / "consumer-wheel-final/probe-final" / name
        with (gallery / name).open("xb") as stream:
            stream.write(source.read_bytes())
        if sha(gallery / name) != sha(source):
            raise ValueError("review gallery differs from archived image")
    value = dict(schema="quantbt.q12116.synthetic_archive.v1", status="PASS_EXACT_RETAINED_BYTES",
        archive=str(output.relative_to(ROOT)), archive_sha256=sha(output), archive_bytes=output.stat().st_size,
        unique_content_blobs=len(seen), compression="GZIP_WITH_INTERNAL_CONTENT_IDENTICAL_HARDLINKS",
        original_bytes=sum(r["size"] for r in records.values()), files=records,
        retained_gallery={str(p.relative_to(ROOT)): sha(p) for p in gallery.iterdir()},
        policy="All synthetic work outputs retained; installed package trees remain reproducible scratch")
    with receipt.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({k: value[k] for k in ("status", "archive_bytes", "original_bytes")}))


if __name__ == "__main__":
    main()
