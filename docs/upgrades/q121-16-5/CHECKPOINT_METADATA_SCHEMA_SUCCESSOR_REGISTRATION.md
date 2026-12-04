# Checkpoint Metadata Schema Successor Registration

12 November 2026, Asia/Saigon. **OWNER_APPROVED_NARROW_PREPARATION_AND_PURE.**
[Approved proposal](CHECKPOINT_METADATA_SCHEMA_SUCCESSOR_PROPOSAL.md),
[Q121-16.5](../../../upgrade/implement.md#q121-16-5), its linked guide,
[original preflight scope](CHECKPOINT_INVENTORY_PREFLIGHT_REGISTRATION.md) and
[cleanup rules](../../BUILD_TEST_CLEANUP.md) govern this successor.

## Scope And Source Lock

Only normalized-read result V1 may supply delta_pins. Require that exact schema
and a bounded valid hash map; reject missing/renamed fields and wrong schemas,
without evidence_pins fallback. Existing plain metadata hash/chain, window,
identity/ref and stat-only payload checks remain. No source/receipt rewrite.

Add an end-to-end synthetic prepare fixture with the historical schema shape,
STARTED/SEALED journal, raw metadata hashes and four fake payload files. They
are deliberately not valid gzip/bootstrap JSON, proving preflight needs only
stat, not payload content. Test schema/field/hash/chain corruptions and detached
pin maps. Preserve all old admission-contract and financial/accounting tests.

Change only checkpoint165_metadata.py, test_checkpoint_metadata.py and the
harness closed-context selector. Add one context and this registration. Bind
the failed source to94ccdaf and authenticate old evidence/post-failure pins;
do not retroactively call the failed lane sealed. No production/Rust/array/
math/account/fee/clock/roster/publisher/endpoint/default change.

## Unchanged Budget And Exact Cleanup Inventory

Carry **150.2068624518458s** upper debit into original600s, not a new grant.
<=300s/command, one worker/numeric thread, RSS<=512MiB, scratch<=64MiB; all five
source/pure lanes combined retained<=4MiB, phase nonraw<=96MiB. Keep free
disk>=5GiB+512MiB, RAMavailable>=512MiB and freeinodes>=10,000. Reserve30s for
cleanup/static/metadata; distinguish upper budget debit from measured runtime.

New create-only retained lane:
`.maturin/q121-16-5/attempt-001/checkpoint-schema-successor-01`.
**Only disposable root:**
`.maturin/q121-16-5/attempt-001/scratch/checkpoint-schema-successor-01`.
Synthetic pytest files only; entry/log/JUnit/pins/PASS/FAIL receipts outside
scratch. No new environment/staging/build/JIT cache or background queue.
Before exact deletion require host PID/cwd/FD/maps, stable owner lock, ignored/
canonical path and source/evidence hash/stat reconciliation; cleanup receipt
is required even after failure. Report actual free-space delta separately from
allocated blocks. Preserve source/Git, every artifact/data/alpha/evidence file,
current environments/offline cache and unrelated services.

## Execution And Exit

Use Q121165_ACTUAL_CONTEXT=checkpoint-schema-successor-01 and Python3.12/-B:
seal -> collect -> pure -> architecture -> host cleanup. First new failure
stops without automatic repair/retry. Seal authenticates only allowlisted plain
JSON metadata and payload stat identities, never payload bytes. Workers deny
retained payload opens, native imports and financial execution before collection.
Execute the complete previous pure roster plus new metadata fixture cases;
old375PASS remains historical rather than being added to new execution counts.
Architecture only after purePASS, with unchanged thresholds.

Exit needs exact two-reference admission bound in entry, full roster/results,
source/metadata identity, resource/cleanup receipts and local docs/commit. The
sealed admission must still say decode_authorized=false, native_authorized=false,
actual_source_certified=false; no key/tombstone/arrival/fanout/output count is
invented from rows. All six source cases/output terms remainHELD/UNKNOWN.

No actual checkpoint/bootstrap/raw/normalized byte opens, fresh payload hashes,
decode/scanner, native import/staging/account/pilot, Rust tests/build, HTTP,
optimizer, CI/push/release or16.6. Existing read556.990146s/decompression
1,806,944,841B/native45/64 ledgers stay unchanged. Preparing a16MiB/120s future
read specification does not reserve or spend it; decode/native need new approval.
