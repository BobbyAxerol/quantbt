# RI Phase 4 — Selected-interval growth on canonical account returns

Quick now accepts `SELECTED_INTERVAL_GROWTH` through its existing
output list. The view sums canonical log returns on the original
`START_ASOF` population and compounds each complete state population
within its capital segment. It retains `UNKNOWN`, log eligibility
counts, exact provenance and the canonical reasons for a null
result. Recapitalization boundaries stay visible. The dossier marks
the view descriptive and keeps the original account drawdown.
[Quick metrics](../../diagnostics/RI_QUICK_METRICS.md) ·
[Machine receipt](ri-full-closure-p04-selected-growth-96.json)

| Synthetic account control | Public result |
| --- | --- |
| +10%, −20%, +10% with labels A, B, A | A compounds to +21%, B to −20%, the account segment to −3.2%, and the original account drawdown remains 20%. |
| The same path with the middle state unknown | The unknown group keeps its −20% growth and the segment log sums still reconcile. |
| Terminal loss within B | B has one valid log across two selected periods and compound growth is null. A keeps its complete supported view. The account retains −100 monetary PnL. |
| Stale reporting FX | The unaffected state keeps its +32% result. Affected state and account growth are null, with the original FX and path-continuity reasons. |
| Recapitalization | The boundary is explicit. The separate recapitalized segment compounds to +10%. |

Five controls failed on the prior source and the corrected roster
passed 94 cases. Folder, in-memory, JSON, Markdown and CLI dossier
readback agree in the named scope. The three unrequested flow, FX
and recapitalization reports remained byte-identical. The initial
roster stop on a stale test filename and the two in-scratch symlink
checks are retained. Cleanup retired 207 reviewed entries,
reverified 42 pins and returned 1,601,536 observed bytes.

RI-04/11 owns this opt-in view through the canonical account panel.
Q121 owns `collect_action_receipts` on the shared outcome boundary.
Its `049f39e` terminal landed after these source controls and needs
the affected source-binding and Phase 12 reruns. The report uses
synthetic fixtures with zero financial or optimizer executions and
zero holdout looks. Wider producer-backed soft populations, current
native flow/FX and actual policy comparisons retain their existing
owner gates. The affected offline consumer recheck has advance
approval within Phase 12.
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p04-selected-growth-96)
