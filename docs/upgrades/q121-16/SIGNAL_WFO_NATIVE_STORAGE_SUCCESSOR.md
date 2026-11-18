# Signal WFO - Retained Tail Admission And Post-Exit Guard

18 November 2026 UTC. The single default wheel producer completed successfully,
263.705896955seconds/143,114,240B sampled scratch/1,106,628,608B sampled RSS.
Wheel SHA256`f2fcb0a0b8254fb84bc7e1484787d0be3fc7db1ab7b4b9eaea7c9e568d254812`.
Keep its original process/source/output receipt; it is not a whole-resource PASS.

Immediate post-build inventory found retained33,636,352B versus old32MiB
(33,554,432B), an81,920B overrun. The250ms loop missed the final wheel write and
did not check resources after child exit. Preserve the counterexample and all
old records; label the old aggregate resource gate **NOT_PASS_OVERRUN_RETAINED**.
Do not retrospectively enlarge it or rebuild a valid wheel to obtain a new date.

Prospective tail recommendation under owner auto-approval:36MiB retained for
the same lane; keep scratch320MiB/RSS/reserve/times/output/correctness gates.
Measured wheel2,560,153B plus already-retained tested/failed binaries and source
evidence exhausted the old forecast. Allow for exact staging config, metadata,
new receipts/source bindings and compressed final-doc preimages; expected
tail remains below36MiB. All old costs/FAILs and01:30UTC18November/1,800seconds
remain. This is evidence retention, not a speed/economic threshold increase.

Archive private harness preimages, add unconditional post-child measurement
before validating caps, and test the36MiB strict boundary. Seal registration5,
requalify changed harness/architecture, then cold-verify the existing wheel's
source/output seal and fresh-stage/surface it. Preserve/reuse33batch and99FFI
units by exact Rust/binary identity; no compile, account or unit replay needed.
No second producer, file truncation/evidence relocation, new data, network,
CI/release or full-phase promotion. The old operational overrun remains visible.
