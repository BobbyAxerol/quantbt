# Actual-fill DCA: source progress, acceptance still OPEN

25 November2026UTC, working-tree successor to local commit `23d87c5`.
**Historical resource-stop checkpoint.** The later
[final source/artifact report](ADAPTIVE_DCA_FINAL_ACCEPTANCE_REPORT.md) and its
terminal supersede the resource block for the named option only. The evidence
and pending statements below describe the original stop, before that successor.
No CI/release/push/default promotion or native build has run. The previously
qualified artifact pair is still the pair in
[the preceding report](DCA_CYCLE_PORTFOLIO_REPORT.md); it does not contain this
uncommitted implementation. The original181selected/3accepted limits/126OPEN,
16.6closed,R05INCONCLUSIVE and whole16.7/16.8OPEN remain unchanged.

## Implemented in the working tree

An explicit `DcaGridSpec(cycle_policy="actual_fill_vwap_v1", ...)` extends the
existing Python V4 account/matcher. It requires predeclared reference/quantities,
percentage TP/SL, a complete base/safety/parent/OCO batch and full eligible fills.
After each accepted entry/safety fill, update actual entry-fill VWAP, protective
quantity and TP/SL before the next matching frontier. Fees remain separate from
the gross execution-price anchor. Refused safety fills do not enter the basis.
Exit-to-flat retires the group before a safety can reopen it.

The typed `ActualFillGroupV1` participates in command identity; public metadata
uses its strict versioned mapping. Unsupported native compilers/backend/clock
combinations refuse the policy. The owner leases each adaptive symbol to one
group. Foreign entries/reductions, conflicting OCO identities and external
cancel/amend/replace mutations refuse before touching protection/targets.
Liquidation releases leases. Exclusive ownership is not a separate inventory
or PnL ledger for concurrent strategies. There is no new account engine.

## Evidence obtained so far

-30complete source public returns were saved before assertions. All30match
  literal fill order/bar/symbol/quantity/price/fee, every retained position and
  signed-cash NAV mark, plus actual fill counters for score. These include
  both sides/paths and audit/score, gap/slippage/multiplier2/fees, zero/two
  safety levels, open inventory, base/safety margin refusal, foreign inventory
  and lifecycle conflicts, sequential cycles and future suffix changes.
-Long100+99 uses actual VWAP99.5 and TP102.485 for quantity2. Short100+101
  uses VWAP100.5 and TP97.485 for quantity2. If safety is refused at capital150/
  leverage1, only base1at100 and TP1at103 fill; finalNAV153. Ladder quantities
  1@100+1@99+2@98 give VWAP98.75 and TP101.7125 for quantity4.
-Earlier source images passed426pure tests, then1086broader pure tests and
  architecture, then428pure tests after provenance repair. These are separate
  image-scoped receipts, not additive test counts or final-image acceptance.
-The last edit normalizes accepted Real percentage inputs to Python float and
  adds NumPy/non-Real tests. The30source requests use Python float literals;
  their proposed constructor-only join and cold full accounting/outcome check
  have been prepared but **NOT_RUN**. The final broader regression also
  **NOT_RUN**: disk admission failed before launching its child.

There were32source public invocations:30complete returns; one schedule failure
before execution-bar advancement and one adaptation failure after execution.
One invalidated/incomplete account was regenerated after the adaptation repair.
Its original exact fill facts/counters were not recovered by the first harness;
this absence is retained explicitly. No completed public account was replayed.
The planned18installed calls have not run. No number here proves all-account,
all-product, partial-liquidity, carry/correction/async or venue acceptance.

## Failures and repairs retained

1. Whole-ladder validation was incorrectly repeated on the static driver's
   individual transport commands. Keep full public/reactive-batch preflight;
   internal scheduling checks clock/backend capability. Regression added.
2. A typed policy object leaked into fill provenance, so outcome adaptation
   refused it. Keep the typed financial field and normalize public provenance
   to a strict supported mapping. Original FAIL and missing partial facts kept;
   later exception paths now snapshot available actual owner facts.
