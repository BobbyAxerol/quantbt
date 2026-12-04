# Q121-15 Execution Journal

## Admission

- Owner approves phase15, the 1.05/1.10/1.10 p50/p95/RSS gates, and additive
  canonical view/preset/export without changing legacy defaults.
- Entry source is `cd508830ba370de7a36a4558e7e48f77d8cad7ac`; registration is
  [test_execution_plan.json](test_execution_plan.json). Admission commit is
  `b5a0ef3`; no publication or phase16 action is authorized.
- B0 wheel members are checked against the retained public1.2.0/0.4.3 artifacts.
  B1 is an exact Git-archive source snapshot. The private source-matched native
  wheel is selected by Rust pins and SHA, not its legacy0.4.3 filename alone.
  B2 does not inherit a public/installed certificate from either comparator.
- Three delegates author/review source only. All project runtime belongs to
  the main serial owner. Delegates are now closed; no unrelated service stops.

## Profiling And Changes

- The pinned B1 profile captures 100k-bar generic, numeric and static public
  controls. Generic `_step_value` has3.2M calls and17.48s cumulative under
  cProfile; `_quantize_r2_commands` has5.15s cumulative. These overlap and are
  instrumented timings, not unprofiled speedup evidence.
- Resolve payload access once per step and avoid empty-command quantity
  preflight. No Rust state machine, wake schedule or lifecycle replay changes.
- Validate source/roles/budgets before APF cache lookup, reuse the existing
  bounded cache, and avoid materializing panels on an analysis hit. The
  ordered maximum-depth projection uses the same reporting recurrence without
  reducing full episodes when only the maximum is needed.
- Commit `8de81da` follows46 focused passing tests. Later source additions and
  output guards require their own fresh qualification; this receipt is not
  silently extended to them.

## Public Views And Boundary Review

- One immutable canonical view-data spine is used by existing result/endpoint
  methods, legacy analyzer opt-ins, native financial snapshots and APF. Exact
  counts, units, missing observations and retention reasons remain explicit.
- The renderer paginates panels, categories and lossless table continuations;
  both themes and PNG/SVG/PDF use the same snapshot. No engine/fit/objective is
  invoked by rendering. Research report plotting rechecks access and preserves
  the existing public-redaction default.
- Static independent review caught a utility metadata-dict projection and
  private-label disclosure in the initial research adapter; these were fixed
  before claiming qualification. APF benchmark review required per-repeat
  hashes and final origin/tree checks, now present.
- Main review found typed fill rows were available without `fills_report`,
  and intrabar zero levels mean inactive while flat. Projections now use the
  retained typed fills and preserve inactive-level gaps, not inferred orders.
- APF analysis exports must protect both training and evaluation roots on
  cache miss and hit. This additional safety check changes no financial data.
- Native-currency financial-request WFO has no certified window lowering or
  historical NAV scorer. A pre-work unsupported guard is not a financial-WFO
  implementation or certification. The owner approves existing-route
  qualification plus this NOT_SUPPORTED guard; a new financial-WFO contract
  is outside this phase. Terminal NAV is not a Sharpe series.

## Failures Retained

- `public-smoke-v1` retains an options harness failure: a table containing
  instrument strings was cast wholesale to float. Typed categorical/numeric
  hashing fixes the harness; its old timings are not reinterpreted.
- `integration-v2`:79pass/6fail. Failures expose a stale validity mask in a
  new test fixture, wrapped-label matching, multipage filenames, and a test
  assuming legacy `data_hash` means all market bytes. The existing field is a
  span/schema identity; the new causal test uses a positive execution mutation
  control and compares completed-prefix selection/accounting directly.
- Original failing receipts, source pins and logs are immutable. A fixed
  harness does not turn those original receipts into PASS.
- `integration-v4`:86pass; this predates the final legacy-result adapter and
  native compatibility fix and is not silently extended to later source.
