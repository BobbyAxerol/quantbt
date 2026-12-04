# Opt-In Native Financial Observations V1

Status: owner-approved NAV contract; transport/report activation remains pending.
This extends the existing native account, not APF returns or financial WFO.

## Sampling And Information Rights

The optional plan declares an opening timestamp, strictly increasing grid times,
event sampling and a finite snapshot capacity. The horizon remains request.as_of.
Opening must not follow any admitted event; every grid lies inside the declared
opening/horizon. Legacy requests allocate no observation collector.

Opening, requested grids, closing and committed events use the actual existing
account. A grid is sampled after all events at that timestamp, including generated
same-timestamp callback actions. Paused callbacks never expose this exchange-side
history to the strategy. Capital operations have separate before/after snapshots,
even when event detail is disabled. Exact retries do not produce another flow.

Each event snapshot preserves scheduler economic/available/received times and
event/source/sequence identity. Grid/opening/closing rows have no invented source
identity. Position values reuse native product conventions; a premium asset value
is not relabeled UPL. Wallets retain all seven integer buckets, not only cash.
Each row also retains the supplied mark/FX value, revision and economic/available/
age clocks used by its valuation frame. An unavailable witness is not a known
price: its clocks and the invalidity reason must be read together. Missing prices
have no fabricated witness. These exchange-side artifacts are not strategy input.

The valuation frame is evaluated at the sample timestamp. Missing, unavailable
or stale marks/FX produce invalid NAV plus native issue reasons. No extrapolation,
zero substitution or reconstruction from terminal NAV is permitted. A later mark
or correction never rewrites an already recorded observation.

## Flow, Retention And Failure

Pre/post flow values describe the entire committed financial operation, including
any attached fee. They are not automatically an exact TWR factor: the downstream
return service must reconcile the explicit flow and investment-cost boundary.
This phase adds facts only; it does not fabricate Sharpe or claim TWR from NAV.

Requested observations are independent of optional audit posting retention.
Capacity/valuation errors before mutation preserve the old account. An output
failure after mutation preserves committed accounting and available history,
poisons the execution and returns an explicit incomplete artifact, never a retry.

History is append-only and shared immutably across native checkpoints. New runs
have independent account/cache/cursor ownership. Python receives typed buffers
on the cold path; copies and pickle reconstruction must retain immutable backing.

## Qualification

Independent tiny controls cover opening, no-fill MTM, borrowing/claims, external
flows, delayed facts, sparse grids, same-clock events, missing/stale/future prices,
negative NAV, exact duplicate facts, retentions, checkpoint/reset and prefix
mutation. Callback chronology and partial-output failure receive separate proofs.
No optimizer, private alpha, network, remote gate or release is authorized here.
