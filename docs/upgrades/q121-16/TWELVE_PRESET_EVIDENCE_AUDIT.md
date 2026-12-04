# Twelve-Preset Evidence Audit

15 November 2026 UTC. Read-only source/receipt/JSON-field/hash inspection; no
imports, tests, decode, renders, accounts, native calls, builds, network or
commits. This document is the only audit write. No phase gate is closed here.

## Exact Identity Map

`src/quantbt/viz/domain_views.py::PRESETS` contains exactly these 12 names.
Seven accepted visual **roles** are 28 requests / 282 pages / 592 export files,
but only **six distinct preset names were directly rendered** in those tranches.
Triangle and basket both use `arbitrage`; shared native uses `portfolio`.
`replay` has source/public-wrapper qualification, not a separate actual render.

| Preset | Correct retained source / branch | Current evidence and remaining boundary |
|---|---|---|
| `account` | N05 saved `BacktestResultV2`, ordinary account branch | Four-role artist/export PASS on a cold field adapter; not a restored public instance. APF/native account aliases have different result-dependent meaning. |
| `target` | Same N05 result, genuinely produced by `QuantBTEndpoint.pct_equity`, `close_target_v2` | Historical genuine target-route artists; new target-specific cold projection/size/export tuples not in the seven-role roster. Desired contract-unit path is unavailable. |
| `portfolio` | Accepted Stage 3 shared-native packet, native research branch | Actual cold public-wrapper artist/export PASS. Single-symbol N05 portfolio alias is not shared-capital or attribution proof. Ordinary portfolio route also has historical artists. |
| `event` | Ordinary account projection; genuine event provenance must come from event-route evidence | Historical generic callback and command-tape public-route artists. N05 can exercise retained-account/fill-absence projection, not event execution. Missing current cold tuples and route-reuse binding remain explicit. |
| `intrabar` | New accepted three-bar public result | Actual public producer/full capture/accounting/readback PASS; charts still pending at this audit snapshot. Keep its two actual fills despite flat bar-end positions. |
| `reactive` | Ordinary account projection plus explicit policy-unavailable tile | Historical genuine numeric reactive public-route artists. N05 can exercise projection/absence only; it supplies no callback/wake trace or reactive producer provenance. |
| `arbitrage` | Accepted triangle and basket native packets | Two actual cold public-wrapper roles artist/export PASS; native NAV/inventory/package/fees, not invented spread or leg PnL. Ordinary retained-report branch is separate. |
| `options` | New accepted 32-snapshot/four-instrument public result | Actual public producer/full capture/accounting/readback PASS; charts pending. Four fills and 12 rejected packages remain, with open marked inventory. |
| `financial` | N05 calendar financial snapshot | Four-role cold-adapter artist/export PASS; no inferred NAV/TWR history or live-owner restoration. |
| `apf` | Five-account joint canonical `APFResult` | Four-role actual APF public plot artist/export PASS. Physical funds and unit NAV remain separate. |
| `replay` | Same accepted native research packets under explicit replay selection | Source dispatch, public-wrapper forwarding and alias/page identity qualified; no extra rendered route. Native replay is not the ordinary account replay branch. |
| `wfo` | Pinned original populated 2x19 selection table | Four-role shared public-domain cold route artist/export PASS; no optimizer rerun. R/Q and authoritative continuous-scope account remain unavailable. |

Evidence sources: [four-role report](VISUAL_FOUR_ROLE_REPORT.md),
[native report](DOMAIN_NATIVE_VISUAL_REPORT.md),
[two public producers](DOMAIN_TWO_PUBLIC_PRODUCER_REPORT.md),
[native source qualification](DOMAIN_VISUAL_SOURCE_REPORT.md), and
[original inventory](PACKET_B_PRESET_INVENTORY.md). Older statements that the
intrabar/options results are missing are superseded by the producer report,
not retroactively changed into rendered PASS.

