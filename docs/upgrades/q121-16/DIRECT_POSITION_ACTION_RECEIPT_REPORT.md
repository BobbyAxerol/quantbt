# Native V6 action receipt for a direct position reduction

The previous V6 reducer left a physical action open after a direct audited
position reduction had closed the inventory and the native client received
the actual account report. The native cash and position were already
correct. The isolated control reproduced the missing completion at time 20.

V6 now joins the original direct position fill to its native position posting,
the actual exchange dispatch and the delivered account receipt. A posting must
match the original owner, instrument, source and clocks. The signed change
must reduce existing inventory for the fill to supply exit authority. Opening
fills supply no exit authority. Positions, debt and pending receipts continue
to block completion.

The control opens two long lots in Alpha and one short lot in Beta. Alpha
reduces one lot at 110 and one at 90, paying three units of fees for net PnL
−3. Beta exits the short at 95 and pays three units of fees for net PnL +2.
The final available balances are 97 and 102 with both positions flat and zero
reserves. Isolated gross margin retains collateral per account. Pooled cross
gross margin reports 199 for the pool and retains both physical owners.

| Observation horizon | Closed actions | Closed PnL | Allocated fees | Win rate |
|---|---:|---:|---:|---:|
| 15, both final exit receipts pending | 0 | 0 | 0 | Undefined |
| 20, Alpha's account receipt delivered | 1 | −3 | 3 | 0% |
| 35, both receipts delivered | 2 | −1 | 6 | 50% |

Two durable checkpoints produced by the previous installed core preserve
the original postings and 1 MiB of caller state. A fresh process using the
current installed core delivers receipts at 20 and 31 with zero new fills.
Direct position exit authority participates in the reporting identity when
present. The current core reuses the exact previous native artifact and
checkpoint format.

Source passed 72 affected tests. The direct wheel and the wheel built from
sdist passed all eight new controls each. The first restore fixture asked for
closed outcomes before explicit finalization. Its successor checks the prior
native book and pending receipt, then reports outcomes after finalization.
The first cold capture stopped because its total packet allowance counted
only the caller bytes. Both failure receipts are retained. Every scratch
path is absent after host ownership and protected-hash checks.

General shared strategy/package ownership and arbitrary imported,
partial, asynchronous, FX and hedge compositions remain open. The historical
Rust boundary still lacks evidence. Nautilus remains opt-in for owned stops.
OHLC and OLHC are declared simulation paths. CI and release await approval.
[Structured result](direct_position_action_receipt_result.json)
