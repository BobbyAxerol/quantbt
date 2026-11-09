# Q121-16.4 Existing ETH Source Preflight

Status: PASS_SOURCE_READBACK_ONLY / FINANCIAL_CAMPAIGN_NOT_ADMITTED.
This advances source/access admission using retained data while the separate
[collection proposal](COLLECTION_PROPOSAL.md) awaits owner approval. It does
not spend another request or certify a simulated strategy/account.

## Actual Work And Coverage

The existing immutable checksummed loader reopens75source archives for the
2022-01-01..2024-01-01campaign scope plus one explicit closing-source hour.
All selected archive/member identities match the original retained source
review. Full monthly ZIPcustody is distinct from prefix-only authorized facts;
later January2024rows cannot become earlier features or orders. No raw data
is copied to a second pack, downloaded or repaired.

|Readback field|Observed value|Meaning / limit|
|---|---:|---|
|Expected scored hours|17,520|Two complete UTCcalendar years. |
|Valid perpetual rows|17,520|Complete hourly source coverage,not observed executable liquidity. |
|Valid spot rows|17,518|One malformed-close row excluded and one missing raw open. Both remain gaps. |
|Funding calc records in scope|2,190|Actual source records,not synthetic payments or guaranteed holding entitlements. |
|Funding records off nominal00/08/16|1,142|Exact milliseconds retained; do not round onto a bar clock. |
|Funding calc record at exact closing|1|Separate closing-source fact; no new terminal order is permitted. |
|Weekly input slots|104|All104have the inspected prior close,action opens and3earlier funding records. |
|Scheduled weekly exits strictly before horizon|103|The last scheduled exit is2024-01-01 01:00UTC,outside the closing boundary. |
|Actual fills / closed campaigns|null / null|Financial execution has not occurred; input coverage is not activity proof. |

The two spot gaps are2023-03-24 12:00..13:00UTC(excluded malformed close) and
13:00..14:00UTC(missing source open). They do not intersect the inspected weekly
entry input slots. This does not certify valuation/risk/exit behavior while
positions are held through the gap; the admitted financial pilot still needs
stale/missing-mark oracles and actual state/obligation reconciliation.

The proposed schedule reads the prior completed candle atMonday00:00UTC+1ns,
then permits action at01:00. Funding at midnight is earlier than that decision;
a record1mslater is not. Tests preserve offhour times,exclude future records,
require exact price rows rather than as-of repair,and retain a terminal exit
as nonexecutable. Missing observations remain reasons,not zero values.

## Identity And Reuse

- Original source review SHA256:`d3e23e4f0a7a8135fe1c4e3980ca92d6b664aa390191f0d2bced821b5bf9ad78`.
- This subrange's normalized market identity:`385cc18fdaae75c3dd35a21356e9f9c7a401a10e3e08c7291ee748985e476195`.
- Custody identity:`67147cc12745bfbdc0419c15ef6ce4abf6dde978b196c4415c12cbb5e3f5d114`.

These are a new source-subrange readback,not a replacement for the full-range
Q121-16.3study identities/receipts. Raw decimal strings must still be carried
through the existing exact preparation boundary for actual financial requests;
normalized floating-point metadata is not a replacement for financial quantities.
Funding calculation time does not prove historical publication or payment.
Currency numeraire isUSDT,not an assumed USDpeg.

## Tests And Cost

Tenpure contract tests PASS,0failure/error/skip,with independently written
literal clock expectations and a suffix-mutation positive control: earlier
input rows stay unchanged while the later row actually changes. These tests
certify only source-access construction,not mature fit/rank or financial leakage
coverage. Reuse the existing16.3proof only under its original exact scope.

The actual source readback completes in2.738seconds wrapper time,2.379seconds
body time,observed child peak215,248,896bytes. This is preparation/readback cost,
not an execution benchmark or speedup. Source/dependency pins stay unchanged;
HTTPrequests,financial executions,optimizer attempts and builds are all zero.
No native financial call occurs and no environment is installed/restored.

|Evidence under`.maturin/q121-16-4/attempt-001/`|SHA256|
|---|---|
|`existing-eth-inputs-guards-01/receipt.json`|`bd61b1ae496895a64df509e3bee404727575ea5eafd0d8a973d500bb283112ea`|
|`existing-eth-inputs-run-01/receipt.json`|`7337644a5f4f8e4506453a8b0c46b8241ba1697389dc74690cf132a20c450a3e`|
|`existing-eth-inputs-01.json`|`531f3b3b092ca51bc3fd2702a089325eceb6036475fb897a3be580ff2228d66d`|

## Native Financing Binding Review

The proposed modeled loan must use existing endogenous`PackageFinancial`
borrow/repay actions with explicit`CarryBundle.borrow_terms`,capacity,static
principal limits and actual supplied collateral/risk. Do not inject a recorded
borrow fact as if it proved permission to borrow. The current native package
actor stages the event,checks collateral feasibility and preserves rejection
without producing spendable proceeds. Source quota and collateral are separate
conditions; neither guarantees a draw. No new account/loan simulator is needed.
Its configured risk request must also remain valid at each draw. Advancing the
risk frontier is not a refresh of underlying FX/mark timestamps. Bind explicit
available risk updates and age limits in the pilot; do not assume the16.3order
preflight observation option alone supplies every package-borrow risk frame.

The5%Actual/365proposal maps to rate string`0.05`,law`nominal_apr`and explicit
365-day nanosecond denominator on borrow terms,not an hourly5%rate. Accrual
rounding events and repayment order still need recipe/pilot admission; do not
change event frequency to alter rounding. The borrow/repay action template
itself retains its required unused-rate/law defaults. Outstanding principal,
interest and recall do not vanish at the final horizon.

Relevant existing owners:
[package contract](../../../src/quantbt/core/package_execution.py),
[native borrow staging](../../../rust/crates/quantbt-engine/src/account/carry/orders/packages/financial.rs),
[carry laws](../q121-05/carry_contracts.md). This is source inspection,not a new
native financial PASS or a rerun of historical conformance tests.

## Remaining Gate

Admit the actual public recipe,modeled availability/execution capacity/risk/
finite credit and independent account pilot before finance. Other families still
need their true product/price/fixing/issuer inputs and prospective collection.
The32-request discovery quota remains exhausted.16.5/16.6wait sequentially;
CI/push/release/publication remain unapproved. This readback does not waive a
required family or convert source presence into whole-phase PASS.

## Cleanup

Host verification checks149PIDs and1,805protected files with0busyowner/hash
mismatch. The pure fixtures leave no disposable pytest root,so removed paths
are empty; no environment,service,raw source,artifact or evidence is deleted.
Observed available-byte change-217,088is not a recovery claim. Available space
is14,280,364,032bytes with6,214,018inodes at that check; retained lane allocation
is2,240,512bytes after cleanup receipts. Source/artifact/data remain intact.
Cleanupreceipt`cleanup-existing-eth-inputs-01.json`SHA256:
`ef8ae06c4b8cdbc149fe1d9fb2a87841b1d1b604f08e87bd69ca6670fc6a2c3f`.
