# Approved Expected-Unpriceable Cold Successor

Owner-approved successor to [proposal](EXPECTED_UNPRICEABLE_COLD_PROPOSAL.md),
baseline `6eb61d6`; still [Q121-16.5](../../../upgrade/implement.md#q121-16-5).
Detailed guide: [clocks9](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-09),
[liquidity14](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-14),
[report35](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-35),
[causality40](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-40)
and [budget42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-42).

## Contract And Gates

Keep the COMPLETE-only default. Explicit `expected_unpriceable_spot_v1`
research opt-in derives terminal FX from the sealed request, joins every FX
fact to its committed native trace, checks actual terminal held balances and
the numeraire FX. Missing/stale held-base FX requires UNPRICEABLE, aggregate
NAV null, invalid account mask and the declared empty invalid-value slot.
Zero base does not require base FX. No outstanding/censored work, exception,
capture error, unrelated valuation issue or real INCOMPLETE is accepted.
All existing fee/principal/quantity/posting continuity and source freshness,
shared depletion and depth/counter/mask checks remain mandatory. Terminal
valuation balances are joined back to the independently checked monetary totals.
No core/Rust, accounting, prices, fees, margin predicate or tolerance changes.

1. Seal thin successor source/evidence deltas over the recovery manifest.
2. Run pure positive/negative valuation and harness tests plus architecture,
   with native/account/network/checkpoint reads denied.
3. Cold-audit saved W0-BASE packet with external manifest hash
   `2b791061e6dcf9ade742a8fddaf54626cd5528a345d59ed0c12735b065adc9f6`;
   no account call or raw/source checkpoint read.
4. Only after all gates PASS: fresh stage/RECORD/origin/capability qualification
   of the unchanged wheel SHA
   `e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa`.
5. Execute only W0-COMPETE, W0-GAP, W1-BASE, W1-COMPETE, W1-GAP, in that order,
   one full packet and independent cold audit before the next. Reuse K01/K02
   PASS and W0-BASE financial output; maximum five new/eight cumulative accounts.

## Budget And Custody

Carry source upper **453.95143706897466/600 seconds** and execution upper
**326.235311770346/2400 seconds**, including prior failures. No reset, rerun,
automatic retry, decode, download, Rust build, CI, push, release or phase16.6.
Native per-account120 seconds, one worker/numeric thread, RSS2GiB; pure/cold
RSS512MiB. Packet4MiB/header256KiB/256arrays/emergency9175040bytes unchanged.
Source-proof6MiB, combined three execution lanes40MiB, phase nonraw96MiB;
scratch64MiB, free disk5GiB+512MiB, availableRAM512MiB, free inodes10000.
Reuse existing input blobs and historical manifest references; do not duplicate
all-phase tables or move evidence to evade a cap. First new failure stops.

Retain all original FAILs, packets, logs, source/data, exact wheel and active
environments. Only reviewed ignored scratch
`.maturin/q121-16-5/attempt-001/scratch/actual-valuation-cold-01`
may be deleted after host PID/cwd/FD/maps/lock and custody checks. Record actual
free-space delta and cumulative cost. Source/pilot acceptance is bounded:
neither full-phase nor venue sequence/queue/calibration/three-date/task closure.
