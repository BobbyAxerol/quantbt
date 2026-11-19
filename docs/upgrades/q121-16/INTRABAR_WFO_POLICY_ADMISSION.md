# Intrabar Multi-TP WFO Policy And Account Continuity Admission

19 November 2026 UTC; baseline `304a916`. Continue the approved P1/P3 work
inside Q121-16.7, not another research phase. The previous goal turn materially
qualified compiled chronology/provenance and corrected a reproduced tick error;
its full evidence/custody remains protected and is not rerun.

Follow the [plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[execution ownership](../../architecture/execution-plan.md),
[strategy boundary](../../adr/ADR-RP-002-strategy-engine-boundary.md),
[WFO causality](../../adr/ADR-RP-005-wfo-optimizer-schedules.md),
[completion contract](COMPLETION_EXECUTION_CONTRACT.md) and cleanup runbook.

## Confirm Before Extending

Rust intrabar already accepts `IntrabarMultiTpPlanV1`, but the shared
`WfoExecutionWindow` has only scalar-TP DataFrame/session fields. Its slice,
stitch, final assembly and execution adapter cannot convey a typed multi-TP
plan. First capture the actual constructor refusal without accounts, before
changing source. This is a public transport/capability gap, not evidence that
old WFO accounts used a hidden multi-TP simulator.

## Frozen Additive Contract

Extend the existing window, not the financial owner or endpoint. Append optional
`multi_tp` after legacy fields. Preserve V1/default for None. Nonempty plan
requires explicit `wfo-intrabar-multi-tp-window-v2`; exact plan type/row calendar,
intrabar route and no finite scalar TP are mandatory. Other routes reject.
Slice exact corresponding rows. Stitch only all-scalar or all-plan windows,
one fixed target width; reject mixed/width-changing schemas before execution.
Inactive full-calendar rows use a deterministic prototype row, but have no entry
signal; it is never an authorization to amend an active campaign. Full request
hashes may include future inactive intent rows and are not prefix-decision IDs.

WFO plan execution additionally requires explicit execution-endpoint metadata
`wfo_intrabar_multi_tp_policy="intrabar_multi_tp_v1"`. That marker binds the
existing meta/domain economics/config identity; plan windows cannot silently
share scalar history. Marker requires Rust, the actual supported post-fee and
declared-path contract, positive tick/lot grids, and plan windows throughout.
No marker/unknown marker, scalar payload under marker, unsupported reference/
Numba route or scalar-TP collision must fail before account creation. Existing
scalar paths keep their defaults and config identities.

Use the existing endpoint's strict intent normalization, preserving signed
signal magnitude, explicit entry_size/side, stops/trailing/technical exits and
exact timestamps. Do not substitute `from_frame` defaults that turn a signal
of4into quantity1. Only the typed plan is added. Native execution still owns
actual-entry Q0, target allocation, partial target exits, runner protection,
funding, risk and accounting. A later fold's new target rows apply to a new
entry, never retroactively to an existing campaign. Session quotas and pending
next-open entry cross fold boundaries without account resets. Final account
executes one stitched/assembled intent, not a sum of diagnostic equity curves.

## Proof Ladder

Use disjoint source delegation, stop writers before sealing or tests. Pure
row/schema/slice/stitch/ownership/negative tests and strict-normalizer spy tests
precede exact-wheel staging and clinical finance. Fresh native stage from the
unchanged 9cea3280 wheel, RECORD/source/origin/capabilities checked; no Rust build.

First tiny literal controls prove TP1 does not cancel TP2--4/runner, total exits
never exceed actual entry, held bracket/quotas/pending intent survive fold,
changed target rows affect only a new campaign, and full net-PnL/cost/outcome
reconciliation. Retention and same-bar path/risk use the already frozen
chronological contract. Save native and public outputs before assertions.

Then actual public Mode4/per_fold_causal and Mode5/global flows on a fixed tiny
synthetic panel, with two proposals per study/fold. This is SOFTWARE_CONFORMANCE,
not an alpha study or sufficient-trial economics/generalization claim. Keep
objective, selection, sampler, account and horizons identical within paired
software controls; no search-model tuning. Include permitted-prefix mutation
and raw IS/forward/final policy identity. Meta off initially isolates transport;
existing mature-meta evidence is not relabeled as new-contract proof. Modern
Mode5 dossier/selector and mature-meta qualification remain separately required
where this bounded exercise has not witnessed them. No old optimizer rerun.

## Finite Resources And Custody

Opening16:08:12UTC, hard stop19:08:12UTC; <=1800guarded commandseconds,
<=600percommand/source-or-JIT, <=120perclinical account. One financial/JIT
worker and one numeric thread; sourceRSS512MiB/runtime2GiB, RAMavailable>=512MiB
and prospective runtime admission>=1536MiB. At most128new native financial
attempts,128Numba/reference API attempts if genuinely needed,32proposal slots
for software qualification; count all attempts, IS/observer/final separately.
No account retry on a new error; preserve raw output and diagnose cold first.
Output caps unchanged: native256arrays/256KiBheader/4MiB, public2MiB; no dropping
audit/plan fields or truncation. Forecast before financial launch.

Scratch256MiB, retained96MiB+8MiBpublication, disk>=5GiB+whole360MiBforecast,
>=10000inodes. Keep source/preimages/allFAILs/exactwheel/evidence/data/alphas/
active environments and offline dependencies. Host PID/FD/maps, two protected
hash passes and exact inactive-scratch cleanup before local commit. No network,
private alpha, CI, push, release, default promotion or completion of full16.7/
16.8/P0--P3by inference from this transport increment.

Source gates first qualified132pure nodes. Added three actual-window integration
tests and corrected NaN-only TP padding on unscored/preload rows; rerun the
affected source suite, no financial execution. Content recovery preserves the
exact earlier two source/test versions by their original hashes, not old inode/
stat metadata. Its first cold attempt recovered the source file then stopped
because the appended test also added one import; correct that exact inverse
mapping and reuse the already recovered file. Keep FAIL/cost; no account/retry.

The first financial control completed one native account/full raw packet, then
capture stopped on a valid infinite score metric in strict JSON header encoding.
Use explicit IEEE754-bit tags for nonfinite header scalars; preserve full native
pickle and unchanged accounting values, no zero/null substitution. Pure negative/
round-trip/cap tests precede cold adaptation of that exact request/output through
the existing adapter, with native execute blocked and no first-account rerun.
Only after full cold accounting PASS may the six unused cases continue. Keep
the original FAIL/debit and every cap/deadline; this is recorder recovery,not a
changed financial validity gate or repaired original public-return receipt.

Public-WFO capture subsequently encountered readonly mapping metadata after
the first Mode4 study had completed. Keep its11native accounts and4trials;
add lossless readonly-mapping capture with pure tests, reconstruct the exact
requests from stored trials via a recorded-study adapter without optimizer,
ask/tell or native execution. Every fingerprint/options and saved objective
must match. Preserve the first cold adapter's missing-get_trials failure too.
Only after full cold PASS continue the unused Mode5/mutation controls.
Mode5 is one full-sample window, not the two monthly Mode4 folds: fix that
incorrect fixture assertion only and audit its already saved complete output,
no account rerun. Keep all caps, costs, source images and the original deadline.
