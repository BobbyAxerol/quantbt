# Account-Position Close-All Public Qualification

22 November 2026 UTC, baseline `f48224e`. Approved P2/P3 in Q121-16.7.
**15 named public controls and complete cold reconciliation PASS**, from 16
attempted native financial invocations including one retained ingress rejection.
No completed account rerun, optimizer, study, build, network, CI or release.
[Original admission](CLOSE_ALL_PUBLIC_ADMISSION.md) and
[bounded source-sequence successor](CLOSE_ALL_PUBLIC_SEQUENCE_SUCCESSOR.md).

## Implemented And Exercised

Existing static `event_driven(input_mode="orders", backend="rust",
accounting_backend="native_currency_v1").simulate(financial_request=...)`;
explicit quantity-free bundle V2 and whole-net-position mandate. Exact wheel
`4c5153b6cbd0f124fe08d68b4f0fc24b79a29789749566ac07b4c080a5b7b27f`,
ELF `b57b4a78282d4c562c124f259ec5c7550cd67c5973a4d837ca5d743a0aea8a0b`;
Native 0.4.4 / API 0.4 / ABI 0.5, the 26-capability handshake and source SDK
origin are verified. The preceding [1,261 Rust tests](CLOSE_ALL_NATIVE_REPORT.md)
remain separate native evidence, not an additional 1,261 public accounts.

Added an opt-in `account_position_close_all` section to official `full_report`
and `show_metrics`, directly from the detached native getter. It does not trust
mutable metadata for quantity, derive PnL or infer action completion. Legacy
reports without this feature keep their original keys. The two-line reporting
addition and four reusable tests do not change native execution or accounting.

**103 current source/cold/report tests PASS**, including wrong opening inventory,
fees, trigger clocks/IDs, altered metadata/state, omitted detail and source
sequence negatives; architecturePASS. Actual native output is saved in full
before adapter/report/oracle assertions. Every control checks official report /
printed JSON equality, detached nested getter mutations and preservation after
public wrapper references are released. Cold reconstruction creates no account.

## Literal Accounting Results

Independent accounts start with 20,000 USDT. Currency quantum is 0.01,
contract/tick quantum and multiplier are 1. Mark is 100; reporting uses the same
currency, not an assumed USD/stablecoin peg. Fees are 0.01 USDT per actual lot.
Prices/liquidity and IM 10% / MM 5% are
explicit modeled inputs, not venue calibration. Wallet equals NAV here because
remaining inventory has basis equal to the declared mark.

Trigger observations are separate declared inputs from the fixed valuation /
risk-preflight frames. The mark-trigger case ends flat; these controls do not
certify a live synchronized margin-price path or liquidation under price shocks.

|Control|Wallet / NAV USDT|Terminal Lots|Native Task Disposition|
|---|---:|---:|---|
|C01 opening 2 + BUY 3, actual 5 at trigger, SELL 5 @ 95|19,974.92|0|Filled 5; fee 0.08 |
|C02 short 5, mark TP, BUY 5 @ 89|20,054.95|0|Filled 5; fee 0.05 |
|C03R1 partial SELL 2 @ 94, later liquidity|19,987.98|3|Canceled; filled 2 / remainder 3; fee 0.02 |
|C04 same-time addition after trigger|19,974.92|3|Filled latched 5; later 3 not included; fee 0.08 |
|C05 flat at trigger|20,000.00|0|NoOppositePosition; no child/fee |
|C06 SELL against short 5|20,000.00|-5|NoOppositePosition; no child/fee |
|C07 no immediate liquidity|20,000.00|5|Canceled; fill 0 / remainder 5, no retry/fee |
|C08 pre-arm cross / deadline cross|20,000.00|5|Expired; no latch/child/fee |
|C09 unrelated working/cancel-pending exit|20,000.00|5|Rejected competing commitment; no Close-All child |
|C10/C11 prefix with changed future inputs|19,999.97 each|5 each|Scheduled; no future latch; fee 0.03 each |
|C12 score / C13 compact|19,974.92 each|0 each|Same C01 account/state; audit detail omitted |
|C14 minimum 6 versus actual 5|20,000.00|5|Rejected QUANTITY_MINIMUM; latch 5 / remainder 5 |
|C15 newly registered fixed-lot reference|19,974.92|0|No Close-All task; ordinary reduce-only close |

C01 demonstrates native quantity 5 despite opening inventory 2. C04 is deliberately
**not flat despite task Filled**: quantity is latched at trigger, not continuously
expanded to cover later additions. C03R1 demonstrates that trigger/partial fill /
canceled remainder is not complete position closure. C09 never borrows inventory
already committed to an unrelated pending exit. C14 never clips or enlarges a
five-lot mandate to satisfy a six-lot minimum. These distinctions appear as data
in the official report, not an inferred success flag from terminal equity.

## Scope Of Reconciliation

All actual cash buckets, opening lots/basis/realized counts, terminal native
positions and wallet/NAV reconcile. Audit profiles additionally join actual
fills to position postings and once-only fees by operation/report identity.
There are 10 retained audit fill rows and 14 aggregate original fills across the
independent controls; the four omitted rows belong to score/compact and are not
fabricated. Reduced-retention fill/fee/journal support is explicitly
`OMITTED_BY_RETENTION`; retained balances/positions/order aggregates/state agree.
Gross fee-volume tracking is `NOT_CONFIGURED`, not a fabricated zero witness.

Future mutation preserves exact prefix commands, account buffers and task
state. Audit/score/compact preserve aggregate economics and exact native task
state. The fixed-lot reference preserves account economics only on this matched
expressible fixture; it is not proof a static quantity can replace Close-All on
arbitrary paths. High policy/mandate uint64 and task `9007199254740993` IDs remain
exact, without floating conversion. No Sharpe, completed-action win rate or
alpha profitability is inferred from these tiny fixtures.

Observed maxima: 115 native arrays, 37,002 B complete native header and 2,099 B
official financial JSON, within unchanged 256-array / 256 KiB header / 4 MiB
packet and 256 KiB JSON
caps. These are actual captured sizes, not universal static/error upper bounds.

## Retained Failure And Limits

Original C03 was rejected by the native causal clock because source sequence 21
at time 20 preceded sequence 100 at time 10. Its request/debit/error/log remain and no
financial result, zero outcome or PASS is assigned. Only that sequence changed
to 101 in C03R1 after prospective registration; C01/C02 were not rerun. A subsequent
pure decorator still named original C03; 81 PASS / 1 FAIL was retained, then the
decorator was corrected to the sealed roster. Current 103 PASS is not a sum of
historical repeated nodes. All 16 financial invocations and failed/source costs
are charged. No margin, accounting, price, fee or execution rule was relaxed.

This qualifies the declared synthetic static native-currency net/cross,
positive-linear last/mark whole-position subset. It does not certify venue
queue/latency/hedge/isolated/liveOMS, Close-All feedback/family/WFO, campaign
ownership or completed-action PnL. Other accepted data/fidelity limits remain.
Generic/financial/async action authority, final lifecycle matrix, R04 lineage,
matched R05 costs, other 16.7 owners and 16.8 artifact/installed/privacy/docs gates
remain required. No whole-phase or release claim.

[Result index](close_all_public_result.json) and
[cleanup](../../maintenance/Q121_16_7_CLOSE_ALL_PUBLIC_CLEANUP.md) require terminal
two-pass inherited hash/host PID-FD-maps custody, exact inactive scratch cleanup
and a local commit. Full outputs, original FAILs and private/offline resources
are retained.
