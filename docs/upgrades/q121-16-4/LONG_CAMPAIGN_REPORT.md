# Q121-16.4 Continuous Funding, Basis And Financed-Carry Campaigns

Status: **NINE_RUN_ACCOUNTING_AND_COLD_PARITY_PASS / ACTIVITY_PARTIAL / PHASE_OPEN**.
Owner-approved [conditional grant](long_campaign_admission.json), implementation
`affac7f`. These are public research recipes, not private alphas or investment
recommendations. Correctness and complete retained evidence precede performance
or economic interpretation. No positive-PnL gate was introduced.

![Certified daily native account facts](assets/long_campaign_daily.png)

The figure uses only the certified cold daily data, not an engine replay or
invented intraday path. Its PNG hash equals the retained renderer artifact.

## What Actually Ran

- Existing ETHUSDT spot/perpetual/funding snapshot, account horizon
  `2022-01-01T00:00:00Z` through `2024-01-01T00:00:00Z`:730daily returns.
- 103registered weekly slots: first entry3January2022at01:00UTC, last
  entry18December2023, final scheduled exit25December2023. Decisions use the
  preceding completed close and eligible rates at midnight+1ms; execution01:00.
- Three independent native family/generic pairs and three fee controls:9fresh
  sessions, no retry. Family and generic receive identical requests, policy and
  retention, but never share mutable account/order state.
- Net opening NAV20,000USDT, maximum entry budget2,000USDT, base one-way fee
  0.0004and stress0.0008, zero modeled slippage. One financed loan1,000USDT from
  finite5,000credit, simple5%Actual/365, one interest-first repayment after the
  final registered exit. Borrow principal is never investment income.
- Exit/hedge quantities follow received fills and actual inventory. Partial
  exits retain exposure and block incompatible new entries. Capacity is shared
  at a frontier, not replenished per submitted order. No terminal forced flatten,
  debt forgiveness, weekly account reset or equity splice.

Prices and funding values/timestamps are real source inputs. Publication/payment
availability, executable capacity, rules, fees, risk and credit are explicitly
modeled. This is **hybrid real-input integration**, not venue calibration,
observed queue/borrow availability, guaranteed neutrality or certified alpha edge.
Raw spot gaps and exact funding timestamps remain intact.

## Gates And Accounting

| Gate | Actual result |
|---|---|
| Pure consumer/calendar/policy/store/reducer tests |331PASS,7.25seconds; wrapper8.778seconds |
| Existing four controls |4,402observations, complete request/array/header/policy/oracle parity;0native reruns |
| Full source/new clock |78archives,103slots,6recipe/fee request identities; PASS |
| Exact native restoration |PASS; no rebuild or environment install |
| Fresh long executions |9/9PASS, no retry;577,899original observations independently reconciled |
| Family versus generic |3/3exact full-buffer and received-policy pairs |
| Fee controls |3/3same actual fills; independently rounded incremental fees equal cash/NAV difference |
| Final cold readback |PASS,1,028input pins, original requests rebuilt and packets reaudited;0newnative sessions |
| Cleanup |PASS,173hostPIDs/6,852protected files,0busy/mismatch |

Integer fees, funding, cash, principal and interest reconcile exactly. Maximum
absolute float NAV discrepancy is`7.275957614183426e-12`USDT, below the unchanged
`1e-8`oracle tolerance. The financing histories contain103,495observations each:
the explicit V2consumer is exercised beyond the V1ceiling without truncation.
Output schema1and V1defaults remain unchanged.

The oracle independently reconstructs fill PnL, weighted basis, per-fill fees,
strict-pre-boundary funding and loan arithmetic. Native postings check structural
seven-bucket continuity; they are not an independent reservation-sizing/risk
oracle. Same-clock fill-prefix reconciliation is not proof of every fill-cause
identity. One accepted quote draw/repayment is supported; recall, correction and
cash-shortfall repayment need their own admitted oracle. Pure tests cover prefix
mutation/new availability clocks; no new long financial mutation run is claimed.

## Whole-Period Outcomes

Base-fee results below use actual continuous NAV. The matching generic account
has exactly the same result, not a separately aggregated strategy sleeve.

