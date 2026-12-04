# Q121-08 Work Journal

## 2026-11-06, Asia/Saigon: Admission And Exact Fill Budgets

Entry: Q121-07 closed at `0a05b27`; Q121-08 registration committed at `212dc96`.
Guide/owner contracts and2GiB RSS/4GiB scratch/5GiB reserve remain unchanged.
Q121-09 is queued, not started.

The actual source review confirms legacy `FullSession` quantity is leaves-based
and its ordinary bar API does not implement delayed receive-time financial
feedback. These are explicit version boundaries, not equivalent new capabilities.
The new per-fill arithmetic uses Q121-02 exact quantum multiplication and shared
currency rounding; it never writes cash, positions or financial fee history.

Serial-owner admission:15 passed. Exact fill-budget unit suite:7 passed,0 ignored,
including400 bounded quote budgets compared with exhaustive integer-lot sizing.
Expected/observed controls: notional100 -> debit101; total-debit100 -> base9.90,
debit99.99/dust0.01; base-paid fee leaves9.90 available from gross10; multiplier10
applies once; two minimum fees differ from one aggregated fill; rebates remain
signed but do not finance additional accepted size. Failed budget commit leaves
the budget unchanged. These are pure arithmetic controls, not account/matching,
public-route, lifecycle or venue qualification.

Receipts retained without overwrite:

- `.maturin/q121-08/attempt-001/admission-owner-001/receipt.json`
- `.maturin/q121-08/attempt-001/rust-budget-001/receipt.json` (pre-format source)
- `.maturin/q121-08/attempt-001/rust-budget-002/receipt.json` (formatted source)

Final unit receipt source manifest:
`450268e2512e76589439db0cbd971ac849051b1a0ef183c64d693f9d0c05c087`.
No source changed during either native execution. Final sampled process-tree RSS
666,128,384bytes; scratch413,384,704bytes. Exact registered scratch is still active
for08 implementation and will be removed only after terminal qualification and
host-owner/protected-hash checks. No native wheel, primary environment, private
alpha, network operation, service change or publication was involved.

Still open: canonical order lifecycle, financial/clock integration, actual public
callbacks, targeted regressions, full coverage manifests and final cleanup. These
unit results do not close Q121-08.

## 2026-11-06, Asia/Saigon: Canonical Algebra And Received Facts

Implemented a passive single-order reducer over integer quantity counts, not a
new registry/account. It retains bounded command, accepted revision and execution
report identities; submitted/accepted/working/terminal and pending actions remain
orthogonal. Total amendments, cumulative1/2/3/3, authorized corrections, late fills
and priority changes have independent expected states. Same-time source/cause
ordering uses explicit owner-supplied economic ordinals; receive time never
substitutes for economic order. Missing certificates retain boundary-first policy.

Added exact quote/base/native fee binding to existing financial operations and
side-aware signed cash rounding. The shared numeric substrate computes the exact
lot lattice for an Exact-currency policy; it does not skip off-grid amounts with
a guessed float. Negative rebates remain real signed fees but not extra preview
financing. Positive prices in nonnegative premium definitions remain usable;
zero/signed-price and inverse order-matching profiles remain explicitly outside
this bounded modeled profile. Financial replay/product accounting capabilities
are not removed or relabeled by that matching boundary.

The existing financial journal can return its touched-key effects only after a
successful `commit_observed`. Delayed actor projection folds these native facts
without recomputing PnL, fees, basis or margin. Actual financial fill at10 is not
client-visible at11 when receipt is12. Out-of-order reports use committed deltas,
not a before-state that could contain unreceived fills. Score retention still
delivers net output99 from gross100 with one base-unit fee; no audit rows needed.
Stale/foreign previews and precommit faults cannot emit these effects.

Qualification checkpoints, all with unchanged pinned source during execution:

- `rust-order-algebra-001`:18 domain +185 engine library tests passed.
- `rust-order-projection-001`:3 native financial integration tests passed.
- `rust-order-lattice-001`:3 independent native lattice tests passed.
- `rust-order-foundation-001`:272 engine library/integration tests passed.
- `python-order-records-002`:30 immutable/structural request tests passed.

