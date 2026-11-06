# Q121-08 Work Journal

## 2026-11-06, Asia/Saigon: Admission And Exact Fill Budgets

Entry: Q121-07 closed at `0a05b27`; Q121-08 registration committed at `212dc96`.
Guide/owner contracts and2GiB RSS/4GiB scratch/5GiB reserve remain unchanged.
Q121-09 is queued, not started.

The actual source review confirms legacy `FullSession` quantity is leaves-based
and its ordinary bar API does not implement delayed receive-time financial
feedback. These are explicit version boundaries, not equivalent new capabilities.
The new per-fill arithmetic uses Q121-02 exact quantum multiplication and shared
currency rounding; it never writes cash, positions or financial fee history.

Serial-owner admission:15 passed. Exact fill-budget unit suite:7 passed,0 ignored,
including400 bounded quote budgets compared with exhaustive integer-lot sizing.
Expected/observed controls: notional100 -> debit101; total-debit100 -> base9.90,
debit99.99/dust0.01; base-paid fee leaves9.90 available from gross10; multiplier10
applies once; two minimum fees differ from one aggregated fill; rebates remain
signed but do not finance additional accepted size. Failed budget commit leaves
the budget unchanged. These are pure arithmetic controls, not account/matching,
public-route, lifecycle or venue qualification.

Receipts retained without overwrite:

- `.maturin/q121-08/attempt-001/admission-owner-001/receipt.json`
- `.maturin/q121-08/attempt-001/rust-budget-001/receipt.json` (pre-format source)
- `.maturin/q121-08/attempt-001/rust-budget-002/receipt.json` (formatted source)

Final unit receipt source manifest:
`450268e2512e76589439db0cbd971ac849051b1a0ef183c64d693f9d0c05c087`.
No source changed during either native execution. Final sampled process-tree RSS
666,128,384bytes; scratch413,384,704bytes. Exact registered scratch is still active
for08 implementation and will be removed only after terminal qualification and
host-owner/protected-hash checks. No native wheel, primary environment, private
alpha, network operation, service change or publication was involved.

Still open: canonical order lifecycle, financial/clock integration, actual public
callbacks, targeted regressions, full coverage manifests and final cleanup. These
unit results do not close Q121-08.

## 2026-11-06, Asia/Saigon: Canonical Algebra And Received Facts

Implemented a passive single-order reducer over integer quantity counts, not a
new registry/account. It retains bounded command, accepted revision and execution
report identities; submitted/accepted/working/terminal and pending actions remain
orthogonal. Total amendments, cumulative1/2/3/3, authorized corrections, late fills
and priority changes have independent expected states. Same-time source/cause
ordering uses explicit owner-supplied economic ordinals; receive time never
substitutes for economic order. Missing certificates retain boundary-first policy.

Added exact quote/base/native fee binding to existing financial operations and
side-aware signed cash rounding. The shared numeric substrate computes the exact
lot lattice for an Exact-currency policy; it does not skip off-grid amounts with
a guessed float. Negative rebates remain real signed fees but not extra preview
financing. Positive prices in nonnegative premium definitions remain usable;
zero/signed-price and inverse order-matching profiles remain explicitly outside
this bounded modeled profile. Financial replay/product accounting capabilities
are not removed or relabeled by that matching boundary.

The existing financial journal can return its touched-key effects only after a
successful `commit_observed`. Delayed actor projection folds these native facts
without recomputing PnL, fees, basis or margin. Actual financial fill at10 is not
client-visible at11 when receipt is12. Out-of-order reports use committed deltas,
not a before-state that could contain unreceived fills. Score retention still
delivers net output99 from gross100 with one base-unit fee; no audit rows needed.
Stale/foreign previews and precommit faults cannot emit these effects.

Qualification checkpoints, all with unchanged pinned source during execution:

- `rust-order-algebra-001`:18 domain +185 engine library tests passed.
- `rust-order-projection-001`:3 native financial integration tests passed.
- `rust-order-lattice-001`:3 independent native lattice tests passed.
- `rust-order-foundation-001`:272 engine library/integration tests passed.
- `python-order-records-002`:30 immutable/structural request tests passed.

Counts overlap across commands and are not summed as independent experiments.
Of185 engine library cases,66 exercise the new budget/lifecycle/received/binding
components. The first record test receipt remains as pre-shared-parser evidence;
the second reuses Q121-02 numeric validation instead of a duplicated Decimal
implementation. Rust source manifest for these native checkpoints is
`91274ca01fb31befe7114ad1b4399993bf5230dba809894db7dd594a94c28a75`;
Python/native/test/tool manifest for records-v2 is
`18c5bca47153f5c8e50aa17763abff097dc1e58e073c58d20d42465efd0a5b28`.

These early functional Rust commands used the default Rust test-harness thread
count, with one Cargo/build owner and one numeric-library thread. They are not
the final single-thread performance/resource certificate. The harness now sets
and reports `RUST_TEST_THREADS=1` for subsequent/final qualification. Old receipts
are retained unchanged. Maximum sampled aggregate RSS of the native component
commands was711,741,440bytes and scratch532,811,776bytes, within RAM/disk budgets;
there is no speedup claim.

Typed descriptors and scenario-local order metadata currently compile but are
not yet connected to CarrySession dispatch, native FFI or public callbacks.
Compiler unused-field warnings reflect that unfinished integration, not passing
matching coverage; do not suppress them to manufacture a gate. Q121-08 remains
IN_PROGRESS; public trace39.2, TIF/risk/reservation integration, actual route
comparisons, full coverage/reporting and cleanup are still open. Q121-09 is queued.

### Final Foundation Readback Before Integration

`rust-foundation-serial-002` qualifies293 native cases (272 engine +21 domain),
0 failed/ignored, explicitly `RUST_TEST_THREADS=1`. Its exact Rust manifest is
`ae87cecffabd8506c1397b7b31c992a36d46f33f574c8e3aa9ba2bfbde3a84e7`.
The only change from the preceding native identity is mechanical organization
of13 unchanged financial helper test bodies into four focused fixture/test
modules, each below500lines. Main then reran the serial affected native suite;
no financial expected value or tolerance changed. Maximum sampled RSS731,303,936
bytes and scratch601,911,296bytes remain within the registered ceilings.
`serial-owner-final-001` separately passes15 OS-owner supervision tests under the
current harness. Current documentation-link/anchor and module-architecture
checks pass. These commands are component receipts, not an08 phase exit.
