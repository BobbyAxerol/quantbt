# Actual Shared-Account APF Economics

## Decision And Scope

All five 730-day accounts PASS [independent financial qualification](JOINT_FIVE_LONG_ACCOUNT_REPORT.md).
On the frozen 2023 evaluation, all three registered contrasts return
`NO_MATERIAL_GAIN_WITHIN_SCOPE`. This does not establish that TA has no edge:
it establishes no material contribution at the tested small entry caps, modeled
execution/timing and whole-account hurdle. Keep the current baseline; no default
allocation or strategy is changed. Software/accounting correctness and investment
benefit are different conclusions.

This is retrospective real-price/rate evidence with modeled execution, rules,
FX availability, finite conversion and a USD/index-point TA variant. It is not
venue-calibrated, independent OOS, a broad alpha tournament or live-risk proof.
2022 is the retained design/history segment; this comparison fits no new APF
allocator. The original causal WFO anchor schedules remain source-bound inputs.

## Registered Paired Question

One account opens with 20,000 USDT and zero USD. No external capital is added.
Pcash and Pnew at each size have matched USD reserve/conversion. Carry entry
caps are 2,000/1,900/1,800 USDT. TA entry caps are only 100/200 USD inside the
1,000/2,000 USDT reserve allocations, not constant 5/10% gross TA exposure.
Fees and funding are already in native NAV and are not deducted again.

The 2023 evaluation has 365 paired daily intervals, including flat days, 45
complete eight-day blocks plus the retained remainder. Bootstrap: 16,384 draws,
seed 731, nonwrapping paired blocks, family nine (three metrics times three
contrasts), 95% family confidence; expected tail resolution 45.51 draws.
Primary materiality is 0.5 bps/day of full-account return. DD/ES noninferiority
margins remain +2/+0.2 percentage points respectively.

| Contrast | Delta mean (bps/day) | Family-adjusted mean CI (bps/day) | Delta daily DD (pp) | Delta loss ES (pp) |
|---|---:|---:|---:|---:|
| Pnew5 - Pcash5 | -0.000917 | [-0.069117, +0.074013] | +0.012735 | +0.003777 |
| Pnew10 - Pcash10 | -0.002152 | [-0.139290, +0.148444] | +0.025644 | +0.011462 |
| Pnew10 - P0 | -0.030285 | [-0.166789, +0.119392] | +0.078061 | +0.014314 |

All primary CIs lie inside the registered +/-0.5 bps/day band. That status is
not a risk-equivalence certificate: tail estimates worsen, and this inference
uses daily endpoint DD, not all intraperiod states. Intervals are conditional
on these fixed paths/procedures and the eight-day dependence assumption; they
do not cover refitted learning, longer regime dependence or search multiplicity
beyond the declared family. No best allocation is selected after outcomes.

## Annual And Whole Paths

Returns are percent; DD is maximum depth on UTC daily endpoints. Sharpe uses
the existing canonical daily account reducer, annualization 365 and ddof 1.

| Account | Whole return % | 2022 return % | 2023 return % | Whole daily DD % | 2023 daily Sharpe |
|---|---:|---:|---:|---:|---:|
| P0 | 1.073105 | 0.063486 | 1.008979 | 0.061235 | 12.728795 |
| Pcash5 | 1.021822 | 0.063885 | 0.957325 | 0.064168 | 10.963478 |
| Pnew5 | 0.915537 | -0.037999 | 0.953898 | 0.241715 | 7.227742 |
| Pcash10 | 0.970168 | 0.064303 | 0.905282 | 0.082561 | 8.043910 |
| Pnew10 | 0.749700 | -0.146128 | 0.897139 | 0.520808 | 3.791448 |

The high daily carry Sharpe reflects the sampled, mostly hedged/funding path
under this model; it is not independent alpha evidence or low intraday risk.
P0's retained-event whole DD is **2.185683%**, versus **0.061235%** on daily
closes. Event marks preserve the native ordering and individual price vintages;
they are not synchronized executable venue quotes. Their economic meaning must
not be conflated with daily endpoint statistics or exchange liquidation risk.

Pcash/Pnew have respectively three/nine invalid event valuations in 2023; their
full event-mark whole/2023 DD remains **UNAVAILABLE**, not interpolated. All 730
daily endpoints are valid. On complete 2022 event windows, DD is Pcash5 2.078854%,
Pnew5 2.237483%, Pcash10 1.970396%, Pnew10 2.305754%. These windows are not whole-
period event-risk certificates. Open terminal inventory is marked, never forced
flat to improve the result.

## Calendar Consistency

Quarter returns in percent. These are fixed calendar strata, not a fitted
market-regime model, and their durations/support remain in the canonical tables.

| Quarter | P0 | Pcash5 | Pnew5 | Pcash10 | Pnew10 |
|---|---:|---:|---:|---:|---:|
| 2022-Q1 | 0.038567 | 0.036155 | 0.113236 | 0.033754 | 0.183302 |
| 2022-Q2 | -0.007508 | 0.001365 | -0.059620 | 0.010272 | -0.114030 |
| 2022-Q3 | 0.015757 | 0.007370 | -0.027840 | -0.001031 | -0.070944 |
| 2022-Q4 | 0.016661 | 0.018984 | -0.063677 | 0.021296 | -0.144200 |
| 2023-Q1 | 0.273444 | 0.255894 | 0.322583 | 0.238163 | 0.371616 |
| 2023-Q2 | 0.190474 | 0.183375 | 0.171237 | 0.176147 | 0.152024 |
| 2023-Q3 | 0.121288 | 0.113492 | 0.115740 | 0.105613 | 0.109855 |
| 2023-Q4 | 0.420225 | 0.401373 | 0.341131 | 0.382510 | 0.260848 |

