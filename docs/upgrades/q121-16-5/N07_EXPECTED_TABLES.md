# N07 Independent Expected Tables

Source/cold authoring only. No native account, import, build or test was run by
this subtask. Original goldens and request constructors are unchanged. These
tables precede outcomes and never use `whole_golden.result()` or a legacy result
tree. Only immutable layout constants and array packing helpers are reused.

## Frozen Inputs

Horizon100, deadline100, maximum_actions16; opening Q2000/A0; integer quantum1;
entry10@100; TP4@110; stop limit94 triggered by LAST90 at4; zero fees. Entry
opportunity10@100 at1; G03 also TP2@110 at3 and stop3@94 at5. TP GTD100;
G02 stop GTD5, all other stops GTD100. Native local cancels have zero latency;
the two G03 declared responses alone impose rejection6 and acceptance8.
The profile still records `cancel_latency_ns=2`. `orders/algorithms.rs:126`
passes `local=true` for native-locus wakes; `orders/scheduling.rs:157` chooses
zero latency for `local || declared`. The external-submit disabled-plan test
at `orders/business_tests.rs:395` instead verifies a cancel6 ->8. That is not
the native-locus algorithm path. Neither profile nor source is changed here.

| Case | Named boundary | Q total | A total/reserved/free | Open/committed/pending-stop | Status/actions |
|---|---|---:|---|---|---|
| G01 | rejection5, before decide | 1000 | 10/4/6 | 10/4/10 | Running/3 |
| G02 | expiry5, before decide | 1000 | 10/4/6 | 10/4/10 | Running/3 |
| G03 | rejection6, before decide | 1502 | 5/5/0 | 5/5/2 | Incomplete/4 |
| G03 | corrective dispatch6 | 1502 | 5/5/0 | 5/5/2 | Incomplete/5 |
| G03 | accepted correction8 | 1502 | 5/2/3 | 5/2/5 | Incomplete/5 |

Pending-stop intent is virtual open lots minus STOP commitments, not free lots
minus all commitments. Never allocate G01's pending10 as another executable10.
At native expiry5, G02's received wallet can still be A0free/10reserved until
the expiry report is delivered. Same-time native and client snapshots differ.

## Complete Suffixes

| Case/variant | Authored later actions | Final Q/A/NAV | Known status/reason | Actions |
|---|---|---|---|---:|
| G01 literal | retry stop6 at5 accepted; TP4 and retry6 expire100 | 1000/10/2000 | Incomplete/DEADLINE_INCOMPLETE | 4 |
| G02 literal | eleven stop6 arrivals at5 reject EXPIRED_ON_ARRIVAL; local TP cancel5; expired TP timer100 is no-op | 1000/10/2000 | Incomplete/MAXIMUM_ACTIONS | 15 |
| G03 literal | stop3 canceled8; TP2 expires100; canceled stop timer100 is no-op | 1502/5/2002 | Incomplete/KNOWN_CANCEL_REJECTED | 5 |
| G01 future | LAST120 at20; TP4 then stop6 fill120 at21 | 2200/0/2200 | Complete/KNOWN_TARGET_FILLED | 4 |
| G02 future | stopped at5; no executable order at21 | 1000/10/2000 | Incomplete/MAXIMUM_ACTIONS | 15 |
| G03 future | TP2 fills120 at21, after stop canceled8 | 1742/3/2042 | Incomplete/KNOWN_CANCEL_REJECTED | 5 |
| G01 default | no rejection; stop6 accepted4; TP and stop expire100 | 1000/10/2000 | Incomplete/DEADLINE_INCOMPLETE | 3 |
| G02 default | same genuine expiry/retry/cancel chain, no requested frontier capture | 1000/10/2000 | Incomplete/MAXIMUM_ACTIONS | 15 |
| G03 default | TP cancel effective5; extra stop2 accepted5; stop remainders3+2 expire100 | 1502/5/2002 | Incomplete/DEADLINE_INCOMPLETE | 5 |

G02 arithmetic: actions3 after initial stop, each terminal retry permits another
six-lot attempt while `actions + 1 + live_cancel_reserve + 1 <= 16`. With TP as
the sole live child, retries use actions4..14 (eleven). A twelfth would require
17 slots. Stop and TP cancellation consume action15, not16. No retry suppressor
or market fallback is introduced.

## Journal

Canonical operations are reserve, release, principal/base exchange; operation
IDs are opaque and never sorted numerically. Each listed operation has two
postings. Reserve releases cannot stand in for new financial fills.