Counts overlap across commands and are not summed as independent experiments.
Of185 engine library cases,66 exercise the new budget/lifecycle/received/binding
components. The first record test receipt remains as pre-shared-parser evidence;
the second reuses Q121-02 numeric validation instead of a duplicated Decimal
implementation. Rust source manifest for these native checkpoints is
`91274ca01fb31befe7114ad1b4399993bf5230dba809894db7dd594a94c28a75`;
Python/native/test/tool manifest for records-v2 is
`18c5bca47153f5c8e50aa17763abff097dc1e58e073c58d20d42465efd0a5b28`.

These early functional Rust commands used the default Rust test-harness thread
count, with one Cargo/build owner and one numeric-library thread. They are not
the final single-thread performance/resource certificate. The harness now sets
and reports `RUST_TEST_THREADS=1` for subsequent/final qualification. Old receipts
are retained unchanged. Maximum sampled aggregate RSS of the native component
commands was711,741,440bytes and scratch532,811,776bytes, within RAM/disk budgets;
there is no speedup claim.

Typed descriptors and scenario-local order metadata currently compile but are
not yet connected to CarrySession dispatch, native FFI or public callbacks.
Compiler unused-field warnings reflect that unfinished integration, not passing
matching coverage; do not suppress them to manufacture a gate. Q121-08 remains
IN_PROGRESS; public trace39.2, TIF/risk/reservation integration, actual route
comparisons, full coverage/reporting and cleanup are still open. Q121-09 is queued.

### Final Foundation Readback Before Integration

`rust-foundation-serial-002` qualifies293 native cases (272 engine +21 domain),
0 failed/ignored, explicitly `RUST_TEST_THREADS=1`. Its exact Rust manifest is
`ae87cecffabd8506c1397b7b31c992a36d46f33f574c8e3aa9ba2bfbde3a84e7`.
The only change from the preceding native identity is mechanical organization
of13 unchanged financial helper test bodies into four focused fixture/test
modules, each below500lines. Main then reran the serial affected native suite;
no financial expected value or tolerance changed. Maximum sampled RSS731,303,936
bytes and scratch601,911,296bytes remain within the registered ceilings.
`serial-owner-final-001` separately passes15 OS-owner supervision tests under the
current harness. Current documentation-link/anchor and module-architecture
checks pass. These commands are component receipts, not an08 phase exit.

### Integrated Order Admission Registration

The existing CarrySession is being extended with the actual order arena,
command-arrival/match/feedback nodes and the same native-currency journal. The
new opt-in modeled profile reserves native spending at its declared upper price
and per-fill fee bound; it does not infer venue execution from an OHLC touch.
Positive per-fill rounding/minima are bounded conservatively by exact tradable
lot blocks; anticipated rebates do not finance admission. Fee-inclusive quote
spend remains capped in its own currency, not by reporting-FX conversion.
The reservation preview is not an additional PnL/account engine. Actual fills
release/re-reserve the accepted remainder in one existing financial journal.

Before the first coupled-order test outcomes, registered controls assert:
two competing GTC orders share three actual lots; a cancel requested at20 is
not effective until24; a failed four-lot FOK leaves three lots for a separate
three-lot FOK; actual fill at10 is absent from the client view at11 and present
at12; a dirty callback cannot retry and cannot rewind that fill. Native request
records and synthetic opportunity tapes are not public-FFI route certificates.
Each report distinguishes actual cumulative lots, demand-unit consumption and
client-known quantities. A cancellation acknowledgement that overtakes fill
details masks its quantity fields until the received execution prefix is complete.

The preceding `rust-order-session-001` failure is retained: three new static
audit fixtures placed an entry at bar0, which is reserved for the initial
snapshot in that runner. Their calendars now contain the explicit empty initial
bar; expected quantities, fees and accounting were not changed. The corrected
`rust-order-session-002` passes207 engine-library cases with one Rust test thread,
but predates the coupled admission/matching work above. It is not an08 exit.
Public routing/FFI, observed-report corrections, final source-bound regression,
performance/resource receipts and cleanup remain open;09 has not started.