## Original Account Packet And Fields

Use `tools/q121_runtime/apf166_visual_inputs.py::ACTUAL_SOURCES['account']`:
`.maturin/q121-16-8/attempt-001/night-n05-04/consumer-wheel/account-full-output/manifest.json`.
Manifest SHA256:
`b85540ae943a8a7c797a7bb0868db0839c887b93abf7253943050c32145621db`.
This audit rechecked its raw-file hash and all 17 referenced JSON member hashes;
it did not decode numeric buffers or rerun their accounting.

The original `account-intent.json`, `account-request.json`,
`account-identity-before.json`, `account-returned.json` and
`account-assertions.json` bind the save-first installed-wheel call and retained
output. Producer code is `night168_consumer.py::account_consumer`, using the
Q121-15 public example recipe. Original receipt says 128 hourly rows, positive
fee-bearing positions, plots NOT_RUN at production. The later four-role tranche
supplies the account renders. Original versions are core 1.2.1/native 0.4.4;
this is not a fresh installed-source certificate.

| Retained field / provenance | Legitimate chart use / limitation |
|---|---|
| `equity`, `initial_capital=20000`, `returns`, `closes`, `leverage`, liquidation fields | Original observed account path and initial-capital-anchored DD. No new account or scope baseline. |
| `positions` / `symbols` | 128-row single-symbol accepted contract units; original label is `Position_DEFAULT` / `DEFAULT`. Requested `SYNTHETIC` is explicitly ignored for legacy compatibility; do not relabel it. |
| `fees`, `funding`, `margin` | Original posted cost paths and timestamped `initial_margin` / `maintenance_margin`; no recomputation/double deduction. |
| `diagnostics` | `turnover`, `rejected_orders`, `reject_code`; the shared rejection panel consumes only `rejected_orders`. No invented canceled-action history. |
| `metadata.engine_id`, `engine`, execution contract | `close_target_v2`, same-close target execution, bar-close signals, first target not executed; `target_intent_kind=pct_equity_transition`, Rust transition authority. This is target/pct-equity provenance, not event/reactive provenance. |
| Desired path | No canonical `target_units_report`. `legacy_requested_positions_report` and transition processed signals are not desired contract-unit quantities; keep `desired` UNAVAILABLE, never relabel/re-size them. |
| `fills`, `orders`, `trades`, report tables | Lists and retained fill/order tables are empty. Native compact metadata nevertheless records seven committed fills and positive total fees. Empty detail is not zero activity; fill-detail panel is UNAVAILABLE. |
| Currency | Stored run config names USD, but current `unit_for` does not read that nested config. Without an authorized canonical currency handoff its actual label is `account currency (unspecified)`, not silently USD. |
| Policy / wake | No typed callback/wake projection. Current reactive adapter always emits policy UNAVAILABLE and says retained accounting is not a policy replay. |

The manifest contains all 17 `ACCOUNT_FIELDS`; `read_field_input` makes a
`SimpleNamespace` view adapter, not a restored `BacktestResultV2` instance.
Its guarded `build_input_view` currently permits account source presets only
`account` and `portfolio`. It **rejects** `target`, `event`, and `reactive`.
The underlying public `build_domain_view(source.view_data, preset=..., scope='auto')`
can project them; a new harness must use that route explicitly or qualify a
narrow helper extension, never claim the old helper already supports them.

## Target, Event And Reactive Obligations

Static branch census for this exact N05 source, not newly executed results:

| Request | Expected panels | What it can establish |
|---|---|---|
| `target` | `equity`, `drawdown`, `exposure:DEFAULT`, `desired` unavailable, `costs`, `margin`, `rejections` (7) | Genuine retained target-account projection; missing desired path disclosed. |
| `event` | Same seven plus `fills` unavailable (8) | Event-named cold projection/omitted-detail behavior only, still identified as `close_target_v2`. |
| `reactive` | Event set plus `policy` unavailable (9) | Reactive-named projection and honest policy-absence behavior only. |