| Prefix | Operation sequence | State after final operation (Qfree/Qreserved/Afree/Areserved) |
|---|---|---|
| common | reserve Q1000 at0; release Q1000 and buy10 at1; reserve A4 at2 | 1000/0/6/4 |
| G01 rejection | no financial effect at4 or5 rejection; reserve A6 on retry5 | 1000/0/0/10 |
| G02 | reserve A6 at4; release A6 at5; eleven rejections have no postings; release TP4 at5 | 1000/0/10/0 |
| G03 | release TP4, sell2@110, reserve TP2 at3; reserve stop6 at4; release stop6, sell3@94, reserve stop3 at5; release stop3 at8; release TP2 at100 | 1502/0/5/0 |

Final releases occur at100 for executable GTD children. Future fills replace
only their own later releases; earlier journal prefixes remain unchanged.
`fills.rs` releases the entire old reservation and re-reserves the remainder:
the complete G03 literal journal is13operations/26postings. The frozen saved
22-posting slice retains valid net equations, not this complete operation table.

## Coverage And Interpretation

The authored dispatch ledger includes setup, observation, observation feedback,
command arrival, matching, report feedback, controller wakes, expiry (including
no-op timers), all grids, opening and closing. Snapshot money comes from the
whole dispatch's committed journal prefix, not individual intermediate postings.
Source `capture_report_frontier` does not capture Match actions; their history,
feedback and wake observations are nevertheless mandatory. Every captured
native/client/corrective frontier is retained, including empty client policy
lists (the sole policy has native locus).

Every command, order, report, definition join, child and trace row is authored.
No Submitted or CancelPending report is published by this native-local path.
Trace descriptions preserve Rust Debug spelling, including report references.
Terminal ordinals and event/report/operation/reservation IDs use symbolic
bindings. Synthetic labels are not native predictions. Full native/public
history clocks, identities, offsets, masks, prices, wallets, positions and NAV
are checked, not just terminal equity.

The15 purposes are3 literal audit,3 future audit,3 default audit, and literal
score/compact for each case. Requested history/frontiers survive all retention
modes. Only unrequested historical report arrays/reasons/definition joins,
financial audit postings, and algorithm child/trace arrays/strings may be
omitted outside audit. Summary task quantities and trace_dropped remain required.
Default plans omit business_responses and report_frontiers entirely (`None`),
not an empty requested response table. Empty explicit G02 responses are `[]`.

Positive synthetic prerequisites precede one-field negatives for money,
command/order/task/revision/report identity, clock, masks, fills, journal order,
later retry removal, terminal remainder, child role, trace, frontier phase,
received wallet, history and public/native parity. No test command is owned by
this subtask; registration, codec/controller integration, partial/error custody,
source seals and qualification remain with the main agent.

## Claims And Holds

### G02 Expanded Report Is A Proven Hold

Source-exact literal counts (lower=upper, pending main-agent cold validation):
64 dispatches,76 history samples,54 frontiers (16native/17client/21corrective),
14orders,15commands,17reports,1fill,7operations/14postings. The54 frontiers
contain399order rows,399request rows,336terminal rows,276child rows and37policy
rows. The future suffix adds5dispatches/5samples and1corrective frontier;
the default omits the business setup and every requested frontier.

The existing renderer expands each tuple into named dictionaries. Fixed field
names plus the smallest legal values give conservative rounded-down minima:
order280B, request190B, terminal110B, child130B, four wallet rows480B/frontier.
Thus an included subtree alone is at least
`399*(280+190)+336*110+276*130+54*480 = 286290 B > 262144 B`.
This deliberately excludes outer keys, frontier metadata, clocks,37policy rows,
commas between rows and the rest of financial summary. It applies even with
one-digit generated IDs and compact JSON, so neither opaque native ordinals,
pretty spacing nor V2 transport compression can rescue the256KiBfinancial cap.
`n07_bounds.explanation_bounds()` exposes the terms and a conservative finite
upper bound for this business-explanation subtree, not an unproved upper bound
for the whole financial/public result. The full financial JSON is NOT measured.

Disposition: **HOLD_PROVEN_EXPANDED_FINANCIAL_JSON_OVERFLOW** for G02 literal,
future, score and compact requests. No finance authorization follows from a
fitting codec envelope. Source/cold work may finish independently. Removing
mandatory observations, changing horizon/retry budget, or increasing a cap is
outside this subtask and this unchanged-contract package.

These are independently authored source predictions, not actual native evidence.
No whole-packet/native qualification is claimed before main-agent execution.
There is no permission to repair production or change the response contract.
Any discrepancy in mandatory source predictions must be diagnosed; runtime
output alone cannot amend these expectations. No inherited unmatched field is
an allowed omission. Public rendering and failure/custody gates are separate
from this getter-tree audit and must not be inferred from a synthetic PASS.
