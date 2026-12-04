# Long-Campaign Preflight: Source Contract And Output Feasibility

Status: **SOURCE_OUTPUT_ACCOUNTING_PREFLIGHT_PASS / NINE_LONG_RUNS_AND_COLD_READBACK_PASS**.
Current [long result](LONG_CAMPAIGN_REPORT.md) retains the activity shortfall and
whole16.4scope. Earlier prospective sections below remain historical contracts;
they do not override the actual source-specific receipts.
This is an implementation checklist within Q121-16.4, not another phase, changed
economic recipe, live runner, qualified writer or authorization for nine runs.
The owner approved the [conditional long proposal](LONG_CAMPAIGN_PROPOSAL.md);
the [separate machine grant](long_campaign_admission.json) binds the budget.
The [four short controls](TRADED_FINANCING_CONTROL_REPORT.md) stay complete in
their registered scope. No completed account/optimizer needs to be rerun here.

## Actual Source Boundaries

| Boundary | Current source evidence | Required new path before long launch |
|---|---|---|
| History capacity | `family164_oracle._history` requires `n <= min(100000, plan.maximum_snapshots)`; `_MAX_ROWS` also separately caps order reports. | Admit observation rows according to an explicit, validated V1/V2 input plan. Preserve report-row limits, complete history, clocks, prices, offsets, issues, quantum math and tolerance. |
| Signal clock | `campaign164_preflight.permitted_view` accepts only an hourly boundary +1 ns; `family164_preflight.weekly_support` generates that same historical clock. | A separate new-clock view/calendar must use the approved +1 ms, model completed-close signal availability explicitly, and retain exact rate timestamps. Do not reuse the old PASS as proof of this new view or rewrite old +1 ns receipts. |
| Order capacity | `pilot164_request.make_request` declares 32 orders / 32 reports per order. The public profile supports up to 4096 orders and bounds the product at 1,000,000. | Freeze a long-specific profile, proposed 512 orders / 32 reports per order. Prove the policy emits <=4 orders per registered weekly slot (<=412 across 103 slots), with no hidden retries; reject over-budget requests. This declaration is not yet activated. |
| Clock/output capacity | Both carry/order components are limited by the minimum cumulative event ceiling; V2 input supports 200000 snapshots / 2000000 cells. | Bind both ceilings to the proposed 180000, check no external Capital events, and retain all requested observations. The successful-clock envelope is 180732 snapshots / 1265124 cells, not proof that generated work fits the clock. |
| Packet persistence | The original `pilot164_packet` retains all original arrays/header, but its entry/header are uncompressed JSON. | A separate versioned long packet must retain all fields/bytes and use a validated bounded reader. Old packets/readers stay valid and untouched. |

With the proposed profile, the maximum report-row envelope is 512*32=16384,
below the existing 100000 report guard. Enlarging history does not imply
enlarging that report guard. None of these source observations is a bug in the
four short cases: they require only four orders and <=1103 observations.

## Cold Consumer Acceptance

- V1 valid history at its declared limit remains accepted; >100000 or >its
  declared maximum remains rejected. V1 defaults and input identity do not change.
- V2 must be an explicitly supported plan/schema, not an arbitrary object with
  a large `maximum_snapshots`. Reject unsupported/malformed schemas, bool/float
  budgets, oversize requests and history exceeding its actual declared limit.
- Test 100000/100001 and the declared V2 maximum/maximum+1 without new financial
  runs. Do not turn a 100001-row shape check into a large-account oracle claim.
- Validate the appropriate conceptual-cell budget using actual group row counts;
  preserve output schema1 and every existing economic/clock/price issue check.
- Preserve independent integer/rational accounting equations and `1e-8` float
  NAV tolerance. No missing valuation, invalid flow, bad offset, correction or
  unsupported financing path becomes admissible merely because V2 is larger.
- Reconcile all four completed traded packets with the new cold path and compare
  complete prior oracle results exactly; no native/account replay. Retain new
  receipts separately from the old source-bound conformance receipts.

## Prospective Clock And Continuous Policy Checks

The owner-approved new clock is weekly midnight +1 ms, action at01:00. A new
permitted view must hash only the eligible prefix, not full-source custody or
future suffix. Model the previous completed candle's signal availability as
close+1ms. Include only rates available by the declared cutoff, with original
`calc_time` unrounded; do not use source custody as publication evidence.

Pure controls must distinguish a fact at cutoff from a fact just after it,
including the known +10ms funding record; future close/rate mutations must leave
earlier view/decision identity unchanged. Account valuation clocks and signal
availability remain separate, explicit modeled contracts.

At a shared exit/new-entry frontier, release the previous position from actual
received fills before a new campaign can consume resources. Residual inventory
blocks incompatible new exposure; no requested quantity becomes actual cash.
Opportunity capacity belongs to a unique liquidity identity shared by all orders
at that frontier. In particular, exit and new entry on the same side must not
each receive a reset copy of that capacity. A partial/empty IOC is retained,
not papered over to satisfy a fill/campaign-count target.