| Recipe | Terminal NAV USDT | Return | Daily Sharpe | Daily-close Max DD | Fills | Closed exposure episodes | Funding boundaries with exposure |
|---|---:|---:|---:|---:|---:|---:|---:|
| Funding |18,963.32031929 |-5.1834% |-0.4744 |9.5055% |179 |75 |2,184 |
| Basis |20,015.16376771 |+0.0758% |+0.7945 |0.0387% |44 |8 |315 |
| Financed carry |19,916.39664541 |-0.4180% |-4.3692 |0.4329% |44 |8 |315 |

Sharpe reuses the existing reporting reducer on exact daily native boundary NAV,
opening baseline excluded,365annual periods, flat days retained. It is not
trade-level Sharpe. Daily-close DD is not intraday worst drawdown. A closed
episode requires both actual spot and perp exposure to become flat; partial
roundtrips spanning multiple weekly slots remain one episode.

Funding retains one open episode and a terminal short280lots=`-0.0280ETH`,
notional`-63.9478USDT`, UPL`-2.49536USDT`. It is not relabeled flat or complete.
Basis and financed carry finish flat; financing principal/interest are both0.

## Attribution: Why The Outcomes Differ

| Net component, USDT | Funding | Basis | Financed carry |
|---|---:|---:|---:|
| Spot trade cash plus final spot value |0 |432.53086000 |432.53086000 |
| Realized perp PnL |-1,076.28690900 |-426.89785100 |-426.89785100 |
| Final perp UPL |-2.49536000 |0 |0 |
| Funding |+146.08670409 |+35.47336615 |+35.47336615 |
| Fees |-103.98411580 |-25.94260744 |-25.94260744 |
| Loan interest |0 |0 |-98.76712230 |
| **Total net PnL** |**-1,036.67968071** |**+15.16376771** |**-83.60335459** |

Funding income does not offset directional price loss in the deliberately simple
weekly funding recipe. This is not an optimized delta-neutral funding strategy.
Basis price components net to+5.633009USDT; funding then exceeds fees by9.53075871.
Financed carry has the same fills and trading components as basis: the whole
98.76712230difference is interest on the fixed loan, including idle periods.
Extra spendable cash is not extra NAV. Its strongly negative daily Sharpe is
consistent with near-continuous small interest expense and sparse trading gains;
it is not evidence of an accounting error or a universal strategy comparison.

## Calendar And Activity Support

These are calendar views of one original account, not learned regimes or
independent OOS tests. The2023baseline is actual1January2023NAV, not20,000again.

| Recipe/year | Annual net PnL USDT | Annual return | Daily Sharpe | Daily-close Max DD | Fills / closed episodes / exposed funding boundaries |
|---|---:|---:|---:|---:|---|
| Funding2022 |-421.11195489 |-2.1056% |-0.2899 |8.6095% |92 /40 /1,089 |
| Funding2023 |-615.56772582 |-3.1440% |-0.8660 |4.2517% |87 /35 /1,095 |
| Basis2022 |+1.70617562 |+0.0085% |+0.6662 |0.0037% |6 /1 /42 |
| Basis2023 |+13.45759209 |+0.0673% |+1.0155 |0.0387% |38 /7 /273 |
| Financed2022 |-48.01414352 |-0.2401% |-18.6942 |0.2401% |6 /1 /42 |
| Financed2023 |-35.58921107 |-0.1784% |-2.6817 |0.1972% |38 /7 /273 |

Registered whole-campaign minima remain30fills/20closed episodes/20carry
boundaries. Funding meets all three. Basis and financed carry meet fills/carry
but have only8/20closed episodes and84inactive weekly slots; activity promotion
is **INSUFFICIENT**. Annual2022also lacks fill support. Do not multiply family/
generic/fee copies into additional independent campaigns, equate scheduled slots
with trades, retune the basis rule after seeing outcomes or replace missing
support with positive terminal PnL. This does not invalidate accounting PASS.

## Stress Fees