### Native Coupled Checkpoint, Not Public Promotion

`rust-integrated-order-001` is FAIL_RETAINED: one newly authored spot-risk test
fixture seeded a flat derivative with a nonzero entry basis. The existing
financial opening-state guard correctly rejected it before the intended test.
The fixture now uses entry0 only when quantity0; no financial formula, expected
cash/position or tolerance was changed. The other231 library cases passed in
that attempt; the coupled integration executable had not run yet.

After that fixture correction and removal of three unused imports,
`rust-integrated-order-002` passes232 engine-library cases plus the three actual
CarrySession order tests. `rust-integrated-regression-001` passes343 unique native
cases across domain/engine library and integration suites, with0 failed/ignored.
These sets overlap; do not add their totals. Both final commands pin Rust source
manifest `2f9524968d12be77fe271d9e23014d7b1b8ebe612e80375827d9cf91de120526`.
The regression log hash is
`4afdb35457c83e26782c50160c1ea716f06bf6df682f11cca40d9ac93dd0b222`.
The integrated command sampled777,302,016bytes aggregate owned RSS and
679,251,968bytes scratch; both below the registered2GiB/4GiB bounds. One
OS-locked owner and one Rust/numeric test thread were enforced. This is not a
matched old/new performance benchmark. `integrated-architecture-001` passes
without raising module limits. New responsibilities remain in focused modules.

Exact coupled outcomes: two two-lot spot orders consume a shared three-lot
opportunity as2+1, leaving one lot reserved until cancel-effective24 (request20,
receive26). QUOTE cash100000counts ends97000, BASE ends300counts, reserve0.
A separate four-lot FOK fails against capacity3 without consuming it; the
independent three-lot FOK then fills3. A client callback cannot see the
time10/gross3 fill at11; it sees received BASE300counts at12. Deliberately failing
that callback retains the actual fill and forbids retry, even with score output
and no audit postings. Nine received-report controls cover duplicate/conflicting
publication, overtaking acknowledgements and masked execution-detail prefixes.
Sixteen shared-risk controls cover completion envelopes, risk/display-numeraire
separation, observation vintages, native-currency shortfall and nonreversing
reductions under an existing initial-margin deficit.

Risk completion scope here is explicitly fixed-price whole packets in the
shared envelope order. Ambiguous fee-role completions, unmapped external
commitments and path-dependent reduce-only completions reject explicitly; no
arbitrary execution-permutation, queue/depth or venue-exact certificate follows.
The actual fill preflight includes its final remainder re-reservation. Public
FFI/static/callback/reactive/intrabar proof, runtime observed corrections, fee-tier
and definition-change rows, full output/matrix/compatibility, matched cost checks
and phase cleanup remain open. Component commits do not close08 or start09.

### Recorded Executions And Quantity Notice Checkpoint

The unreleased profile now declares incremental/cumulative source algebra.
`rust-recorded-order-002` passes240 cases (232 engine-library,3 original coupled,
5 recorded/cumulative controls),0 failed/ignored; these overlap earlier suites.
Its Rust source manifest is
`2c3668431be1cfbf4b824be0bb0d2f61ff65ba340bdc3f61163036b743975073`,
log SHA256 `14ed7b5bb519e2ab843526751d462b7c25419b1905ede4a666b4c4a66086f7d6`.
`rust-recorded-order-001` remains the earlier four-recorded-control PASS, not
another independent experiment. No failed receipt was overwritten.

Across score/compact/audit, cumulative1/2/3 plus retry and a repeated total
produce exactly BASE300 native counts and QUOTE97000 from100000, with reserve0.
The native synthetic matcher also emits cumulative1/3 while actual increments
remain1/2. Quantity notices cannot invent financial fills; missing detail and
mismatched report/financial lots stop explicitly without posting phantom money.

