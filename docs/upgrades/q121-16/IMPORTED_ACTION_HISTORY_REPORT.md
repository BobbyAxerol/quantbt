# Imported owner action lifetime accounting

26 November 2026 UTC. [Admission](IMPORTED_ACTION_HISTORY_ADMISSION.md),
[result](imported_action_history_result.json). Existing financial endpoints gain
`result.with_action_history(*previous_results)` for before-execution
FinancialActionPlanV2 scopes. It joins retained facts from actual prior results;
it never replays an account or infers a trade lifetime from equity. General
requested completion remains false; continue the missing families below.
No CI/release/push/default promotion or unrelated arb/book/FFI work.

```python
# Both original executions receive the same immutable action plan before running.
previous = endpoint.backtest(financial_request=first_request, outcome_plan=plan)
current = endpoint.backtest(financial_request=imported_request, outcome_plan=plan)
# Keep the actual previous result; do not rerun it to construct history.
joined = current.with_action_history(previous)
actions = joined.closed_outcomes()["closed_action"]
```

Without prior authority, imported opening positions, liabilities and foreign
capital retain their existing unavailable status. A complete history proves
contiguous frontiers, stable logical membership, native account/currency/
instrument definitions and limits, all seven cash buckets, exact position/
basis/realized state, reservations/resources and transfer claims. Runtime owner
identities can change. Duplicate, overlapping, gapped, altered or oversized
histories refuse. The first segment requires flat authoritative reporting-
currency capital. Caller-controlled private flags are not public certification.
The source is immutable, at most64segments and16MiB of native audit data.

Every segment independently reconciles its full posting chain. Lifetime native
cash changes, corrected local fee vintages and capital vectors then sum once.
The current complete original state governs obligations. Earlier unresolved
orders, funding entitlements, claims, scheduled events, active borrowing terms
or live managed product authority cannot disappear at import; those joins refuse
and need full-state durable continuation or the still-missing authority contract.
Same-frontier new operations need explicit phase authority and currently refuse.
A correction cannot refer to a missing root in a previous imported journal.

Foreign cash remains pending until actual conversion; foreign capital without
conversion basis still blocks completion. Foreign fees remain native vectors;
no guessed FX fee is published. This produces physical-account closed actions,
separate from position-episode closed trades. Strategy/package labels do not
establish shared-account attribution or package lifecycle completion. An action
history does not silently upgrade interval episode reporting or durable restore.

## Independent native money control

Six new public requests across source, wheel and sdist comprise three pairs and
12 physical account states/12actual fills. No completed account is replayed.
Each prefix starts A/USD1000, B/USD500, buys EUR10 for USD30, borrows EUR20,
accrues EUR2interest, opens two linear units at100 with fee2, and transfers USD10
from A to B with fee1. It ends A/USD957, B/USD510, A/EUR available30, principal20,
interest2, and an open position. The prefix action remains pending.

The imported suffix pays EUR2interest and repays EUR20, sells the remaining
EUR8 for actual USD26 with fee1, then closes two units at110 with fee2.
It ends A/USD1000, B/USD510, zero foreign balances/obligations and flat inventory.
Without history its action cost basis is unavailable. With exact history, A's
closed net is10 and B's0; fees are6 and0; capital vectors are−10 and+10.
Gross position realization20, actual currency roundtrip/interest cost4 and
fees6 reconcile to net10. Two closed actions yield winrate50%; this is an
action statistic, not a claim of two closed trades. Valuation FX is not used to
invent a closed cash outcome.

All fill quantities/prices, fees, interest/repayment counts, before/after posting
values, realized positions, capital flows and original reports read cold on
both current installed targets, with native execution imports blocked. The
807original-path union includes795inherited and12new raw/metadata packets;
prior failed artifacts remain failures. Old financial results are retained and
reused under exact default/source/native joins, not re-executed.

## Regression and current artifacts

2100pure nodes PASS on source and each current installed target, including29new
history/continuity tests. The18legacy warnings declare their existing modeled
OHLC limitations. Module architecture PASS. Current708core wheel and sdist-wheel
hash is83d543e5b7d2e48f3019cf169c0df9e27e22ee17803b8f58b3b265b0c213c726;
sdist hash is e89acb237bf3df25025b8005fd0573db987046f8009431fd38b4f580036ea3bf.
One offline core producer plus one sdist wheel rebuild; no native build.
Native07b57ae612e/ELF5433a733 retains all490exact Rust source inputs and its
963+166Rust/12session safety qualification. This is exact reuse, not fresh Rust
runs. Four Python reporting modules change;703old source members remain byte
identical and one history module is new. Three existing functions have explicit
AST proofs of their unchanged default path; the V1 context/suffix is preserved.
The account, matcher, fees, funding, engine chronology and native bridge do not
change in this lane.

Only this lane's ignored inactive scratch and the two superseded14 consumer
sites may retire after host PID/FD/maps review and two full inherited SHA reads.
Keep current15sites, exact core/native artifacts, source/data/originals/FAILs,
offline dependencies,06financial dependency and protected Codex recovery archive.
The named terminal records actual reclaimed bytes before the local commit.

Required next work still includes full imported position-episode/product/
corrected-cost lineage, shared-account strategy and actual package completion,
FX-valued foreign capital, arbitrary append/restore and native general margin/
partial/async/hedge. Inspect remaining owner/preview domains under process
restart and in-process forks too. Preserve Python V4/V5static linear-perpetual
certification, declared OHLC/OLHC paths, frozen V2/V3 reproduction, separate
close-target allocation and Nautilus opt-in owned stop. This phase is progress
on the requested completion, not whole endpoint acceptance.
