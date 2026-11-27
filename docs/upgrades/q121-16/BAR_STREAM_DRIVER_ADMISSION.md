# Bar-input driver integration admission

Continue the complete [correctness objective](GENERAL_COMPLETION_REQUIREMENTS.md)
after 467855d and the30terminal custody chain. Advance R1B/R2/R8/R10 through the
existing FullReactiveSessionCore and RustReactiveSessionAdapter. Reuse prepared
market/calendar inputs, chronology step/batch capture, typed outputs and the
common execution/outcome readers. No second matcher/account engine or method-
specific bridge. Keep legacy and existing non-stream routes compatible.

Expose bounded opt-in begin/append/finalize/status and root-only durable bytes.
All armed step and batch paths must debit the same owner, including scoped
cancels and committed-boundary errors. Preserve driver projection/cursors/history
and explicit caller bytes; owner metadata4MiB and caller1MiB are independent.
Validate restore off-target before publishing either financial or driver state.
Reset detaches the old stream; foreign/stale/finalized input cannot advance it.
Input completion never implies flat inventory or episode/action completion.

Public preparation must keep exact prefix/calendar/path/ingress/economics,
reconcile native receipts and retain complete actual returned boundaries before
assertions. Restore from a fresh process with only its original known root,
not a preloaded future suffix. Keep physical suffix work separate from inherited
facts. Report outcomes only from adequate automatic sources, never equity-derived
trade counts. Broader general outcome/restore, actual isolated/cross native
margin/partial/async/FX/hedge requirements stay active.

Freeze finite command/account/fill/oracle rosters before execution. Start with
source/zero-account checks; any financial controls and artifact producer need
explicit prospective local admission. Cover partial TP/limit/OHLC/OLHC, funding,
windowed symbols, residual liquidation, step/batch routing, repeated processes,
full caller, atomic refusals and current artifact/installed joins. Reuse completed
accounts and read them cold; never replay a success to repair capture/readers.
Preserve all old missing Rust boundaries and original FAILs.

Private31root:512MiBretained/2GiBscratch,5GiBreserve beyond remaining peak,
one numeric worker/thread, sourceRSS512MiB/native2GiB, RAMavailable512MiB;
source command600s/native900s. Opening admits0finance/0new native/core producers.
Only31scratch is disposable. Retain source/Git/data/alphas/originals/FAILs,
current29public pair and30engine evidence, required27/06consumers/offline
dependencies and compressed history. Two inherited full SHA reads and exact
host PID/FD/maps cleanup precede local acceptance/commit. Preserve the unrelated
owner plan hunk/guide. NoCI/release/push/default/main arb/orderbook/FFI phase.
