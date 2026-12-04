# Detached delivery of booked funding and transfer receipts

The `/119` artifact pair refused a detached V6 handoff when an already-booked
funding or transfer operation still had pending client feedback. The recorded
Rust owner now accepts those receipts under
`financial_imported_cash_receipts_v1` alongside product payment receipts.
The actual account opens on the sealed predecessor book. The native received
view withholds each pending balance effect until its original receive time.

The import checks the original dispatch, native cash postings, timing and
affected accounts. A transfer has two economic participants even when the
native feedback changes one account's balance. Both participants wait for
the same receipt before their respective action outcomes can close. Funding
uses its entitlement owner, including a zero-cash payment or a zero-delta
correction that generated an actual fee. Another detached owner can carry
the same outstanding receipts after partial delivery.

Both margin profiles exercise the same declared sequence in native counts.
The transfer uses 30 from A, settles 10 to B with a fee of 1 charged to A,
and returns the remaining 20. The table shows client knowledge at each
receipt. PnL includes the original funding, product payments and fees.

| Receive time | Native feedback | A Available | B Available | A Receivable |
| --- | --- | ---: | ---: | ---: |
| 33 | Initiate transfer | 96 | 104 | 30 |
| 34 | Settle transfer in part | 95 | 114 | 20 |
| 36 | Return outstanding transfer | 115 | 114 | 0 |
| 37 | Deliver B funding payment | 115 | 112 | 0 |
| 40 | Deliver A product payment | 113 | 112 | 0 |
| 43 | Deliver B product payment | 113 | 118 | 0 |
| 44 | Deliver A funding correction | 112 | 118 | 0 |

B closes at 43 with net PnL 8. A closes at 44 with net PnL 22. The final
outcome equals the uninterrupted owner, with total net PnL 30, fees 5,
funding cost 5 and win rate 2/2. The successor has zero monetary operations
and zero new fills. At a second handoff after partial transfer settlement,
both outcomes still share the return receipt. Separate controls reject an
altered receive time or transfer participant list.

The first local artifact also exposed an independent native bug. A funding
credit of 1 and fee of 1 in the same currency removed the receipt when the
net cash effect was zero. The corrected owner delivers one receipt at 40
with zero balance effects and retains both original operations. The four
controls exercise initial payments and corrections in both margin profiles.
One action stays open before 40. After restore, total PnL is 0, fees are 6,
funding cost is −1 and win rate is 1/2, including the original trade fees.

The foreign transfer control hands off before the initiation receipt at
21 and before the partial settlement receipt at 28. The successor restores
its opening checkpoint, delivers the settlement, and then processes the
new return and two actual spot conversions. The original capital fixing
converts 10 foreign units to 30 reporting units. Full and scoped outcomes
agree at total net PnL 580, fees 18 and win rate 2/2. Individual PnL is
269 and 311, with completion at 40 and 41. The successor journal has the
new return and two spot fills.

## Local qualification

The eleven focused cases are included in the same 97-case regression suite
on current source, the direct wheel and the wheel rebuilt from the sdist.
Both foreign transfer controls passed on all three targets too, for 99
passing cases per target.
The two core wheels have identical content. A separate installed process
restored six current checkpoints and one product-only `/119` checkpoint.
A current core paired with the older native wheel refused the pending cash
receipt seed through both the adapter and the native factory.
The Rust engine, product lifecycle and recorded-order suites passed 1,094
tests, with 12 ignored. The module ownership and import-boundary check passed.
Cleanup confirmed that all 23 temporary roots were removed and checked
2,005 retained hashes twice. Deduplicating the two identical wheel pairs
freed 4,751,360 bytes. Historical custody remains incomplete.

## Remaining scope

General outcomes and durable restore remain open, including pending order
feedback in detached imports, imported live products, cross-owner fill
correction and shared-account strategy/package ownership. Native general
margin, partial fills, async, FX and hedging remain open. The old Rust run
still lacks boundary evidence. Nautilus remains opt-in for owned stops.
OHLC/OLHC remain declared simulated paths. Q121-16.7 and 16.8 remain open.
CI and release await approval. [Structured result](imported_cash_receipts_result.json).

The /121 successor covers still-pending feedback from terminal orders.
[Successor report](IMPORTED_TERMINAL_ORDER_RECEIPTS_REPORT.md).
