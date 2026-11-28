# Committed FX in native financial stream risk reports

Compare an isolated pair and a pooled cross pair on the same linear contract,
orders, price and liquidity clocks. Each pair starts with 218 and 47 native
settlement currency units and 10 reporting units on the short owner. The
owners open +4 and −1 lots at 100. Each fill pays a fee of one native unit.
The mark drops to 60 before the maintenance request at 9. The order arrives
at 11.

Keep the four original successful static books. Before the paired run, the
initial isolated comparison had insufficient opening cash for the short
position. Its order rejection remains in its original book.

Take a fresh-process checkpoint with the maintenance order pending. Use the
same original risk request with an updated report horizon. Compare current
FX of 1 with retained initial FX of 2 and a stale quote control. Authoritative
FX is available at 10 with declared receipt at 13. The actual exchange
dispatch must precede the arrival at 11. A change to the caller's frozen risk
policy or the requested price authority must refuse before advancing state.

The FX recovery keeps cross pool collateral at 153 against maintenance
150. Its delayed order refuses without a fill. Isolated still closes one
long lot at 60, pays fee one and realizes −40. The long keeps 176 foreign
cash, three lots and a residual maintenance deficit of 34. A stale quote
keeps collateral and deficit unavailable. Each restore must preserve the
complete caller packet, two inherited fills and exact suffix work.

Reuse the existing native stream, risk projection and financial ledgers.
Require the additive handshake capability for this report. Compare local
source, wheel and the wheel rebuilt from sdist. Read original terminals
without executing the matcher. Retain artifacts, original ledgers and
failed attempts through exact scratch cleanup. CI and release await approval.
