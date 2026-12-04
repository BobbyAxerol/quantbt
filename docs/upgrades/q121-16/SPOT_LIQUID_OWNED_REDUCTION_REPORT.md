# Native spot reduce-only inventory after base debt

The incumbent booked a reduce-only sale of two base funded entirely by
borrowing. It credited 309 quote through two recorded fills and ended with
zero base and principal of two. The modeled route credited 310 quote for
one two-lot fill. A second case began with two owned base, borrowed two and
owed one base in accrued interest. The old matcher still sold both units
and made settled liquid inventory negative by one. Both invalid recorded
books also restored from their original audited checkpoints.

The native matcher now limits a reduce-only sale to settled liquid inventory
and cash available to that order. The inventory calculation subtracts base
principal, interest and payables from available and reserved base. Locked
amounts and unsettled receipts stay outside this limit. Positive fees in
base draw down the same capacity. The same accounting applies to published
recorded fills, revised fills and fees, and audited checkpoint admission.

The modeled control sells one lot at 106 with quote 205 when only one unit
is eligible. With enough owned base it still sells two lots at 106 with
quote 310. The recorded control preserves fill 21 at 105 and refuses the
invalid late fill at 106 before posting cash or a fee. The valid recorded
case ends with quote 309, available base 3, principal 2 and accrued interest
1. Its historical checkpoint restores without replay and its operation,
cash, balance and reservation audit rows agree on cold readback.

The native depth control shows IOC consuming one price level when there is
only enough base for one fill and its fee. FOK consumes zero in that case.
With sufficient base, FOK posts two separate sales at 106 and 105
with their individual base fees. An invalid
fee revision leaves the original order and financial ledger intact.

R2, R4, R5 and R10 advance for this audited native spot route. General
margin, funding, cross-owner FX/hedge and outcome/restore remain OPEN.
Nautilus remains opt-in owned stop. Historical legacy and the original
incomplete Rust boundary retain their prior dispositions. OHLC and OLHC
are declared simulation paths. CI and release await approval.

Rust passes 1,035 tests. Source, installed wheel and the wheel rebuilt
from sdist each pass 141 native integration and 3,319 strict tests.
The three exact artifact roles each restore the valid checkpoint
and refuse both invalid ones. The installed wheel also passes 133
adjacent public matcher tests. The four source-window closeout controls
pass on each artifact. Build and test scratch were reclaimed.
