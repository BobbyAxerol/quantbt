# Actual Scoring Calendar Controls

19 November2026UTC continuing Q121-16.7/R04 from baseline `156b3c5`, under
the [completion contract](COMPLETION_EXECUTION_CONTRACT.md). Follow
[guide15.I](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
the [native qualification](SCORING_CALENDAR_NATIVE_REPORT.md), existing execution
ownership/WFO chronology and cleanup rules. No phase transition or release.

## Frozen Inputs And Questions

Reuse the pinned32-hour synthetic fixture: OHLC100, capital1000, leverage5,
MM0.005, multiplier1, one-way fee0.001, funding/slippage0, lot0.001. Trading
enters1 at next-open1 and exits1 at next-open4: final999.8, fees0.2, flat.
Use exact existing03fbdb24native wheel, no build/install into primary environment.

Seventeen native dispatch intents/21account slots, no implicit replacement:
matched off/on regular/sparse/block/two-candidate batch/mixed-failure batch/audit
pairs (12dispatches), plus callback failure, final-callback failure, absolute
window[5,12), every-bar liquidation and sparse liquidation (five dispatches).
Mixed batch has healthy32 and explicitly failed1bar; expected callback error
at2 has three completed observations; final error keeps32 but ownerFAILED.
Flat absolute window has seven actual visits. Audit metrics are unavailable,
not zero. Root callback ownership never owns candidate score bars.

Liquidation fixture changes only quantity20 and bar2low1. It is modeled OHLC
stress, not venue fidelity: equity0/flat, entry fee2, one fill. Every-bar source
continues the reducer through all32calendar coordinates; sparse source breaks
at liquidation after three observations. Register both predictions before
outcomes. The earlier source report's shorter-liquidation-prefix wording is
not universal: count actual calls, do not pad or truncate to force equivalence.
No cross-runtime metric-equivalence claim is assumed for these terminal policies.

Calendar-enabled predictions total270completed scalar reducer visits across12
applicable candidate owners, excluding audit's unavailable receipt and every
shared callback root. These are predictions, not measured work. Off work remains
unmeasured, never zero. Receipt identity/status/range, raw results/accounting,
old V1 invariants, reset/output custody and exact off/on deterministic money
must all pass; only the existing seven native-root timing fields and physical
telemetry sidecar are excluded from financial equality.

## Gate Order And Output

Main owns runtime/writer/finance; one disjoint source-only worker owns independent
calendar oracle/tests. Freeze/close writers before seal. Pure typed protocol,
negative/cap/codec/oracle tests and architecture precede fresh exact-wheel
staging/RECORD/origin/handshake and zero-account request construction. Execute
regular off/on pilots first, capture complete native/public/error data before
assertions, then admit the unchanged remaining roster only after pilot readback.
No silent drop, truncation, score0 or account retry on an unknown failure.

Retain original raw native outputs, returns/exception identity, native physical,
reducer and calendar getters before consume/reset; compare detached snapshots
and output-held getters after reset. Reset must clear the active core, not old
receipt/output bytes. Cold audit saved packets without re-execution. Native
packets keep256arrays/256KiBheader/4MiB; trusted-local public returns<=2MiB,
calendar<=128KiB. Fixed32-bar estimates are checked, not universal static bounds;
overflow is retained in full and stops the lane.

No production/Rust/financial/default/objective/sampler/Ridge changes, optimizer,
old-study rerun, fit, data acquisition, benchmark, CI/push/release. These are
bounded direct-wrapper controls, not process/WFO/whole-leaf/six-counter or final
installed-core qualification. Broader requirements remain mandatory.

## Budget And Cleanup

Lane `.maturin/q121-16-7/attempt-001/scoring-calendar-actual-01`; parent native
qualification's final protected delta. Opening23:29UTC19November, hard stop
01:00UTC20November;1,800total command seconds including180publication;source
commands<=120s/source total600s, each financial control<=120s and cooperative
native deadline10,000ms. One financial/numeric worker; sourceRSS512MiB per
worker (main plus one disjoint oracle sidecar), runtime2GiB; RAMavailable>=512MiB.
Scratch128MiB/retained64MiB including8publication; disk>=5GiB+remaining192MiB
forecast/freeinodes>=10,000. Source reads24MiB including sidecar6MiB; protected
streaming separately<=32GiB/pass. Sidecar commands<=30s, no native/accounts.
Pin source/tests/helpers/fixture/wheel before runtime. Keep all FAILs/costs and
exact preimages; two host hash passes and only ignored inactive lane scratch
cleanup before local commit. No blanket cache/environment/evidence deletion.

## Source-Analysis Operational Exception

The oracle worker exceeded its6MiB search allowance: it reports a conservative
22,117,126B candidate search footprint plus about40KiB direct reads. This is not
an exact filesystem-I/O measure; RSS was not sampled. Keep its full report and
the original cap, not a retroactive resource PASS. No financial/native/test/build
work ran in that worker; only the two assigned local oracle/test files changed.
The worker is completed and closed. Under existing owner auto-approval register
a prospective aggregate64MiB source-analysis ceiling: charge32MiB conservative
main allowance plus22MiB worker allowance and reserve10MiB for remaining bounded
reads. No further broad search, financial scope, output cap, RAM/disk/time or
method change. Source/native gates still require their independent measured
resource PASS; this operational exception is retained separately.

## Batch-Off Cold Recovery

Seven dispatches/eight account slots (six scalar and the two-account batch-off)
have executed; batch-off raw output is complete and reset custody is retained.
Its instrumentation wrapper called an optional `session_diagnostics` method that
does not exist on the batch wrapper, causing an AttributeError after the original
native output was saved. Stop the queue, retain the failed command/public return,
and do not rerun either batch account. Correct the optional diagnostic lookup to
return explicit NOT_SUPPORTED only when absent; real getter errors remain errors.

Cold-check the saved raw accounting/bounds and the source-pinned batch method's
post-account scalar assertions/side-effect-free return. A derived projection is
labelled COLD_DERIVED_NOT_ORIGINAL_LIVE_RETURN, not a captured public success.
The skipped default-off calendar getter stays NOT_CAPTURED_DEFAULT_OFF and its
work unmeasured, not a fabricated observation. Reconcile only this exact error.
Preserve all completed output and260purePASS by exact unaffected-source identity;
execute three new diagnostic controls and a fresh zero-account successor surface
before the ten unused dispatches. The original pilot is cold-reused, not rerun.
No production/fee/Rust/request change, replacement account, cap or deadline reset.
Six additional pure projection controls check the exact source-bound return
conditions before cold recovery; no account is called by those controls.
