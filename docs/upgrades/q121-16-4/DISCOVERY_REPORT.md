# Q121-16.4 Initial Public Discovery

Status: DISCOVERY_01_COMPLETE / CAMPAIGN_DATA_AND_RECIPE_ADMISSION_OPEN.
This is source/interface/sample feasibility, not financial campaign admission,
observed execution calibration or whole-phase PASS. The
[registered plan](discovery_plan.json) follows completed
[Q121-16.3](../q121-16-3/phase_report.md); no completed optimizer is rerun.

## Actual Work

Client commit`cf08483`;22pure/fake guard tests PASS, no failure/error/skip.
Tests cover credential/host/write-route rejection, limits, redirect refusal,
bounded unknown/oversized bodies and failed-request accounting without network.
Module architecture and staged source privacy gates PASS.

Subsequent tool-only hardening makes failed postconditions return a nonzero CLI
exit, not merely a FAIL_RETAINED receipt. Twenty-two existing cases PASS on
that source in`probe-guards-02`; two new CLI cases hit a fixture-setup error
because the scratch parent was absent. That failed receipt stays. Correcting
only the invocation's parent-directory preparation allows the two targeted
cases to PASS in`probe-guards-03`, with identical source/test/plan pins. Thus
24distinct current cases pass across those receipts, not22+24+2unique tests.
No live network request is repeated for this tool change; the original probe
remains explicitly bound to its original source and client commit.

Prospective followup: [registered objects/budget](discovery_followup_plan.json)
consume only the remaining15requests, not a second32-request allowance.
`probe-guards-04`passes48pure/fake tests on the cumulative-budget client;
architecture PASS. Prior receipt/body/record mutations or incomplete custody
reject before network; counters continue at18through32. This registration is
not a completed followup or campaign admission. The initial receipts below are
kept unchanged and bound to the source they actually executed.
Host cleanup for that guard round checks149PIDs/1,737protected files with0
mismatch/busy, removes only the inactive pytest root and observes626,688bytes
net recovery. All prior raw/evidence/artifacts remain; no environment/service
is removed. Independent bounded review finds no blocking budget/read-only issue
in the registered invocation. No live followup has yet executed at this entry.

The actual serial probe executes17GETs in5.946117seconds, reads476,247response
body bytes and retains hashes/status/clocks for every object. All17return200
with complete bodies. No retry/redirect/credential, financial account, optimizer
or model fit is used. The source stays unchanged; observed peak RSS474,042,368bytes.
Remaining owner request allowance is15, not32new requests. This round's maximum
body sum11,798,528bytes was registered before fetching, under16,777,216total.

## Parsed Samples, Not Assumed Coverage

All four archive samples match their published SHA256 checksum and one bounded
CSV member. CSV shape, unique increasing timestamps and positive coherent OHLC
are checked without changing raw decimals or filling missing observations.

| Sample | Parsed rows | Actual open-time range, UTC | Non-hourly steps |
|---|---:|---|---:|
|BTCUSDTspot|744|2024-01-01 00:00to2024-01-31 23:00|0|
|ETHBTCspot cross|744|2024-01-01 00:00to2024-01-31 23:00|0|
|SOLUSDTspot|744|2024-01-01 00:00to2024-01-31 23:00|0|
|ETHUSDT_240329dated|682|2024-03-01 00:00to2024-03-29 09:00|0|

The dated archive's final row is **not an expiry/fixing certificate**. Actual
product definition, trading/settlement clocks and official fixing are still
required; do not infer delivery from its filename or last close. January
samples align with retained ETH data but do not certify two-year coverage.
Source URLs and exact archive/CSV digests remain in the frozen plan and readback.