The overtaking-ack control has actual gross3 at10, client execution detail only
at30, cancel-effective24 and ack26. At the27 decision the ack's quantity fields
are unavailable and client BASE is still unknown, not imported from the physical
account. A terminal correction known40/received42 changes the recorded execution
to2 units at9: final BASE200, QUOTE98200, actual lots2, correction delta-1,
terminal remainder8, reserve0. The saved27 decision is unchanged. Monetary/basis
restatement uses Q121-04's existing native journal, not strategy/execution replay.

`python-order-records-003` passes43 immutable/structural/handshake cases. Its
Rust/Python/test/tool source manifest is
`28221732a5b3655e5d5448558a42a11aa2458c5408a9db41b1eb37b678f95a6d`.
It verifies that an old native module cannot silently ignore order opt-in.
New cold lowering files are present but still unwired/uncompiled by the engine
commands above; they have no FFI certificate or promoted capability yet.

Working-order, quote-budget and nonlatest-cumulative correction combinations
remain explicit unsupported source contracts, per the registered ADR. Managed
product/carry correction restrictions inherited from05/06 remain in force; these
controls do not waive them. Initial order risk is a separate frozen snapshot at
started_at, not a final-report risk frame silently moved into the past. Clock
capacity is explicit and bounded; future generated nodes cannot grow it.
No08 exit,09 start, wheel build, remote workflow or publication has occurred.

### FFI Integration Admission And Remaining Projection Check

The first actual FFI compile, `native-order-ffi-check-001`, is FAIL_RETAINED
because main integration duplicated two bounded received-count getter methods
also supplied in the delegate's final follow-up. Source pins remained unchanged
during that command; no competing build/test owner ran. Main removed its duplicate
definitions and closed all current delegates. `native-order-ffi-check-002`
then passes the full native binding compile at Rust manifest
`0bcd8bbc3e85587b5eb2142bf05e53622c96e565d3cea4d8ffaaa8499840d819`.
This is compilation, not a public execution or wheel certificate.

The private optimized candidate is now building under the same guarded owner;
no site-packages, environment, package version or remote state is changed.
Registered public controls execute guide39.2 through a real strategy, derive
hedge/replacement from received facts, check27 BASE*seconds and30% primary
completion, and mutate a visited future opportunity without changing earlier
decisions. Static retention and callback-exception controls are separate.

Source review found another combination that must not be called complete:
the new client projection currently receives order effects, but non-order
carry/direct financial effects still need their explicit receive notification.
Actual account accounting already owns those effects; the missing piece is
actor delivery, not another financial engine or an assumed zero cash change.
This is retained as an in-scope08 integration item before promotion. The
[candidate public contract](public-order-contract.md) labels that limit and the
remaining fee/definition/combination/performance/cleanup obligations.

### Received Account Effects Admission

Private candidate v1 public order controls pass50 cases in
`public-financial-orders-002`; the first attempt's wrong suffix expectation is
retained. Legacy overlap has22 passing and10 failing cases in
`public-legacy-acceptance-001`: eight static report-name assumptions and two
reactive terminal-report discrepancies; all failures remain evidence.

Before modifying the account observer, register these expected controls:
committed income/funding at10 received12 is absent at11 and present at12;
carry uses its supplied receive clock, direct operations explicitly use the
modeled profile feedback latency. Changed future cash does not change earlier
decisions. Shared order/account receipt capacity and clock failure must reject
before financial commit; receive retries do not double credit. Callback failure
after receipt preserves actual cash and discards unsubmitted commands. No-fill
cash changes stay visible; this is not an invented fill or performance return.
Use touched effects from the existing account journal and the same scheduler.
Source operation IDs and economic/available/received clocks must be inspectable.
No new ledger, financial replay, environment or service operation is admitted.

Two disjoint author-only delegates handle legacy report reconciliation and a
pure effective-rule component. Main remains the sole locked build/test owner;
source-changing delegates will be paused/closed before a qualifying command.

