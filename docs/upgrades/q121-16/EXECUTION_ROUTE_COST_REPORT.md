# P3 Execution Route Cost Result

22 November 2026 UTC. Existing P0--P3/Q121-16.7 only. No SDK/Rust/default,
alpha, economic recipe, optimizer, native build or16.6change.
[Admission](EXECUTION_ROUTE_COST_ADMISSION.md),
[machine result](execution_route_cost_result.json),
[scope lock](COMPLETION_SCOPE_RECONCILIATION.md).

## What Was Actually Compared

Two fixed controls, each3warmups,20ordered warm pairs and5fresh-process calls
per arm. Current source `5f1397e`; exact native0.4.4wheel315fd984, ELF86edf484,
all457Rust build pins unchanged. This is source-core/local-native qualification,
not final installed-core or a comparison with published1.2.0.

| Control | Arm0 | Arm1 | Financial outcome in both |
|---|---|---|---|
| Existing24-bar fixed-policy frame | Generic callback, legacy Python loop/single-pass | Expressible static command tape | Final20,001.82913079322;2fills; fee0.08076803633545804; funding0.010192009083864507; flat/no liquidation |
| Existing2-bar multi-TP control | Fresh public endpoint/backtest | Prepared runner/run | Final1,180 from1,000;6fills; fourTP2andrunner2; zero fee/funding; flat/no liquidation |

Tape decisions at closes0/8 become eligible at bars1/9, identical IDs and every
command field. Core paths, quantities, prices, fees, funding, margin and actual
fill principal fields match. Static and callback fill metadata differ by known
source provenance; full retained event-table bytes also differ. All fields are
archived, not silently removed. This does **not** establish equality of whole
audit outputs or every order-transition representation.

Fresh/prepared have equal all15financial result fields, identical complete
fills and native request/terminal fingerprints. Their metadata explicitly
differs in preparation/cache ownership. Both return full audit results; no
scalar/score-versus-audit comparison. MTP uses the original modeled OHLC
contract, not a venue-orderbook or newly invented callback implementation.

## Timings And Resources

Times are milliseconds for the public call including endpoint construction in
fresh arms. Import/fixture construction, input hashing, capture and readback are
outside that clock. Cold means first call in a new process **after imports**,
not interpreter-startup latency. Prepared cold includes preparation/first run;
warm preparation10.635984ms is reported separately, not hidden.

| Control/arm | Warm p50 | Warm p95 | Cold median | Warm peak RSS |
|---|---:|---:|---:|---:|
| Callback |33.7693|42.1845|51.1667|193,630,208B|
| Static tape |60.6377|65.3518|84.9931|209,108,992B|
| Fresh intrabar |10.4774|12.3591|31.7949|191,037,440B|
| Prepared intrabar |7.8541|10.1891|34.0101|190,787,584B|

Static/callback p50ratio1.79565,95%CI[1.61521,1.93955]; p95ratio1.54919,
CI[1.37312,1.93588]. The locked reducer labels that conditional latency
comparison REGRESSION; it is **not** a new-versus-old software regression
certificate. Static retained1,136,263B versus callback367,954--367,956B on this
tiny fixture. Mandatory adaptation/audit overhead and different full outputs
must not be ignored to advertise fewer native calls as automatically faster.
This lane did not profile components, so it does not attribute all extra time
to rendering or claim a measured root cause.

Prepared/fresh p50ratio0.74962,CI[0.71804,0.79172]; p95ratio0.82442,
CI[0.60667,0.98300]. Warm latency subgate PASS: about25%lower p50 on this
two-bar control. Cold prepared was not faster, and all five observations,
including78.907316ms, remain in the machine result. This says nothing about
long WFO throughput, optimal endpoint choice for every alpha or global speedup.

Both overall work-qualified gates remain **INCONCLUSIVE**. Callback reports
24callbacks/PyO3calls,24bars,2commands/2fills; static reports2commands/2fills
but has no matching independent completed-step census. Intrabar reports one
boundary call/zero callbacks/6fills in each arm; exact native completed steps
remain unavailable. Producer metadata is not an independently attested account
start count. No missing counter is fabricated as zero.

Statistics unchanged:20pairs, paired nonwrapping blocks4,16,384PCG64 draws,
seed731, linear quantiles, per-cell95%CI;1.05/1.10/1.10limits. These are
conditional route costs with different complete output, not family economic
inference or a default-promotion recommendation.

## Failures, Reuse And Complete Custody

128charged public financial intents:112final-cohort observations,15other
complete controls/warmups and one incomplete capture. No proposal slots or
optimizer/old-study rerun. Preserve127complete public results/2,159full field
files/48,242,867encoded field bytes, plus the original16field incomplete prefix.
All complete fields have hash/size and decode/reencode readback; native/SDK
owners are not reconstructed from evidence.

Six original failures remain: zero-account RangeIndex probe; nested Timestamp
capture; list-versus-tuple command comparison; expected producer fill-provenance
difference; controller output-name collision; retained-cap guard. The narrow
successors are linked by sealed entries, with no production/economic changes.
Source/negative gates finish with29current named checks and architecture PASS;
historical repeated PASS counts are not summed as new tests.

The completed56-call tape cohort was reused unchanged. Its optimizer/account
was not rerun. Eleven observations from the interrupted prepared cohort remain
separate; a new complete prepared-only cohort preserves uninterrupted warm
lifetimes and the original statistics. None of the failed/interrupted samples
was trimmed into a favourable summary.

The original48MiBresource gate stays FAIL. The post-stop inventory was
50,370,949B,39,301Babove that cap; this is **not** an exact sampled peak.
The [prospective64MiBsuccessor](EXECUTION_ROUTE_COST_CAPACITY_SUCCESSOR.md)
keeps all output, no audit stripping. End-runtime retained55,298,700B,
scratch7,639,057B; every earlier failed span is included in the conservative
charged ledger. Full actual-output inventory justified the amendment before
new calls, not a retrospective PASS.

## Exit And Remaining Scope

Exit requires the machine index's host custody receipt: two full inherited
protected-hash passes, PID/FD/maps checks, exact inactive scratch removal and
unchanged source/artifact/evidence. Preserve all packets, partials, errors,
artifacts/private inputs and offline dependencies; no blanket cache purge.

The original P3 route-cost measurements are now supplied with truthful
comparability/support limits. Do not open a new profiler, alpha study, action
profile or broad soak to turn these INCONCLUSIVE results green. Final affected
wheel/sdist/installed consumers, coverage disposition and handoff remain
Q121-16.8. Historical performance/ownership/unknown-work limits remain; no
whole-phase, release-ready, CI, publication or default-promotion claim.
