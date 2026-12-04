# Detached handoff of working recorded orders

The `/121` artifact pair refused four handoffs with an accepted working
reduce-only order. The controls cut before cancel submission and while
cancel was scheduled, under isolated and pooled cross. The current V6
`recorded_reports` owner carries the native lifecycle, original reservation
IDs and resources, order priority, received report context and pending
cancel, amend and GTD expiry on their original schedule. The capability
is `financial_imported_working_orders_v1`.

An intermediate wheel treated an inherited reservation ID as an external
ID. The final native input check authorizes opening reservations only when
their rows exactly match the sealed predecessor, including account, task,
currency and count. External financial operations retain the ordinary ID
checks. The owner verifies the same reservation rows again when installing
the restored orders.

| Control | Observed accounting and execution |
| --- | --- |
| Partial fill then cancel, isolated and pooled cross | Order 10 has one filled and one working lot at the cut. Cancel becomes effective at 11. Both successors retain the same reserve and report the same received quantities, cash and lots as uninterrupted execution. |
| Pending amend in both margin modes | The original amend arrives and the revised fill closes Alpha at 17. Beta closes at 31. |
| Second detached cut after the cancel | Order 10 is terminal at the second cut. The owner retains order 20 and receives the delayed report at the original time. |
| Pending GTD expiry | The original expiry at 11 retires the order and releases its reserve. |
| Changed resource count, task or omitted reserve | Admission is rejected before the new owner runs. |

For the cancel controls, the final ledger records new position-fill
operations 220 and 255 and has zero remaining reservations. Alpha and Beta
close at receive times 34 and 31. Their combined native-count PnL is 6,
fees are 6 and the closed-action win rate is 1/2. Inherited economic
operations stay with the original owner. The client receive clock still
publishes the predecessor's delayed execution details.

## Local qualification

The same 149 tests passed on source, the direct wheel and the wheel
rebuilt from the sdist. This roster includes all 11 focused controls. Fresh
installed processes restored 5 checkpoints, including the prior
`/121` checkpoint. The current core paired with the `/121` native wheel
refused the working-order packet through the adapter and the native factory.
The Rust engine, product lifecycle and recorded-order suites passed 1,094
tests, with 12 ignored. The module ownership and import-boundary gate
passed.

Cleanup confirmed 15 temporary roots absent,
verified 1,949 retained hashes before and
after cleanup and recovered 2,379,776 bytes by
linking the byte-identical core wheels. Inherited historical custody
remains incomplete.

## Scope

The detached packet covers bounded accepted working reduce-only position
orders in incremental report mode, under the same recorded order profile
and instrument definitions. Arbitrary venue queues, live products,
cross-owner fill correction, shared-account strategy/package attribution
and general outcome, restore, native margin, partial liquidity, async,
FX and hedge remain open. The historical Rust run still lacks boundary
evidence. Nautilus remains opt-in for owned stops. OHLC/OLHC remain declared
simulation paths. Q121-16.7 and 16.8 remain open. CI and release await
approval. [Structured result](imported_working_order_handoff_result.json).

[Detached correction successor](IMPORTED_MODELED_CORRECTION_REPORT.md).