Loan policy stays the proposed single1000 draw /5000 finite credit, simple5%
Actual/365 with explicit daily accrual and one interest-first payment after the
final registered exit. It is not103 independent weekly loans/accounts. Continuous
account state and debt remain through the horizon; no reset, equity splice,
forced terminal flatten or forgiveness. These longer clocks still require the
registered source/output/accounting gates before financial execution.

## Lossless Output Design

Prospective long-packet representation:

1. A small versioned per-run manifest binds case/facade, exact request/source/
   wheel identity, retention, dispositions, byte sizes and hashes.
2. Complete canonical request bytes and complete JSON header/policy bytes can be
   gzip-compressed deterministically (`mtime=0`). Keep their original-byte hashes,
   declared uncompressed lengths, encoding and compressed-byte hashes. Preserve
   available issue/status fields and original numeric widths; no report replay.
3. Numeric NPZ keeps every requested native/history/order/package array, dtype,
   shape, masks and values; object/pickle payloads remain forbidden.
4. A blob is shared only after length, digest **and full byte equality**. Different
   per-facade provenance remains in each run's manifest; matching economics does
   not erase distinct executions. Header/request sharing is separate from NPZ
   sharing. Never deduplicate merely by approximate numeric equality.
5. A reader checks exact registered member names, no path traversal/symlink,
   bounded compressed/uncompressed sizes and bounded decompression, complete
   schema/groups, hashes and requested output presence. Add malformed/missing/
   oversized/corrupted/truncated cases before using it for long accounting.
6. Seal complete finance/packet output before renderer/reduction. Interrupted
   writes and unknown costs remain visibly incomplete and non-retryable. Do not
   delete failures or overwrite a canonical blob/manifest to free budget.

The writer is not implemented or qualified by this document. It must roundtrip
the existing four controls byte-exactly and feed the unchanged financial oracle
before launch. The historical pilot format and all prior packets stay untouched.

## Actual Cold Byte Evidence

One bounded standard-library cold job uses the existing short-control grant's
remaining budget: no native/NumPy import, financial run, test, build, HTTP, new
source data or scratch. Original packets are read only; compression is in RAM,
and only a small immutable measurement receipt is retained.

| Component | Full original bytes | Full gzip bytes | Adverse original bytes | Adverse gzip bytes |
|---|---:|---:|---:|---:|
| Canonical request string (not the whole entry JSON) | 128794 | 10072 | 128232 | 10043 |
| Complete buffer header JSON | 26826 | 2309 | 26927 | 2397 |
| Complete policy JSON | 2464 | 454 | 2472 | 452 |

All12 component byte roundtrips match. Eight comparisons across two pairs prove
complete request/header/policy/NPZ byte equality within each family/generic pair.
These are measured opportunities for lossless sharing, not additional economic
oracle tests, two-year compression guarantees or proof of a safe decoder.
No compressed replacement file is retained and no original file is changed.

Receipt root: `.maturin/q121-16-4/attempt-001/traded-financing/commands/cold-bytes-01/`.
The receipt records0.086634seconds /19,845,120bytes peakRSS; existing entire-phase
retained is30,044,160bytes at that check, below64MiB. Both registered scratch
roots stay absent; cleanup disposition is no new scratch/no deletion, not a
claimed reclaimed-byte saving.

## Gate And Next Decision

This source/cold-output review is progress on admission, not implementation or
long acceptance. Keep all eight required preflight checks explicit: consumer
V1/V2, cell budget, new prefix clock, continuous resource policy, long order/
event envelope, exact writer/reader, source/risk/valuation admission, and serial
owner/resource/case ledger. Run no long session until those checks pass under
an owner-approved recipe/budget. Current four-control evidence remains intact;
16.5/16.6 still wait for their predecessor/protocol gates.

## Qualified Implementation Successor

The approved implementation now passes331pure cases in7.25seconds; its serial
wrapper takes8.778seconds with253,456,384bytes peak owned RSS. The separate cold
preflight takes27.436seconds with310,689,792bytes peak RSS and verifies all4,402
original observations across the four saved controls. Complete request, buffers,
headers, policy and independent oracle outputs match; no old native run repeats.

The new calendar admits103weekly slots,78source archives and six distinct
recipe/fee requests. All requests use explicit V2 retention,512orders/32reports,
180,000event ceilings and the approved clocks. Whole-phase retained at this
checkpoint is33,599,488bytes. The88MiBblob ceiling plus8MiBnonblob/log headroom
fits the128MiBgrant at this checkpoint; this is not a compression guarantee.

Immutable receipts: `long-campaign/commands/unit-01/` and `preflight-01/` under
the retained attempt root. The source-bound `long-campaign/admission.json` seals
these gates. Exact native restoration remains mandatory before new execution.
No financial session, build, HTTP request or optimizer attempt has occurred in
this successor yet. The earlier sections describe the original prospective
review, not a replacement for these source-specific results.
