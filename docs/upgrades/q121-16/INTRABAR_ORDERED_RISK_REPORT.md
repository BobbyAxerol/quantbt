# Intrabar Ordered Risk: Bounded P0 Qualification

19 November 2026 UTC; baseline `78009f1`. The owner explicitly reaffirmed
P0--P3 implementation approval. This increment fixes execution/risk ordering
on an explicit specialized intrabar contract, not ML, sampler selection or a
new alpha experiment. Full P0--P3, Q121-16.7/16.8 and release remain OPEN.
[Admission](INTRABAR_ORDERED_RISK_ADMISSION.md) /
[machine evidence](intrabar_ordered_risk_result.json) /
[current status](CURRENT_ACCEPTANCE_STATUS.md).

## Confirmed Defect And Corrected Behavior

The legacy scalar bracket resolves protection against the whole bar before
checking remaining-position maintenance. A stop can therefore be recorded
after the account should already have liquidated on the declared price path.
The reference completed at negative equity; native legacy instead panicked
when its metric guard rejected that negative observation. Native did **not**
return a certified -900 account. Both original behaviors are retained.

All table controls begin with 1,000 USD, multiplier 1 and zero fees/slippage:

| Control | Legacy Reference | New Native | Meaning |
|---|---:|---:|---|
| Long190 at100, OLHC, stop90 | -900, ordinary stop |0, liquidation near99.722992 | Maintenance is reached before stop. |
| Short190 at100, OHLC, stop110 | -900, ordinary stop |0, liquidation near100.250627 | Mirrored first-passage result. |
| Long/short19, stop90/110, maintenance0.5% |810 |810 | Solvent protection remains an ordinary stop. |
| Carried long19, opening40 |0, liquidation |0, liquidation | True opening insolvency still precedes an exit. |
| Carried long19, opening80 technical exit, later low20 |620 |620 | Later wick cannot liquidate an already flat account. |

High-leverage controls use leverage20/maintenance5%; solvent controls use
leverage2/maintenance0.5%. These are different declared fixtures, not a comparison
at identical leverage. Full native/public/report packets were saved before
assertions. Four matched native/reference controls agree on every financial
path, event flags and actual fill amounts without replaying the reference.

Two further accounts use19contracts at100, maintenance50% and a3% funding
charge57USD. Opening settlement triggers liquidation **before** the pending
technical exit; closing settlement also triggers maintenance. An exit does not
receive unconditional priority. Zero funding events and credits are covered
by the literal Rust controls.

Two multi-TP stress accounts qualify price-arrival risk before closing credit.
They deliberately use an extreme50% one-way fee to place residual equity exactly
on maintenance at close; this is an adversarial accounting fixture, not realistic
trading costs. The Rust control reproduces legacy credit rescue; the new public
accounts liquidate before that credit. Quantities, actual costs and zero-equity
adjustments reconcile in the saved facts.

## Usable Contract

Pass `ExecutionContract.intrabar_bracket_chronological(same_bar_policy=...)`
to the existing `intrabar_bracket_reference(...)` or
`intrabar_bracket_rust(...)`. Explicit `OHLC_PATH`/`OLHC_PATH` is mandatory.
The contract requires post-entry-fee admission, opening valuation/maintenance,
funding-risk rechecks, actual-fill marking and first-passage risk/SL/TP order.
At a tie: maintenance, stop, then TP. At close: price risk, settlement, risk,
endpoint protection. Trailing does not revisit an earlier wick.

Native policy `chronological_path_v1` is in request/cache/terminal identity;
capability `native_intrabar_ordered_risk_v1` and schema1 are checked before
construction, including cached and one-shot paths. Conflicting factory metadata
is rejected. Older wheels and unqualified Numba/new-contract combinations reject
explicitly. No silent fallback or default promotion. Legacy disabled-policy
identities and outputs remain under their existing reproducibility contract.

The same native owner records actual fills, fees, funding and separate account
adjustments. Official closed-position net metrics work through the existing
shared producer; immutable clock identity prevents relabeling new outcomes as
legacy. A four-TP position is not four closed trades. Missing/truncated authority
is unavailable, not a zero win rate. The zero-equity liquidation convention is
still a disclosed model limitation, not exchange liquidation accounting.

## Tests And Artifacts

- 451 current Python source tests PASS, including 34 new controls and four new
  reference financial executions; architecture/format PASS.
- 156 distinct execution-library nodes qualified: 155 PASS from the first full
  suite reused by exact unchanged production/test-body/log identity, and the
  corrected fixture node freshly PASS. The original155PASS/1FAIL stays retained.
  Fourteen new literal tests cover risk/stop/TP ties, funding, actual slippage,
  gaps, invalid levels, trailing, reversal, retention and prefix mutations.
- 204 FFI tests freshly PASS, including version/schema/default identity guards.
- One exact default native0.4.4 wheel, SHA-256
  `9cea3280d758012d6143560461bc860744e1e9ce41ad5a264f807c6b41127e15`;
  RECORD/origin/handshake and zero-account request roster preflight PASS.
- 13 new native clinical accounts and 13 complete saved-output cold audits PASS;
  66 actual-packet ownership/copy/pickle/policy/path negative checks PASS.
  No financial retry, optimizer or completed study rerun.

Six completed legacy reference diagnostics plus one failed/uncertified attempt
are separate from the four new-policy reference accounts and13native accounts.
Rust unit tests also execute synthetic financial transitions; they are not
external Python/native clinical invocations. Initial typed-fixture failure,
legacy-panic fixture failure and a source-history resolver failure remain in
the work ledger. Nine historical source versions were reconstructed against
exact hashes; original stat metadata is not claimed reconstructed. Two unused
seals, including an in-progress archive seal, are retained but not qualified.

## Resources And Remaining Scope

One financial/compiler worker and one numeric thread. Native producer219.57s;
that is build duration, not an execution speedup. Source/runtime peaks, retained
evidence, exact binary archives, two complete protected hash passes and host
cleanup are in the machine index. Only registered inactive scratch is removed.

This is a local current-source/native contract qualification, not the final
installed core pair or whole WFO proof. Numba support, full generic event
outcomes, partial/cancel/venue lifecycle, Mode4/5/holdout policy continuity,
remaining performance/work/soak gates and16.8artifact closure remain required.
OHLC paths are modeled, not observed ticks; no OKX/Binance native-order fidelity,
isolated margin, hedge inventory or new release approval is inferred.
