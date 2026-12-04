# Imported native V6 transfer claims and shared receipts

The previous core rejected native transfer operations in the V6 action plan.
This prevented a successor owner from continuing an unsettled claim even
though native accounting supported transfer claims. The first implementation
also reproduced a second failure when a single receipt closed both actions
at the same native dispatch.

The updated core binds the successor's opening claim to the sender,
recipient, currency and remaining amount in the predecessor's native
audit. Each initiation, settlement and return reconciles its native
cash postings and capital flow. Both participating actions wait for the
actual client receipt. One receipt can belong to both actions and counts
once in the native pending-event census. When it closes multiple actions,
the report retains the native dispatch sequence and uses the declared
scope order to distinguish rows at that boundary.

| Clock | Native fact | Action disposition |
|---|---|---|
| 15 | Alpha initiates a transfer of 30 to Beta. The sender has a receivable and Beta has no new spendable cash. | Both actions retain the transfer obligation. |
| 22 | The successor credits 10 to Beta and reduces the claim to 20. | The remaining claim and settlement receipt are still pending. |
| 26 | The successor returns the remaining 20 to Alpha. The claim clears. | Both actions still wait for client receipts. |
| 28 | The actual client receives the settlement. | The return receipt still gates both actions. |
| 32 | The client receives the return. | Both actions enter the closed population. |

Final native cash is 98 for Alpha and 102 for Beta. The settled 10 is
capital moved between their action scopes. Their closed net PnL is +8
and −8, with 5 total fees and a 50% win rate. The results agree under
isolated gross and pooled cross gross margin. The latter retains 200
units of eligible pooled collateral.

Each tested margin law restores a checkpoint with 20 units of claim
remaining and the settlement receipt still pending. The fresh process
appends the authorized return and delivers receipts at 28 and 32 without
booking another fill. The 1 MiB caller state and original prefix are bound
to the checkpoint.

Source passed 39 affected tests. The direct wheel and sdist-derived wheel
each passed both margin cases. The core reuses the same native wheel and
checkpoint format. The two failed runs and the new test and build receipts
remain in the local evidence. All build and test scratch paths were absent
after host ownership and protected-hash checks.

The supported composition uses disjoint physical account scopes and
native fee-free transfer operations. Outstanding receipts at a detached
owner boundary still require full-state durable continuation. Shared
strategy/package ownership, other imported obligations and the wider
margin, partial, async, FX and hedge objective remain open. The older
Rust boundary lacks evidence. Nautilus remains opt-in for owned stops.
OHLC and OLHC are declared simulation paths. CI and release await approval.
[Structured result](imported_action_transfer_receipts_result.json)
