# Closed HTF Prefix Conformance Admission

Existing Q121-16.8 acceptance, under the owner-approved
[completion contract](COMPLETION_EXECUTION_CONTRACT.md) and
[phase](../../../upgrade/implement.md#q121-16-8), not a new feature engine,
alpha tournament, research study or default. Exact target is
[guide CAU-03](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16).
The previous [combined hedge controls](COMBINED_HEDGE_QUALIFICATION_REPORT.md)
remain complete and are not rerun.

## Scope And Frozen Feature Contract

There is no generic packaged HTF feature/resampling API to certify by adjacent
bar-visibility tests. Add a small public example and its independent tests;
use existing pandas resampling and the actual native-event strategy route.
This qualifies an explicit caller-owned feature protocol, not arbitrary
precomputed indicators or a newly advertised general SDK feature service.

Base bars are close-labeled one-hour observations. Inputs must be timezone
aware and aligned to UTC hours; normalize once to UTC, require strictly
increasing physical timestamps and finite positive closes. Do not manufacture
missing bars. Four-hour bins use epoch-UTC origin, `closed="right"` and
`label="right"`: (00:00,04:00] contains closes01/02/03/04. Only a bin whose
right endpoint has been observed and which has exactly four hourly samples
is complete. A partial leading/trailing bin cannot become a feature.

Feature is the mean of the most recent two consecutive complete four-hour
mean-closes. Two complete consecutive bins are warmup; a missing completed
bin restarts consecutive support. Staleness is age since the most recent
complete bin, inclusive valid at2hours and stale strictly beyond2hours.
Return explicit complete/consecutive counts, missing-completed count, last
completed time, warmup/stale/ready flags and a null value while not ready.
Before any complete bin exists, last-complete is null, warmup=true and
stale=false (no completed observation has an age yet); ready remains false.
No forward/back-fill, nearest future observation or implicit timezone.

The strategy receives only the current immutable bar snapshot, accumulates its
own prefix, logs every feature record, and submits one unit once when first
ready with feature>=104. No later retuning. Single-pass/fast with full native
trace and audit retention avoids a second static replay account; the independent
oracle remains mandatory. V3 next-open remains explicit:
the close callback cannot fill against that same bar's open. The native bar
index/phase contract is tested, not a reconstructed exchange nanosecond clock.

## Finite Roster And Independent Expected Results

Synthetic hourly closes01:00--24:00 UTC on3November2024, values101--124;
open=close-0.5, high=close+2, low=open-2, volume1,000. This date also covers
the New York DST repeated hour under a timezone conversion of the same physical
timestamps. Initial capital20,000, leverage1, multiplier1, one-way fee0.0004,
slippage0, funding off. No forced terminal close.

| Case | Expected |
|---|---|
|UTC baseline |First complete bin04:00; first ready08:00, feature104.5. At09/10 value remains104.5;11 is stale/null;12 refreshes108.5. One market order after08close, filled at the next bar09open108.5, fee0.0434; end position1, NAV20,015.4566. |
|New York timezone |Same physical rows expressed with America/New_York index. UTC feature/command/fill/account values equal baseline, including DST repeated local hour without duplicate UTC times. |
|Future suffix mutation |From11:00 onward add1,000 to OHLC prices. Feature/decision/command/account prefix through10:00 unchanged; later completed feature values must change. Do not compare forced terminal outcomes. |
|Gap12:00 |Remove only12:00 input row. Last complete bin remains08 until16;13 is stale/null. At16 only one consecutive bin so warmup/null,20 restores readiness. Same first entry and final NAV as baseline; no fake bar at12. |

At most four new financial owners, one actual route per case. Preserve the
full input/result/native/feature/command captures before assertions and debit
each call before execution; no account retry. Pure negative tests cover naive
time, duplicate/regressive/off-grid clocks, invalid prices, incomplete bins,
DST normalization, interval boundary, gaps, warmup/stale and suffix mutation.
No optimizer, ML fit, performance benchmark or financial study.

## Admission, Artifact Rights And Resources

Lane `.maturin/q121-16-8/attempt-002/closed-htf-prefix-01`, opening and
immutable60minute deadline saved before writes. Source<=600seconds including
180seconds main reads/preparation and at most one90second independent test
delegate; runtime<=600seconds; all commands/custody<=1,800seconds.
One worker/numeric thread; sourceRSS<=512MiB, runtime<=2GiB, availableRAM>=512MiB.
Retained<=32MiB; scratch+outside-checkout target<=256MiB; launchdisk>=5GiB+320MiB,
always>=5GiB. Preserve all previous costs and FAILs.

Source/pure/negative/full-writer/architecture gates precede offline installation
and zero-account origin/handshake. Use exact core3d7fce69/native315fd984 wheels
only with the pre/post loaded-core-module current-source projection already
qualified; changed APF modules must not load. Native457build pins stay current.
The example is pinned caller code, not a wheel member. No Rust/core patch or
rebuild. Newly changed APF whole-core qualification remains separate.

Full measured capture, not universal static-bound claim: financialJSON<=256KiB,
publicJSON<=2MiB, native<=256arrays/256KiBheader/4MiB. Complete overflow/error
bytes are retained before stopping; no truncation, omitted fields or audit
removal. On this classic public route, native output means the complete native
fill/event/trace metadata exposed in the original public result, not an
unpublished PyO3 account-owner checkpoint. Preserve every public result field.
Any source/runtime error is retained before a bounded prospective
recovery; never blindly replay an account. No network/CI/release or new phase.

Host cleanup inherits the combined-hedge terminal chain, reads protected hashes
twice and removes only the inventoried inactive fresh consumer/test scratch.
Keep all source, exact artifacts, packets, data, offline dependencies and FAILs.
ATM-10 parent-control, final manifest/route/affected APF artifact and handoff
remain open; this admission neither waives nor substitutes for them.
