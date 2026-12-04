# OMA-01 source binding and scope freeze

The maintainer approved the 12-track plan and static OMA-01 work.
The [source binding receipt](oma-01-report.json) records exact symbols,
Git blobs, artifact hashes, affected tests, fixtures and requirements.
The [OMA guide](../../../upgrade/QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma02)
and [unified plan](../../../upgrade/implement.md#oma-01) own the scope.

## Source and artifact checkpoint

| Role | Exact source | Evidence available |
| --- | --- | --- |
| OMA worktree | Setup `8bd349107eecd76eb10d35280e7588dba2bc8e79` on Q121 /102 `f97613b6e73bb62ad6e60395e5575af1aa0d3c54` | Source and offline core/native package identity. The /102 report covers executable price-grid reserve with bounded IOC and restore controls. |
| Q121 comparison | /103 `9ebc46e4673b1702073c08ca120d1f286471895d`, /104 `7b10c5e7f53a310a03cda75bb2426636f1d6ebed`, /105 `1bbbcbf0af94724f31919729f4d8bb5d8840b7e6` | /103 qualifies modeled quote FOK, freshness and bounded restore. /104 changes canonical signed outcome arithmetic. /105 uses native cash strictly before an inclusive report start while retaining qualifying closes at the boundary. /104 and /105 inherit the /103 native ELF. |
| RI comparison | `aafeeb8bf04cf6daec636bcd653e584144bcf049` through custody on /105, candidate `09a160d4df7c15f54f8d77ce11f1eba46125b9ae`. | RI passed 63 synthetic reporting/consumer and authored funded-history cases on exact source and independently on both installed core wheels. Fresh native/runtime and authorized cold restore remain open. |

The OMA guide is preserved byte for byte. Both companion guide hashes
match its source register. Applicable sources include local
`AGENTS.md`, `CONTRIBUTING.md`, the two planning ADRs and
[ExecutionPlan ownership](../../architecture/execution-plan.md).
The Git and configuration snapshots in the JSON bind the relevant
rules, SDK docs, packaging and dependency locks. The Python core
package is `quantbt-engine 1.2.1` and the paired native package is
`quantbt-native 0.4.4`. Existing producer receipts are used at
their exact source/core/native tuples. This phase reads wheel
metadata and archive members without installation or imports.

## Track and public route binding

Source symbols below refer to /102 unless another checkpoint is named.
Tests are exit candidates. Their presence is a source finding, with
execution status recorded separately. Each OMA phase keeps W1–W7
and the cross-references in the guide. The JSON also records the exact
symbols of the factory/run routes and all 188 namespaced requirement IDs.

| Guide | Public route | Source and symbol | Owner | Clock and capability | Evidence | Exit test | Gap |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OMA-01 §§2, 14, 16 | Existing factories, `backtest`, `simulate`, `walk_forward` | `QuantBTEndpoint`, `ExecutionPlan` | OMA census, endpoint owner SDK | Route/backend/retention and preparation identity | Source and pinned artifact metadata | SRC-01…08 and SDK-01/02/14/15, including installed origin at the runtime gate | Sync decision, installed OMA smoke, original Dynamic Grid grant and repro |
| OMA-02 §§3–4 | Static native-currency orders through `venue_binding` | `VenueExecutionProfileV1`, `VenueAttachedBindingV1`, OKX SWAP and Binance USD-M adapters | OMA policy, Q121 effective-rule application | Definition effective/available clocks, attached subset only | `test_venue_attached_binding.py`, `test_public_effective_rules.py` | POL-01…08, DAT and COR-01…04 pre/post and unknown effective-time fixtures | Source-bound profile transition and venue/account applicability receipts |
| OMA-03 §§5, 12.5, 12.9 | Native-currency FillReplay, target and shared portfolio | `FinancialReplayRequest`, `CarrySessionV1`, `reduce_unit_path` | Q121 ledger and reducer, OMA field policy | Actual postings, due flows and committed valuation. FillReplay uses supplied facts | /104 signed accounting and /105 inclusive boundary receipts are newer comparison evidence | RES-01…08, R1M and COR-14/15, fee/borrow/release and fixed-facts flow test | Profile-specific withdrawable and credit views, integrated /105 consumer evidence |
| OMA-04 §§6, 8 | Native orders, ordinary/depth and bounded maintenance | `order_command_arrival`, `OrderRiskObservationPlanV2`, `CrossMarginRiskProfileV1` | Q121 admission/risk, OMA ordinary policy | Arrival preview against current revision, matching/posting later | /102 reserve grid, scoped gross margin and `test_live_order_risk_v2.py` | MAR-01…08, INT-01/07/09, both actual fill orders and partial recovery | Qualified net/hedge profile tables, eligible order loss and tier portions |
| OMA-05 §§7, 12.7 | Typed native risk, option/package routes | `RiskRequest`, `assess_risk_v1` | Q121 shared risk, OMA exact profile/fixtures | As-of mark/FX and risk scope. Generic gross and declared scenario capabilities | Source and joint-risk/package fixtures | PMR-01…08, INT-05, joint marks, option risk numerator and missing-input guards | Exact risk units, account eligibility, spot-in-use and MR components |
| OMA-06 §§8–10 | Static lifecycle and native reactive orders | `InformationViewV1`, `run_native_financial_orders`, `NativeFinancialStreamSessionV2` | Q121 scheduler/feedback, OMA trigger policy | V2 next-bar close, V3 next open, V4/V5 declared path and received view | Event chronology and stream binding tests. Narrow attached route | TRG, CLK, INT-02/10 and COR-12 pair sequential/sealed-batch and verify client prefix | BAR1M suffix, receive frontier, native transition and retry combinations |
| OMA-07 §10 | Explicit orders, native order/depth replay | `order_match`, `fill_depth_order`, `would_self_trade` | Q121 matcher, OMA profile oracle | Eligibility, one opportunity budget and modeled/observed evidence classes | /103 receipt, Q121-09 journal and native eligibility tests on /103 onward | MTX, EX1 and COR-05/06/09…11 including STP × FOK, arrival liquidity and restore | Master-group STP modes, side effects by profile and tested feedback scope |
| OMA-08 §§11, 13 | Intrabar brackets, native algorithms and Grid/DCA routes | `AlgorithmBracketV2`, `ExecutionAlgorithmTask`, `prepare_intrabar_request` | Q121 task state, OMA slots/pilot | Activation, commitment, effective cancel and fill-relative anchors | Q121 bracket journal, 12 scoped public partial-parent accounts and 31 actual fills | ALG, INT-03/04, locked DG treatment and post-late-fill protection controls | Native vs synthetic parent scope, hard cap proof, original user alpha evidence |
| OMA-09 §12 | Portfolio/basket/arbitrage and APF comparisons | `QuantBTEndpoint.portfolio`, `family_config_values`, RI `compare_joint_replays` | Q121 account/package, OMA contention, RI reads | Serialized physical resources, actual package legs and independent settlement clock | Public atomic and joint-risk tests. RI resource evidence and RI-10 PLAN_ONLY | PAK, INT-05…07 and COR-15, concurrent resource and failure/finality controls | Same-scope full replay, coherent lower marks and exact native RFQ/spread applicability |
| OMA-10 §§12.3, 12.6 | Native maintenance/close and outcome reporting | `maintenance_place`, `restore_financial_stream_checkpoint_v2`, `produce_completed_outcomes` | Q121 action/posting, OMA channel proof | Breach vs authorized execution versus settlement and terminal report | /102 and /105 scoped receipts | LIQ, COR-07/08/13/14 and R1M, cancel/partial/stall and exact fee/debt traces | Venue takeover, forced repay, broader native margin/async/FX and general restore |
| OMA-11 §§14–15 | Existing SDK, WFO Mode 1/4/5, RI/APF reads | `FinancialWfoEndpointScorerV1`, `build_completed_report`, RI `read_opportunity_lifecycle` | Endpoint and Q121 producers, OMA opt-in, RI readers | Existing schedule and data roles. Report options do not authorize finer execution | Q121-15/16 journals and RI synthetic campaign parity | END, ECOA, MET and SDK default/off, explicit opt-in, unsupported, and retention/cutoff parity | Source-bound optional resolution and consumer replay-free evidence on final artifact |
| OMA-12 §§15, 17–20 | Installed public routes and opt-in Nautilus differential | Native handshake `native_financial_module`, `QuantBTEndpoint.nautilus_validation` | OMA reviewer, Q121/RI and release owners | Exact source/ABI, common execution contract, fixed comparison budgets | Q121 /102 and /105 artifacts and RI static receipt | VAL and affected Q121/RI suites plus independent oracles, exact-wheel install and rollback | Approved integrated artifact, comparator version/license, venue authority and review |

The route census includes signal/target, default and native brackets,
legacy and explicit lifecycle, reactive, fill replay, portfolio/basket,
arbitrage/options, WFO and Nautilus. The native-currency order route
requires the typed financial request. Its static venue binding has
different preconditions from the reactive information view, and
those are distinct from the fill replay/accounting-only route.
The current event clock registry also distinguishes V2 close from
V3 next-open and V4/V5 chronological contracts. The census found
no dedicated BAR1M public option in the inspected source.

## Frozen scope and fixture admission

| Profile | Binding disposition |
| --- | --- |
| Legacy/default research | Preserve existing endpoint, sizing, leverage, route and WFO selection identity. Explicit request plus data is required for BAR1M preparation. |
| Generic synthetic cash spot and ordinary linear | First literal fixtures for reserves, fees, physical scopes and funded admission. Existing producer proof applies only to its tested contracts. |
| OKX first, Binance USD-M second | Bind actual venue adapters and independently check cash, cross/isolated, net/hedge and order semantics per applicable tuple. Freeze policy mode and account-effective evidence before exact historical qualification. |
| Spot margin, inverse, expiry, receipt assets/claims and options | Retain Q121 product/ownership contracts. Native maturity, settlements, borrow and profile inputs remain explicit per tuple. |
| Exact PM, special native channels, calibrated queue/impact | Profile-gated. Declared model and historical-exact claims have separate status. Nautilus differential applies only to common supported semantics. |
| BAR1M valuation, execution/risk and scenarios | Fixed-fact valuation can qualify independently. Execution/risk uses causal eligibility, shared liquidity and feedback. Scenario observations retain their registered assumptions and identities. |

Use the guide's synthetic fixture families with the literal cases in
the JSON. Initial packs cover parent/lower completeness and late arrival,
admission and reservation, finite modeled liquidity, closing-side race,
sequential/sealed feedback, fixed-fact flow/MDD, risk gap, shared
capacity and the inclusive outcome boundary. Preserve separate
signal, execution, mark/index/FX and due-event inputs. The rows freeze
small synthetic acceptance inputs and expected facts. New observed
data, alpha runs and calibration have their own gates.

## Concurrent work and affected checks

Review uses Q121 /105, RI's /105 results and the OMA setup tip.
The pairwise inventory in the JSON distinguishes Git changes and
working changes. Q121–RI and Q121–OMA committed plans merge
cleanly in memory. RI–OMA has one append conflict. Q121 and RI
now also share the committed canonical reducer. Preserve both
checkpoints and the current working changes on integration.

Q121 owns the /103 matcher/checkpoint changes, /104 signed ledger
and /105 cash scope. RI owns the campaign and native lifecycle
consumers, including `produce_completed_outcomes` input/clock parity.
OMA owns binding and the profile-specific literal oracle. Q121's
immediate-match ownership follow-up touches matching, transport,
capability and tests in its worktree. Its owner terminal is pending
at the pin. On an approved successor, repeat the native effective-rule, price-grid, FOK,
checkpoint, ACC-01, outcome-boundary/funded history and affected
RI campaign/resource/native-lifecycle controls using the matching
wheel/profile/retention. The detached Q121-16.7 controller work
is an additional WFO/reactive dependency to check at runtime admission.

## Budget, verification and open exit gates

The static checkout review used a 32 MiB incremental disk budget for
plan, receipt and Git objects and kept the 5 GiB operational reserve.
The inventory has zero build/test scratch, extra environments, mounted
consumers, generated data and deletes. Byte and inode readings, exact
retained evidence and no-deletion disposition are in the JSON. Report
the observed filesystem delta independently of any task reclaim.
The [cleanup phase](../../../upgrade/implement.md#oma-resource-cleanup)
applies to every later build/test lane. Runtime budgets and
performance tolerances use a paired existing baseline, qualified
workload and real preflight. They remain pending until those lanes
are admitted.

The scoped source binding is ready for review. The remaining gates
are the explicit integration baseline, installed smoke/import
evidence, independent comparator attribution and license,
authorized original Dynamic Grid input/reproduction, venue
applicability evidence and integrated runtime. The source/metadata
checkpoint records no new engine, venue, optimizer, empirical or
release result. Restore the predecessor route/artifact by its
retained identity if a later authorized candidate fails. Report
the first divergence and keep every rejected or failed receipt.

## Approved /106 source and installed closeout

The maintainer approved A and B in sequence. A reached its exit
at OMA merge `8e6d84c79f5224af1aecbcdc96b9d9b7325e9163`, with
parents OMA `ef2424a` and Q121 /106
`ea03f7aa4b909f406fccc6c8e7ed246fbe825d72`. The merge matches
the predicted plan, preserves the guide hash and has the exact
Q121 execution source. The [A receipt](oma-01-106-action-a.json)
binds the compared refs, overlap, 32 retained artifact/log hashes,
source and native capability and four inherited restore successes
and two refusals. The first static verification stopped before
commit because it searched for the literal capability in a file
that imports the constant. The correction verified the same staged
merge. The dependency worktree observations remained unchanged
through the resumed validation.

B used the two approved Q121 /106 core wheel roles. Four serial
installs used one disposable target and the existing offline
tooling/dependencies. The old ELF is the /105-paired native that
was originally published on /103. Both current and predecessor
checks verified all installed package files except the installer's
rewritten RECORD and checked all loaded QuantBT and native paths.

| Core artifact role | /106 ELF | /105-paired ELF | Origins and interfaces |
| --- | --- | --- | --- |
| Direct wheel | Descriptor and typed modeled request accepted | Both guards return `MISSING_NATIVE_CAPABILITY` for `order_modeled_immediate_match_ownership_v1` | 273 module origins and 17 SDK signatures per install. API 0.4, core ABI 0.5 and exact stream V2. |
| Sdist-derived wheel | Descriptor and typed modeled request accepted | Same two pre-session refusal checks | 273 module origins and 17 SDK signatures per install. API 0.4, core ABI 0.5 and exact stream V2. |

The sole native capability difference is owned immediate match
(66 current, 65 predecessor), with identical shared descriptor
fields and stream V2 schema. The [B receipt](oma-01-106-action-b.json)
includes per-role SDK signatures, loaded ELF and core paths, artifact,
command, log and cleanup hashes. Runtime counters are zero native
sessions, financial executions and checkpoint reads.

B took 24.897 seconds with peak child RSS 217,206,784 bytes and
peak observed scratch allocation 38,555,648 bytes against the
approved 300 seconds, 1 GiB RSS and 256 MiB disk. Before each
deletion the host scan covered 170–172 processes. Only the four
exact scratch subdirectories were removed per install. Artifact,
source and retained-log checks passed and no scratch remains.
The four immediate post-deletion free-space deltas total
154,116,096 bytes across repeated installations. The filesystem
as a whole went from 15,924,424,704 to 15,923,281,920 free bytes
and from 5,650,796 to 5,650,775 free inodes over B. Those are
separate measurements. Rerun requires a fresh target install
from the preserved wheel tuple.

**Owner review.** Close the baseline and installed-origin items in
the approved scopes. Q121 has since published /107
`bb3b74dfae594f21b8a58f73ca5733f31cbd102a`, and RI authenticated
it at `e7fab96710e715a95c5283e8dc760ec770ed3d1a`. Q121 owns
the cumulative-confirmation and correction changes. /107 is a
comparison checkpoint, with OMA A/B results pinned to /106.
Original Grid, venue/comparator reference and affected active
runtime remain open. See the [next OMA-01 owner action](../../../upgrade/implement.md#oma-01-action-c).

<a id="oma-01-action-c-result"></a>
## Action C — Static /107 impact and gap disposition

The maintainer approved static review from OMA on /106. The
[C receipt](oma-01-106-action-c.json) compares exact Q121 /107
`bb3b74dfae594f21b8a58f73ca5733f31cbd102a` and RI
`fcdc7cd36d43620ebb0ad980dee171803df99e53`. Across Q121 /107
and OMA changes since /106, only the plan intersects. The receipt
pins 26 artifact/log digests, source and ABI values, five affected
route groups and five test source files. Two initial static lookups
stopped while resolving a symbol from successor working source.
The successful check resolves symbols at the sealed Git refs.

### Recorded-route impact

| Route or proof | Finding at /107 | Required verification for a future admitted OMA candidate |
| --- | --- | --- |
| Explicit native-currency recorded batch through `event_driven`/orders | `native_financial_module` needs `order_recorded_cumulative_confirmation_v1` on recorded input. `FinancialExecutionRequestV1` adds the capability for typed cumulative corrections. Public factories and compatibility defaults have the same source. | Typed component and envelope guard. Keep the older native failure before owner creation. |
| `NativeFinancialStreamSessionV2` in recorded mode | New capability is required even for an empty opening. The stream V2 declaration and native API/core ABI remain `0.4`/`0.5`. Core/native package versions remain `1.2.1`/`0.4.4`, with new artifact and ELF hashes. | Current and predecessor descriptor controls and three distinct restore cuts. Keep one-shot and resumed order, ledger and received clocks matched. |
| Confirmation, rejection and correction | A qualifying higher-sequence report on a fully filled order schedules one zero-delta receipt. A retry deduplicates. Correction targets the actual fill. Changed totals, ambiguous financial facts and correction of a confirmation follow their explicit rejection paths. | Five focused functions and nine parametrized producer cases in `test_recorded_cumulative_confirmation.py`. Check exact fill IDs, fees, cash, reserve and receipts at the recorded event and client-delivery boundaries, including before and after restore. |
| Modeled and canonical reporting boundaries | The OMA /106 installed evidence still covers the modeled immediate-match contract. Q121's current recorded changes are a separate capability. | Check impacted legacy negotiation and typed input via `test_order_business_contract.py` and `test_q121_recorded_contract.py`. Retain scoped modeled, boundary cash and canonical outcome regressions where impacted. |
| RI consumers | Composed RI `6ece518` has 83 scoped cases on source and each installed role, with the /107 descriptor and /106 refusal. Active native/runtime and cold remain owner gates. | RI owns downstream effect of the confirmation and correction on action/fill counts, opportunity denominator, as-known/settled paths and APF result provenance. |

Q121 reports 230 selected cases per source/installed role, including
23 /106 failures that pass on /107, and three checkpoint receipts.
These remain inherited producer results. C rechecked the exact
wheel, ELF and receipt identities from disk. Local installed or
active runtime claims remain on the approved /106 proof from A/B.

### Remaining gap disposition

| Gap | Source and disposition | Owner, required input and exit |
| --- | --- | --- |
| Original Dynamic Grid | OMA guide D0 values and synthetic tests retain their labels. Q121 Packet B is an opt-in TA variant with different declared economics. The available RI slot reports and pilot registry lack a source-to-run join for the original D0 within this review. | Alpha/data owner supplies a sanitized exact strategy digest and route, parameter and input snapshot, grant, opening capital/positions/reserves, fee/sizing/slot conventions and original run/trace ID. OMA binds the tuple, then proposes a separately approved replay to compare first divergence and intent/reservation/fill/slot/fee/equity. The maintainer can explicitly defer the original repro to OMA-08 with its limited claim. |
| Venue and Nautilus reference | Existing source covers modeled OKX SWAP and Binance USD-M adapter bindings. Q121 has Nautilus 1.230.0 evidence for the owned route and particular partial-liquidity/task contracts. The two reviewed offline dependency roots have no Nautilus dist-info. The historical receipts can guide the model comparison. | OMA policy and venue/data owners supply credential-free dated applicability, effective/known times, account/product/position mode, price unit and fee/margin receipts. Q121 risk/ledger owner checks independent account-level expected values. Comparator owner pins exact Nautilus source/wheel/ELF and license and uses a common-contract differential. Exact venue claims retain their guards until the corresponding proof. |
| Active recorded runtime | /107 makes a clear scoped improvement to the producer contract. RI has a separate installed/pre-session qualification. Public modifiers and recorded restore need OMA-compatible source and artifacts under a named follow-up. | Q121 owns producer semantics, OMA the route and oracle, RI the retained results. Select the /107 tuple before any OMA run. Then adopt the bounded test list and permitted synthesized checkpoint prefixes. Exit requires exact-once receipt and correction provenance, preserved balance/fee and state chronology, negative guards, scoped checkpoint proof and downstream checks when applicable. |

C reached its static exit with one worker and the 120-second,
32 MiB documentation/metadata budget plus 5 GiB reserve. The
successful source scan took under one second. It created zero
build/test scratch, installs, sessions, checkpoint reads and data
grants. Filesystem free space before the receipt was 15,881,842,688
bytes with 5,650,461 free inodes. Reclaimed bytes were zero.
OMA-01 remains open at the owner gate. The proposed
[next action D1](../../../upgrade/implement.md#oma-01-action-d1)
is exact local /107 source integration for the recorded work, with
its own approval. Active recorded/restore tests and OMA-02 have
separate admissions.

<a id="oma-01-action-d1-result"></a>
## Action D1 — Exact /107 integration

The maintainer approved D1. OMA merge
`c44340823ce7490431fb65c5243b0ad22f1eef40` has parents OMA
`2afa445e68e68334dd593e313a91aace92cfd76e` and Q121 /107
`bb3b74dfae594f21b8a58f73ca5733f31cbd102a`. The [D1 receipt](oma-01-107-action-d1.json)
records the exact tree, overlap, producer and RI receipt identities
and 26 artifact/log hashes. Only the plan overlapped incoming Q121
and OMA changes. The staged plan matched the three-way prediction,
with exact guide and scoped Git attributes, unchanged A/B/C receipts
and matching Q121 source for all shared execution files. The link,
anchor and whitespace checks passed. Q121 and RI worktree
observations were unchanged across integration.

Public SDK source and the compatibility contract were unchanged
from /106. Native API `0.4`, core ABI `0.5` and the stream V2
declaration are preserved. The added recorded capability is
`order_recorded_cumulative_confirmation_v1`. The D1 receipt pins
the sealed /107 direct and sdist-derived roles, native wheel/ELF,
the five routed requirement groups and five test sources. Working
recorded-correction changes stayed with the Q121 owner. OMA's
installed qualification remains the /106 pre-session result from B.
RI's /107 installed result remains scoped to its own candidate.

The integration completed in 3.028 seconds. Expected checkout
payload was 5,795,035 bytes against the 64 MiB disk budget, with
5 GiB reserve. Free space went from 15,865,413,632 to
15,863,681,024 bytes and free inodes from 5,650,396 to 5,650,381
over the operation. No build/test scratch was created or deleted.
The filesystem delta is an observation during concurrent work.

**Owner review.** The /107 source alignment gate is closed. The
[D2 proposal](../../../upgrade/implement.md#oma-01-action-d2)
scopes the outstanding active recorded boundary and cold restore
proof. Original Dynamic Grid, exact venue/comparator reference and
broader active runtime keep their own open items.

<a id="oma-01-action-d2-result"></a>
## Action D2 — Offline recorded runtime and cold restore on /107

The maintainer approved the [D2 scope](../../../upgrade/implement.md#oma-01-action-d2).
D2 passed on OMA source `58dcde628a35325841cc042c24159d765d10cc05`,
integration `c44340823ce7490431fb65c5243b0ad22f1eef40` and Q121 /107
`bb3b74dfae594f21b8a58f73ca5733f31cbd102a`. The [machine receipt](oma-01-107-action-d2.json)
binds the loaded ELF, each core artifact role, test IDs, import origin maps,
JUnit reports, stored/raw fixture hashes and attempt logs. The successful
/107 observations verified native API `0.4`, core ABI `0.5`, stream V2 and
`order_recorded_cumulative_confirmation_v1`.

| Role or guard | Observed exit |
| --- | --- |
| OMA source and /107 native | 9/9 named focused cases. 291 imported core/native origins recorded against the source tuple and native wheel. |
| Direct /107 core wheel and /107 native | The same 9/9 cases. 291 loaded origins verified against the two archives. |
| Sdist-derived /107 core wheel and /107 native | The same 9/9 cases. 291 loaded origins verified against the two archives, with a separate install and provenance for this role. |
| Direct /107 core with predecessor /106 ELF | Component, envelope and empty recorded stream each returned `MISSING_NATIVE_CAPABILITY`. Owner factory and batch calls were zero. |

Three fresh processes restored the exact sealed packets with verified
caller state and imported files. The receipt records the client frontiers
emitted after each restore.

| Packet | Client frontiers | Inherited / suffix original fills |
| --- | --- | --- |
| `preceding-fill` | `[13, 14, 15, 22]` | 3 / 0 |
| `current-undelivered` | `[14, 15, 22]` | 3 / 0 |
| `current-corrected` | `[]` | 3 / 0 |

All three ended with one zero-delta confirmation `[12, 13, 15, 0]`,
one authorized correction, quote/base balances of 97,980 and 200 with
zero reserve, and report fee counts `[10, 10, 10, -10]`. The focused
controls also checked the original 96,970 quote and 300 base, duplicate
confirmation and refusal when the target or attached financial fact is
invalid.

The first attempt stopped after the OMA probe advanced an already completed
native chunk. The driver restores the saved completion bit and rejects
that call. The producer harness reads the result directly for this packet.
The continued probe verified an absent pending decision, healthy finalization
and the same exact result at generation zero on the completed chunk. It then
ran the sdist-derived and predecessor roles. The first stop, log and machine
receipt remain sealed as `INCOMPLETE`. The joined exit uses seven successful
fresh processes, with zero repetitions of completed checks.

Execution used one worker and 58.807 seconds across the two timed invocations.
Peak child RSS was 271,314,944 bytes, peak allocated scratch was 38,633,472
bytes, and both lanes initially retained 671,744 allocated bytes of supporting
evidence at measurement. The host PID, FD and map checks cleared all five
disposable target generations. The final cleanup rechecked 57 protected
paths, and both scratch roots are absent. Immediate filesystem observations
across the five removals totaled +182,685,696 available bytes. Entry to final
exit on the shared filesystem went from 15,846,801,408 to 15,837,933,568
available bytes and from 5,650,251 to 5,650,138 free inodes. A rerun requires
a fresh offline install.

**Owner review.** The named /107 recorded runtime and cold cuts are closed.
Q121 sealed /108 `d0c44df61c159d778f53349b2227f4ab62b96016` while D2 ran.
Its working cumulative correction contract touches recorded ingress, the
live reserve and fee transaction, checkpoint and action attribution. RI
authenticated producer evidence and custody by `7da971ad14f413a1b000ed80ae681aac5225c669`.
Its static composition receipt at `fc149e55db8a2d3fa0f84c443609c5bef9f58956`
validates source and plan identities. RI runtime and restore qualification
for that candidate remain separate gates.
Q121 owns these execution semantics, OMA the feasibility tests and RI the
consumer evidence. D2 qualifies /107. General restore, broader profiles,
original Dynamic Grid, venue and Nautilus source authority and OMA-02 remain
open. [Proposed Action E](../../../upgrade/implement.md#oma-01-action-e)
reviews the /108 intersection and prepares the remaining owner decisions.

<a id="oma-01-action-e-result"></a>
## Action E — /108 static impact and OMA-01 scope review

The maintainers' Action E approval covered a read-only comparison and
this documentation. The [E receipt](oma-01-108-action-e.json) joins Q121
`d0c44df61c159d778f53349b2227f4ab62b96016`, RI custody
`7da971ad14f413a1b000ed80ae681aac5225c669` and RI static composition
`fc149e55db8a2d3fa0f84c443609c5bef9f58956` to the OMA /107 and D1/D2
receipts. It verifies all 20 changed files from the sealed Q121 source,
including four Python and six Rust production paths. The guide and OMA
history retain their exact hashes. The public factories and endpoint
source are byte-identical across the two producer commits.

| Reviewed pair | Common base and overlap | Owner and integration order |
| --- | --- | --- |
| Q121 `/108` and OMA `/107` | `/107` `bb3b74d`. Only `upgrade/implement.md` overlaps. The in-memory dry join preserves the Q121 `/108` closeout and the exact OMA section. | Q121 seals the producer, OMA can integrate `/108` locally after approval. Then run OMA's named consumers. |
| Q121 `/108` and RI static docs | `353fa51`. The plan and `metrics/reporting/ledger.py` merge cleanly in the text preview. | RI owns its composed candidate, reader and retained population tests. Its private composition, wheels and OMA's possible source integration have distinct identities. |
| RI static or installed docs and OMA `/107` | `353fa51`. The ledger text merges cleanly. The plan and `.gitattributes` each have one conflict hunk. | A separately approved joint merge must preserve both guide attributes and plan sections by anchor, then verify links, ledger attribution and downstream tests. |

At entry Q121 had working restatement V2 edits on eight `/108` source
paths and additional report ingress paths. Before the documentation gate
Q121 sealed `/109` `1bbaffb1bc8f74ee36f225edde0a76606d7050c5`, adding
typed authority for quantity changes after later cumulative reports.
The `/109` producer report records 398 cases per role, including all
377 from `/108`, and the V2 stream-append predecessor refusal. This
successor observation leaves its exact cross-branch qualification for
[F0](../../../upgrade/implement.md#oma-01-action-f0). RI sealed offline
packages at `cf8d590` and consumer/descriptor evidence at `d1d3bf1`.
RI's later delivery register `18fc9fb` keeps its original, runtime,
independent and delivery gates open. These are observations of owner
worktrees. Action E leaves OMA source on `/107`.

### Public route, owner and required exit tests

| Guide / public route | Exact owner and contract | Current evidence and next exit |
| --- | --- | --- |
| `OMA:SDK-02/09/11/15`. `event_driven`, `simulate(financial_request=...)`, typed and component ingress | Q121 owns `native_financial_module`, the support list in `financial_transport.py` and `q121_boundary_descriptor`. The new requirement is `order_recorded_cumulative_working_correction_v1`. Original typed request identity is retained. OMA owns acceptance of the exact loaded paths and SDK signatures. | Q121 and RI have separate artifact and guard receipts. For OMA, check source and both installed roles, typed and component guards, the empty recorded stream, API/ABI, and native refusal before owner creation. |
| `OMA:ECOA-08`, `OMA:INT-01`. Recorded lifecycle | Q121 owns `SingleOrderV1::confirms_cumulative_total` and `validate_recorded_after_confirmation`. A working or eligible terminal confirmation can publish a zero-delta receipt. Later original monetary events must follow its sequence and economic-time frontier. | OMA's proposed checks verify time and sequence refusals, confirmation deduplication and the actual correction target. Preserve economic, available and received times independently. |
| `OMA:ECOA-01/08`, `OMA:INT-01`, `OMA:VAL-01`. Recorded correction, fee posting and working hold | Q121 owns `CarrySessionV1::order_observed_report` and `prepare_order_financial` / `commit_order_financial`. The account change and refreshed reserve commit together using availability at the correction boundary. OMA owns literal oracles and profile applicability. | Working spot increase/bust/completion and atomic unfunded refusal, older price/fee corrections with fixed quantities, ordinary reduce-only linear isolated and pooled cross. Broader risk, liquidity, packages and venue authority need their own proofs. |
| `OMA:ECOA-08`, `OMA:VAL-05`. `NativeFinancialStreamSessionV2.restore` | Q121 owns `validate_recorded_confirmations` and `validate_recorded_stream_checkpoint`. V2 retains recorded identity, clocks, correction authority and exact prefix facts. OMA owns independent receipt/restore checks. | Verify five current packets and one predecessor by packed/raw hashes and independently restore on the approved `/108` tuple. Compare the client frontiers and inherited and physical suffix fill counts. |
| `OMA:ECOA-03/06/08`, `OMA:VAL-08`. V6 outcomes and retained RI reports | Q121 owns `FinancialActionPlanV6.validate_request`, `bind_stream_action` and `produce_completed_outcomes`. A confirmation without a financial operation preserves its receipt and has zero monetary effect. RI owns `reduce_ledger` and retained research/APF witnesses. OMA owns the account and action-level oracle. | Cover the known-versus-settled cutoff and signed fees, completion and opportunity count. The physical producer fixture has only one closed action at receive cutoff 35, then two after receipt 38. The scoped final aggregate is net −3, fees 6 and win rate 50%. Re-run exact RI consumers under their admission when joint evidence is required. |

Q121 `/108` preserves native API `0.4`, core ABI `0.5`, stream V2
descriptor and package versions `1.2.1`/`0.4.4`. Both Q121 core wheel
paths hash to `cd79d9be741ac87c3cbf601ae8efe68a2a14f1f120c6c4a7786e0ee27b98964e`.
The sdist hashes to `7ffbec135bff306130ca4d3f426dd16792b45510bc3f07440e23fa1e6a9383a2`,
the native wheel to `0698aa2c779736df0a4ee408e596e8e2298219d875b6c0e8309836f744e3133c`,
and the ELF to `b0d50020159ec9319279e2230d44aaf8c8d71f6baaaea5f8acbd350f9d14dd86`.
RI's composed wheels have their own hash and share the exact native.
Q121 reports 377 selected cases per role, including 20 named affected
cases and the nine D2 cases. The recorded `/107` negative roster had
18 failures among the 20. RI reports 83 cases per role, verified
origins and the capability matrix, with zero fresh financial sessions
and zero checkpoint reads in that installed receipt. E rehashed
existing sealed archives, JUnit reports and synthetic packets. OMA's
directly executed runtime receipt is the scoped `/107` D2 result.

<a id="oma-01-action-e-scope-decisions"></a>
### Open evidence and owner decisions

| Item and status | Owner, exact input and permitted use | Exit and disposition for approval |
| --- | --- | --- |
| `OMA-01/original-grid` · `BLOCKED_SOURCE/DATA` | The alpha/data owner supplies a sanitized strategy digest and route, parameters, exact data snapshot/range/calendar and grant, original trace/run digest, starting capital/positions/reserve, and original fee/sizing/slot rules. OMA binds the tuple. Packet B TA and the synthetic fixtures retain their labels. | Admit a bounded D0/DG-E0 control, match the original and record the first divergent intent, admission, reserve, fill, cancel, slot, fee or equity. Supply authorized inputs for OMA-01 or explicitly carry the blocked reproduction to OMA-08. Original and legacy parity claims wait for the receipt. |
| `OMA-01/venue-reference` · `BLOCKED_PROFILE/DATA` | Venue/data owner supplies credential-free snapshots for the applicable date, venue, account/product/position mode and region when material. Record effective and known-at times, rule and raw receipt digests, fee and margin units and lawful access. OMA owns scope and Q121 ledger owner checks the literal oracle. | `POL-01…08` and `VAL-03` use primary OKX and eligible Binance USD-M controls for raw field units, independent IM/MM and fee/reserve values, and uncertainty/refusal. Supply inputs for OMA-01 or explicitly carry the evidence as a gated OMA-02 item. Exact historical and account claims remain blocked. |
| `OMA-01/venue-reference/Nautilus` · `BLOCKED_SOURCE/PROFILE` | Comparator owner and license reviewer pin exact release source, wheel and ELF, toolchain/license and reuse rights. Use the same tape and declared costs/assumptions within common owned contracts. Existing Q121 1.230.0 opt-in receipts guide the design. | `SRC-07` / `VAL-02` compare independent status, fills, fees and positions and record the first divergence. Supply the authorized pins for OMA-01 or explicitly carry the comparison gate to OMA-12. OKX authority remains the profile and literal ledger evidence. |

Resource exit used one worker. The successful static core took 3.115
seconds. Preliminary checks stopped on distinguishing the working and
sealed plan hashes, matching flat versus nested receipt counts and
locating the Q121 plan closeout heading. The machine receipt records the
stops and gives the exact completed checks. Free disk at static exit was
15,799,062,528 bytes with 5,649,784 free inodes. The review used in-memory
merge previews and produced zero installs, build/test scratch, sessions,
restores and deletions. Reclaimed bytes were zero.

**Owner review.** E is complete. [F0](../../../upgrade/implement.md#oma-01-action-f0)
submits the bounded `/108` versus `/109` source-baseline decision. The
[F1 draft](../../../upgrade/implement.md#oma-01-action-f1) preserves the
exact `/108` integration option, budget and rollback preimage. Source
integration, runtime, the two scope decisions and OMA-02 require
approval. OMA-01 keeps the whole-phase gate open.

<a id="oma-01-action-f0-result"></a>
## Action F0 — Recorded-runtime baseline recommendation

F0 passed on OMA documentation preimage
`e209d9728a9aed3370a550c91112f33b64cea144` with the active `/107`
source. The maintainer approved the read-only comparison of Q121
`/108` `d0c44df61c159d778f53349b2227f4ab62b96016` and its direct
successor `/109` `1bbaffb1bc8f74ee36f225edde0a76606d7050c5`.
**Recommend `/109` for OMA's next source integration.** Its producer
roster preserves all three `/108` role rosters and adds V2 authority
needed for a correction to one older monetary fill after later
cumulative reports. `/108` remains the separately pinned V1-only
alternative. [Machine receipt](oma-01-109-action-f0.json).

| Comparison | `/108` working correction | `/109` typed historical restatement |
| --- | --- | --- |
| Exact producer scope | V1 working spot and ordinary linear reductions. When correcting behind the cumulative frontier, price and fee changes keep the earlier quantity and declared total. | Adds V2 with explicit `through_report_id` and `through_quantity_lots`. Downstream actual fills and their monetary roots remain intact, and revised snapshots must fit the applicable accepted order revision. |
| Inherited verification | 377 producer cases on each source/direct/sdist-derived role. Six sealed cold packets with V1 chronology. | 398 on each role. The three JUnit differences all equal the same 21 new V2 case IDs. The first focused result retains four fixture expectation mismatches from 19 initial cases. The final focused roster passes all 21. |
| OMA source join from `/107` | 20 incoming paths, 10 production files, clean plan-only overlap. Estimated 9,784,688 checkout bytes including the full text preview. | 29 incoming paths, 16 production files, clean plan-only overlap. Estimated 9,856,093 checkout bytes. Both Q121 closeouts and the exact OMA section survive the in-memory preview. |
| RI consumer evidence | Separate composed core artifacts, 83 named installed/boundary cases per role, and a later 73-case reader roster per role. | Intake `1aaf6b5`, custody `2fbabca`, static compose `f04279a` and offline packages `21c8f8c` bind RI's separate candidate `bcadd2b`. RI owns its installed, runtime and restored attribution gates. |

Q121 `/109` keeps native API `0.4`, core ABI `0.5`, stream V2 descriptor,
core version `1.2.1` and native version `0.4.4` in the compared source
and metadata. The descriptor initializer adds exactly
`order_recorded_cumulative_restatement_v2`. Both producer core wheels
hash to `e7e60866f26bed6cbe2690e94b330236ea7845677092fd2b9a6a1b2c4c2857ca`.
The sdist hashes to `8333184db9fe6adec638c458b40c6cee71a4cfff78bd50717c1b56b45be565f4`.
The native wheel hashes to `bc7b1635741047aa4f85ad2935b8ced0b9f2f7fddc221f8845f0a225cf9ad63f`
and the ELF to `d4ee8d1301aec60b8711c9990c8559f81449f2cf5c227910e4a7689ce8a48252`.
RI's `/109` wheel roles hash to a distinct digest with the same producer
native ELF. The Q121–RI preview joins the plan and ledger cleanly.
The RI–OMA preview retains one plan hunk and one `.gitattributes` hunk
for separately approved joint integration. The ledger text preview
is clean. Q121 owns execution and transaction semantics, OMA owns the
profile and literal account/clock oracles, and RI owns reader attribution.

| Guide and public boundary | Affected exact source contract | Required OMA evidence |
| --- | --- | --- |
| `OMA:SDK-02/09/11/15`. Existing `event_driven` / `simulate(financial_request=...)` typed and component ingress | `OrderExecutionRecordedRestatementV2` is an explicit typed choice. `FinancialExecutionRequestV1`, `native_financial_module` and Rust `order_request::recorded::action` negotiate the capability. Factory, endpoint and stream adapter source are byte-identical across `/108` and `/109`. | Source and both producer wheel roles with current native, V1 compatibility and `/108` typed/component V2 refusal. Keep SDK signatures and existing defaults. |
| `OMA:ECOA-08`, `OMA:INT-01`, `OMA:VAL-01`. Recorded lifecycle and account | `AuthorizedCumulativeRestatement`, `CumulativeBook::apply` and `validate_revised_limits` validate the one-root amount change and every affected accepted revision. The native account owner commits fees, cash, inventory and live reserve. Terminal lifecycle and time-at-knowledge rules remain observable. | Working increase, bust, terminal bust, chained changes and later fee-only revision, with exact quantity/money/reserve assertions. Invalid authority and conflicts leave the committed state intact. |
| `OMA:VAL-05`, `OMA:ECOA-08`. Stream append and restore | `NativeFinancialStreamSessionV2.append` applies the per-request V2 guard before native append. `validate_cumulative_restatements` and checkpoint validation bind original authority and effective quantities. | `/108` can start the existing V1 stream. A V2 append refusal preserves the V1 session state and generation. Restore five new and one predecessor packet independently after approval. |
| `OMA:ECOA-03/06/08`, `OMA:VAL-08`. V6 physical outcomes and RI readers | The existing V6 and canonical reducer consume the actual monetary root, later fills and client receipt clock. RI retains its attribution, cohort and APF read model. | Compare isolated/pooled-cross actions and signed amounts at cutoffs 35 and 38. Preserve source receipt identities, as-known versus settled results and stable opportunity count. RI owns its separate joined consumer proof. |

F0 verifies stored and raw hashes only for the six synthetic packets.
Expected frontiers are `[22, 27, 32]` for `spot-13` and `spot-20`,
`[27, 32]` for `spot-25`, `[18, 21, 22, 31, 32, 38]` for both physical
linear packets, and `[11, 14, 18, 20]` for the `/108` `predecessor-working`.
Their inherited/suffix counts are respectively `2/1`, `2/1`, `3/0`,
`5/1`, `5/1` and `1/1`. The exact packet identities and candidate
runtime case lists are in the receipt. D2 remains OMA's executed `/107`
proof. Broader financial corrections, general outcome import or restore,
and joint margin, partial, async, FX and hedge remain open.

F0 reverified 106 Git, archive/member, receipt, packet and log hashes.
The first static capability count omitted a named constant. The final
static pass checks complete descriptor entries and the exact capability
delta. The main pass took 3.331 seconds in one worker. Available disk
went from 15,763,476,480 to 15,763,468,288 bytes and 5,649,485 free inodes
at both check points. The work used in-memory previews, zero installs,
zero native sessions, zero checkpoint restores and no scratch or deletions.

**Owner review.** [F1 /109](../../../upgrade/implement.md#oma-01-action-f1-109)
requests the exact local source merge and cites its 64 MiB budget and
rollback preimage. The F2 draft is for separate approval after F1.
Both [evidence decisions](#oma-01-action-e-scope-decisions) remain open.
The latest Q121 working atomic financial corrections need their own
producer receipt, and OMA-02 remains at its owner entry gate.

<a id="oma-01-action-f1-109-result"></a>
## Action F1 — Exact local /109 source integration

The maintainer approved the exact Q121 `/109` source integration on
`feat/oma-institutional-simulation-v1.2`. OMA merge
`03b49eeecb2be20cb8bbe78f88211b69238bc45e` has first parent
`48af08ead48baca241703659b73ef4420c57ba47` and second parent
`1bbaffb1bc8f74ee36f225edde0a76606d7050c5`. The staged tree and the
merge tree both resolve to `92e0f066b8ec0afd5ad6f72ea6dfabbde3f0420b`.
Q121 `/108` is in the second parent's ancestry. The first parent
retains the exact OMA preimage and `/107` runtime evidence. [Machine receipt](oma-01-109-action-f1.json).

| Gate | Observed F1 evidence |
| --- | --- |
| Three-branch scope | The `/107`-based join had 29 incoming paths, including 16 production files. Only `upgrade/implement.md` overlapped OMA's commits. The staged plan matched the in-memory preview byte for byte, kept the two Q121 closeouts and preserved the exact OMA section. |
| Source and ABI | Staged and committed `src`, `rust` and `tests` match sealed `/109`. The public factories, endpoint and stream adapter files match the compared source behind F0. Native API `0.4`, core ABI `0.5` and stream V2 source remain on the validated contract. The added `/109` recorded capability is `order_recorded_cumulative_restatement_v2`. |
| Preserved evidence and plan | All 106 F0 pins passed again both before and after staging. The OMA guide bytes and its `whitespace` attribute match the preimage. Eleven prior OMA paths, including the historical receipts, were preserved. Scoped links, anchors and staged whitespace passed. |
| Rollback | Exact OMA `/107` docs and source preimage `48af08e`, D1 integration `c443408`, and D2 artifacts/receipt remain identifiable. The `/109` Q121 core and native identities and the `/108` predecessor ELF are bound for separate runtime admission. |

Q121 had already published `/110` `ec558eaa43bf092ff3f4e4d45c54a99893506428`
at this checkpoint. It adds the atomic multi-root account preview and
retains the `/109` public request scope. The Q121 working tree further
overlaps recorded routing, ledger and checkpoint paths. F1 used the
sealed `/109` blobs while that work continued on the producer branch.
RI verified `/110` static core reuse at `5f3ce37` and installed RI
retained-core ingress with `/109` and `/110` native at `538c17a`.
The latter is RI evidence for 24 accepted ingress decisions across four
pairings and 69 capabilities, with zero financial dispatch or checkpoint
reads. Its reader qualification and artifacts retain their RI identity.
The public grouped orders route, original evidence and broader runtime
keep their owner gates.

The timed integration took 6.451 seconds on one worker. The estimated
checkout payload was 9,858,862 bytes against the 64 MiB allocation.
Available disk was 15,572,520,960 bytes at entry and 15,570,763,776
bytes at exit. Free inodes went from 5,649,167 to 5,649,154. No build,
environment install, session, restore, scratch deletion or reclaim was
required for F1. The three-worktree snapshots record concurrent changes
and the clean OMA merge state.

**Owner review.** The `/109` source gate is closed. The [F2 proposal](../../../upgrade/implement.md#oma-01-action-f2-109)
requests a separate offline runtime gate on 50 named cases per role,
three predecessor V2 refusals and six cold restores, with the exact
cleanup inventory and budget. Original Dynamic Grid, venue/Nautilus
authority and OMA-02 remain open pending their explicit decisions.

<a id="oma-01-action-f2-109-result"></a>
## Action F2 — Offline `/109` recorded runtime and cold restore

The maintainer approved the [F2 scope](../../../upgrade/implement.md#oma-01-action-f2-109).
The local checkout at `11e7aa8bdeb445478dd6c7498da34fd9e1814d3e`
uses OMA integration `03b49eeecb2be20cb8bbe78f88211b69238bc45e` and
Q121 `/109` `1bbaffb1bc8f74ee36f225edde0a76606d7050c5`. The
[F2 receipt](oma-01-109-action-f2.json) binds each test ID, archive and
ELF, loaded module map, process, packet hash and actual result. All three
roles matched the 69-capability `/109` descriptor, stream V2, native API
`0.4` and core ABI `0.5`. Each verifies 312 imported package origins.

| Exact role | Result |
| --- | --- |
| OMA source plus `/109` native | 50/50 named cases. 21 V2 restatements, 20 V1 working corrections and nine D2 regression cases. |
| Direct `/109` core wheel plus `/109` native | The same 50/50 cases. Six fresh-process sealed packet restores on this wheel role. |
| Sdist-derived `/109` core wheel plus `/109` native | The same 50/50 cases in a separate target, with its distinct artifact-role provenance. |
| Direct `/109` core wheel plus `/108` native | Typed, component and append each returned `MISSING_NATIVE_CAPABILITY` for V2. The typed and component calls started zero native work. The V1 session reached client clocks `[3, 12, 13]`. Its state, generation zero and cumulative/suffix work remained identical after the refused append. |

The cold restore probes matched the stored/raw packet seals and caller
state, then checked exact client receive clocks and original fill
partitioning. The five current packets and one predecessor were each
restored in their own fresh process.

| Packet | Client receive clocks after restore | Inherited / physical suffix original fills |
| --- | --- | --- |
| `spot-13`, `spot-20` | `[22, 27, 32]` on each | 2 / 1 on each |
| `spot-25` | `[27, 32]` | 3 / 0 |
| `linear-isolated`, `linear-cross` | `[18, 21, 22, 31, 32, 38]` on each | 5 / 1 on each |
| `/108` `predecessor-working` | `[11, 14, 18, 20]` | 1 / 1 |

The three `/109` spot cuts ended with 95,050 quote available, 2,000
reserved, 300 base, two corrections and report fee counts
`[10, 10, -5, 3, 2]`. Both linear cuts ended with 92 and 105 quote
available, zero reserve on either account, signed action net −8 and +5,
fees 3 per action and completion at 38 and 31 respectively. The final
metric tuple is two closed actions, net −3, allocated fees 6 and win
rate 0.5. The focused 35/40 controls verify the cutoff before and after
receipt 38. The predecessor spot cut ended with 604 quote available,
zero reserve, four base and total report fees 4. The receipt preserves
orders and client clocks separately from signed financial counts.

The preliminary admission stopped before execution while converting
the existing interpreter's resolved host path to a repository-relative
name. The continuation pinned the same interpreter through
`.venv/bin/python`. The attempt is retained and ran zero installs or
runtime cases. Total measured time including that stop was 104.562
seconds with one worker. Peak child RSS was 278,638,592 bytes, peak
scratch was 38,764,544 allocated bytes and retained proof occupied
860,160 allocated bytes at measurement. Host PID, FD and map checks
cleared all four disposable installs. All 31 protected paths were
rehash-verified and the scratch root is absent. The four immediate
filesystem observations totaled +144,519,168 available bytes. On the
shared filesystem available bytes went from 15,533,174,784 to
15,531,450,368, with 5,648,901 and 5,648,846 free inodes respectively.
A future rerun needs fresh offline installation.

**Owner review.** The named `/109` recorded runtime and six synthetic
restore cuts are closed. Q121 sealed `/111`
`2627438ead2dd4daf1f91e1528f0783f0bc944e0` before the admitted run.
It moves the `/110` multi-root operation into public cumulative order
groups with one client receipt. Its producer result blob SHA-256 is
`5ce532616b2cd7ba2a09572157fe6b4cc6327e54bfcdaf4e3204277e72aa5af3`.
The producer reports 406 cases per role, including eight group cases,
four current checkpoint cuts and one predecessor. RI handoff `91b584b`
records `/110` and flags grouped ingress and account as shared contract
areas. OMA source and runtime evidence stay on `/109` while [G](../../../upgrade/implement.md#oma-01-action-g-111)
proposes the `/111` impact and candidate review. Q121 owns the public
producer and financial facts, OMA owns literal feasibility/runtime
proof and RI its downstream readers. Original Dynamic Grid, venue and
Nautilus evidence, general runtime and OMA-02 remain gated.

<a id="oma-01-action-g-111-result"></a>
## Action G — `/111` grouped correction impact and OMA-01 completion scope

G passed the approved static check. OMA is on `/109` at documentation
preimage `85b2565`, with the F1 merge `03b49ee` and F2 runtime receipt
intact. G compared sealed `/111` `2627438ead2dd4daf1f91e1528f0783f0bc944e0`
and its `/110` parent `ec558eaa43bf092ff3f4e4d45c54a99893506428`.
Recommend pinning exact `/111` through the rest of OMA-01. It puts the
previous internal multi-root account operation on the public recorded
route while preserving the 398 producer case IDs from `/109`. [G receipt](oma-01-111-action-g.json).

| Scope | Verified evidence and owner |
| --- | --- |
| Three-branch overlap | From `/109`, `/111` brings 47 paths including 35 under `src/` and `rust/`. Only `upgrade/implement.md` overlaps with OMA, and the in-memory preview preserves both Q121 closeouts and all OMA bytes. The source checkout estimate is 10,169,035 bytes. The Q121–RI plan and ledger previews are clean. RI–OMA has one append conflict in the plan and one in `.gitattributes` on the reviewed heads, with a clean ledger preview. |
| Ingress and ABI | `OrderExecutionRecordedCorrectionGroupV1`, its members, `native_financial_module` and `NativeFinancialStreamSessionV2.append` bind one new capability `order_recorded_correction_group_v1`. The initializer has 70 capabilities, with unchanged native API `0.4`, core ABI `0.5`, public factory/endpoint source and stream V2 descriptor. Q121 owns the route, OMA verifies its current/predecessor pairing offline. |
| Group transaction and receipt | `order_observed_correction_group` and `preview_correction_group` bind each accepted root, apply cash, fees and reserve together, and publish one client receipt. Check exact retry, stale source, member limit and final reserve rejection with no partial effect. Q121 owns state and postings, OMA the literal account and client-clock oracle. |
| Restore and downstream cutoff | `validate_recorded_stream_checkpoint` and legacy V1/V2 controls preserve prefix authority and independent receive/available clocks. Five packed/raw synthetic seals reverify. The V6 linear cases retain a single qualified action at cutoff 35 and reach two after receipt 38. RI owns the population, attribution and APF reader on its own composed candidate. |

The exact `/111` core wheel hash is
`48043242ccc633467e34ce9a082989115ed2197caa419fcfaebec8a196aca65f`
for both provenance roles. The sdist hash is
`8d4938f30136d63394f74f7c66d3849facfed84227200f086ef8f93b936137c6`.
The `/111` native ELF is
`5cd90c5281075164d0f14a1f282160c75a7881f34360e40d41855689ec3004ae`.
The `/110` ELF is
`f0537352b0e77ed9f91f2526adcfe7524942c03ff29f360270fd4417602b6abc`.
G verified all sets of 406 JUnit IDs as the corresponding 398 `/109` IDs
plus the same eight new IDs. Those results are Q121 producer evidence.
The final OMA phase run uses the eight group
cases and all 50 previously qualified F2 cases on each role. The two
additional proposed public probes cover member limit and working reserve
failures demonstrated at the Q121 Rust layer. The fixture rights remain
the existing synthetic scope.

RI authenticated `/111` at `55601bf`, verified custody at `103b335`,
and sealed static composition `886f670` for candidate `198457e`. Its
later `e5732b1` receipt records both offline RI wheel roles and the sdist.
Its `/110` package/ingress receipts retain their original scope. RI owns
the installed `/111` consumer and downstream qualification.
Q121's unsealed spot-reduction successor touches related group and
reserve sources. The completion proposal pins the already reviewed
single-order spot-purchase and ordinary linear reduction profiles.

G used one worker and the accepted static pass took 3.390 seconds.
Earlier checks used an approximate closeout heading and a flat RI test
schema. The final pass verifies the sealed headings, exact case sets and
RI receipt fields. The receipt preserves the preliminary observations.
The final static probe observed 15,510,425,600 free bytes and 5,648,655
free inodes. It used in-memory previews with zero runtime, install,
scratch deletion or reclaimed bytes.

**Owner decision.** The [one OMA-01 completion package](../../../upgrade/implement.md#oma-01-completion-111)
submits source integration, scoped offline and restore evidence, fixes
and reruns inside the same budget, verified cleanup and the full closing
report together. It also proposes explicit transfer of Dynamic Grid D0
to OMA-08, exact venue evidence to OMA-02 and Nautilus to OMA-12, retaining
their blocked claim statuses and owners. The W1–W7 and SRC-01…08 phase
exit can close in its approved scope after technical gates pass and the
owner accepts those dispositions. OMA-02 is the next separate phase.

<a id="oma-01-111-closeout-result"></a>
## OMA-01 closeout — Exact `/111` source and named offline runtime

The maintainer approved the whole completion package, including the three
external evidence dispositions. OMA-01 reached
`COMPLETE_SCOPED_WITH_DEFERRED_EVIDENCE` on Q121 `/111`
`2627438ead2dd4daf1f91e1528f0783f0bc944e0` at OMA merge
`c0cafa6184153853cb13f1210a39e5645546d54e`. The first parent is
`d8abadac89bc773af7e38b46cfbf17a2a9d33355`, the exact `/109` rollback
preimage. The second parent is the sealed `/111` source, including `/110`
by ancestry. The tree is `ec1b8f00341bf7f0754093f9a24ba40fd8eec57e`.
[Phase receipt](oma-01-111-closeout.json) · [Runtime and cleanup receipt](oma-01-111-closeout-runtime.json).

The merge checks kept both Q121 closeouts, the exact OMA guide and
its attributes, and all predecessor evidence. Only `implement.md`
overlapped OMA changes. The staged and committed `src`, `rust` and
`tests` match sealed `/111`. Q121's `/112` grouped spot reduction
and follow-up source remain outside this exact one-order scope.
RI's `/111` installed-reader receipt `4cb8c3f` covers 157 named cases
per role and its own grouped ingress pairing, with zero financial
executions and checkpoint reads. Those are RI-owned results. The
later `/112` checkpoint is comparison evidence.

### Named runtime results

| Gate | Actual exit |
| --- | --- |
| Current `/111` source, direct core wheel and sdist-derived core wheel | 58/58 per role. Eight group cases plus all 50 F2 cases. Each checked 312 loaded origins, native API `0.4`, core ABI `0.5`, stream V2 and 70 capabilities. |
| `/110` ELF guard | Typed and component grouped requests refuse before native work. An existing compatible session refuses grouped append and preserves state, generation and cumulative/suffix work. All three return `MISSING_NATIVE_CAPABILITY`. |
| Grouped spot cold packets | `spot-11` emits `[12, 13, 29]` and `spot-20` emits `[29]`. Both retain two inherited fills, run zero suffix fills, and finish with quote available 97,193, reserve 1,000 and base 200. Two monetary roots join one client receipt and fee adjustment −13. |
| Grouped linear cold packets | Isolated and pooled cross each emit `[18, 21, 22, 31, 32, 38]`, with five inherited and one suffix fill. Terminal quote balances are 90 and 105 with zero reserves. Two closed actions yield net −5, allocated fees 6 and win rate 0.5. |
| `/109` predecessor single packet | Emits `[22, 27, 32]`, with two inherited and one suffix fill. Quote available 95,050, reserve 2,000 and base 300. |
| Public member-limit and unfunded-reserve oracles | Both refuse at operation 30. The first returns the accepted-limit error with `(97,000, 980, 200)` for quote available, held quote and base. The second returns `InsufficientSpendable` with `(20, 980, 200)`. Both preserve committed roots `1000` and `1001`, account operations, original fills, balances and public report history. |

The original receipt wrapper stopped on an outdated guide key after
the merge committed. A post-check validated that same commit and tree.
Two public probe attempts exposed a reserve literal error and the
fail-stop carry audit guard. Twenty counts of fees had reduced the
original hold to 980. The corrected probes compare committed account
operations and public order history after refusal. A poisoned carry
audit page remains guarded, and the healthy grouped spot proof checks
both linked roots. The census also moved two RI-owned symbols to RI's
sealed reader ref after an initial lookup in Q121. Failed attempts
are retained. All nine previously passed processes were preserved.

Three timed runtime invocations totaled 136.229 seconds. Runtime exit
was 412.474 seconds from the phase's conservative timing reference,
before the final documentation checks. Peak child RSS was 278,401,024
bytes, peak scratch was 38,920,192 bytes and retained lane evidence
occupied 1,261,568 bytes at measurement. Six disposable target
generations were removed after reviewing host processes, FDs and maps.
The final pass rehashed 99 protected paths, including prior attempts.
The three scratch roots are absent. Immediate free-space observations
over the six removals totaled +222,949,376 bytes. Available disk at
last runtime exit was 15,425,527,808 bytes with 5,647,999 free inodes.
Rerunning needs a fresh offline target.

### Guide exit and evidence carried forward

| Work package | Closing disposition |
| --- | --- |
| W1 · Baseline and toolchain | Exact merge, matching wheel and ELF origins and the `/109` rollback are sealed. |
| W2 · Public route census and reproduction | Seventeen public signatures, the source-bound scope and historical probe register are retained. Exact D0 reproduction remains input-gated in OMA-08. |
| W3 · Shared sources and owners | Rebound 35 symbols across the 12 tracks, with separate Q121 producer, OMA acceptance and RI consumer provenance. Affected source references and executed tests have distinct evidence labels. |
| W4 · Profiles and reference | Scoped synthetic spot purchase and isolated/pooled-cross linear reduction profiles are fixed. Exact venue evidence carries to OMA-02 and the Nautilus common-contract differential to OMA-12. |
| W5 · Fixtures, budget and rollback | Twelve fixture registrations and the matched executed roster retain their evidence classes. Approved runtime, resource and cleanup exits passed. |
| W6 · BAR1M | Source binds the fixed-fact `reduce_unit_path` reducer and declared intrabar paths. There is no full BAR1M route on `/111`. Minute producer, eligibility, data and feedback remain capability and data gates. |
| W7 · Stable SDK | Factory shape, existing defaults, compatibility source, package versions and ABI are pinned. Grouped ingress extends the named typed capability and has current/predecessor evidence. |

The phase receipt records `OMA:SRC-01` through `OMA:SRC-08` and retains
all 188 registered requirement IDs and 65 historical probes in their
original evidence classes. The owner-approved transfers preserve
`BLOCKED_SOURCE/DATA` for D0, `BLOCKED_PROFILE/DATA` for exact venue
applicability, and `BLOCKED_SOURCE/PROFILE` for Nautilus. The alpha/data,
venue/account and comparator/license owners retain the corresponding
input and closure requirements. Broader margin, partial liquidity, async,
FX, hedge and general restore remain profile or coverage gates.
[External owners, rights and exits](#oma-01-action-e-scope-decisions).

**Next phase.** OMA-02 is `NOT_STARTED`. Its phase approval and dated,
account-effective venue evidence remain entry decisions.