`rust-account-receipts-001` retained236 passing cases and one failing capacity
fixture: its second supposedly independent income reused the first financial
source identity, so duplicate-conflict correctly preceded capacity admission.
The fixture now gives each independent income its own source ID. Money, clocks,
limits and expected capacity/noncommit assertions are unchanged. The effective
rule author was stopped after saving an unwired draft; all delegates are closed
before further qualification. No draft is counted as implementation evidence.

The corrected account-receipt native library suite passes237 cases in
`rust-account-receipts-002` (manifest
`371e9668778ff9aef7a99df130499c78c626a819b9d329045e729f313c201412`),
0 ignored. This covers touched effects and shared capacity/clock noncommit,
not yet candidate-v2 FFI execution. The retained first failure is not rewritten.

`public-legacy-acceptance-002` passes the acceptance and affected lifecycle
suites with both explicit Python/Rust routes. It loads the exact v1 private
native artifact, not the newly modified account observer. Static Rust's numeric
`order_report` is read under its real schema; no order event is fabricated.
The reactive cold reducer now recognizes autonomous cancellation naming the
order directly, so no-fill FOK terminal state no longer reports pending.
Actual quantities, fees, positions, margins and FIRST/FULL activation expectations
are unchanged. Legacy IOC terminal/remainder conventions remain versioned.

### Candidate V2 And Public Projection Controls

The optimized v2 build is admitted with `--locked --offline`, the existing
single-owner tooling and registered scratch, without environment installation.
Before its public tests, register high-uint64 command/task round-trip and native
boundary rejection of boolean/float IDs/latencies. A malformed cold request may
not be silently coerced; partial knowledge arrays must remain readonly/masked.
Account receipt tests use a1.00 income credit and a0.10 funding debit, no fills,
actual10/received12, all three output retentions, future cash mutation and dirty
callback handling. Final audit must preserve source IDs, native operation IDs,
economic/available/received times and delivery state; score/compact omit rows
explicitly but retain counts. No new optimizer or empirical venue claim follows.

The v2 native build/extract pass at Rust manifest
`413ad9b43755b74192546d7da588452a5d6e53a09649da032a8f307c0699d024`.
Exact private CPython3.12 wheel SHA256:
`bac6260611371dbb1ffcaba36451407d7f63a1948740dfc15978c5aeb9711fdc`;
extension SHA256:
`347cdf6708ae95cad82ef3b52a484acb6e0fd0fa7391a7c88314e39c1177e4e9`.
Build147.64s, sampled process-tree RSS920,899,584bytes, scratch949,735,424bytes;
these are guarded resource observations, not an old/new speed comparison.

`public-account-receipts-002` passes64 contract/public cases,0 skips, at manifest
`83d604bd5da74a89939ccdb6ef15e0af65757636424aeb492858fbe6aae96543`;
log SHA256 `e9c005e541ef9ccca81c7b838203e0ce0ce22989d6ce2f7dbfa91cae83f778ff`.
The actual public funding debit0.10 and income credit1.00 are unknown at11,
known12, with final cash19,999.90/20,001.00 and zero fills. Future cash mutation
leaves prior decisions unchanged; callback failure keeps committed cash and no
staged order99. The existing27 BASE-seconds/30% partial-hedge golden is rerun
on v2, not assumed from v1. High-u64 command/task/revision IDs round-trip exactly;
legacy signed reservation metadata refuses overflow. Tampered Python bool/float
IDs/latency are rejected by the native cold reader. Array masks/readonly and all
retentions pass. Architecture gate passes without threshold/exception changes.
Source imports plus unpacked native artifact are not an installed/public release
certificate. Fee/definition rows and final specialized overlap/regression/cost/
cleanup remain open; this checkpoint neither closes08 nor begins09.

### Effective Fee And Definition Execution Admission

