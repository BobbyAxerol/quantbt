# Actual-fill DCA final acceptance continuation

25 November2026UTC after host cleanup commit9c7b220. Continue the existing
[actual-fill work](ADAPTIVE_DCA_PROGRESS.md); no change to its economic scope.
[Host recovery](../../maintenance/Q121_16_8_HOST_CACHE_RECOVERY.md) verifies
3.180GiB recovered and9.578GiB free. This is renewed execution admission after
the original resource stop; no earlier FAIL or blocked producer becomes PASS.

Lane `.maturin/q121-16-8/attempt-002/adaptive-dca-final-01` reuses all30 original
source packets. First qualify current source/architecture and the strict
scalar-constructor-only join, then independently read actual fills, positions,
basis, cashNAV, realized/unrealized PnL, fees/funding/margin and automatic closed
outcomes. Cold readers deny public account execution. No completed account rerun.

Only after these gates: one offline core wheel/sdist producer, one wheel-only
sdist rebuild, two exact isolated RECORD targets, origin/native-ELF checks,
affected installed pure tests,9 already registered unstarted public requests
per target and full cold readback. Save full returns before assertions.
32 prior invocations/30 complete originals plus at most18 new calls remain
50 total/64 original cap and48 complete outputs if successful. All incomplete
attempts, original missing partial facts and other FAILs remain explicit.

Prospective whole output192MiB includes old adaptive retained evidence:
retained64MiB, scratch80MiB, targets40MiB,8MiB headroom. This32MiB increase over
the blocked160MiB forecast retains predecessors and final custody instead of
dropping evidence. Keep5GiB reserve plus whole remaining forecast and available
RAM512MiB. One worker/numeric thread; sourceRSS512MiB, runtime/build2GiB;
complete command log/public packet2MiB unchanged. Original cumulative limits
source1800s/runtime1200s/build1800s, commands600/120/900s and25Nov23:30UTC stop
remain. Carry173.35042522894219 source/20.5238515639212 runtime seconds, add30
conservative old failure seconds,120 preparation and360 custody before new
command receipts. No budget or numerical result reset.

Only scratch roots are the successor's `scratch` and
`/tmp/quantbt-q121-adaptive-dca-final-01`. Preserve source/Git, private data,
old evidence/FAILs/logs, exact artifacts, environments and offline dependencies.
Current source/artifact joins, docs/migration, two full inherited protected SHA
reads, host-visible exact cleanup and scoped local commit are mandatory.

No native build, optimizer/private-strategy replay, default promotion, CI,
push/release or arbitrage/orderbook/other FFI work. All six broad workstreams,
181/3/126 register and whole16.7/16.8 remain OPEN;16.6closed/R05INCONCLUSIVE.
