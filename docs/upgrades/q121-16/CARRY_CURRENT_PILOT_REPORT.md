# Current Carry - Eight Fixed Long-Window Controls

15November2026UTC. **PASS_EIGHT_FIXED_CURRENT_CARRY_CONTROLS_NOT_FULL_STUDY**.
All planned controls, source/artifact/input gates, three score/audit pairs,
five independent money oracles and host cleanup PASS. No optimizer was opened.
Authority: [admission](CARRY_CURRENT_PILOT_ADMISSION.md),
[16.7plan](../../../upgrade/implement.md#q121-16-7),
[owner completion contract](COMPLETION_EXECUTION_CONTRACT.md).
Full machine-readable[index](carry_current_pilot_result.json).

## What Was Actually Tested

The existing ETHUSDT1h pack contains37,968perpetual hours, with original spot
gaps and exact funding clocks preserved. Prepared original decimal facts and
the full market roundtrip losslessly before finance; all eight actual native
request projections match their frozen preparation. No download, native build,
dependency installation, P-TA/P-EXEC or completed-study rerun.

Use unchanged public committed-risk-v3 recipe:20,000USDT capital,2,000entry
budget, one-way fee0.0004, slippage0/no extra borrowing. Original risk/lifecycle,
730D rolling monthly calendar and financial daily-NAV scorer remain. Capacity,
availability/rules/execution are modeled, not venue-calibrated. Policies use
actual fills and retain residual inventory; no automatic terminal flattening.

| Fixed control | Period | Daily endpoints | Terminal NAV, USDT | Raw daily Sharpe | Original fills |
|---|---|---:|---:|---:|---:|
|lookback3/entry0bps, score AND audit |2020-01-02--2022-01-01 |730each |24,071.72465237 |9.162206 |54each |
|lookback30/entry1bps, score AND audit |same early IS |730each |23,789.23109536 |8.809551 |22each |
|lookback60/entry2bps, score AND audit |same early IS |730each |23,045.62929296 |8.179885 |20each |
|lookback30/entry1bps, late audit |2022-04-02--2024-04-01 |730 |20,301.60300171 |6.868237 |6 |
|lookback30/entry1bps, continuous audit |2022-01-01--2024-05-01 |851 |20,329.59911088 |6.697478 |8 |

The final row is **one native account over28sealed monthly policy windows**,
not a sum/concatenation of independent monthly NAV paths. The full padded market
index begins in2020; source labels correctly use actual economic policy clocks
beginning2022. All three score/audit pairs have identical original balances,
positions, realized PnL and complete daily NAV/return paths. Original score-case
JSON keeps its then-pending audit status; the final reconciliation supplies the
three completed pair dispositions without rewriting those original records.
Score/audit copies are the same economic paths for parity, not additional
independent statistical samples or separate OOS evidence.
All28continuous windows use the same fixed dictionary; adaptive selection and
mature meta learning are not tested by that control.

Native-request digests intentionally match across parameter variants with the
same tape/retention: Python policy parameters are separate. Case/params/provider
source and frozen preparation bind each execution; a native-request SHA alone
is **not** a strategy/result cache key or evidence of equal candidate behavior.

## Independent Accounting And Actual Work

The five audit controls independently reconcile original nonzero fills, decimal
fees, actual prior-position funding entitlement/payment, daily wallets, position
basis/realized PnL and NAV. Maximum daily NAV absolute error is
1.0913936421275139e-11USDT. Counts use1e-8USDT currency quantum.

| Audit | Funding, USDT | Fees, USDT | Terminal spot ETH / perp ETH |
|---|---:|---:|---|
|low |4,115.62165094 |53.91306857 |+0.606 /-0.606 |
|mid |3,805.90719095 |28.61532559 |+0.558 /-0.558 |
|high |3,057.64195964 |23.89466668 |0 /0 |
|late |308.31226531 |4.69922360 |+1.118 /-1.118 |
|continuous |333.32864063 |7.52190975 |0 /0 |

These are fixed technical/economic controls, not a new sampler/selector or ML
tournament. Funding dominates their reported PnL; fixed-quantity holdings can
change gross notional as prices move. High Sharpe here does not establish live
capacity, independent OOS, universal edge, adequate campaign support or a robust
selected dictionary. Fills are not silently renamed completed trades/campaigns.

| Control | User callbacks | Submitted commands | Committed nonzero fills | Execution FFI |
|---|---:|---:|---:|---:|
|low, each retention |2,946 |54 |54 |5,895 |
|mid, each retention |2,585 |22 |22 |5,173 |
|high, each retention |1,970 |20 |20 |3,943 |
|late audit |1,356 |6 |6 |2,717 |
|continuous audit |1,547 |8 |8 |3,111 |

Command submissions/FFI are cross-checked by a separate same-pass bridge observer;
fills agree with the original owner and independent audit. Each case has exactly
one account. Prebuilt fixed replays have no WFO strategy-generation dispatch;
that population is N/A/null, not fabricated0. Event-only scored bars are also
N/A/null, never730/851daily samples. Getters/close are excluded from execution FFI.

## Qualification, Costs And Forecast Limits

173current cold tests, architecture, exact staged wheel0.4.4/origin/capability,
input/request readback and14runtime receipts all PASS. Wheel SHA is
e18239bc0f8637ba60c0805f7254e8cc9b73f4c94570ca2149a44807e4145903.
No runtime failure or account retry occurred. Two pre-seal harness review gaps
were repaired/tested before any account: duplicate scope and missing attached
partial custody on callback failure. Original/failure custody keeps finite caps.

Preparation took92.897096s. IS execution-plus-full-capture took50.734946--52.861222s
per case; control commands including setup/checks took65.493598--74.120424s across
all eight. These are one-observation engineering controls, **not isolated native
latency or a speedup benchmark**. Full V2 packets and compatibility archives are
both retained; that deliberate pilot custody is not an efficient per-trial writer.

A hypothetical3584ISaccounts each using this identical full pilot capture would
consume50.51--52.63hours for IS alone. **This is not the intended study's ETA**:
native-only/short-forward costs and its lossless study-writer overhead are not
separated yet. Do not revive the old37,313.79s forecast or launch from that number.
The unchanged fresh Mode4 budget is3584proposal slots; a conservative account
roster is3584IS+504observer+28selected-forward+1public deployment+4requested
score/audit replays=4121, before unforeseen failed work. Proposals are not accounts;
the actual census can only come from the complete running lineage.

Commands used688.871641s, host cleanup3.059081s. Peak observed tree RSS904,413,184B,
scratch42,291,200B; retained82,534,400B at cleanup is within128MiB. Host checks
covered165PIDs/5,600protected files. Only two staged-native files and8,159pytest
files/four internal test symlinks were removed without following links. Observed
free-space increase42,283,008B; final free9,467,092,992B. Empty scratch parent4KiB
remains. All source/input/packets/logs/wheel/FAILs/env/offline dependencies kept;
the cleaned native target is not currently installed.

## Remaining Mandatory Work

Qualify the lossless full-study writer and phase-cost admission before the new
28x128Carry run; preserve RidgeV1/labels/undefined masks/full trial ledger.
Complete legacy original owners, Mode1regression/matched measurements and
reset/cancel/soak. Final source/artifacts/installed310records/96WPs/docs/privacy/
handoff remain16.8. These eight controls do not replace a mature meta study or
the still-required current full-public WFO return/clock proof.