Register the bounded modeled rules before new execution tests: cumulative gross
quote volume is account/currency scoped, starts from explicitly supplied committed
history and advances only after this run's actual modeled order fills commit.
The threshold-crossing fill uses the pre-fill tier. Maker/taker roles, signed
rebates, minimum fees and native rounding remain per actual fill. Schedules must
be BOTH effective and available at the dispatched execution's own clocks, not
the final horizon or client receipt. Failed FOK/financial preflight earns no tier
credit. Direct market-fact/recorded-correction combinations require explicit
volume reconciliation and reject, not stale or fabricated volume credit.

Definition updates use the explicit cancel-all working-order policy. Stable
symbol/instrument IDs and immutable canonical price/quantity encoding remain;
tradable tick increment is a positive multiple of those price counts. Pending
submissions therefore cannot reinterpret the same integer price after a tick
change. Product/quantity rebasing is not inferred here. Each cancellation is a
real committed fact; a structural failure stops the run with prior effects
retained, not an advertised atomic venue migration. Old-tick quotes are discarded
when constraints change. Report IDs join their applied definition revision;
final definition history includes clock/alias/tick evidence without duplicating
holdings. No implicit rule-feed is exposed to the client callback as future data.

Expected public controls before outcomes: first3units at100 with1% fee crosses
30,000 native quote-count threshold; a subsequent2-unit maker rebate-0.1% and
0.5-unit taker fill using a later effective/available0.2% schedule must post
fees300,-20,10counts, gross executed volume55,000counts and NAV19,997.10.
A tick-multiple5 update cancels working old-grid demand; a new off-grid request
rejects and a valid canonical price is unchanged. Renaming does not create a
second inventory. Future fee/definition changes cannot alter earlier decisions.
Pure transition revalidation is not promoted as a working-order runtime policy.

Fee review found a concrete reserve-bound counterexample to test before fixing:
at price100, quantity quantum1, currency quantum1, HalfEven and fee0.002,
one lot rounds fee0 and30 lots fee6, but ten3-lot fills charge10. The earlier
max(aggregate fee, minimum-block rounded fee times block count) is not a
conservative bound. Register an actual `order_required_resources` witness that
must reserve at least10 without financial mutation. A fix must bound fractional
per-block fees upward for reservation ONLY; actual per-fill rounding/fees,
positions and realized PnL must stay unchanged. No tolerance/gate relaxation.

The first exact-name reserve reproduction command exited0 but selected0 tests:
the short test name did not match Rust's fully qualified path. Its immutable
command receipt is retained and is NOT counted as a passing test/reproduction.
Rerun with the complete module path before changing the reserve calculation.

`rust-split-fee-reserve-repro-002` selects the actual test and fails with
reserved6 versus required split fees10; the failed receipt is retained.
`rust-split-fee-closure-001` then passes250 library cases,0 skips/ignored, at
manifest `a06f20753885894fd6e70b340435d3b81cad24ee50050e57487180006074e3e7`.
The fix uses an upward-rounded positive fee bound for each exact lattice block
in reservation only. Actual `amounts()` still produces fees0/6/1 for1/30/3lots.
A dynamic-programming oracle exhausts all partitions up to20lots across three
fee bases, five signed/zero rates and three minima; no actual fee/money equation
is replaced. This conservative reserve may exceed the tightest attainable fee
total; it cannot fund extra exposure using anticipated rebates. Effective-rule
execution/public certification remains separate and incomplete.

`public-effective-rules-003` passes71 public/contract cases on exact v3 wheel
`1279217ddd04b825e729fa20fdea8b5f8f50958389b59586f7b67954e9dd4f80`,
extension `2f17bd97d64e0c840d208fb537951fbec2b0c577a775e07e2e4dc4d57f9a63f4`.
This includes actual fees300/-20/10counts and volume55,000, NAV19,997.10,
FOK one-lot short noncommit, cancel-all tick revision, off-grid rejection,
stable canonical fill100.00, rename without duplicate BASE and output definition
provenance. Broader mutation/unfunded-fee/checkpoint controls remain in progress.
The first native checkpoint harness compile used the financial account method
name on CarrySession; it is retained FAIL_RETAINED. Only that test call is fixed
to the actual existing `checkpoint()` API, with expected money/volume unchanged.

