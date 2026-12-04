# Checkpoint Metadata Schema Successor Proposal

**PROPOSED / NOT_AUTHORIZED.** Remains Q121-16.5 preparation/pure only.
[Failure report](CHECKPOINT_INVENTORY_PREFLIGHT_REPORT.md) and all failed-source
pins, receipts/costs stay immutable. No actual checkpoint/bootstrap was opened.

## Narrow Repair

The historical normalized-read result schema is
quantbt.q121165.normalized_read_execution_result.v1 and records its plain
journal hashes in **delta_pins**, not evidence_pins. Fix this adapter mapping
explicitly for that schema. Do not add a permissive field fallback, alter old
receipts, accept unauthenticated journal values or change any payload/reference.

Add a tiny synthetic metadata fixture matching that historical top-level shape
and test the mapping plus wrong-schema/missing-field/hash/chain negatives.
The existing admission-contract tests and all old financial/accounting code
remain unchanged. No production/Rust, decoder or source-scanner implementation.

## Successor Gate

Register a fresh immutable context/lane with exact scratch inventory. Carry the
failed seal's source pins, transcript and total150.2068624518458s upper debit
into the original600s; no reset or replacement of failed receipts. Same
one-worker/thread/RSS512MiB/300s-command, scratch64MiB, combinedretained4MiB/
phase96MiB and disk5GiB+512MiB/RAMavailable512MiB limits. Reserve cleanup costs.

Authenticate old metadata/source, prepare/seal the exact two references using
only plain metadata and stat, then guarded collect/pure tests -> architecture
-> host cleanup. First new failure stops without automatic repair/retry.
Do not claim PASS for unexecuted tests or infer retained keys/fanout/output bytes
from row counts. Unknown terms and six source cases stayHELD.

No actual payload/hash/decode, native import/staging/account, Rust test/build,
HTTP, optimizer, CI/push/release or16.6. This proposal does not authorize its
own repair, the two-checkpoint read or any native execution.
