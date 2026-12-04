# Carry Financial Window And Permitted Callback Source Qualification

**SOURCE_SETUP_AND_CALLBACK_BOUNDARIES_PASS / CURRENT_NATIVE_ACCOUNTING_OPEN.**
20 November 2026 UTC, baseline `fa3869b`.
[Admission](CARRY_BOUNDARY_SOURCE_ADMISSION.md),
[fixture recovery](CARRY_BOUNDARY_CANCEL_FIXTURE_SUCCESSOR.md),
[result index](carry_boundary_source_result.json).

## Correctness Finding And Fix

The actual pre-fix `FinancialWfoWindowV1` accepted an inherited non-`None`
`multi_tp` object even though the financial provider never consumes that
intrabar field. The retained reproducer constructs the real window with zero
provider calls and zero account execution. The fix rejects every non-`None`
value at ingress; it does not lower or simulate multi-TP on a financial route.

All other source statements are unchanged under the exact AST/preimage proof.
Normal Carry windows still have `multi_tp=None`. Constructor/replacement,
slice, prepare and continuous stitch preserve that default and the financial
request's opening capital, approved calendar, retention and economics identity.
The valid intrabar-plan negative control proves this is a route-capability
refusal, not just rejection of malformed objects. No API signature/default,
financial operation, risk rule, matching, objective, sampler or Ridge changed.

## Qualified Source Witnesses

| Area | Actual Witness | What It Does Not Prove |
|---|---|---|
| Fresh public source setup | New guarded process imports `quantbt`, public endpoint and financial window; module origins/source hashes, registry fingerprints and explicit chronology clock captured | Not installed core/native or native account execution |
| Window/default field | All three retentions; real immutable construction, params replacement, exact-day slice, two-window continuous build, invalid and valid-plan rejection before builder | Not a new long Carry account or another optimizer |
| Entry margin | Every legacy registry entry retains `LEGACY_PRE_FEE_V1` through metadata round-trip; chronological/post-fee explicitly separate | Not a new economic estimate or implied venue margin model |
| Handshake/product identity | Each request schema/API/ABI/numeric/data mismatch, missing capability/descriptor and changed product/lifecycle/member identity rejected by real validators using fake readers | No claim that a particular loaded wheel passed an actual descriptor call |
| Permitted callback | Real protocol dispatch and wrapper at pre-action, allowed, closing and adjacent-policy-gap clocks; exactly-once user counts | Passive fills/funding at closing need the separate native accounting witness |
| Error/intent custody | Original raised object and locally staged typed cancel preserved; capture records only actual permitted user invocation with failure type | Staged commands are not submitted orders, fills or committed account state |

37 distinct new source tests qualify:34unchangedPASS from the original run plus
three successor nodes, including both parameters of the corrected fixture.
74existing window/callback/work-capture regression nodes PASS. Fresh import,
architecture and final publication/cleanup witnesses are listed separately in
the result index; old and repeated nodes are not added as new tests.

## Preserved Failure

The first new suite stopped on a fixture that attached place-only fields to a
typed cancel. The real guard rejected it before dispatch. Only the fixture was
corrected to `command_id/action/order_id`; the original FAIL, source preimage,
34PASS and all cost remain. No native/account or financial retry occurred.

## R06 Disposition And Remaining Gates

This closes the finite fresh-source setup/default/window/permitted-wrapper
questions raised by the [applicability review](CARRY_APPLICABILITY_REPORT.md).
It also corrects one discovered capability guard. Preserve the completed
28origins/3,584terminal attempts, typed/MET and four continuous accounts under
their original source/artifact identities. No optimizer or account was rerun.

R06 remains OPEN for affected current-artifact accounting and actual
core/native descriptor/origin qualification: fee-bearing SELL admission,
fills/fees/funding, closing-boundary passive economics, terminal obligations,
score/audit parity and original permitted-wrapper composition where required.
Current source imports/fake descriptor tests do not replace those native proofs.
The final core wheel/sdist is invalidated by the new ingress guard; unchanged
Rust has not been rebuilt. Reuse an applicable exact native artifact and
requalify affected consumers under16.8, not all completed studies.

Original public-returnFAIL,112abandoned terminal attempts, oneUNKNOWN intent,
lost Python-work lineage and absent historical support remain unchanged.
R04external metrics,R05strict performance,R07remaining lifetimes,16.7/16.8and
P0--P3are not declared complete. No new economics/speedup, CI or release claim.

## Resource Exit

One source/cold worker; zero native imports/accounts/optimizer/fits/builds.
The index requires exact inactive scratch cleanup, host ownership and two
protected hash passes, hashes for all evidence, RSS/time/disk/inode accounting
and preservation of every original failure, artifact, source and private input.