### Late Resource And Identity Review (Before Final08 Gate)

The native checkpoint control now passes. It restores the same account, volume
tier, order/receive state and future clock: final QUOTE96,975counts, BASE300counts
and gross fee volume3,000counts match exactly. This is native static checkpoint
proof, not support for checkpointing arbitrary Python strategy state. The
additional v3 public fee tests pass9 cases, including future-schedule mutation
and unfunded fee increase cancellation with zero fill/volume credit. The newer
unused-currency guard still requires its current candidate proof.

Before exit, register a source-identity negative: liquidity ID reused after a
different opportunity with changed availability/content must not mint a fresh
budget. Exact retry of the same source fact remains idempotent. Inspect both
the native input boundary and actual matching, not only the most-recent quote.
This identity check does not certify09 depth/replenishment or queue assumptions.

`public-financial-overlap-regression-004` passes647 cases with0 skips, covering
all new valid fee/definition/public controls, financial/carry/product/risk suites,
explicit Python/Rust legacy acceptance and actual existing R1/sparse/intrabar
overlap. It loads v4 wheel
`7d042316f17b024abf3bb105bcaf46ed2a15129c6a8cb7979774e0e1234ccc37`,
extension `ed44b9659791c81b2a8e82a65abef215981b3690f0f7c0677d3609dc0e0401e3`,
at receipt manifest `4dec2906f2697ad43d8b54847b2a3ff52ce9bd9c8867188c612a12f9d79b5153`.
This is a bounded affected suite, not a complete release suite or every-profile
Cartesian certificate. The separate `public-liquidity-identity-repro-001` is
FAIL_RETAINED: one negative fails because the replaced old ID is accepted again;
the exact retry positive passes. The known identity gap therefore blocks08 exit
despite the647 passing cases. No result is hidden/deselected into a full PASS.

The identity correction validates the immutable input fact namespace at the
existing CarrySession boundary, before account creation: one globally distinct
liquidity ID binds one exact opportunity and all three source clocks. An exact
retry stays valid; changed content/clock or another-symbol reuse rejects rather
than minting liquidity. The basic08 input tape is immutable;09 must preserve
this identity rule for its additional streaming/replenishment model, separately.
One further exact candidate slot5 is registered within the SAME resource caps,
for this actual native source correction. Older artifacts/failure receipts remain.

The cost control uses513 deterministic hourly bars, market reversals every32
decisions,20,000 capital/leverage3/fee0.0004/slippage0/funding-off and the existing
v3-next-open contract. For each research/audit retention and static/generic
input, compare explicit current Python/Numba and Rust on identical data, account,
commands and requested output. Warm3, measure20; strategy state is fresh every
run and all513 callbacks are counted. Check equity, actual positions, fees,
funding, turnover and margin outside timing under the registered tolerance.
This is current matched public cost, not an old/new speedup, WFO or new financial
request versus legacy-fidelity claim. No optimizer or private alpha is used.

Final read-only review registered two additional source-derived witnesses, not
yet execution-qualified: definition effective10/available20 with order accepted15
must cancel/release at actual activation20, retaining definition10 as provenance;
and fee-free spot quantity2 at1.5, currency quantum1/HalfEven, requires reserve4
for possible split1+1 debits2+2, not aggregate3. Cash3 must reject admission under
the conservative split profile. Reproduce before fixing; do not change actual
per-fill principal rounding. The reviewer made no edits/tests and is closed.
The v5 source identity guard also needs exact-retry no-op after a superseding
quote at later microsteps of the same source timestamp, not just a cold conflict
check. The first two identity controls pass; the new microstep control fails
with3 fills instead of2 and remains FAIL_RETAINED.