| Recipe | Base NAV | Stress NAV | Incremental fee / NAV loss USDT |
|---|---:|---:|---:|
| Funding |18,963.32031929 |18,859.33620357 |103.98411572 |
| Basis |20,015.16376771 |19,989.22116028 |25.94260743 |
| Financed carry |19,916.39664541 |19,890.45403798 |25.94260743 |

Actual fill price/quantity/clocks match in each pair. Fees are rounded half-even
per fill at each rate; doubling the rate need not exactly double already-rounded
integer totals. Residuals versus twice base fees are-8/-1/-1quote quanta, each
quantum`1e-8USDT`; the exact oracle retains them. There is no tolerance adjustment.

## Cost, Complete Output And Cleanup

- One immutable source preparation0.907seconds, reused across9fresh owners.
- Public simulate calls sum23.814seconds, including Python strategy/native
  boundary work. Finance wrapper175.145seconds includes persistence and cold
  independent oracle; **not** an isolated Rust throughput/speedup benchmark.
- Separate final cold readback wrapper146.019seconds. Seven registered commands
  through cleanup total364.866seconds versus3,600cap; every registered command
  PASS, every run below600seconds. Peak owned RSS853,385,216bytes, below2GiB;
  peak scratch6,905,856bytes, below256MiB.
- Nine complete packets reference259,219,764raw component bytes (NPZ itself
  already compressed). Gzip yields23,701,103logical referenced bytes; byte-exact
  sharing reduces them to16,457,961unique encoded bytes/28blobs. This is measured
  representation size, not dropped observations or a general compression bound.
- At cleanup, entire attempt retained57,298,944bytes, below both96MiBtarget and
 128MiBceiling. Registered inactive import/test roots removed;6,926,336observed
  free bytes recovered. Exact wheels/raw packs/all packets/failed and passing
  historical receipts/environments remain. No service is stopped. See
  [cleanup receipt](../../maintenance/Q121_16_4_LONG_CAMPAIGN_CLEANUP.md).

No Rust/core rebuild, dependency install, HTTP, optimizer, ML fit, CI, push or
release occurs. Existing16-session pilot and four controls are untouched.
Two exploratory read-only console queries initially used a nonexistent metadata
key/path; corrected inspection changed no evidence and launched no financial
work. They are not registered passing scientific tests or financial retries.

## Evidence And Disposition

Retained root:`.maturin/q121-16-4/attempt-001/long-campaign/`.

| Evidence | Path under root |
|---|---|
| Current unit/preflight/source seal |`commands/unit-01/`, `commands/preflight-01/`, `admission.json` |
| Exact wheel restore |`commands/restore-01/` |
| Nine immutable intents/complete finance |`native-session-intents/`, `finance/`, `finance-complete.json` |
| Original-packet reconciliation, daily/annual metrics and source pins |`commands/readback-01/cold.json` |
| Cold renderer and PNG |`commands/render-01/` |
| Host cleanup/protected hashes |`commands/cleanup-01/` |

Cold report SHA256:`d3180ba6d02b52ff2ff2888941a8cb23cf8d2b2edb897c641238956719508d19`.
Wheel SHA256:`0554d6dedfcd4238155fb5ffe5103e792b3b9c816947b08561bf95ed4bbc244c`.
Request/market/source/wheel/fee/facade identities and full-policy decisions are
bound per run, not inferred from matching terminal NAV.

**This tranche is complete within its nine-run grant. Q121-16.4 is not closed.**
Pair/basket/triangle/cross-venue/calendar/shared-composition campaigns still need
their own admitted units, source, capacity and lifecycle policies. The previously
owner-reviewed unsupported options lifecycle/third source cycle and real receipt
history stay BLOCKED. This tranche does not activate16.5/16.6, replace observed
qualification or authorize CI/publication. Basis/carry activity shortfall needs
explicit disposition, not an unannounced additional search/campaign.

**Owner disposition, 9November2026:** approved retaining the basis/carry
activity shortfall as INSUFFICIENT, without retuning or additional campaigns to
force support. This does not convert the unmet20episodegate into PASS. The owner
also approves preparing source/unit/contracts/admission for the remaining
families, **not** further native finance, network,16.5or CI/release.
