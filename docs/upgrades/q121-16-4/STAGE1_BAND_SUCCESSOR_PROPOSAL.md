# Stage 1 Bounded-Band Successor Proposal

Status: **OWNER_APPROVED / QUALIFICATION_REQUIRED_BEFORE_FINANCE**. The
[stopped two-case result](STAGE1_NATIVE_REPORT.md) is preserved, not overwritten.

Recommended amendment, before any replacement request is used:

1. Keep market IOC, sources/week, all grids/fees, capital/budgets, priorities,
   clock/latency, actual-output resources and oracle tolerances. No core/Rust
   patch, rebuild, liquidity fabrication, hindsight pricing or risk-gate bypass.
2. For each binding, freeze a finite modeled upper price at125%of that pair's
   completed close in the original Jan3 00:00+1ms permitted prefix. Ceil to its
   declared tick; keep this bound for the whole fixed week. This is a new
   caller-declared risk/admission convention, not a historical venue price band.
   Do not select/revise the multiplier from later fills, PnL or future extrema.
3. Add an independent pure root-affordability gate at the upper band, including
   quote fees for fee-inclusive budgets, exact lot lattice/minimum and cash
   obligations. Require all original source execution quotes inside the frozen
   band; otherwise remain BLOCKED, never widen it based on later data or clip.
4. Seal four new full request/spec hashes and a separate successor namespace.
   Requalify pure/source/writer/artifact gates. Keep report reason text and the
   new positive/adverse behavior gate. Reuse the unchanged qualified native wheel.
5. Only after those gates: at most8fresh successor runs, the same
   twofamilies x twoscenarios x tworoutes. This would be **2old inactive +8new =
   10total tranche sessions**, not a reset or reuse of the old eight-session cap.
   Current six unspent slots are not silently reallocated. Stop at any new
   mismatch/behavior/capacity failure, no automatic financial retry.
6. Retain the original1,200-second aggregate preparation/finance/readback budget
   across old and successor work, including all prior costs and cleanup; do not
   grant a fresh1,200seconds. Keep120seconds/run, one worker/thread, RSS2GiB,
   scratch64MiB, whole-phase retained128MiB, disk5GiB+512MiB and availableRAM512MiB.
   Admission must recalculate retained headroom/current costs before launch.

Expected evidence: actual traded/residual branches, all-snapshot integer/NAV
reconciliation, original rejection text, full family/generic parity and measured
cost. No profitable-arbitrage, observed calibration, long-campaign activity or
whole16.4claim is implied. The owner approved this exact amendment on9November2026.
Successor evidence uses `stage1-native-bands-v2`; the old four requests and stopped
lane remain immutable. Implementation and qualification precede any successor
financial execution. No16.5/CI/release activation.
