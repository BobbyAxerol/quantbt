# Native funding costs in physical-account action reports

27 November 2026 UTC. [Admission](NATIVE_ACTION_FUNDING_COSTS_ADMISSION.md),
[ADR](../../adr/ADR-Q121-020-native-action-funding-costs.md),
[result](native_action_funding_costs_result.json). Funding already affected native
action net PnL. The action funding-cost field now receives its actual native
allocation where units and complete lifetime evidence permit it. Existing
endpoints, action plans, completion and authoritative net remain unchanged.
This is reporting over existing accounts; no matching/accounting rerun.

The current-operation correction lineage is shared with the existing fee
projection. Superseded payment facts stay in the source but are not added to the
current vintage twice. Every funding root is checked against its actual signed
seven-bucket postings through correction deltas, after separately retaining its
current fees. A balanced final account cannot hide a wrong root amount, currency,
owner or fee. Native capital, borrowing, interest and other channels are not
silently reclassified as funding. Complete imported physical-action histories
aggregate genuine segment costs after existing currency/basis/resource/frontier
continuity checks. Missing history retains its unavailable status.

`closed_action.source.funding_attribution` has schema
`quantbt.native-action-funding.v2`: native operation references, current per-
account/currency counts, nonzero historical/current funding activity and source
identities. V2 actions additionally expose `native_funding_counts`; V1 exposes
`funding_native_count`. A paid debit−5 gives allocated cost5; a credit5 gives
cost−5. This field is descriptive under authoritative net and is never deducted
from net again. Trade denominators and action membership are unchanged.

Any nonzero foreign funding activity makes a report-currency scalar unavailable
without recorded conversion basis, including offsetting foreign payments with
zero net and a superseded foreign amount corrected to zero. The native vector
remains visible. Native actual FX cash stays in net; no rate/price/equity proxy
is introduced. Foreign capital and strategy/package shared-owner requirements
retain their existing explicit boundaries.

## Validation and original financial evidence

2298pure tests PASS on source and each exact installed target, including48new
funding, correction, history, signed-cost, root-posting and FX-activity controls.
One new literal paid-funding carry case proves net1975counts, fees8 and funding
cost17 across imported owners; another proves a foreign zero-net vector cannot
invent a zero report-currency cost. These are authored fact tests, not executed
financial accounts. Architecture PASS.711old Python members and all510Rust inputs
are hash-exact. The existing singleton action net kernel and moved fee-vintage
prefix/tail have exact source joins. Native977+166+47product+6recorded+12safety
evidence is inherited unchanged, not rerun in this lane.

Source and both installed readers deny native imports and all execution paths.
Each reads52original report views over49saved accounts plus three joined history
views.49views remain available; three standalone imported suffixes remain
unavailable because lifetime history is missing. Net PnL, support, winrate, fees,
completion and other preexisting metric rows are exactly unchanged. Native
funding allocations are independently compared with frozen original count
oracles. All1088original raw paths, missing raw book and old unknown prefixes
stay intact. There are zero new accounts, native sessions, fills, native builds,
Nautilus controls, optimizer/private alpha work or financial replay.

| Original scope | Qualified action allocation |
|---|---|
|19recorded corrected entry and late fill/funding orders|cost5/5/0, native action nets13/13/18 unchanged|
|19busted entry|fee1/funding cost5, action−6; trade count0/winrate null preserved|
|18supplied/model product rights and variations|actual signed funding and corrected fees once; original action nets preserved|
|16inverse/foreign funding with actual conversion|native currency1 funding−50000 retained; scalar funding cost remains unavailable; action net74.88 unchanged|
|15imported multi-account cash/capital/debt history|joined action nets10/0, fees6/0, funding0 preserved; standalone suffix without history remains unavailable|

Retained operational failures: the first cold harness incorrectly expected a
standalone imported suffix to be available, and the added literal history fixture
initially used another fixture's account0 posting helper for account7. Both
guards correctly refused. Their logs/partial reports remain, with no financial
execution/retry. The first715core pair is retained; a corrected pair adds the
strict foreign-activity rule. Two local offline core wheel/sdist producers and
two sdist-wheel rebuilds; the exact native11 wheel is reused, with no native build.

Current715core wheel `8c636c83ebdd2af85e2dc99b82f410385a6b97bd27fb37052f029e9b7bfbc63a`;
sdist `b354a4e3371c55209b4694fdacf0378327700c321c750f573b4648ccf6414dc6`;
reused native11 `ce66983bf7a53893bc37cd91d0cb7b12cfb2693009e3810805c93dc74000612f` / ELF `e6a636040f66edc4deb1154fba00bc09af7d84b574898ed6885d288e8e0b72d8`.
Only ignored inactive20scratch and exact superseded19consumer sites may retire
after host PID/FD/maps review and two inherited protected SHA reads. Keep current
20sites,06dependency, all sources/data/alphas/raw/failed reports/artifacts/offline
cache and the protected Codex recovery archive. The terminal records actual
free-space change and the local commit. No CI/release/push/default promotion.

General imported trade/product/strategy/package/FX-capital outcome authority,
general durable cross-feature restoration and native general margin/partial/
async/FX/hedge remain required work. Python V4/V5static linear-perpetual and named
native certificates remain scoped. Nautilus remains opt-in owned stop; OHLC/OLHC
remain declared simulated paths. Whole requested completion is false.
