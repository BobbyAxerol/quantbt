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
