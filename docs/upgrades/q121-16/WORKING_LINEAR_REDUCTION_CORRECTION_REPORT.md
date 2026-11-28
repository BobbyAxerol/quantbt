# Working recorded fill corrections for linear reductions

28 November 2026 UTC. [Admission](WORKING_LINEAR_REDUCTION_CORRECTION_ADMISSION.md).
[General requirements](GENERAL_COMPLETION_REQUIREMENTS.md).

The previous Rust audited orders provider refused corrections on a partially
filled position order while the order was working. The original books show a
sale of one lot at 95 from an imported long of four lots at 100. The account
recorded one fee and held 22 settlement counts, leaving 72 available and three
long lots. Both refusal controls retained those facts.

The new native capability supports recorded incremental correction of an ordinary
reduce-only linear order with an active reservation. The existing financial
preview supplies the corrected position. The owner checks that the remaining
order can still reduce that position. For a change in quantity it computes the
current hold from the corrected account, then commits correction, release, new
hold and report together. Same-quantity revisions verify that the existing hold
survives intact. Prices and fees come from the caller's recorded executions.

| Control | At the correction boundary | After closing the imported position |
| --- | --- | --- |
| Increase from one to two lots at 96 | Long 2, realized price PnL −8, available 80, held 11 | Remaining sells 1 at 98 and 1 at 105. Gross −5, fees 3, net −8, cash 92. |
| Bust the original fill | Long 4, realized price PnL 0, available 67, held 33 | Remaining sells 3 at 98 and 1 at 105. Gross −1, fees 2, net −3, cash 97. |
| Increase with fee 82 | Correction fails when the recalculated hold exceeds spendable cash. One original fill, long 3, available 72, held 22. | The recorded control terminates with the original state. |

All values are native settlement-currency counts. The original audit retains
price 95, one lot and the original fee. The revised audit gives two lots at 96
for the increase. The bust retains the identity of the original row with zero
executed quantity and zero revised fee. It contributes no revised fill.

The durable controls restore before and after correction, using the same
root request and an exact 1 MiB caller payload. The first generation has
one physical fill. The correction generation inherits that fill and adds
zero. The last suffix again inherits one and books exactly two new fills.
Correction is available at 8 and reported to the client at 14. The final
sale is available at 16 and is received at 22. Both terminal reserves are
zero. The uninterrupted and restored original and revised account books
agree on the terminal balances, positions, operations, fees and resources.

The earlier native wheel refuses
`order_recorded_working_linear_reduction_correction_v1` before constructing a
financial owner. The fixture uses the audited event-driven orders endpoint
and the existing recorded-reports stream. This capability qualifies reserve
and accounting reconciliation of supplied facts. Configured margin, multiple
owners, product and funding on the same corrected order, externally acknowledged
execution, no-hold orders and automatic closed-outcome attribution remain OPEN.

## Local qualification

The result and private original evidence register bind the source, installed
wheel, rebuilt sdist wheel and exact native wheel. Pure tests, maintained native
cases and the Rust regression are recorded independently. Cold readback reads
retained original books and starts zero financial owners. Earlier harness and
compiler resource failures are retained with their actual dispositions. Links
and anchors in the changed documents pass. The full repository checker still
reports inherited line-address references in older audit documents.

Each exact consumer passed 3,319 strict regressions and nine maintained native cases. Cold readback covered 36 original books, 48 physical fills, 12 inherited fill observations and 12 fresh restores. All local scratch cleanup checks completed.

## Terminal custody and scratch cleanup

Earlier exact inventory passes also retired 437,056,329 logical
bytes from nine superseded native extractions and 389,231,496
logical bytes in failed compiler scratch. Current wheel archives and original
financial evidence stayed in custody.

The terminal check removed 109,163,557 logical bytes in
3,627 inactive scratch files. It also retired
2 superseded core-only extractions,
covering 16,931,064 logical bytes in
1,522 verified files. Their exact wheel
archives remain available for reinstalls. Filesystem-wide available space
changed by 134,942,720 bytes during the measured interval. This observation includes
concurrent filesystem activity. Exact current artifacts, installed consumers,
original books and offline tooling remain available.
The second full protected read matched 511,618 paths.
It still recorded 15,988 inherited missing paths and
3 external changes. Those gaps remain visible
in both passes. Full inherited custody is OPEN.
The private `working-linear-correction-54/exit-custody.json` links the receipt.
