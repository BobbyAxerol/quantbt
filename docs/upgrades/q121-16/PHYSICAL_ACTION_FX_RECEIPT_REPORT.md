# Native physical action receipts with historical FX

The incumbent V6 refused the two-currency request before creating an owner.
The same native owner under the historical V2 action plan booked the exchange
facts. V2 kept both actions open at 32 and reported terminal time 35 for
both at the later observation. The original native client receipts were
different for those actions.

The new V6 report joins the native order and account-feedback dispatches
to each physical account. Multi-currency action statistics require the
original historical FX binding. Use the original request for native
replay and the complete original request tuple for a finalized stream.
The binding reads native audit and FX knowledge without changing the book.

Both owners start with reporting Available 100 and foreign Available 100.
Their qualified original foreign basis is 2. The corrected native fills
leave foreign cash 92 and 105 after three effective execution fees per
account. Each account converts its own foreign cash, at 3 for Alpha and
1 for Beta, and pays one reporting-currency conversion fee. The terminal
reporting cash is 375 and 204. Foreign balances are zero. The original
fee vintage remains in the journal. The six effective foreign fee units
use the rate 2 from their original monetary dispatches. Together with
conversion fees, the allocated reporting fees are 7 per action.

| Actual observation | Completed action receipts | Closed action net | Allocated fees | Win rate |
| --- | --- | ---: | ---: | ---: |
| 32 | Alpha at 32 | 75 | 7 | 100% |
| 35 | Alpha at 32, Beta at 33 | −21 | 14 | 50% |
| Scope [33, 35] at 35 | Beta at 33 | −96 | 7 | 0% |

The scoped baseline uses actual Available postings and committed FX strictly
before the starting boundary. For start 22 it uses the initial rate 2
and baseline 594. For start 23 it uses the rate 3 committed at 22 and
baseline 791. For start 27 it uses the rate 1 committed at 26 and
baseline 580. A stale initial FX at start 22 makes that interval
unavailable. The update at 22 becomes eligible for start 23.

Separate isolated and cross native streams resume after observations
17 and 32. The continuation applies the two actual conversion operations
once alongside the new committed prices and original coefficients. It
refuses a missing conversion source clock before changing the state.
The final continuation inherits eight fills and books zero new fills.
It delivers Beta's outstanding receipt at 33 and produces identical
action economics with the complete original input chain.

The scope remains ordinary recorded linear orders on disjoint physical
accounts, actual cash conversions and qualified historical FX. General
imported and package/cross-product action lineage, arbitrary native margin
and partial liquidity, and hedge liquidation remain OPEN.

## Local qualification and custody

Source, installed wheel and wheel rebuilt from sdist each pass 3,319 strict
regressions and 46 maintained native cases. The unchanged native wheel
has 1,035 verified Rust tests and 12 ignored. Cold readback checks 33
candidate and four original books, including 12 fresh restores and 84
inherited stream fill observations. It starts zero financial owners and
replays zero fills. Early disk admissions, an interrupted sdist
regression and two earlier smoke expectations remain recorded. Their
successors cover the same code and the admitted original operations.

Exact cleanup removed 37,391,536 logical bytes of scratch
and 24,923,788 logical bytes from inactive previous core
extractions. Original wheels, admitted books and the current installed
consumers remain available. The inherited custody gaps retain OPEN status.