- `native-regression-v1`:1196pass,2skip,1fail. The inherited batched fixture
  has identical equity/positions/fees/turnover but eight native lifecycle
  events versus seven in Python. The published B0 probe also has seven.
  Q121-08's accepted-demand fix inadvertently retained clipped reduce-only
  leaves in legacy BarTouch. The narrow correction preserves explicit cost
  model partial leaves, FOK accepted demand and full-fill child activation.
  Fresh long/short GTC/IOC/FOK expected-value tests precede a new native build.
- An attempted interrupt after that broad run returned `No such process`:
  the owner was already terminal; no signal was delivered or service stopped.
- Native Rust changes invalidate source-match reuse of the Q121-12 binary
  for B2. B1 retains that exact old artifact; B2 must use a newly built,
  independently extracted candidate002 and fresh source-bound receipts.
- The first Cargo filter also compiled unrelated integration targets. Only
  that verified owner was interrupted after659.54s, with failure retained;
  the corrected `--lib` run passes all7 semantics tests in151.57s including
  compilation. Offline native build passes in206.97s, peak tree RSS below1GiB.
  Candidate002 wheel SHA is
  `8dedbb1051c03a45d963a888eddf4f0a4f449e41a137fca05db4e3f6199b4f6c`.
- A focused invocation used a nonexistent test filename: no tests ran and the
  exit4 receipt is retained. The corrected full directory invocation has
  199PASS, including the original batched parity failure, all Q12115 tests and
  the complete Q12108 order directory. No epsilon or expected event count was
  weakened to obtain that result.
- `public-smoke-v2` passes all8 requested public fixtures across B0/B1/B2,
  including options, numeric, static and all five WFO modes. Financial and
  WFO lineage checks pass; these are admission samples, not warm gate evidence.
- Smoke exposed unnecessary timestamp-to-JSON work in the measurement harness.
  Typed temporal hashes now retain dtype/unit/timezone/missing bitmap and
  integer ticks. Schema is version3; old rows are not rewritten or pooled.
  Five direct mutation/unit/categorical/integer controls pass. This changes
  evidence preparation only, outside the unmodified public-call timer.
- Independent public views/API/source-scope checks have20PASS. Legacy result
  API alignment is commit`97c8283`; narrow native fix is commit`ad3bad0`.

## Remaining Qualification

Full paired warm/cold costs, broad affected regressions, rendered image review,
source-bound manifests and exact host-verified cleanup remain current work.
Smoke admission alone does not satisfy the performance gate. Missing fixtures,
historical source-lock failures, noise or unsupported tuples are never PASS.
No source-ready, artifact-qualified, empirical or published status is inferred
from this execution journal.

## Broader Current-Source Reconciliation

- WFO first broad run:216PASS/98FAIL, all failures trace to the missing exact
  optional`cmaes0.12.0` dependency/metadata. An already retained RECORD-verified
  copy is exposed only by package name; the spawned proof gets an isolated
  scratch package/metadata root, never a secondary environment on sys.path.
  No network, environment creation or site-packages change occurs.
- WFO second broad run:313PASS/1FAIL. The remaining process test overwrote
  PYTHONPATH, dropping the selected native/dependency paths. Its harness now
  preserves them; the real four-recipe process matrix passes separately.
- A new real-producer render suite initially had test-only assumptions about
  a nonexistent snapshot serialization method, legacy fee compatibility,
  invisible padding axes and zero bar-end positions. Those are corrected;
  intrabar round trips are admitted by actual fill evidence, not invented
  positions. Seven real public routes render both themes without replay.
- Independent static review found five cold projection gaps. Current tests
  retain options margin timelines, intrabar rejection bits/account costs,
  ambiguous zero bracket levels and financial carry/product/risk/valuation
  diagnostics.22focused checks pass, including process-WFO and source scope.
- The first broad reporting attempt was deliberately interrupted at its
  verified pytest PID; JUnit preserves228PASS/2FAIL and unrun items are not
  counted. The slow work was difflib formatting a historical multi-megabyte
  AST-lock comparison, not a backtest. A plain-assert diagnostic isolates that
  old guard in3.08s. Historical locks retain their failures; the exact current
  manifest is a separate successor certificate, never a rewrite of old tests.
