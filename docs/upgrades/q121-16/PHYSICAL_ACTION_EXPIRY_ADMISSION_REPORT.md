# Dedicated native linear expiry without order ingress

V6 previously refused the static endpoint before owner construction whenever
the order bundle carried an empty command and report roster. The original
endpoint accepts the economic tape with V2 and retains both physical
settlements. Its V2 outcome population uses the historical horizon rule.

The static V6 admitted request can now include a typed linear expiry with
both order rosters empty. The existing recorded gross authority supplies
native valuation and feedback. Incomplete ordinary order ingress still
fails validation. Both accounts can close on their own product and FX
receipts with zero submitted orders and zero matcher fills.

| Observation | Actual completed receipts | Net PnL | Fees | Funding cost | Win rate |
| --- | --- | ---: | ---: | ---: | ---: |
| 29 | Alpha 29, Beta pending | 135 | 1 | 18 | 100% |
| 35 | Alpha 29, Beta 33 | 39 | 2 | 18 | 50% |
| [33, 35] | Beta 33 | −96 | 1 | 0 | 0% |

At the official 105 fixing, the original four and one lots settle separately.
The actual claims are 20 and 5, with zero remaining. Alpha's revised funding
is −8 native counts. Both owners finish with zero foreign cash and positions
and reporting balances of 1,335 and 1,104. Beta's account receipt at 33
controls the late completion in both margin laws.

The original four pre-owner V6 refusals and four native V2 journals are
retained. The cold oracle reads 12 V6 books, compares every native journal
section and verifies each process-local owner against its own headers. It
starts zero new owners and replays zero fills. The original and candidate
books have matching monetary, time and ownership facts for both margin
laws. The independent literal outcome table uses the V6 actual receipts.

Source, wheel and wheel built from sdist each pass 70 maintained native
cases and 3,319 strict regressions. The exact Rust artifact retains its
1,035 passing tests and 12 ignored. The local producer and all exact
consumer extractions use cleaned scratch. The exact funded-product
receipt proof and the accounting for an expiry-only action with other
orders remain linked in the [full expiry report](PHYSICAL_ACTION_EXPIRY_RECEIPTS_REPORT.md).

Shared package actions, imported native lifetimes, general venue and hedge
execution and generalized durable authority remain OPEN. CI and release
await approval.

Scoped local scratch removal and the exact artifact checks passed.
