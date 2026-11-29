# Recorded partial exit and owned cancellation in native V6

The V6 physical-action validator previously refused every cancellation before
creating the native owner. Eight retained V2 controls had actual matching,
order state, margin, cash, fees and feedback for the same tape. The V6 route
now admits a scheduled cancellation of a declared reduce-only order whose
client submission precedes the cancellation. The order ID selects its actual
physical owner. The original native execution and receipt frontier supply the
cancellation outcome and client arrival time.

Alpha reduces two lots through two separate order fills. Its first order
sells one at 110 with fee 2. One lot remains working when the cancellation is
pending at 10. The exchange applies the cancellation at 11. Its feedback is
received at 17. A second order sells the last lot at 107 with fee 1 and the
client receives it at 34. Beta sells its lot at 95 with fee 3 and receives its
feedback at 31. Both accounts start at 100 and enter at 100. The final cash
amounts are 114 and 92. Isolated and pooled cross reconcile the same fills and
account journals to their own native risk profiles.

| Observation | Completed actions | Net PnL | Fees | Win rate |
| --- | --- | ---: | ---: | ---: |
| 10 and 11 | None | 0 | 0 | Undefined |
| 31 | Beta | −8 | 3 | 0% |
| 35 | Beta and Alpha | +6 | 6 | 50% |
| [34, 35] | Alpha | +14 | 3 | 100% |

A separate control uses a real account exit after the partial fill. With
inventory flat and the order terminal at 16, the action has only its
undelivered cancel feedback pending. It closes at 17, when that receipt
arrives. The before-owner guard rejects a cancel with an unknown order ID
or a submit at the same client instant. The original native lifecycle rejects
a fill submitted after the order is canceled, preserving the earlier two
order fills and omitting any posting for the rejected fill.

Fresh restores preserve the queued cancellation at 10 and the pending
client feedback. The final append at 35 delivers receipt 34 with zero new
fills. Six separate restore processes verify the original 1 MiB caller
payload. Cold readback checks 24 current static books, eight original
static books, two stopped original books and eight checkpointed books. It
starts zero financial owners and replays zero fills.

The maintained suite passes 98 cases per source, installed wheel and wheel
built from sdist. The strict suite passes 3,319 cases per target. The exact
native artifact carries 1,035 prior Rust passes and 12 ignores. Local build
and test scratch is reclaimed. CI and release await approval.

The admitted contract covers the recorded reduce-only order and its owned
cancel. Arbitrary amended orders, external venue business responses, shared
package authority, general liquidity and generalized margin or hedge
execution remain OPEN.

Scoped local scratch removal and the exact artifact checks passed.
