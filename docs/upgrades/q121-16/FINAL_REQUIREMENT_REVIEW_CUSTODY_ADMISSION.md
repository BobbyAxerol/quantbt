# Source-Review Checkpoint Custody

24 November 2026 UTC. Existing Q121-16.8 cleanup under the continuing
[completion contract](COMPLETION_EXECUTION_CONTRACT.md), following the
[source review](FINAL_REQUIREMENT_REVIEW_REPORT.md) and
[SIGINT applicability](SIGINT_CURRENT_APPLICABILITY_REPORT.md).

## Independent Scope And Budget

This is custody for the new source-review checkpoint, not renewal of the
interrupted Carry grant. Carry's original 00:25 hard-stop failure, all costs,
pending successor and uncertified terminal status remain unchanged. No account,
signal, SDK/native import, build, optimizer, installation, network or release.

The source review's existing 600-second command cap and 01:29:02 UTC wall stop
remain. Prospectively admit up to 240 seconds for this checkpoint's separate
host-custody command, maximum combined booked source plus custody 840 seconds.
Two full protected reads previously took approximately 184--199 seconds;
240 is headroom, not a speed claim. Launch only with at least 360 seconds to
the existing wall stop. Source RSS stays 512 MiB, retained including new public
files stays 16 MiB, test scratch stays 16 MiB, disk reserve 5 GiB plus 32 MiB.
No resource cap is raised and no unused prior review reservation is erased.

## Protected Image And Genuine Preimages

Anchor at the last fully certified predecessor ending in protected delta
`66e6bd5dfb8bce3595fbcffbfbc97e7dd2f478870f4298a1a5ff7d87ee5ba709`.
The incomplete Carry delta is not used as a certified parent. Its actual new
source/outputs/FAILs are explicitly included as protected additions, not omitted.
For the four already authorized changed documents, use the genuine retained
Carry pre-edit archive directly, validating both archive hash and every original
member against the certified parent. Do not copy its large archive or fabricate
current-byte preimages. This image protects the retained evidence; it does not
certify that the failed Carry command met its earlier deadline or budget.

## Ordered Gates And Cleanup Inventory

Freeze the current review/public/source/artifact inputs; require fresh scoped
architecture/docs/readback/privacy/whitespace PASS before host execution.
Use the shared runtime lease. Inspect actual host cwd/fd/maps ownership before
deletion. Protect every inherited path plus current review, retained Carry
additions, current SDK/Rust inputs, exact artifacts and published files.

Only two literal ignored disposable roots are eligible:

- `.maturin/q121-16-8/attempt-002/final-requirement-review-01/scratch`.
- `/tmp/quantbt-final-requirement-review-20261124`, an empty custody root.

Inventory exact files/hashes and internal pytest symlinks. Reject escaping
links or unexpected member types. Read every protected hash once, unlink only
inventoried scratch files/internal links without following, remove empty
directories, then read every protected hash again. Do not unlink the shared
runtime-owner lock or remove any source/evidence/cache/environment.

Retain both hash-pass receipts, host inventory, authorized transitions and the
new delta. Terminal `closure/custody.json` plus `closure/final-validation.json`
alone prove this checkpoint's cleanup. Keep whole-phase/release flags false;
the Carry timing certificate and remaining main adjudications stay separate.
