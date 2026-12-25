# Execution Review Fixes

An independent review compared the execution routes with hand-computed fills, cash and margin. This page lists what changed for users, which runs to repeat and what is still limited. No default endpoint, schedule or option changed.

## Repeat these runs

| If a run has | Old result | Now | Details |
|---|---|---|---|
| a maker rebate on a resting order and other orders near the cash limit | the unpaid rebate could fund another order | the rebate counts after its fill | [test](../../../tests/q12116/test_pending_maker_rebate.py) |
| an imported prefix whose successor reuses an ID | accepted | refused | [rule](migration.md#spent-identities-across-an-imported-prefix) |
| `%_equity` sizing with `alloc_per_trade` above 1 on the Rust route | 50 meant 50 times equity | 50 means 50%, and 2 means 2%, not twice equity | [contract](../../contracts/pct_equity_transition_v1.md) |
| packages with one start clock, not sorted by ID | tuple order | `package_id` order | [rule](migration.md#package-priority-at-one-start-clock) |
| an order, package or package recovery within one unit of a margin limit | decided by float rounding | decided at one currency unit | [rule](migration.md#margin-decisions-at-one-currency-unit) |
| an account above about 10^7 units of money at 8 decimals (10^9 at 6) and an order at the margin limit | one missing unit was accepted | exact; refused by name if an averaged price or a venue profile cannot show the unit | [rule](migration.md#margin-decisions-at-one-currency-unit) |
| an addition while a reduce-only close is working | the close could be cancelled at its first fill | the addition funds the difference or is refused | [rule](migration.md#additions-after-an-accepted-close) |
| a bracket or trailing exit after another order closed its lots | could sell a newer position | closes only its own remaining lots | [rule](migration.md#protection-after-an-outside-close) |
| a stop that triggers in a market halt | could spend all actions and stay open | goes out at the first reopened book its actor sees and fills as far as that book allows | [rule](../q121-10/oco_bracket_profiles.md#when-the-market-is-halted) |
| an exit the instrument rules refuse: price band, size limits, or a market exit without an upper band | repeated until the budget or the clock ran out | not repeated until its price, size or definition changes the answer; a refused stop with no other exit ends the task and the position stays open | [rule](../q121-10/oco_bracket_profiles.md#rejections-that-repeat-in-active-protection) |
| a price that arrives before `starts_at` and is already through the stop | waited for the next price | a Native mandate exits with the entry fill, a Client after the fill report and its submit delay | [test](../../../tests/q12116/test_price_known_before_start.py) |
| own orders that cross with no outside quote | rested, or reported no liquidity | `STP_CANCEL_TAKER` | [rule](migration.md#self-trade-prevention-without-an-outside-quote) |
| a buy and two sells that arrive in one nanosecond | a funded sell could be cancelled | kept | [test](../../../tests/q12116/test_transient_close_reservation.py) |
| a bracket or trailing mandate with the synthetic depth STP bundle | every exit refused | refused before the first event | [rule](../q121-10/oco_bracket_profiles.md#when-the-market-is-halted) |

Win rate on the V4 and V5 chronological routes could count a breakeven trade with several exits as a win or a loss. Cash was right. [Rule and example](../../metrics/PUBLIC_REPORTING.md#automatic-closed-position-outcomes).

Two report readers were too strict; the runs themselves were right. V6 now links a recorded fill by its operation. Closed trades can be read for accounts above about 8 million units.

## Example: who owns the lots

A trailing mandate buys 5 at 100. At t6 another order sells 5, and at t8 a third order buys 7. The trailing price is hit at t12.

- Before: the exit sold 5 of the 7 new lots.
- Now: a Native mandate sends nothing. A Client mandate sends its exit once, reads `PROTECTED_LOTS_CLOSED` and stops. The position stays 7.

Do not read an open position as a protected one. Check the task's `actor_known_status`, `reason` and `known_exit_committed_lots`, and give the new position its own mandate. `known_working_count` counts entries only. A Client that never heard of the outside close can still show `known_open_protection_lots` of 5. [Runnable test](../../../tests/q12116/test_protection_owned_lots.py).

## Limits that remain

- **Equity equal to maintenance margin.** `fill_replay` and the bar engines liquidate at equality. The native account with a configured margin ratio holds at equality and acts on a shortage. The Binance and OKX profiles keep their own thresholds. Do not compare the routes at exact equality.
- **Native maintenance trigger.** It still ignores a shortage up to `1e-8 + 1e-12·x`. Only order and package decisions use the one-unit rule.
- **A Client that missed a partial outside close.** Its exit can ask for too many lots and be refused while another exit rests. [Details](../q121-10/oco_bracket_profiles.md#rejections-that-repeat-in-active-protection).
- **A resting reduce-only order for the whole position.** An ordinary sell of the same position is then refused with `pending reduce-only completion requires path-dependent sizing`, even to close it. Cancel or shrink the resting order first.
- **Refusals that can clear, at zero latency.** A budget above 22 can end the run with `generated order causal batch`. Raise `CarryBundle.max_microstep` or lower `maximum_actions`.
- **Tick grid after a definition change.** A Client rounds its orders to the new grid from the time the venue applies it, not from the time it hears of it. Its choice of whether to send again does use the receipt time.
- **Frequent definition changes.** Each definition that changes any rule lets a refused exit be sent once more, even if the changed rule is another one. Leave room in `maximum_actions` so the stop still has an action. A definition that repeats the rules costs nothing.
- **Shared net positions.** Two mandates on one side share one position. An outside close is not assigned to one of them.
- **Spot.** Balances have no owner, so an outside sale does not end a spot mandate's right.

## Capability

Pair core and native wheels that both advertise `financial_imported_spent_identities_v1`. Packets with an ended protection right use the names `QBTFR001` to `QBTFR003`; older wheels refuse them. Other packets keep their layout. An older wheel also refuses a packet that contains a new reason, such as `REFUSED_CHILD_REMAINDER`, `PROTECTED_LOTS_CLOSED` or the margin resolution reason. Packets from older wheels restore, with the limit described under [protection after an outside close](migration.md#protection-after-an-outside-close).