3. A hand-written two-safety oracle used393instead of395 as weighted cost.
   Independent rational arithmetic corrects only that expected TP. Its complete
   original return remains;17completed prefix accounts were cold reused, then
   only13unstarted accounts executed. No matcher or tolerance change for this.
4. Two premature dispatches were rejected by the exclusive owner lock before
   child launch; the wrapper then failed to hash their absent logs. Their
   original intents/prelaunch failures remain; missing duration is explicit,
   a conservative10seconds was charged, and the wrapper now handles absent logs.
5. Two final-source admission attempts each stopped before sealing/launch,
   including after admitting a bounded source-only tail. Original resource
   failures remain; no final source receipt or package result is invented.

## Resource block and exact resume

[Admission](ADAPTIVE_DCA_ADMISSION.md) originally forecasts160MiB incremental
work with5GiB reserve. Global free space declined from5,596,237,824B to
5,328,470,016B while this lane uses about22MiB. Even the explicitly registered
8MiBsource-only tail cannot meet the reserve. No safe broad cleanup is assumed:
the inspected debug target contains a native ELF, not expendable incremental
cache. Source/data/artifacts/FAILs/environment/offline dependencies are kept.

Private lane `.maturin/q121-16-8/attempt-002/adaptive-dca-01` retains genuine
initial and intermediate before-images, source seals, all requests/raw packets,
append-only revised oracle, operational failures and resource debits. Disposable
roots remain its `scratch` and `/tmp/quantbt-q121-adaptive-dca-01`; they are not
claimed cleaned. Parent protected-delta/terminal hashes and late post-commit
pins were checked at entry. Two complete inherited SHA reads and host-reviewed
cleanup remain pending. No local commit has been made for this unfinished lane.

After enough disk is actually available: record renewed finite admission
without resetting old debits; execute final pure/architecture and `readback.py`
against the30saved originals, including the constructor-only join. Do not
execute those accounts again. Then admit one core wheel/sdist producer and
sdist-derived wheel,9new registered accounts per exact isolated target,
installed pure/RECORD/origin and cold full accounting/outcome gates. Complete
current-source/artifact joins, docs/status/migration and two-read host custody
before a scoped local commit. Existing failed `source-final` entry was never
created; use a new explicit successor name and retain the blocked attempts.

## Six owner workstreams

| Workstream | Current status |
|---|---|
| V2/V3 and legacy DCA | OPEN; frozen unordered extrema assumptions remain; no claimed repair by this option. |
| Cycle on Rust/Nautilus | OPEN; no native source/ABI/build change, explicit refusal preserved. |
| Adaptive DCA | OPEN; narrower actual-fill/full-quantity Python V4 implementation and30source controls above; final/installed/accounting joins pending. General refill/partial liquidity still unsupported. |
| Inventory per strategy | OPEN; exclusive-symbol refusal prevents mixing for this option, without concurrent strategy lots or reconciled per-strategy PnL. |
| Portfolio target plus TP/limit | OPEN; `portfolio()` still close-target only. Target deltas must come from actual inventory/admission at the execution frontier. |
| Wider final acceptance | OPEN; current pair joins, remaining outcome/carry/correction/async/cost clauses and main16.8are not closed by these controls. |

Arbitrage/orderbook/other FFI work remains deferred under the owner's priority.

## Subsequent owner-requested resource recovery

The separate [resource receipt](../../maintenance/Q121_16_8_RESOURCE_RECOVERY.md)
records10342byte-identical library paths sharing retained payloads and4392
unprotected generated caches removed. Both historical environments/current
tooling/offline dependencies remain. Two full SHA reads cover301993files and
all30saved returns; source/owner edits stay unchanged. Observed recovery
508329984B leaves5369212928Bfree at the worker exit, only503808Babove5GiB.
The resource block therefore remains: no source-tail/package admission follows.

The two previously listed disposable scratch roots have now been removed under
that separate host-reviewed custody. Recreate fresh controlled scratch only
after renewed admission. The earlier "not claimed cleaned" statement describes
the original resource-stop checkpoint. Final adaptive regression, original-packet
accounting/outcome readback, scalar-normalization join, installed acceptance and
the adaptive lane's final terminal remain pending. This cleanup closes only its
named resource inventory; it does not turn any of the six workstreams into PASS.
