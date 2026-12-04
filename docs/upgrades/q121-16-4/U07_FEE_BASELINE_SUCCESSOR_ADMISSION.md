# U07 Explicit Initial Fee Schedule: Pure Successor Admission

11 November 2026, UTC. **OWNER_APPROVED_INPUT_AND_PURE_TESTS_ONLY**.
Still [Q121-16.4](../../../upgrade/implement.md#q121-16-4), not16.5.
[Original failure and diagnosis](U04_U07_COMMITTED_RECOVERY_REPORT.md#u07-input-gap-not-a-new-core-fix),
[U07 contract](SUPPLEMENT_CONTRACTS.md#u07---independent-admission-reservations-and-profile-changes),
detailed guide [risk](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-07)
and [orders](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-08).

## Authorized Change And Gates

Keep the original builder, all34manifest requests/expectations, failed U07packet,
and all U04/U05/U06 outcomes immutable. A separate versioned U07fixture contains
exactly thirteen successors. Only add revision1, effective0/available0, zero-base
tier, explicit maker/taker native-per-lot fee1in currency0. Retain the original
revision2fee2effective6and original availability6or12for the future fork.
Keep risk, cash, reservation, clocks, identity, comparison and expected amounts.
No static fallback when an entire dynamic schedule is unavailable.

Tests must prove exact approved delta, initial and boundary eligibility,
delayed/future independence, missing/late baseline rejection, unchanged negative
risk cases, typed validation/Fraction equations, immutable inputs and lossless
create-only serialization. Historical expected blobs are referenced, not copied.
Contract-only import/audit guard prohibits account/native/network/process calls.
Seal only after current-source pure tests PASS and custody remains intact.

Source closure is the prior1258source pins plus new focused modules/tests and
this admission. Historical files and62spent financial intents are pinned before
testing and checked again before seal/cleanup. No prior source pin is exempted.
Do not modify a pinned source while commands run. Failed receipts stay retained;
pure qualification is not evidence of the positive native account path.

## Budget And Cleanup Inventory

One pure worker/thread; RSS<=512MiB,120seconds/command,<=600seconds new pure
work including failures/cleanup; also retain prior157.43199266609736seconds in
the1200second continuation ledger. Scratch<=32MiB, new retained<=2MiB,
whole-phase retained<=128MiB, disk>=5GiB+32MiB,>=10000free inodes and RAM
available>=512MiB. Current disk admission is rechecked before execution.

Create-only evidence roots: original `u07-fee-baseline-successor-01` and
corrected pure continuation `u07-fee-baseline-successor-02`, under
`.maturin/q121-16-4/attempt-001/`. Only removable roots are the same two names
under `.maturin/q121-16-4/attempt-001/scratch/`.
Only host-PID-checked inactive registered ignored scratch can be removed.
Keep JUnit/logs/source pins/input blobs, original failures/packets, artifacts,
private data and environments. Verify protected hashes before and after cleanup,
report measured free-space delta, and keep resource exceptions explicit.

## Pure Inventory Correction, Before Input Publication

The first suite has305PASS/0failed/error/skipped and zero contract-boundary
violations. Its wrapper stops FAIL_RETAINED because a recursive intent glob
also sees23synthetic intent files inside test scratch. All62real intents and
financial packets are unchanged; no native account exists in this pure run.
Retain that JUnit/receipt and exact additive source snapshots. Correct only
the inventory domain to exclude disposable scratch consistently with historical
custody; add a regression proving fake changes are ignored but real changes
remain rejected. The separate02entry pins current source and all01evidence;
charge both attempts without reset, rerun pure tests, then seal only on PASS.
No financial retry, expanded financial authority or changed fixture law follows.

## Explicitly Not Authorized

Zero native imports/accounts, U04-U06 reruns, wheel staging/handshake/restore,
Rust/core edits, native build, HTTP, optimizer, CI/push/release or16.5.
A future pilot needs its own admission and exact-wheel staging/handshake.
This input successor grants no automatic retry of the spent original U07case.
