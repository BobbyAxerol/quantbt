# Active Matching Frontier And Waiting-OCO Correction

18 November 2026 UTC. Source baseline `2c1e697`, continuing
[completion authority](COMPLETION_EXECUTION_CONTRACT.md),
[16.7/EXM-02](../../../upgrade/implement.md#q121-16-7) and
[execution clock](../../contracts/v1_1_execution_clock.md).
Follow [guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan).

## Frozen Matching Contract

Within the existing generic V2/V3 phase, snapshot the active priority frontier
after commands. Visit each eligible order once; children activated by fills
append after already eligible peers, in stable command/creation order. Continue
that same phase until the finite queue drains. A child cannot be missed merely
because its slot precedes its parent, nor jump ahead of an already-active peer.
Each waiting slot activates at most once, so a static queue needs no more than
the command-slot count. OCO cancellation covers pending active **and waiting**
siblings; a canceled waiting sibling cannot later resurrect on parent fill.

This matches the existing Rust session priority contract; no stop-first rule
is invented for generic OCO. Keep V2 close and V3 open pricing, unknown OHLC
path limitations, margin/fees/funding/quantities, full-versus-first activation,
expiry/cancel/replace, public endpoints and defaults. This correction changes
Python fills for the demonstrated missed-child/wrong-priority/resurrection
cases, not a promise of historical byte equality on those bugs.

Static matching diagnostics count both source-slot frontier inspections and
actual queue visits; do not hide newly visited work or label it a speedup.
No new execution/account engine, sampler, objective, Ridge or report metric.

## Evidence Before And After Patch

Before patch, execute twelve fixed Python public controls: child-before-parent,
already-active peer and waiting-OCO, each V2/V3 x static/reactive. Save full
original result before comparison; report mismatches rather than relabeling
them financial PASS. New tiny controls are not completed research reruns.

Then fix the static Numba source and Python reactive matching owner. Matrix:
long/short x V2/V3 x static/reactive x child-before, active-peer, nested-child,
waiting-OCO, sibling OCO, and untriggered parent. Check exact fill identities,
bar/price/quantity/fees, terminal positions/equity, canceled/waiting dispositions
and no observer-visible premature protection. Include existing full-fill versus
clipped-parent and lifecycle regressions. At most 256 Python public invocations
including any internal public replay; distinguish calls from measured physical
account starts. No optimizer or original completed account is rerun.

Retain complete public objects through the already qualified trusted-local
mapping-proxy writer. No global pickle changes. Capture each intent and complete
return/error before assertions; outputs may not be truncated. No blind retry.

## Source And Runtime Boundaries

This lane runs interpreted Python/Numba source with JIT disabled and native
imports denied. Rust/source/compiled/installed integration is not certified by
these tests; no native build or finance in this lane. Exact-wheel controls and
compiled Numba require separate prospective admission after source gates.
Existing Rust queue semantics may guide literal expectations, not substitute
for original-route financial output. Earlier proofs retain their original
source/artifact scope.

Independent read-only review records that late attachment needs authoritative
ever-filled/full-fill facts across retention, amendment and alias lifetimes;
current terminal FILLED alone is not proof of full original demand. Stop-limit
arming history must be separate from current per-fill ambiguity (whose eventual
zero is intentional). These remain explicit required follow-up work, not fixed
or waived by queue/OCO tests. Same-bar pre-entry extrema and venue fidelity also
remain explicit; generic OHLC is not automatically OKX-conformant.

## Budget, Custody And Exit

Fresh lane `.maturin/q121-16-7/attempt-001/event-matching-frontier-source-01`;
two-hour wall, commands <=900 seconds including failures and closeout, each
<=120 seconds. One worker/numeric thread, RSS <=512 MiB, available RAM >=512 MiB.
Retained <=64 MiB, exact scratch <=64 MiB, publication <=8 MiB; disk reserve
5 GiB plus whole136 MiB forecast, free inodes >=10,000. No network/private alpha,
native import/JIT/compile/build/optimizer, CI/release or phase promotion.

Initialize original source/document preimages against the previous named-open
final custody **before production edits**. First protect tracked docs absent
from that map using exact HEAD equality, never waive an existing protected pin.
Keep unrelated owner plan text and all failures. Only this lane's inactive
scratch is disposable; host PID/cwd/maps/FD ownership, complete hash readback,
exact preimage reconciliation and cleanup receipt are required before commit.
Exit is scoped source/reference evidence, not whole EXM-02 or 16.7/16.8 PASS.
