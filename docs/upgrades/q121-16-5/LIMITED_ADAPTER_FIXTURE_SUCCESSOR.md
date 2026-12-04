# Pure Control-Budget Successor

The first sealed command retained 88 PASS /3 FAIL (91 cases,9 subtests). All
three failures concern the same synthetic helper: price100 ticks represents
1 USDT under the market grid, so its50-USDT budget correctly exceeds the
10-ETH/order limit and blocks the command. The tests expected an admitted
command and were inconsistent with their own units. No financial/native call
or normalized-source decode occurred.

Correct only this helper budget to1 USDT. Do NOT change the frozen W0/W1
budgets, source prices, lots, fee, account, modeled rules or K01/K02 goldens.
The initial source versions, JUnit, logs, entry and FAIL receipt stay intact.
The successor is a changed-control verification, not an unchanged retry.

Use exclusive `limited-adapter-02` retained/scratch roots next to01, one
attempt each for tests then preparation only if tests PASS. Charge the prior
62.19764302310068 seconds into the unchanged600-second pure budget;16MiB new
retention cap applies to both rounds combined. Only the controller's explicit
successor custody and this one test budget change old executable pins; preserve
their original source bytes and verify every other old pin unchanged.

Both registered scratch roots require host-verified cleanup. No native import,
restore, account, HTTP/build, pilot retry, cap increase or16.6 is authorized.