- Current diagnostics:234PASS/1historical AST lock deselected. Metrics:
  1010PASS/7historical byte-lock failures/31prior historical locks deselected.
  The seven additional files are exactly the approved result/view/guard
  additions; current source verification binds their complete bytes. No
  numerical metric test failed. Original command receipts remain non-PASS.
- Old/new scope manifests are versioned separately. Current cold rendering
  corrections are bound by [revision4](source_authority_changes_v4.json);
  prior versions remain intact. The complete current Q12115 directory has
  111PASS. The fresh native broad run has1197PASS/2historicalSKIP; those two
  obsolete fixture placeholders are not reported as executed behavior.
- The public target/account gallery exports both themes and PNG/SVG/PDF from
  the real completed result. It is source execution, not installed-wheel or
  observed-market qualification. Visual inspection is separate from arrays.
- Visual review identified a forced zero line that made small positive equity
  movements hard to inspect. Absolute equity/unit-NAV/physical-funds lines now
  autoscale to their unchanged complete data; no extrema or negative NAV are
  clipped. Whole-second UTC ticks omit only redundant zero nanoseconds.
- Retained evidence remains within64MiB. Future identical source-pin sets use
  read-only content-addressed hard links with identical bytes and individual
  command paths; old receipts are untouched. Complete comparison data remains
  in immutable JSON, while stdout prints only a compact index/ratios.

## Paired Callback And Harness Cancellation

- Two complete low-churn shards retain twenty alternating B0/B1/B2 triplets.
  The immutable `warm-generic-low-complete` aggregation verifies every source,
  contract, finance/counter hash and unique sample index. B2 median9.2366s
  compares withB015.2627s andB117.3941s. Both frozen warm-budget gates PASS;
  this does not certify other workloads or a new release.
- The initial high-churn ten-pair shard was stopped deliberately after its
  observed triplet cost forecast exceeded a bounded command. It remains
  `FAIL_RETAINED`, not a completed shard and not part of warm aggregation.
  The same twenty-pair target will use five-pair shards with their own disclosed
  warmups. No trial, clock, finance, callback, command or fill policy changes.
- Stop handling exposed a measurement-harness defect: `InterruptedError` from
  SIGTERM can be swallowed by the standard-library selector's EINTR retry.
  The handler now raises a distinct RuntimeError subclass. Two tests reproduce
  both the old swallowed exception and the corrected propagated cancellation.
  SIGINT unwound the old controller; host PID checks found all its workers
  reaped and unrelated services untouched. The attempted later signal found
  no remaining controller. Original raw samples/log/exit-2 receipt stay intact.
- This cancellation-only harness revision changes its evidence identity.
  The already completed low-churn aggregation remains self-contained; it is
  not pooled with a different harness identity. Subsequent workloads retain
  their own exact registration and are synthesized as separate comparisons.

## Mature Meta And Final Actual Producers

- `mature-event-meta-current`:40PASS across generic callback/command Python
  andRust plus reset-flat W3. `mature-v3-meta-current`:12PASS for the actual
  generic v3-next-open Python/Rust clocks. These include mature fit/rank,
  applied parameters, raw measurement/account reconstruction, off/shadow RNG
  and unavailable/future market/label/model rejection.
- Scalar three-cutoff matrix:127PASS/3SKIP; portfolio/basket/arbitrage/delivery:
  92PASS/12SKIP. All these skips explicitly reject comparing their own account
  to an inapplicable same-close scalar scorer. Their original-account checks
  run; the skipped comparisons are not PASS or missing engine implementation.
- Actual renderer coverage now additionally executes generic callback,
  activation-time command tape, numeric reactive, Mode1/4/5, APF and a selected
  diagnostics-first Mode5 procedure. No financial source patch was needed.
  Initial test receipts retain duplicate profile/report-level rejection, an
  entry mistakenly placed at initial-state bar0, and a full-result witness
  backdated before the actual search. Correct fixtures honor the existing
  factory/activation/availability contracts, not weakened production guards.
