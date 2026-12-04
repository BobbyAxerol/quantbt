# Financial stream continuation implementation admission

Continue after `f78c8e942721cd3ec0e70394d50667e207f67b70`. The full
[remaining requirements](GENERAL_COMPLETION_REQUIREMENTS.md) stay active. This
lane implements foundations for R1/R2/R2B through the existing CarrySession and
financial feedback owner. It does not redefine general completion as a small
package or linear-only fixture.

Required implementation: append newly known native inputs without reconstructing
an account; bind immutable plan/opening/profile/retention and the exact retained
external input prefix; honor inclusive causal input seals and source ordering;
stage all admission changes before publishing once. Existing financial/carry,
product, order and FX commit bodies remain the mutation authority. Old fills,
fees, funding rights and correction history must never be executed again.

Version the continuation checkpoint and request-chain provenance explicitly.
Restore against the original known root, not a predeclared future horizon;
retain pending callback/report/liquidity state, rotate live authority, and keep
opaque caller state separate from owner metadata and its declared1MiB budget.
Complete stream reports must distinguish root-before-original and append-before-
suffix bindings. An open or unsealed action cannot obtain PnL from cash spend.

R1B controller/bar extension and finalization, shared-owner membership, general
native margin and hedge remain required implementation. A sparse-event
implementation or safe refusal does not close those rows. Preserve frozen
legacy reproduction, opt-in Nautilus and declared OHLC/OLHC semantics.

Before compilation/financial execution, freeze the exact source/native command
and account rosters, literal money/clock/obligation oracles and artifact plan.
Opening admits no financial account and no native build yet. Controls must
cover atomic failures, changed prefixes/config, source/seal violations, old
economic/new knowledge correction, repeated restore/append, pending partial
reports, funding/product/currency compositions, cache/retention and caller bounds.
Keep all original/failed boundaries before asserting; repair readers cold.

Private root: `financial-stream-continuation-28`. Prospective ceiling512MiB
retained/2GiB scratch, one worker and5GiB reserve beyond remaining peak; source
RSS512MiB/native2GiB and available memory512MiB. Only exact inactive scratch is
currently disposable; current27sites/shared native14,06dependency, all artifacts,
source/private data/originals/FAILs/offline cache and the protected archive stay.
Two inherited full SHA reads and host PID/FD/maps review gate any cleanup.
No CI/release/push/default promotion or main arb/orderbook/FFI phase.
