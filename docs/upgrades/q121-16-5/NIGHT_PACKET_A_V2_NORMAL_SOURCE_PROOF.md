# Packet A V2 Normal Source Proof

**REVIEWED_FINITE_INDUCTION / REQUIRES_EXECUTABLE_SOURCE_GUARDS.**
This proof applies only to the15immutable requests from `packet_public.requests`
and the exact native artifact in the V2registration. It is not a result-size
measurement or a theorem about arbitrary orders/strategies. Partial/error
output and writer custody have separate obligations; this document alone does
not admit native. No source/account/economics or output cap changes.

## Finite Schedule

One native bracket has maximum_actions16. Native discretionary actions reserve
slots for cancellation and a new child in
`orders/algorithms_v1/execution.rs::can_discretionary_action`. In G02the live
TP needs one cancel slot, so stop replacements occupy actions4through14:
11retries, followed by the genuine TPcancel at action15. A stop with absolute
expiry5cannot acquire a later expiry through retry. Native scheduling uses
zero local latency and strictly later microsteps at the same timestamp.
Capturing a frontier never schedules work (`carry/orders/frontiers.rs`).

The longest completed branch is G02future. Summing client-report, native-report
and corrective-wake visits separately gives at most55frontiers,413order rows,
413request rows,350terminal rows,290child rows and38policy rows. The independent
equations in `successor_bounds.cardinality_proof` expand these sums; they also
check the authored event tables. G01/G03have at most4orders and32frontiers;
default captures none. Extra future facts occur only at20/21and do not open
another discretionary action budget. These bounds are not inferred from the
maximum_frontiers128retention guard.

For a looser all-event envelope, C=P=16, total fill-lot capacityQ<=25,
opportunitiesU<=4 and observationsN<=3. ReportsR<=2C+2Q+2P=114, wakes<=R+N+2.
Including every input/setup, arrival, opportunity revisit, expiry, feedback and
wake gives dispatches<=348. Explicit10grid points plus opening/closing give
history<=360; the two history occurrences remain independently retained.
Operations<=2C+3Q+P=123; postings<=8C+10Q+4P=442. These conservative inequalities
include all work, not just terminal activity or one chosen replay prefix.

## Field Domains

- One account0, currencies0/1, no position instruments, fees, credit, debt,
  carry/product/risk/family/package/liquidity policies or callbacks are configured.
  Spot bought<=10lots, exits reduce only, no negative inventory or fee accrual.
  By reserve/fill/release conservation, all lot counters<=10; actions<=16;
  whole wallet and received-wallet buckets are nonnegative and<=2200.
- Bracket-generated command/order IDs start10000and advance at most16; task77,
  policy1, revision1, clocks0through100. The local clock cannot move past100.
  No external identity can replace a generated order/command namespace.
- Execution state initializes report IDs1, operation IDs`1<<61` and event IDs
  `1<<57`. Counters add once per published item, so the envelopes above imply
  report<=114, operation<=`(1<<61)+123`, event<`1<<58`.
  `carry/orders/metadata.rs::order_ordinal` is4times dispatched_count without
  configured liquidity; any same-event offset remains within1392.
- Complete branch enums/reasons are fixed source strings: bracket/spot/limit,
  lots, gtc/gtd, native/client, three frontier phases, lifecycle/terminal enums,
  MAXIMUM_ACTIONS, KNOWN_CANCEL_REJECTED, DEADLINE_INCOMPLETE or
  KNOWN_TARGET_FILLED. One reserve currency exists per spot order. Actor-native
  policy output is one record; actor-client has none. Position lists are empty.
- The only trace variants on this path are the bracket variants declared in
  `algorithms_v1/types.rs`. Their Debug text contains only the bounded command,
  IDs/clocks/prices, enums and fixed reasons. A512ASCII-byte allowance includes
  the complete command, not a shortened type name. Retained trace<=8x16+32=160.
  Static array/enum schemas use their complete fixed source names and columns.

## Serialization

The complete production summary projects no raw history/trace into JSON, but
does expand every requested business frontier. `outside_financial_grammar`
enumerates every other summary/task/response field, including nullable clocks
and all6task IDs/5clocks/20counts, and proves its16KiBallowance. The row grammars
include actual indentation, keys, separators, quantity subobjects and resource
lists. Adding the aggregate occurrences and full frontier scalar/balance
grammar gives the conservative **1006340B** financial/public upper, below
1MiBfinancial and2MiBpublic. No observed/synthetic point size is substituted.

For V2transport, all19frontier fields are exact JSON byte columns plus a full
dictionary. The fixed dictionary has at most64ASCIIstrings, each<=32bytes;
source grammar accounts for every column, nesting and dictionary reference.
Raw numeric occurrences, both histories, NPY headers, worst-case DEFLATE/ZIP
framing and complete pretty header are composed by the existing wire-bound
service. The tag's same-length ASCII surrogate is a byte-count proof only,
never a substitute runtime schema or a changed packet. All actual tags and
fingerprints remain exact. Native<=2MiBforecast requires its computed inequality,
not an assumed compression ratio; the hard4MiBcap remains unchanged.

## Authority And Limits

Executable AST/field/source clauses and the immutable source seal must match
this reviewed induction. Changed inputs, source, callback/profile, request
identity, future-domain or output shape invalidate it. Native output will still
be saved before assertions and checked against the independent whole-packet
oracle. A discrepancy stays FAIL/cold-review, not permission to change this
proof after observing an outcome. Normal bounds do not certify exception,
partial, physical I/O, interruption, or arbitrary foreign getter failures.
