# Joint Pilot - Economically Equivalent Event Frontiers

The source04successor has100fresh/287verified reusedPASS and architecturePASS.
Cold replay of the original P0packet now reconciles all33postings,2fills,
fees/funding and terminal NAV20,000.71322126USDT; open525short lots are disclosed.
No account was rerun. History remains blocked at snapshot7because multiple
same-timestamp ledger prefixes match its exact wallet/position state.

For event observations, an exact commit ordinal is not part of the native
observation schema. Correct the oracle to prove the required economic state,
not invent an ordinal. Accept several compatible prefixes only when all seven
wallet counts, lots, binary basis and retained position state are identical.
Use the earliest feasible prefix: greedy earliest matching preserves existence
of a nondecreasing prefix sequence for subsequent observations. The complete
terminal ledger still must be consumed, and every observation's source prices,
valuation masks and NAV must independently reconcile. Distinct economic states
or no valid prefix remain blocked. Emit all equivalent-frontier ranges and
`exact_event_commit_ordinals_known=false`; do not claim exact event provenance.

Add literal positive/negative tests, reuse the unaffected287nodes, rerun current
accounting/harness/new tests and architecture, then cold-audit the same P0packet.
Preserve both coldFAIL receipts, all costs and the original three account calls.
Only the unused Pnew10pilot remains executable after every gate passes. Keep
source deadline21:14:45UTC/600s cumulative and the original runtime deadline/
1800s cumulative, all caps and no account retry/build/optimizer/remote action.
