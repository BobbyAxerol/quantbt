# ADR-Q121-025: Requested quantities and conditional target lot boundaries

Status: scoped repair qualified; final25exit-custody required after049b36d. NoCI/release/push/default
promotion, main arb/orderbook/FFI phase or replay of completed financial work.

Continue the user's required matching/accounting audit. Inspect requested lot
rounding on explicit Python/Rust V4/V5 orders, conditional portfolio targets and
opt-in Nautilus candle profiles. A floor of a newly requested amount must not
grant a whole lot from a materially smaller request. Committed lot normalization
is a different responsibility: it retains the existing inventory/episode law,
including legitimate nonzero quantities on zero-step instruments. Reuse the
shared bounded-ULP floor rather than adding an endpoint-specific account engine.

First freeze pure helper/adapter characterizations and independent exact
boundary expectations; forbid account constructors and native finance imports.
Do not infer a confirmed defect merely from an epsilon in source. In particular,
current chronological FOK/leaves already compare the accepted quantity exactly,
and NativeEventConfig already invokes the shared gross-cross/netting guard.
Verify those guards; reuse the completed isolated/cross physical-account proof.

Where the defect is confirmed, repair new explicit chronological and opt-in
native profiles. Preserve frozen V2/V3/DCA results and ordinary close-target
portfolio semantics. New requested rounding must be transported consistently
through static preparation, callbacks/prepared runs, target sizing and actual
native owner execution. Retain the source request, effective amount and rule
provenance; stale prepared inputs must not silently retain superseded sizing.
This changes neither price-path order nor fee/funding/account ownership.

Retest actual TP/limit/stop/FOK/partial leaves with affected quantities and
public oracles frozen before execution. Include the remaining explicit V5
funding-triggered partial-liquidation composition, if its route is still
unqualified. Native matching must retain raw facts before projection. All
1443inherited original paths, the native24missing return/outcome header and
earlier missing/unknown/FAILs remain; never reconstruct an original native book
from a guessed report or replay a complete account to repair evidence.

Use existing preparation/planning/engine/result contracts and ownership ADRs.
One numeric worker/thread, source/cold512MiB, native/build/installed2GiB,
available RAM512MiB; source600s/build900s/producer1800s. Retained384+16MiB,
scratch4GiB, reserve5GiB beyond remaining whole peak. Calls/artifacts are not
admitted until exact finite rosters and literal oracles are recorded. Only
reviewed ignored inactive25scratch is initially disposable. Preserve current24
sites,06dependency, all artifacts/source/private data/evidence/offline cache
and protected Codex archive. Final current-artifact/installed/cold/docs joins,
two full inherited protected reads, host PID/FD/maps cleanup and local commit
gate the exit. Whole general outcome/restore/native execution remains required.