- `public-final-source-v5`:128PASS in133.29s pytest time; whole source pin
  `fb88af231a012eea799268d2d7206c2d147840491e5d6f069105d0a33bfdfec2`.
  Rendering does not repeat analysis/calibration, mutate the original record
  or present full-development evidence as independent OOS. This replaces no
  original receipt and does not complete the remaining performance/cleanup.

## Owner-Approved Retention Amendment

- The64MiB retained guard stopped `warm-wfo34-final`; original registration,
  partial rows and `FAIL_RETAINED` receipt remain intact. No financial failure
  or complete twenty-pair certificate is inferred from this interrupted shard.
- The owner approves96MiB retained only. The original plan hash and all other
  limits/gates remain frozen; subsequent entries bind a separate amendment hash.
  Byte-identical historical source pins will share storage, preserving every
  original path/content hash. Failed JUnit/log evidence is not deleted.
- Timing confidence intervals are now also disclosed when actual counters are
  unavailable, with a separate descriptive latency/RSS-only classification.
  The overall same-work gate remains INCONCLUSIVE; missing counters are never0.
  Original measurements/summary gates are not rewritten or selectively pooled.
- `retention-amendment-tests`:4PASS. `pin-deduplication-v2`:PASS;83 source-pin
  paths/hash values preserved,4,472,832 allocated bytes and the same actual
  available-space increase observed. No JUnit/log/artifact was removed.
- `warm-wfo345-report-v2`:20 final-core matched repetitions each forMode3/4/5
  and reporting; financial hashes/lineage match. Full gates remain INCONCLUSIVE
  because historical actual counters are unavailable and latency intervals
  cross limits. The command PASS certifies collection/custody, not those gates.
- High-churn generic callback:four bounded five-pair shards completed and
  aggregated with unique indices0..19, identical host/harness/core/native pins,
  and36 disclosed warmup rows. Both comparisons PASS; no partial old shard enters.
  B0/B1/B2 median20.9916/23.4546/16.8836s; B2 ratios0.8043/0.7198.
- Documentation review maps40acceptance items. Focused composition14PASS and
  final reconciliation16PASS (overlap) close reset-after-liquidation, changed
  fee/slippage policy decisions and synchronous slow/failing sink witnesses.
  Current numeric/data/handshake321PASS; one old-installed-extension-only case
  is explicitly deselected on the private candidate. No accounting/Rust patch.
- Built-in dynamic model triggers and generic bar-open/funding-forecast signal
  APIs are not claimed. Fixed schedules and existing actor/data-availability
  proofs retain their exact scope; unsupported schedules reject before work.

## Final Measurement And Collector Reconciliation

- All17primary workloads complete20warm pairs and5fresh-interpreter samples
  per arm, with unchanged financial hashes and recorded WFO lineage. Seven
  warm comparisons PASS;22lack old actual counters and5have noisy timing
  intervals. Neither source/command PASS nor a faster median waives these gates.
- APF384/2048 both sizes complete. Canonical output and cache capacity match;
  2048prepared p50 falls21.0945s->0.3390s, fresh22.1726s->16.1307s. This is
  five-repeat descriptive request cost, not a changing-candidate WFO speedup.
- Collector review found a real assembly defect before publishing: multi-case
  raw files were not filtered per workload. A red witness retains1FAIL/7PASS;
  after the narrow filter fix8PASS. Actual raw data/engine/methods are unchanged.
  Final memory summaries contain exactly20B2observations for each workload,
  not a combined count from neighboring cases. Descriptive CI reanalysis keeps
  original comparisons/gates intact and drops warmups explicitly.
- `final-evidence-reconciliation`:PASS, no missing proof or warm/cold cell.
  Generated full artifacts live under `closeout-v1`; compact public summaries
  retain exact hash references without distributing local raw receipts.
  `public-evidence-summary`:PASS. Source status is
  SOURCE_QUALIFIED_PERFORMANCE_OWNER_REVIEW, not unconditional phase exit.
- Host-verified cleanup remains the last operational step; no Q121-16,
  installed candidate, CI, push or release is authorized.
