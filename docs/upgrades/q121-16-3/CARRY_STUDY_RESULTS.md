# Q121-16.3 Public Carry Study Readback

Status: CARRY_STUDIES_COMPLETED / LOCAL_PHASE_SCOPE_COMPLETE.
This reads retained original-account results; it adds no optimizer, account,
model fit, bootstrap or financial replay. See the
[protocol](public_study_protocol.md), [registered recipe](P_CARRY_RECIPE.md),
[fresh-run admission](CARRY_SUCCESSOR_ADMISSION.md) and
[current exit map](EXIT_GATE_MAP.md). Registration-time status text and older
failed receipts remain historical, not the current study disposition.

## Work And Support

Carry Mode4 runs ETHUSDT1h, rolling730D IS,28monthly origins January2022 through
April2024,128attempts/origin, legacy TPE/seed731. Native and active Ridge V1
share the same eligible pool; native means anchor selection, not Python versus
Rust execution. Lambda10, minimum12actual matured origins and predicted-Q
floor-0.10 remain unchanged. No early stopping or new recipe selection occurs.

`public-study-carry-mode4-03` is PASS in10,887.957862seconds wrapper time,
10,883.621536seconds study body. Exactly3,584attempts are2,068COMPLETE plus
1,516PRUNED, with128unique attempted IDs in each study. Attempt count is not
unique effective-parameter count. The old1,152logged attempts and3,873.132801
seconds failed Carry work remain additional cost, not recovered checkpoints.
Carry Mode5is a separate first256attempt study, now complete.

Of28calendar origins,14have an actual learned decision, folds14--27. Every
fit has at least12actual matured origins. Thirteen learned paired valid/active
origins span397days;26paired valid/active origins span821days overall.
`SUPPORTED_DESCRIPTIVE_ONLY` is not a significance certificate. No CI was
registered or estimated. Regime/state annotations are NOT_SUPPLIED: calendar
year tables do not become independent-regime evidence.

## Fold Decisions And Missingness

All entries below use the same four-operand mask within each cohort:

```text
IS contribution = IS_anchor - IS_selected
Q = OOS_selected - OOS_anchor
R = (IS_anchor - OOS_anchor) - (IS_selected - OOS_selected)
R = IS contribution + Q
```

| Matched cohort | All calendar | Actual model-ready |
|---|---:|---:|
| Calendar / paired origins |28 /26|14 /13|
| Mean R |+0.298501|+0.597002|
| Mean IS contribution |+0.209061|+0.418121|
| Mean Q |+0.089440|+0.178881|
| Q helps / harms / ties |1 /0 /25|1 /0 /12|
| R positive / negative / zero |12 /1 /13|12 /1 /0|

About70.04% of matched mean R comes from the IS contribution,29.96% from Q.
All measured Q uplift is fold19, August2023: Q=2.325451, IS contribution0.472380,
R=2.797832. Fourteen parameter changes are not fourteen forward improvements.
Own-mask IS means (0.199892over28 or0.399784over14) must not be substituted
into the matched decomposition above. Independent arithmetic from the four
operands reproduces the stored means, maximum row residual1.776357e-15.

Missing pairs remain in the denominator:

- Fold8, September2022: anchor and selected forward are NO_VARIANCE; R/Q are
  null, not zero or unchanged. The fresh run advances beyond this old failure.
- Fold20, September2023: anchor forward is NO_VARIANCE, but selected forward
  is valid and negative, Sharpe-1.743516. R/Q still cannot be formed. Therefore
  zero observed *paired* Q harms does not establish no harmful outcomes across
  all28origins. No undefined outcome enters Ridge as a valid relative label.

On each policy's own mask, active positive-forward Sharpe is20/27overall and
13/14model-ready; native is20/26and13/13. These denominators differ. On the
common paired mask both have20/26positive overall and13/13model-ready.

| Calendar view | Paired count | Mean R | Mean Q | Active positive forward |
|---|---:|---:|---:|---:|
|2022|11|0|0|5/11|
|2023|11|+0.504585|+0.211405|11/12|
|2024January--April|4|+0.552649|0|4/4|

These dependent historical views mix fallback/learned decisions in2023.
The observed benefit is limited, concentrated and conditional on this public
sample. It is not broad forward superiority, a new default or live alpha proof.

## Original Continuous Accounts

Both Mode4accounts open with20,000quote units at2022-01-01UTC, with851daily
observations through2024-05-01. They use one original native account through
policy switches, not a concatenation of reset-capital diagnostic accounts.
The quote numeraire is USDT; no USDT/USD peg is inferred. Values below are
separate from equal-origin fold Sharpe differences and from TA's retained
full-calendar/preload Sharpe convention.

| Original account | Same-pool native | Active Ridge |
|---|---:|---:|
| Final NAV, quote |20,472.36239806|20,484.98134579|
| Total return |+2.361812%|+2.424907%|
| Daily raw Sharpe |8.23228190|8.30167513|
| Max drawdown |0.06123550%|0.06123550%|
| Original fill records |42|42|
| Quote fees |32.31743682|32.28525445|
| Quote funding received |501.07985488|513.42925024|
| Terminal perpetual lots | -1194| -1223|
| Terminal spot quantity |1.194|1.223|

