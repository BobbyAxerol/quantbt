# Current OHLCV execution and reporting matrix

25 November 2026. Scope: owner-prioritized P0–P3/EXM closure. Source baseline
2e17687 plus the explicitly recorded chronological factory additions. Rows below
separate a model's assumptions, actual retained proof and current artifact
qualification. No legacy pending paragraph overrides a later named receipt.
This is not whole-guide or arbitrage/book/FFI completion.

## Endpoint and model selection

All chronological paths are declared scenarios, never recovered tick history.
The current bar event model is last-risk/gross-cross/netting/full eligible
quantity; it is not an order-book fill model. No profile implies isolated margin,
observed queue/latency or volume capacity. Dataset clocks and funding phases must
match the selected contract. A close-derived signal filled at that same close
is an explicit close-execution assumption, not a next-open causal certificate.

| Public family/profile | Contract, owner/backend | Retention and outcome authority | Default/adoption and evidence |
|---|---|---|---|
| `pct_equity` | Legacy equity-rebalance engine; its declared close/shift convention | Legacy paths/state statistics; no inferred episode/action roster | Reproduction only; not replaced by a chronology claim |
| `signal_notional`, portfolio targets | Existing target/portfolio owners; target contract, sizing/shift/netting remain explicit | Retained path/metric contract; a target path alone is not a closed-action ledger | No automatic change of target economics; use event chronology for explicit ordered fills |
| Grid/DCA legacy adapters | Existing bar adapters and their limit/path assumptions | Original retained outputs; no invented campaign membership | Legacy reproduction; no universal ordered-bar certification |
| `orders`, `native_event_lifecycle`, reactive/event facade, V2 | Python/Rust event owners; next eligible close, unordered-OHLC legacy | Score/compact/audit have separate facts; outcome only with admitted typed source | Frozen V2, not chronology; original gate results remain historical |
| Same families, V3 next-open | Same owners; open fill with legacy risk ordering | First-ambiguity history independent of eventual fill; detailed authority depends on retention | Frozen historical contract; opening fill price alone is not corrected risk ordering |
| `event_driven_chronological`, static Python | Existing event facade and V4 owner, explicit opens and joint OHLC/OLHC | Audit default retains original fills/trace; automatic closed-outcome group unavailable without an admitted source | New explicit selection, subject to this lane's gates; prior public Python chronology evidence reused |
| Same factory, callback Python | Same V4 account; decisions after received completed-bar observations | Same retained facts; automatic closed-outcome group unavailable; callback policy is caller owned | Both paths pass both installed targets; no bar-open future H/L/C/V access |
| Same factory, static/callback Rust | Existing V4 native step/batch owner, capability gated | Audit/default net episode source; score does not manufacture omitted ledger | Explicit Rust only, no `auto` performance promotion; current d8 dependency join required |
| V4 prepared/dense/scalar | Existing immutable preparation/window/scalar contracts | Dense and scalar retain different information; original requested history stays explicit | Existing prepared/score proofs; no numeric/IR equivalence inferred |
| `intrabar_bracket_reference`, legacy | Python oracle, `intrabar_bracket_v1` | Sparse fills and original report contract | Frozen default policy including explicit terminal close setting |
| `intrabar_bracket`, legacy | Compiled Numba regular/session | Audit may use its declared second pass; no admitted automatic net-outcome source | Frozen legacy; no new outcome ledger inferred from positions |
| `intrabar_bracket_rust`, legacy | Existing Rust intrabar owner | Admitted audit facts support net episodes; multi-TP actions require native membership | Frozen legacy; default migration not silently applied |
| `intrabar_bracket_chronological`, reference/Numba | Same respective owners; chronological_path_v1, post_entry_fee_v1, explicit path | Audit default, no implicit final flatten; Numba net outcomes remain unavailable without source authority | New explicit recommendation, same admitted numeric contract; capability limits preserved |
| Same factory, Rust single/multi-TP | Existing native intrabar owner; actual fill/Q0/target quotas/runner | Audit net episodes; synchronous MTP action roster only where admitted; no async completion guessed | Explicit Rust default for this new factory; both single-TP paths pass both installed targets; original multi-TP dependency proofs reused |
| `fill_replay` | Original supplied fills and accounting owner, declared funding phase | Audit FillReplay V2 episodes with exact source/costs | Recorded fills are not an OHLC matcher; no policy-replay fidelity inference |
| WFO evaluation/selected holdout | Original schedule and execution endpoint contract | Full versus sliced outcome scope checked; Mode5 retains retrospective role | Reuse original saved selections/27 request bindings; no optimizer or carried deployment recreated |
| Native-currency financial event/orders | Event tapes/financial request, not ordinary OHLCV bar inference | Flat-opening and paid-funded episode scopes admitted; unpaid/pending economics unavailable | Boundary included for reporting only; new book/arb/FFI work deferred |
| Options/arbitrage/book/package facades | Own quote/event/product contracts | Their original exact qualified populations only | Outside OHLCV adoption; not relabeled as candle execution |

