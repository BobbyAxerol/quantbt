"""Small prefix samples only; explicitly not whole-archive integrity proof."""
from __future__ import annotations

import hashlib
import json

from .archives import members, lines, DecodeBudget


def inspect_archive(path, kind, *, maximum_bytes=8 * 1024**2):
    budget = DecodeBudget(maximum_bytes)
    rows = []
    with members(path, kind, budget, prefix_only=True) as records:
        for name, size, stream in records:
            samples = []
            for line in lines(stream):
                samples.append({"bytes": len(line), "sha256": hashlib.sha256(line).hexdigest(),
                                "text": line.decode("utf-8-sig")})
                if len(samples) == 2:
                    break
            rows.append({"member": name, "declared_size": size, "first_lines": samples})
            break
    return {"status": "PREFIX_INSPECTED_NOT_ARCHIVE_INTEGRITY", "members_sampled": rows,
            "decompressed_bytes_attempted": budget.used, "kind": kind,
            "whole_archive_integrity": "NOT_CHECKED"}