| Metadata/source probe | Actual response | Consequence |
|---|---|---|
|Deribit ETH expired futures|1inverse contract, ETH-8NOV26.|Does not enable inverse order execution or prove multiple cycles. |
|Deribit USDC expired futures|7linear contracts, one ETH contract.|All shown expire2026-11-08 08:00UTC; historical universe/three cycles not established. |
|Deribit USDC expired options|356linear contracts,74ETH entries.|Same single expiry; not a complete historical option universe, premiums or three-cycle evidence. |
|ETH delivery-price query|10official returned dates,2026-10-30through2026-11-08; source advertises2,503records.|Only10were fetched. Historic publication/payment availability and matching product definitions are not established. |
|Index names|370returned names.|Identity catalog only, not FX/parity or product-history admission. |
|OKX ETH spot and perpetual candles|24confirmed bars each,2024-01-01 00:00..23:00UTC.|Second-venue feasibility, not long synchronized execution/risk history. |
|OKX perpetual metadata|1current ETH-USDT-SWAPrecord.|Current profile; do not backdate its rules/constraints to2024. |
|Receipt protocol endpoint|Current holder counts,total stake and market cap only.|No issuer conversion ratio, reward/redemption or debt history. Receipt campaign remains blocked by missing fields. |

Retrieval time is custody time, not historical`available_at`. A successful HTTP
response is not a source-rights/schema/coverage or financial PASS. A small
catalog response does not prove older products cannot be obtained elsewhere.
No USDC/USDT/USDpeg, missing borrow capacity or fixing is invented.

## Next Gate

Reuse admitted16.3ETH raw prices/rates with the original31spot gaps/8excluded
close clocks and boundary-only funding restrictions. Do not redownload those
sources or rerun TA/Carry search merely to add a family label. Family/public
facade and financed-account execution still need their own admitted policy.

Continue only metadata/price-history feasibility within the remaining15requests
and aggregate body ceiling, prospectively recording any new objects. Target
older actual dated/option definitions, fixing and quote availability before
presenting a finite collection/campaign protocol. Current receipt statistics
cannot substitute for an issuer ratio/claim/debt pack. Required missing data
stays BLOCKED, not a synthetic observed-profile certificate.

Per-family collection scope, public generic policy, clocks/units/finite credit,
support minima and independent checkpoint bridges must be sealed before finance.
No scientific estimator, optimizer or positive-PnL requirement is added here.
Q121-16.5/16.6remain approved but sequential, awaiting predecessor/protocol;
16.7/16.8and CI/push/publication remain unauthorized.

## Evidence And Cleanup

All paths below are under `.maturin/q121-16-4/attempt-001/`:

| Evidence | SHA256 |
|---|---|
|`probe-guards-01/receipt.json`|`1c3859cd42c9dd95da5f63f33638cddf355471de95c37bc2dd987b88ba4b372c`|
|`discovery-01/receipt.json`|`f31370fd3416f8579b67ec0a44a7203883eebeb5d43a444c2f6ce3f60428332e`|
|`discovery-01/sample-readback.json`|`75c97d71438615ae326129f8954f494d5f059eb8cbac14c6fed4ec531e27c615`|
|`cleanup-discovery-01.json`|`7d094cac4700072de34e42404e4954758c29ede83f4a01469b09bb49852a04fe`|
|`probe-guards-02/receipt.json`|`6622fce9210686c49114f1acb9452686dd10d8b9d2c9a5d24de871845bb75f16`|
|`probe-guards-03/receipt.json`|`1c86a2ffe5b4e18e60ac84606b749cc2b4991b0317fd697b1cc0abcc084372ec`|
|`cleanup-discovery-guards-02.json`|`95797335dea39e5f710f4bad436fb3d2b4f0cae29ee8c4582d950adf7614ff48`|

Readback adds0HTTP/financial/optimizer calls. Host cleanup checks150PIDs and
1,719protected files,0mismatch/busy. No disposable pytest root remains, so
removed paths are empty; no cache/environment/service or raw sample is deleted.
Observed net free-byte delta-204,800reflects the recorded operation, not claimed
recovery. A later host cleanup checks148PIDs/1,729protected files with0mismatch/
busy, removes only the newly used pytest fixture root and observes-36,864net
free bytes, not a positive recovery claim. All failed/passing receipts and raw
samples stay; the whole lane is1,171,456allocated bytes, well below64MiB.
No active native staging is falsely claimed after16.3cleanup.