Yes, this adapter legitimately validates those **projection and unavailable-data
contracts**, after explicit harness admission and actual checking. It cannot
create event/reactive endpoint conformance, positive fill/wake evidence or an
original live result method. Preset selection is not an engine check: native
financial and WFO metadata can divert dispatch; assert the intended domain,
preset, scope and unchanged source identity, not merely successful construction.
An intrabar result relabeled `target`/`reactive` is not substitute provenance;
changing its preset also removes intrabar-specific levels/rejection-bit handling.

Historical V5 receipt/log authenticate 128 PASS, including real `pct`, `generic`,
`commands`, and `reactive` artists at 1400x900 in both themes. This audit matched
the receipt's source-pin/log hashes and current hashes for the three relevant
test files plus `domain_account.py`, `domain_retained.py`, `domain_data.py` and
`domain_api.py`. `domain_views.py` has since changed for native research dispatch;
the renderer has later fixes. Therefore preserve historical route PASS, but
record targeted current dispatch/dependency reuse before promoting it. The
historical tests are not new mobile/export or final installed qualification.
Exact witness root is `.maturin/q121-15/attempt-001/public-final-source-v5/`
(`receipt.json`, `source-pins.json`, `command.log`, `junit.xml`); corresponding
tests are `tests/q12115/test_actual_route_rendering.py`, `test_public_plots.py`
and `test_domain_views.py` in that same test directory. Native replay's source
witnesses are `tests/q12116/test_native_financial_history_views.py` and
`tests/q12116/test_domain166_render_plan.py`, not a replay runtime export.

## Numbered Next Tasks

1. Finish the already separate intrabar/options work from the two accepted
   result manifests: actual public `quick_plot`, both themes and both registered
   canvases, every page, numeric/mask/clock/fact checks and PNG/SVG/multipage PDF.
   Decode/recheck only under that lane's admission; no producer rerun.
2. Admit the N05 source explicitly for `target`, `event`, `reactive`; pin its
   original provenance and fields above. Qualify the exact 7/8/9-panel census,
   missing fields, immutable snapshots and shared public dispatch with execution
   disabled. A Namespace builder call is not a public result-method certificate.
3. Plan and render the missing three-name cold combinations (12 logical requests
   across two themes/two canvases), retaining actual preset headers and absence
   tiles. Compute pages/resources prospectively; do not extrapolate the old
   one-page account figure or drop panels. Label event/reactive outputs as cold
   projections of a target account, not as their financial-route proof.
4. Join genuine historical target/event/reactive witnesses to current source
   with a scoped dependency/dispatch reuse record, including callback and command
   event routes. Keep native `replay` as explicitly source/public-wrapper-qualified
   alias, bind exact panel/mask/fact identity to accepted native renders, and
   distinguish it from ordinary account replay. Do not count alias plans or
   helper mocks as separately rendered/actual producer routes.
5. Reconcile all 12 rows with separate producer, projection, public wrapper,
   artist/export, unavailable-field and installed columns. If current route reuse
   cannot be justified, recover original saved genuine event/reactive results;
   only a genuinely unresolved producer gap warrants separately admitted minimal
   execution. No missing desired/wake data authorizes invention, automatic scope
   reduction or a finance call in a cold lane. Keep that proof OPEN meanwhile.

No additional financial producer is established as necessary by this audit.
Positive desired-unit/fill projection controls already exist historically;
bind/reuse or qualify them cold, without manufacturing data in the N05 packet.
A positive reactive wake/policy replay claim would require its own authoritative
typed trace/projection proof; the current renderer does not implement that claim.
All requested software obligations remain accounted for. Final installed-source
proof is still 16.8; 16.7 work/performance/Carry/soak and wider phase synthesis
remain separate. This audit is neither all-12-rendered nor whole-16.6 PASS.
