# Funded native recorded spot reductions and restore

The incumbent accepted a late recorded spot reduce-only sale after another
trade had sold the last unit of base. It credited the quote proceeds and
stored negative one unit of base. The retained comparison had one unit
remaining and accepted the same sale at its original price and clocks.

The native journal now binds an original recorded spot reduction to the
account's available base and the reservation of the order being executed.
The base debit includes positive fees charged in base. A sell can use its
own reservation. Base held by an unrelated order stays with that order.
The failure is detected before the new sale, its proceeds or its fees post.

| Source case | Native ledger result |
| --- | --- |
| One base remains when the late report arrives | Fill at 106, economic time 10, available time 15 and client receipt 30. Ends at 309 quote and zero base. |
| Independent sale already spent the base | Refused. Ends at 310 quote and zero base. Original fills 21 and 40 remain. |
| Additional fee in base | Sale and fee succeed together when both are funded. Insufficient base leaves the earlier fill intact. |
| Another order holds the last base | Refused. Its original reservation stays funded. |

The audited QBTFC002 reader also checks the archived base cash postings.
The older valid book restores without executing another fill. The older
book with a base overdraft stops before publishing a restored owner. Fresh
continuation from before the delayed report preserves the current owner's
inventory and processes only the suffix.

General spot borrowing, corrected spot settlement, arbitrary venue
reconciliation, margin, hedge and full-program acceptance remain OPEN.
CI and release await approval.

The Rust, native integration and strict regressions pass 1,035, 126
and 3,319 cases respectively. The Python suites pass on each of the
three artifacts. Local build and test scratch was reclaimed.
