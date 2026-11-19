# P0 Typed Chronological Request Result

19 November 2026 UTC; baseline `2a55d9d`.
[Admission](EVENT_CHRONOLOGY_TYPED_ADMISSION.md),
[index](event_chronology_typed_result.json),
[approved plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).

## What Changed

`ChronologicalCommandTapeV1` preserves optional exact UTC-nanosecond expiry.
It reuses V5 order shapes but rejects their bar-index expiry. `Some(-1)` is
distinct from `None`; no float, unsigned-bar conversion or sentinel erases it.
The domain representation preserves all i64 values; financial admission still
requires a valid explicit opening/closing boundary, excluding invalid/NaT clocks.

`NativeChronologicalRequestV2` binds the immutable template, commands, expiry
presence/value, retention and policy. Pure admission checks the entire tape
before constructing an account, including future commands and snapshot bar zero.
The runner requires matching immutable source ownership and a pristine account;
execution never implicitly resets/retries it. Explicit reset clears the existing
FullSession while retaining immutable market preparation. Equal content with a
different source owner is not silently substituted into a bound runner.

Execution uses the existing command lifecycle and the same static account/output
collector and online metric reducer as legacy typed workloads. Only expiry
transport is versioned; there is no second account or fee/funding calculator.
Legacy raw sentinel and V5/V1 behavior remain distinct and unchanged. A V5 typed
tape cannot be passed to the chronological owner and reinterpreted as UTC.

Audit retains bar-indexed chronological phase, command and order facts before
the next bar clears them. Canonical fill/event rows and the chronological
sidecar each use an explicit row bound. Each sidecar bar header/fact consumes
one row; it reports both retained and dropped rows. `audit_complete()` requires
both sinks complete; score/compact return no trace-completeness claim. These
are row bounds, not a new universal byte/memory-bound certificate. Source-size,
FFI/output transport admission remains necessary before public runtime.

## Actual Qualification

| Gate | Result |
| --- | --- |
| Complete domain library | 61/61 PASS; 13 new named tests |
| Complete engine library | 655/655 PASS; 18 new named tests |
| Complete execution library | 118/118 PASS; 12 new named tests |
| Total current library | 834 PASS; 43 additions and 791 existing regressions |
| Ignored / filtered / unit reruns | Zero / zero / zero |
| Cold display-parser controls | Four PASS; saved logs re-read, no binary rerun |
| Format / architecture / exact offline binaries | PASS |
| Python public accounts / wheel producers / optimizer | Zero / zero / zero |

The library tests execute tiny synthetic financial transitions. They are not
834 independent economic experiments or public/installed qualification.

Hand-computed controls prove the following within the declared modeled paths:

- A limit95 with O100/H105/L90/C100 expires at open without a fill/equity1000;
  expiry at close allows the earlier95 fill, equity1004.962 including fee0.038.
- A valid opening expiry at -1ns cancels, while absent expiry permits execution.
  Large clocks above2^53 retain integer-exact boundaries and distinct identities.
- Original long/short solvent opening exits retain998.48; long-gap80 and
  short-gap120 retain618.632/618.328. True opening maintenance failure and
  insolvency still liquidate, without an invented exit fill.
- A carried1contract owes funding10 before a tied close fill. Two fills at100
  with fee0.0004 leave989.92. Expiry precedes matching at its declared boundary.
- A parent filled after an earlier high cannot activate a child against that
  old high. Changing a future price suffix does not change prior fills/facts.
- Score/compact/audit use identical scalar accounting and metrics; audit limits
  change retention/completeness, not money. Fresh, independent and reset owners
  match while preserving detached output.

## Retained Failure And Scope

All three unit binaries returned PASS initially. The first verifier failed
because libtest displays ` - should panic` for negative tests while its roster
lists function names only. The cold successor normalizes that exact suffix,
keeps failed/ignored statuses and duplicates visible, and rechecks the same
binary hashes/logs. Original FAIL and costs remain; no test/account rerun.

This closes typed Rust-library request/expiry/collector integration, **not the
full prepared runtime or P0**. FFI schema/capability, Python prepared cache,
IR/WFO, current matching wheel/installed consumers, native scoped cancel,
public multi-TP, venue profiles, authoritative closed outcomes/win rate,
performance/soak and remaining16.7/16.8 are still OPEN. No default promotion,
CI or release. Cleanup custody preserves exact binaries/rosters/logs/source and
deletes only registered inactive compiler scratch; amounts are in the index.