## P0–P3 gate reconciliation

| Gate | Saved output/oracle authority | Current disposition and remaining test need |
|---|---|---|
| Opening maintenance/valid reducing exit | [Python](EVENT_CHRONOLOGY_PUBLIC_REPORT.md) and [Rust](EVENT_CHRONOLOGY_PUBLIC_RUST_REPORT.md): original eight counterexample geometries, 998.48/618.632/618.328; genuine insolvency still liquidates | Original numeric owners unchanged; eight new factory route/path cells pass per installed target. Legacy V3 not relabeled |
| First crossing, funding and no pre-parent extrema | INTRABAR_ORDERED_RISK_REPORT, EVENT_CHRONOLOGY_PUBLIC_RUST_REPORT | Declared-path contracts qualified; no unsupported arbitrary funding clock claim |
| Fee-inclusive entry/reversal admission | INTRABAR_ENTRY_MARGIN_NATIVE_REPORT: 61 original native executions/complete cold outputs | Reuse numeric evidence; do not repeat 61 accounts |
| Compiled scalar/session Numba | INTRABAR_NUMBA_CHRONOLOGY_REPORT: nopython, source/old native packet parity, prefix/retention | Same numeric dependencies; new wrapper smoke only, no new full clinical campaign |
| Actual-fill levels/partial/cancel/runner | FILL_BRACKET_LIFECYCLE_REPORT: seven accounts/26 fills; FILL_BRACKET_EXPIRY_REPORT: three retentions | Named controls done; expired retries/MAXIMUM_ACTIONS and protection deficits remain explicit observed behavior |
| Opening TP/stop, net action denominator | INTRABAR_ACTION_PUBLIC_REPORT: six original accounts, partial TP then stop net -60.776, open action win-rate null | Reuse original complete packets; new wrapper controls must preserve episode facts |
| Historical ambiguity | ORDER_AMBIGUITY_PUBLIC_CONTROLS_REPORT: 16 calls, 14 returns/two expected errors; first history/window/capture-off money parity | Named bridge done; unsupported capture routes reject, no history reconstructed from final fills |
| Immutable preparation/scalar/score | [Prepared](EVENT_CHRONOLOGY_PREPARED_REPORT.md), [scalar](EVENT_CHRONOLOGY_SCALAR_REPORT.md), [score boundary](EVENT_CHRONOLOGY_PUBLIC_SCORE_BOUNDARY_REPORT.md), [typed request](EVENT_CHRONOLOGY_REQUEST_FFI_REPORT.md) | Named saved request/output witnesses joined; absence of detail remains explicit; new selectors do not change preparation/cache/retention bodies |
| Multi-TP and future causality | [32 public accounts](INTRABAR_MULTI_TP_PUBLIC_REPORT.md), earlier prefix mutation, plus the 27 saved WFO requests below | Actual-entry quotas/runner and named mutation proof reused. New single-TP smoke is not substituted for this population or arbitrary strategy causality |
| Venue/recorded/Close-All | VENUE_ATTACHED_PUBLIC_REPORT and CLOSE_ALL_PUBLIC_REPORT | Named eight attached and 15 Close-All controls done; no universal venue equivalence |
| Recorded callback/cancel/retry | [Lifecycle](RECORDED_LIFECYCLE_PUBLIC_REPORT.md), [algorithm](RECORDED_ALGORITHM_PUBLIC_REPORT.md) | Original complete output/error witnesses joined; pending policy/debt is preserved even when money is flat |
| Selected WFO policy/holdout | INTRABAR_POLICY_HANDOFF_REPORT: 27 saved requests, two holdout accounts, identical audit/minimal money | Named reset-flat handoff done; continuous carried deployment is not supplied by this fixture |
| Official episode/action display/export | [FillReplay](EXECUTED_OUTCOMES_REPORTING_REPORT.md), [callback](EVENT_OUTCOMES_CALLBACK_REPORT.md), [scope](WFO_OUTCOME_SCOPE_REPORT.md), [older installed pair](INSTALLED_EXECUTION_REPORT.md) | Unchanged producers/reducers and original complete saved witnesses joined; new Rust factory net counts/PnL/win rates verified on both current targets |
| Current artifacts/migration | [This lane's report](OHLCV_EXECUTION_CLOSURE_REPORT.md) and exact producer/consumer receipts | Both current targets pass 14 cells, all fills/marks and report-availability checks; doc targets pass. Final host custody is a separate mandatory terminal |
| Matched performance and broader continuity | Original 16.7 R04/R05 and per-record dispositions | Not closed by these tiny conformance controls. R05 stays numerical INCONCLUSIVE; no universal runtime, continuous carried deployment or arbitrary causal strategy claim |

The 26 retained gate groups have two private join receipts:
`saved-gate-joins.json` and `additional-gate-joins.json` in this lane. They bind
the original complete saved outputs/oracles and terminals; they are not 26 new
financial studies. This supersedes only pending statements for the named
completed controls. Historical reports and their broader OPEN obligations stay.

## Which win rate is being reported

| Population | Calculation and required authority |
|---|---|
| Legacy period/state statistic | Existing estimator retained and labeled; a profitable bar is not evidence of a closed trade |
| Closed net-position episode | `closed_outcomes_v1.closed_trade`: wins / all closed episodes, including breakevens in the denominator; classify from recorded net PnL and the contract's breakeven tolerance |
| Closed campaign/action | `closed_outcomes_v1.closed_action`: wins / all completed authoritative action rosters; partial TP/runner, cancel/settlement/debt obligations cannot inflate completed support |
| Profit factor / expected payoff | Sum of positive net outcomes / absolute sum of negative net outcomes; total closed net / closed count. Zero denominators use null plus explicit status, not infinity or invented 0% |

For example, TP2@110 then stop8@90 after entry10@100 gives one losing action,
net -60.776 after fees, despite a profitable partial exit. No closed support
means undefined win rate. Open realized/unrealized amounts remain in account
reconciliation but outside the closed denominator. The source, shared reducer
and default-display boundary tests pass in the current 415-node roster.

## Outcome boundaries that must stay honest

| Boundary | Existing supported authority and required behavior |
|---|---|
| Carry-in | An episode source needs its actual opening basis/cost/lifetime. Flat-opening producers cannot certify imported lifetime. Existing explicit ReportingRequest may represent supplied complete observations; lack of authority is unavailable, never an inferred winner. WFO carry keeps its actual execution policy and cannot borrow reset-flat holdout proof. |
| Correction | Paid funded final-vintage output is qualified; original and final amounts are not added twice. General corrected-fill/action lineage needs its own authoritative membership and is not supplied by aggregate cash. Existing revised reports and immutable as-observed tapes remain distinct. |
| Async completion | ActionRosterV2/ActionCompletionV1 is supported explicit reporting authority. Pending order/debt/claim/settlement keeps action open even when positions are flat; missing membership makes the whole population unavailable. Automatic generic financial action producer remains outside admitted OHLCV action support, not silently implemented. |
| Scope | Automatic episodes require the admitted full result. A sliced/OOS view cannot reuse full-lifetime outcomes unless an explicit scoped reporting contract supplies the required observations. |
| Cost | Actual signed fees/funding and shared cost allocated once. Slippage embedded in fills is not charged again. Unpaid funding is unavailable, not zero; open realized net is separate from closed net. |

These boundaries are acceptance conditions, not newly approved scope reductions.
415 current source nodes PASS before any new finance in this lane, including
the actual shared reducers/official display and malformed/missing authority
guards. Both installed targets and independent full fill/mark readbacks pass;
the separate terminal custody receipt must also pass before this lane exits.