Both read-only-review witnesses are reproduced by actual v5 public calls in
`public-review-witnesses-repro-005`: delayed definition raises invalid lifecycle
transition; cash3 demand incorrectly has reject-count0 rather than rejecting
the required reserve4. The fixes preserve source definition10/20 while posting
new cancellation at activation20; bound split principal upward for reservation
only; and classify exact repeated liquidity facts as no-op nodes without
restoring superseded budgets. Repeated outer event IDs are deduplicated first,
so the original opportunity is not incorrectly suppressed.

`rust-final-review-closure-001` passes the library and all five coupled08 test
targets at manifest `055d73529b3dfacb6c1601ff1e8ab73ab34926fc2701c72991c3a31334f46452`.
The principal bound has an independent all-small-partitions oracle across five
rounding policies; actual native per-fill cash rounding is not replaced. This
is not yet final public proof. Register exact candidate slot6, SAME caps and
retained old failures/artifacts, before its build. No additional author is active.

The analogous modeled-match clock is registered for an additional tiny probe:
opportunity source-economic10/available12, order accepted11. The newly generated
modeled execution must occur at the exchange-known execution frontier12, not be
backdated to the source opportunity10; fill feedback should be14. This does not
retime authoritative recorded executions, which retain their supplied actual
economic time. Keep source-observation time distinct from a new action's time.

`public-final-review-probe-006` passes the five earlier review/identity controls
but retains a failure for the new delayed-opportunity clock: invalid lifecycle
transition when source10/available12 tries to fill an order accepted11. The
modeled opportunity now schedules its NEW match with economic=exchange-known
available frontier12; source timestamps remain in the original input. Recorded
execution facts are untouched. Qualify the resulting exact source before exit.

`final-public-regression-007` passes668 cases,0 skips, on exact v7 candidate,
including all newly retained review and identity regressions and15 OS-owner
controls. The first cost driver is FAIL_RETAINED because it looked for a
nonexistent public `result.turnover` attribute; the actual public path is
`result.diagnostics["turnover"]`. Only the measurement reader changes. It also
asserts16 actual fills from the lifecycle counter and separately records
materialized fill rows, so compact omission cannot masquerade as zero activity.
No benchmark samples/value receipt was published by the failed driver.

Final evidence capture is registered before execution: four tiny existing public
fixtures retain actual SoA facts for guide39.2, fee tiers, definition cancel and
one-order FOK noncommit. No optimizer/private alpha or new native source change.
The existing cost values remain immutable. A separate analyzer marks unequal
materialized artifacts NOT_COMPARABLE and suppresses their ratios; public callback
cells retain the measured slower Rust costs. Four pure analyzer negatives/controls
join the final affected regression. Cleanup runs only after these consumers exit.

Final capture passes on exact v7 and retains four actual public traces, including
guide39.2 residual27BASE-seconds and30% primary completion. The final affected
suite now passes672 cases,0 skips; native library/coupled set passes268,0 ignored.
Architecture and scoped plan/guide/docs links pass without a threshold change.
The raw cost receipt remains immutable; its original blanket wording is narrowed
by a new analysis artifact. Research/static is NOT_COMPARABLE (Python0 versus
Rust16 materialized fills), with ratios unavailable. Current matched callback
Rust p50 is1.696x research and1.770x audit Python; static/audit ratio0.836. None
is a WFO, historical-speedup or venue claim. Q12103 NOT_MET stays assigned to13.
The future driver wording is corrected, without rerunning or rewriting samples.

Terminal host cleanup passes:147PIDs,1,239 unchanged protected files,15 closed
delegates,1,092,784,128bytes actually recovered. All artifacts/failures remain.
Final cold report initially overclassified empty Rust targets as empty commands;
its exact initial payload is retained at SHA256
`d7061345e8d64f00d78b2d1b9ca08ca417a18bddb65b94f5e6d5e6cb29ba75ab`.
The reviewed metadata-only fix counts all selected targets before excluding a
command. Only one command selected zero tests; final672/268 counts are unchanged.
The post-cleanup tool amendment is reconciled explicitly; runtime/artifact pins
are unchanged. Local scoped08 gate closes; detailed09 assumptions still require
the requested owner freeze before dependent expectations. No10 or remote action.
