# Detached delivery of pending product payment receipts

The /118 artifact pair refused a detached V6 handoff when a product
payment was already booked and its client receipt was still pending.
The current Rust `recorded_orders` route imports the sealed receipt and
its exact native balance effects. The actual book opens from the prior
terminal balances. The separate received view starts before the pending
effects and applies them at the original client receive time. The native
clock schedules and delivers these receipts through the ordinary account
feedback path. The successor journal contains only its own financial work.

The import verifies the original scheduled dispatch, the payment and fee
postings, account and currency, and the entire pending population. The
successor binds the receipt seed to its root and checks the received book
against dispatched feedback at checkpoint restore. A further detached
handoff can carry the remaining undelivered receipts from the same origin.

| Actual control | Observed outcome |
| --- | --- |
| Two pending payment receipts, in isolated and pooled cross | The actions stay open through 39. The first closes at 40 with PnL 24. The second closes at 43 with PnL 8. Together they report PnL 32, fees 4, funding cost 4 and win rate 2/2. The successor has zero monetary operations in these cases. |
| Receipt with an original fee and two new debt facts | The native callback sees Available 127 at borrow receipt 36 and 126 at repayment receipt 37. The first inherited receipt reduces it to 123 at 40. The other account sees 102 until its receipt takes it to 108 at 43. Final PnL is 31 and fees are 5. The successor journal contains only `Borrow` and `Repay`. |
| Further handoff at 40 | Only the second receipt remains. The last owner delivers it at 43 and the combined report keeps the first completion at 40. |
| Both payment receipts at 40 | Native dispatch gives the two feedback events distinct sequence numbers. Both subsequent strategy callbacks observe the combined values, 124 and 108. |
| Changed timestamp or delta | A resealed but altered receive time or balance effect fails against the original dispatch or ledger. |
| Other pending order feedback | The existing full-state checkpoint path remains required for that handoff. |

The twelve focused controls are included in 78 passing tests on source, the
direct wheel and the wheel rebuilt from the sdist. Four current checkpoints
and one /118 checkpoint restore in a fresh process. The current checkpoints
reconcile received Available, Receivable and Payable through both margin
laws. A current core paired with the predecessor native wheel refuses the
new receipt seed through both adapter and native factory boundaries.

The Rust engine, product lifecycle and recorded-order suites pass 1,094
tests, with 12 ignored. Architecture and documentation link gates pass.
Cleanup confirms all 12 scratch roots were removed and verifies 1,916
retained hashes twice. Deduplicating the byte-identical core wheels
adds 2,371,584 bytes of measured free space. Historical custody remains
incomplete.

The two older tests that expected a refusal now verify the exact accepted
pending product receipt. Their predecessor artifacts retain the historical
refusal and proof. This qualification covers pending product payment receipt
effects with sealed V6 physical-account history. Other undelivered feedback
types, cross-owner fill correction, live imported product state, shared
strategy ownership and general execution and outcomes remain open.
Q121-16.7 and 16.8 remain open. Historical Rust boundary evidence remains
unavailable. Nautilus remains opt-in for owned stops. OHLC/OLHC remain
declared simulation paths. CI and release await approval.
[Structured result](imported_product_receipts_result.json)

The /120 successor advances booked funding and transfer feedback alongside
the product receipt contract. [Successor report](IMPORTED_CASH_RECEIPTS_REPORT.md).
