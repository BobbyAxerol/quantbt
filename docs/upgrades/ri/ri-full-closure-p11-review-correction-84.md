# RI-F — Review-store continuity correction

`ConfirmationLedger.seal_review` now uses one directory descriptor to
verify the booked look, verify the terminal receipt and seal the signed
review. It checks the directory identity after reviewer authentication.
A replaced or missing path is refused with a typed `PermissionError`.
The descriptor also keeps a later path replacement from redirecting
the write. Readback and review reuse the same booked-terminal check.
The public API, receipt format and grant requirements are preserved.
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p11) ·
[Machine receipt](ri-full-closure-p11-review-correction-84.json)

| Source check | Result |
| --- | --- |
| Old implementation with the three new regression cases | Three expected failures for a replacement directory, symlink and missing path |
| Corrected implementation | Eleven passed, including all three replacement cases |
| Exact restore and current grant | Readback preserves the original identity, a second look is refused before source access, and a duplicate review is refused |
| Repository protocol metadata | Ten external bindings remain empty. Independent reads and looks both remain zero |

The first disk preflight stopped before running pytest because it used two
incompatible `df` switches. The corrected preflight measured free bytes
and inodes independently. The failed regression run, successful run and
fixture receipts were retained. Cleanup reviewed 179 host process entries,
reverified 33 paths and left zero scratch.

Step 52 has source-level evidence. RI-12 owns the installed rerun on the
next synchronized candidate. Q121 /85 owns disjoint imported FX and native
work at this checkpoint. Real RI-F still needs the authenticated operator
and authoritative store, grant and recovery decision, separate first-look
approval and independent reviewer. [Original reproduction](ri-full-closure-p11-review-continuity-84.md) ·
[Frozen protocol](ri-confirmation-protocol.json)
