# Owned inventory for working spot correction groups

The Rust `recorded_orders` endpoint accepts cumulative correction groups
for an admitted working spot sell with `reduce_only`. Before publishing a
correction, the engine sizes the entire working remainder on the revised
book. It includes only the order's own projected reservation and free
base in that account, subject to its settled liquid inventory after debts
and obligations. The reserve covers the maker and taker fee bounds and the
declared lot grid. The old token is released and the new token is funded
in the same financial transaction as the correction roots.

| Control | Observed native book and order state |
| --- | --- |
| The order's own token is its only backing | The group keeps two filled lots and one working lot. Quote Available is 102,200 and the order holds 105 base counts. |
| A recorded fee consumes one extra base count | One available base count restores the order's token to 105. The exact retry creates one correction receipt. |
| An earlier lot is voided | The corrected order has one filled lot and two working lots. The replacement token holds 210 base counts and quote Available is 101,100. |
| The group completes the order | Three filled lots, quote Available 103,300 and no live reserve. |
| Interest, a payable, another order's token or the taker fee leaves too little base | The group fails before either correction is booked. The actual fills and prior reservation identities remain. |
| An exact maker fee grid cannot price the revised one-lot remainder | The group returns the off-grid error. It retains the original two fills and 210 held base counts. |
| Resume before or after the group with one actual fill later | The client receives the group once at 29 and the final sale at 34. Quote Available is 103,400 and the base and reserve are zero. |

The working spot group capability is
`order_recorded_working_spot_reduction_group_v1`. A typed caller can pin
it in the required capabilities before starting a run. The group keeps
the existing source record schema and immutable receipt fields.

On the preceding installed pair, all four funded cases reached the native
group gate and failed. The current focused roster passes 11 cases, including
the quoted cash, base fees, exact working quantities and immutable source
receipts. The off-grid control uses exact base-currency rounding with a
maker fee of half a native count per lot. The original order is admitted on
that grid, and the proposed correction leaves one unpriceable lot.

The same 432-test roster passes from current source, the direct core wheel
and a core wheel built from the sdist, using the exact candidate native
wheel. A fresh installed process restores two current checkpoints and one
ordinary correction-group checkpoint from `/111`. Both current restores
deliver receipts at 29 and 34, and the predecessor restore delivers its
pending receipt at 29 with zero suffix fills. The preceding native wheel
rejects the new capability pin during typed preflight and append, and the
failed append preserves the prior owner state.

Architecture and documentation gates pass. Rust passes 1,039 engine tests,
47 product-lifecycle tests and eight recorded-order tests. Twelve dedicated
native financial roster controls remain ignored by the ordinary Rust suite.
The 13 disposable scratch paths are absent. Cleanup reclaimed 2,363,392
filesystem bytes by sharing storage for the two byte-identical core wheel
copies, and verified 1,443 pinned hashes twice. The full inherited archive
still has unresolved evidence gaps.

The `/113` successor qualifies ordinary single-correction resizing on
working spot reductions. General correction groups spanning orders,
dependent product-claim revisions and outcome/import/restore beyond the
qualified profiles remain open.
[Single-correction qualification](RECORDED_SINGLE_SPOT_REDUCTION_REPORT.md).
Native margin, partial liquidity, async, FX and hedge remain open beyond
their supported profiles. Q121-16.7 and 16.8 remain open. Older Rust boundary
evidence remains unavailable. Nautilus remains opt-in for owned stops.
OHLC/OLHC remain declared simulation paths. CI and release await approval.
[Structured result](recorded_spot_reduction_group_result.json)
