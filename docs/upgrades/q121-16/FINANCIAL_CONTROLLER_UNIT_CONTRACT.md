# Financial Controller Execution Unit

Existing Q121-16.7/R04 within the continuing completion authority. Independent
[final dependency review](FINAL_CLAUSE_DEPENDENCY_ADMISSION.md) identifies the
real missing mapping, not a missing native producer. This prospective contract
precedes source edits; no existing outcome/gate/default is changed.

## Unit And Ownership

Opt-in `scoring_unit="native_bar_controller_completed_ohlc_range_phases_v1"`
on the existing financial ledger builder/reader. This unit counts completed
native execution-range visits, not daily NAV/Sharpe samples, requested ranges,
last bar IDs, opens, incomplete ranges or external metric work. It is comparable
only within that explicitly named execution unit; no conversion to scalar
reducer/calendar units. Existing V1/V2/V3/default output stays byte-equivalent.

Add frozen `FinancialControllerExecutionOriginV1` facts: invocation, request
digest, Python producer revision, native source revision, origin kind, source
references, optional opening native/controller snapshots. One exact origin per
original bridge when declaring its new work. Missing origin leaves that native
unit unavailable; extra/duplicate/wrong identity origins reject. These facts
are supplied custody, not independent source authentication.

Two origins are allowed:

* `fresh_public_bridge_v1`: no opening snapshot invented. The qualified public
  static/feedback factory creates a new account/controller accumulator, without
  imported work counts. Count baseline zero is a source-proven constructor
  property, explicitly not an observed opening getter. Exactly one original
  batch or constructor crossing, complete source/task/request/physical binding,
  and distinct account owners are required. Account generation is a COMMIT
  cursor, not zero/freshness evidence. Existing checkpoints internal to that
  one invocation do not create another execution unit.
* `observed_native_prefix_v1`: actual supplied opening native snapshot; a
  controller opening snapshot is required for a controller account. Same owner,
  nondecreasing commit generation, same configured controller identity/contract,
  known monotonic counters and complete producer custody are required. Subtract
  initial fills, commands and completed ranges; never sum inherited prefixes.
  No restore/checkpoint feature or missing observation is fabricated. Multiple
  bridges with the same owner retain V3's overlap rejection, not a new resume
  claim; source population qualification remains separate.

## Reduction And Non-Promotion

Map only the three native coordinates (fills, commands, execution ranges) to
their qualified deltas; keep strategy dispatches, callbacks and FFI crossings
unchanged. Event-only execution ranges are NOT_APPLICABLE/null, not zero; original
fill/command evidence remains separately required. Invalid/partial/capture-error
custody never becomes a complete leaf. Only V3's exact legacy unsupported-calendar
reason can be replaced after all origin/controller/native checks pass; no other
reason, failed/unstarted task or metric gap is dropped. Raw prefixes remain.

Ledger V4 exposes unit/delta/origin support and the existing six-coordinate
reduction. It never sets full-study/required-population qualification true.
Missing original-shadow/RNG/work stays UNKNOWN; historical timings/verdicts and
financial accounts do not change. No source math, strategy, fee, NAV, Ridge,
sampler, optimizer, account engine or native binary is changed.

## Admission

Source/cold implementation and tests only now: existing ledger/capture ownership,
one focused mapper module and negative/default/immutability tests. Preserve exact
source preimages before edits. Two disjoint source sidecars (tests and fresh-
constructor review), <=32MiB reads/60s commands each, deadline10:25UTC. Charge
an additional120s conservatively: source bookings660s within900s original cap;
whole1800s/original11:02:59UTC stop unchanged. SourceRSS512MiB, retained48MiB,
scratch64MiB, disk5GiB+112MiB. No SDK/native finance, optimizer/fit or rebuild now.
Cold reuse original controller/financial-WFO packets only after pure/default
gates; exact core producer/installed admission is registered separately if needed.
No Rust build, study rerun, CI, release or another research direction.