TA helps in Q1 of both years but does not improve matched-reserve outcomes
consistently across subsequent quarters. In 2022 Pnew5 has four positive/eight
negative months, against six/six for Pcash5. In 2023 both have eleven positive/
one negative month; Pnew10 has ten/two against Pcash10 eleven/one. P0 has seven
positive/four negative/one flat month in 2022 and eleven/zero/one in 2023.
Do not turn these post-outcome descriptions into a new regime switch rule.

## Activity, Exposure And Costs

All accounts have 21 spot and 21 perp original fills. Each Pnew adds 576 TA
fills, not 576 independent campaigns. Closed-campaign attribution is not inferred
from fill count. Actual spot/perp funding and fees are identical between each
matched Pcash/Pnew pair, supporting separation of the added TA path from carry
budget dilution in this particular run; it does not certify saturated capital
or liquidity capacity.

| Account | Funding net USDT | Fill fees USDT | Additional TA fill fees USD | Active endpoints 2022/2023 | Mean gross/NAV 2023 |
|---|---:|---:|---:|---:|---:|
| P0 | 247.45782474 | 32.31743682 | 0 | 212 / 332 | 0.231643 |
| Pcash5 | 235.10792001 | 30.71207871 | 0 | 212 / 332 | 0.220148 |
| Pnew5 | 235.10792001 | 30.71207871 | 22.83485878 | 280 / 335 | 0.221315 |
| Pcash10 | 222.66287434 | 29.08441490 | 0 | 212 / 332 | 0.208533 |
| Pnew10 | 222.66287434 | 29.08441490 | 45.87746585 | 280 / 335 | 0.210878 |

Funding amounts join 2,191 source-identified payment/correction records,
including zero-amount boundaries. Net is received minus paid. Currency fees
are not added across USD/USDT or converted using terminal FX. Exposure is
actual quantity times available mark/FX: gross sums absolute spot/perp/TA
notionals in USDT, not unrealized PnL. The gross ratio excludes USD cash FX
exposure and is not total account risk, margin leverage or buying power.
Endpoint activity is not time-weighted exposure and does not count flat-ended
intraday round trips. TA is nonflat at 140/365 daily endpoints in 2022 and
78/365 in 2023.
The small full-account contribution and relatively visible extra fee/tail cost
do not justify claiming general TA inefficacy at another sizing policy.

## Dependence And Missing Evidence

The corrected auxiliary table explicitly orders reference first. It reuses
canonical returns and exact activity/log inputs; the original orientation
document is retained as superseded, not overwritten. Baseline-conditioned tail
and signed lag interpretation use the corrected reference, while the symmetric
correlations and all primary paired CIs are unchanged.

| Reference -> candidate | Pearson simple | Spearman | Both-active endpoints | Both-active Pearson |
|---|---:|---:|---:|---:|
| Pcash5 -> Pnew5 | 0.646772 | 0.687004 | 332 | 0.641589 |
| Pcash10 -> Pnew10 | 0.521477 | 0.565856 | 332 | 0.522714 |
| P0 -> Pnew10 | 0.205090 | 0.384424 | 332 | 0.193417 |

These compare shared-account paths, not isolated independent alpha legs. Lower
correlation alone does not imply a useful diversifier: the registered contribution
is near zero and tail losses worsen. All finite-sample tail, rolling and lag
outputs/supports are preserved. Continuous-return MI is unavailable because no
bins were registered; exact binary activity MI is separately available. No new
factor fit or training-vintage claim is made. R/Q/meta-decay is not a metric of
this five-account experiment; its WFO evidence remains separately scoped.

## Evidence, Verification And Next Action

The canonical result ID is
`e082af0470067b53d050089e65f720b6ae32e5fd439e8d0754f6c8f72cae641d`.
Full canonical/calendar/footprint/dependence documents, including masks, episode
rows and every monthly metric, are lossless under
`.maturin/q121-16-6/attempt-001/joint-economics-01/analysis`.
Corrected dependence and 10,264-byte public summary are under
`joint-economics-02`; the latter stays below the unchanged 2 MiB public cap.
Private full canonical JSON is 10,961,963 bytes in the existing explicit derived
chunk codec, not represented as a flat public summary. Public supplied-provenance
`execution_verified=false` is retained; native accounting qualification is the
separate financial certificate, not forged into APF service metadata.

Source: 26 fresh tests plus five additional orientation/activity controls,
31 distinct current PASS, both architecture gates PASS. Three raw source/
cold commands take 210.669723166 seconds; successor commands 10.033600075 seconds.
The main analysis uses 113.363597902 seconds and peak RSS 352,002,048 bytes.
No finance, bootstrap, normalization or account is rerun by the successor.
Host cleanups check 162/147 PIDs and 4,991/5,042 protected files; combined retained
6,156,288 bytes, only empty pytest roots removed. Observed free deltas are
-12,288/-4,096 bytes, not claimed savings. All original/failed financial packets,
source preimages, artifacts and the superseded auxiliary report remain.

Keep baseline allocation and existing defaults. Next close actual joint and
populated-WFO numeric artist/export witnesses plus remaining domain presets;
then finish Q121-16.7 telemetry/performance/Carry and Q121-16.8 qualification.
Neither economics results nor this source-only service proof closes release.