Active ends12.61894773quote units above native. This is not an attribution that
fees or funding alone explain the difference. Native perpetual lot size is
0.001base; terminal spot backing and the matching short remain owned. Lifecycle
is OUTSTANDING_OR_CENSORED under mark-and-retain, not secretly flattened or
reported as closed campaigns. Independent diagnostic-window activity is not
the continuous account's42fills or a count of closed actions.

Prices and funding values are real retained source facts; publication/payment
timing, fees, execution opportunities, risk rules and credit assumptions retain
the declared hybrid profile. The small drawdown/high Sharpe does not certify
exchange-calibrated execution, liquidity, financing or live strategy returns.

## Accounting And Custody

Original-final versus replay and score/audit financial parity PASS. Each native
and applied account has an independent actual-fill wallet/perpetual/funding
oracle over851daily valuations; maximum absolute NAV error3.637978807091713e-12.
No debt/transfer/correction coverage is inferred from this bounded carry oracle.
Those contracts retain their separate literal/native witnesses.

Cold readback checks all83final compressed archive members and exact inventory;
the embedded result manifest predates its final `completed-report` chunk and
contains82members, as explicitly declared. All3,584attempted IDs/dispositions
are restored from typed trial chunks. All28original deployment parameter dicts
match the applied decision report, with `reconstructed=False`. This does not
rerun finance or claim a full-WFO recovery checkpoint.

Market identity remains
`c59c564f7583f42faf96b2211f85768883bebba843a8973b07eb42ca4c7dfbd7`,
custody`82d170a38fb1669db733cf5aee96f7a70dbfe16ec9b838661e04f4177dee371f`.
The unchanged1,656-member source manifest is
`42e8cfc4cf2a839aed2a691331595a06f0aaffbc52a465a27feda5ab59e056e7`.
Study-tree peak RSS is1,803,452,416bytes: search-time~0.5GiB is not the final
encoding/audit peak. Both remain within the approved2GiB guard; no matched
backend speedup is claimed.

All paths below are under `.maturin/q121-16-3/attempt-001/`:

| Retained artifact | SHA256 |
|---|---|
|`public-study-carry-mode4-03/receipt.json`|`000ee687392a15f4e661117e1463bc54bf03c87096489286545eb310ca7441b8`|
|`public-study-carry-mode4-v3/result.json`|`0ed812bb56def85fc65407d883fab93d8bf6782b3d5ac3f6a574cb345f61aac5`|
|`public-study-carry-mode4-v3/archive.json`|`7082dabdad9731d1d5f7ef6ad59505a6e02abd027279d9e3b3fb4877b0fd86fc`|

## Legacy Mode5 Control

`public-study-carry-mode5-03`PASS in1,556.122422seconds wrapper time,
1,552.059084seconds study body. Its256attempts are94COMPLETE/162PRUNED;
11post-search analysis rows are retained separately, not additional attempts.
Trial79, candidate
`01304d073244f1c559de46a21561e9b43a80da96d5afe121030c73a0417b8721`,
selects `funding_lookback=12, entry_bps=0.30000000000000004`. The registered
legacy `full_robust` selector chooses a medoid in a DBSCAN cluster of10;
the selected objective is6.742807794460598, not the highest raw study score.

The single full-development account starts2020-01-01, has1,582daily observations,
finalNAV24,782.32893725, total return23.91164469%, raw Sharpe6.74280779,
MDD0.26096467%,110actual fills, fees98.69039501and funding4,862.11037226quote
units. The terminal spot1.211and perpetual-1211lots remain owned. Independent
actual-fill oracle maximum NAV error is7.275957614183426e-12; original/replay
and score/audit parity PASS. This is not a gain attributed only to funding.

The manifest's28fold count denotes the comparison calendar, not28causal Mode5
optimizations: Mode5uses one full-sample global study. Its raw ledger ID is-1,
normalized to group0only in the attempted-budget summary. It is retrospective,
meta-off and not diagnostics-first financial calibration, independent OOS or
evidence of superiority over Mode4with a different account start/calendar.

All17final archive members pass compressed/raw canonical digest readback.
Study-tree peak RSS2,031,525,888bytes and child high-water2,090,426,368bytes
remain below2GiB, but close enough to retain as resource evidence, not a promise
of uniformly small memory. Final receipt SHA256
`b9672ad46e18f65a1a0d797c339c0855bc9c950520299101134c94e95153c005`,
resultSHA256`5d66dbc1a9ae7928b4a5193ceeb71773a129a38234b8fa88789e51b950ed0c2b`
and final archiveSHA256
`f9fc5c57763f608d2b3dba73be39705c8b121eb6c2c260aa2582f82329a9d935`.

## Remaining Gate

All four TA/Carry studies are complete. Final cold readback verifies199archive
members,7,680successful-study attempts and1,153additional old failed-run attempts;
no optimizer/account is rerun. Terminal queue host cleanupPASS checks149PIDs and
5,850protected files with0mismatch/busy owners and5,050,368bytes recovered.
Final static/documentation and post-readback host cleanup PASS. The
[phase disposition](phase_report.md) closes the bounded local scope, not every
guide/profile or final-package claim.
Shared decision-report continuous-account section is
NOT_SUPPLIED; account figures above come explicitly from `result.json`, not
from an invented populated report section. Future-mutation claims use the
named bounded witnesses in the exit map, not this read-only result review.
No private alpha, new dependency, source/runtime edit, build, CI or publication
is involved; active native staging stays until the queue is terminal.
