# Limited Adapter, Request Writer And Pure/Cold Proof

**PURE_PASS / SOURCE_PREPARATION_TIMEOUT_RETAINED / NATIVE_NOT_RUN.**
This implements the owner-approved adapter/writer step under the
[pilot admission](LIMITED_PILOT_ADMISSION.md) and
[cold budget](LIMITED_ADAPTER_PURE_ADMISSION.md). It is not permission to
execute native or a whole-phase Q121-16.5 PASS.

## Implemented

- Focused research modules under `tools/q121_runtime/limited165`, not a new
  endpoint, matcher or account engine. Existing financial transport constructs
  and validates typed requests; all money/fills remain native-owned.
- Strict source JSON/grids/cursors and bounded normalized reading. Source
  receive/sequence stay null; model-local numeric clocks/cursors are separate.
- Full source/bootstrap ranking retains unknown last-touch ages. Native setup
  stays empty; only in-window confirmations become executable. No promotion of
  a deeper confirmed price into a missing source best quote.
- Whole timestamp groups preserve ordered zero/re-add transitions, all at
  microstep0; native-incompatible intermediate crossing poisons the remainder.
  Global/per-price ages intersect; stale prices do not borrow another update's age.
- Prefix-only band and BBO-derived FX. The band installs through an existing
  effective-definition event only when available, not at opening from a later
  quote. Derived FX depends on the last accepted event in its closed book group.
- Fixed slots, exact fee-inclusive quantities, shared pre-pair references and
  input-side generated-event bounds. Missing price/age/grid/band blocks rather
  than retimes or repairs a slot. No Python depletion or account postings.
- Lossless content-addressed requests and full-output packets reuse the shared
  bounded codec/store. Intent precedes encoding; writer failures retain an
  incomplete receipt. Hash/length/schema/counter/mask/ID checks precede cold audit.
- Independent fraction equations check principal, fees, cash/base continuity,
  report/order/operation joins and IOC remainder. Synthetic packet tests are
  labeled synthetic; they are not actual native accounting evidence.

## Executed Tests

| Run | Outcome | Scope |
|---|---|---|
| Initial sealed test command |88 PASS /3 FAIL;9 subtests | Three controls incorrectly expected an admitted order despite exceeding their own size bound. Original source/log/JUnit/FAIL retained. |
| Changed-control successor |**91 PASS;9 subtests;56 named tests** | The single synthetic helper budget changed50→1USDT; market/K01/K02 budgets and all runtime contracts unchanged. |
| Normalized request preparation |**FAIL_RETAINED: time guard** | Two synthetic typed requests sealed; no completed source/model manifest or receipt. No native/account call. |

Coverage includes unknown bootstrap ages, source/native separation, timestamp
ties, gap poisoning and exact invalidation time, per-price age equality/staleness,
depth-tail/rank constraints, future mutation, exact fee/overflow, typed ingress,
copy isolation, lossless bigint/null/endian arrays, corruption/truncation, missing
ledger, bad masks/joins/counters, incomplete capture and durable writer failure.
The old47 source tests were not rerun or added to the91 count.

Both cold commands deny native import, financial/endpoint execution and network;
core constructors resolve to pinned checkout source. No wheel staging, handshake,
Rust/core change, account, HTTP, raw archive or public-trade decoding occurred.

## Stop And Resource Accounting

The source-preparation worker reached its300-second guard (301.777780 elapsed,
including stop/reap/checks), returncode-9. Peak sampled owned RSS252,567,552B;
this is a guarded preparation cost, not a native execution benchmark. Earlier
test commands cost62.197643 and59.954490 seconds. Combined charged command
time423.929914 seconds is retained against the unchanged600-second budget.

There is no durable per-window expansion receipt from the interrupted command.
Charge the full32MiB normalized-expansion allowance conservatively: cumulative
decompression upper debit1,798,934,685B under2GiB. This is an upper debit, NOT
a measured read count or CRC/row-count PASS. Do not repeat the source decode
as a free retry. No source output is silently substituted from an older receipt.

Exact fault location within preparation is not sampled. Static inspection shows
repeated full-state reference scans under the all-call execution guard; these
are a performance investigation target, not a measured hotspot percentage.
No time/RSS cap was increased and no account outcomes were lost or rerun.

## Holds Before Native Admission

1. **Complete source preparation:** optimize bounded source/reference work and
   cold guard overhead without weakening execution denial; seal a successor and
   obtain approval for any additional normalized read. Persist progress/debits
   before expensive lowering. Reuse K01/K02 seals only under matching identity.
2. **Valuation invalidation:** current positive-FX observation transport cannot
   always express immediate invalidation when BBO disappears or a gap occurs.
   Such descriptors are `HELD_FX_INVALIDATION_UNREPRESENTABLE`; typed construction
   refuses them. Do not ship runnable requests with advisory-only validity flags.
   Actual affected-source counts remain unknown until preparation completes.
3. **Output bound:** `admit_output_bound()` keeps unknown full native getter/
   history sizing at `HOLD_OUTPUT_BOUND` (4MiB/256-array packet limit). Establish
   complete bounds/reserve before an account call; no truncation or cap inflation.
4. **Later separate grant:** exact-wheel staging/RECORD/zero-account handshake,
   then K01/K02 actual native goldens and only admitted source/model cases, each
   with full saved-packet source/liquidity/accounting audit.

Strict observed-source admissions remain0/6; no algorithm100-task/30-fill target,
own-order calibration, queue realism, profitability, Sharpe or decay is claimed.
No16.6, CI, push, release or package dependency/API change.

Machine receipt: [current facts](limited_adapter_result.json).
Cleanup: [registered scratch only](../../maintenance/Q121_16_5_LIMITED_ADAPTER_CLEANUP.md).
