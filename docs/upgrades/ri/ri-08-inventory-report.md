# RI-08 — Mode 4 And Mode 5 Integration Inventory

**Status** `INVENTORY_SCOPE_REVIEW_READY / FULL_TRACK_OPEN`. The owner
accepted RI-07 evidence and opened this read-only RI-08 slice on
27 November 2026 UTC. This report inventories existing source contracts for
an eventual opt-in RI integration.
[Unified plan](../../../upgrade/implement.md#ri-08) ·
[Detailed guide](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#ri-08--existing-mode4mode5-coupling-no-new-optimizer)

## Public routes and account boundaries

| Existing route | Source inventory | Binding proposed for full RI-08 |
| --- | --- | --- |
| Mode 4 stitched WFO | The QMS opt-in requires `per_fold_causal`, an optimizing search, exact-v2 calendar, endpoint scoring, isolated strategy lifecycle, `carry_position` and an authoritative original-result or prepared witness. The final stitched account and independent reset observer use separate contracts. | Keep the search, objective and final account under the capable existing route. Carry the exact fold and original scored/observed evidence identities into any opt-in adapter. |
| Mode 4 typed execution window | `intrabar` selects a typed WFO target. `intrabar_bracket` identifies a compatible execution endpoint. `single_signal` maps to `signal_notional`; `%_equity` maps to `pct_equity`. Window routes require original endpoint scoring and carry. The target-only prepared scorer cannot consume typed windows. A native-currency event request requires an explicit `FinancialWfoProviderV1`; the distinct financial QMS registry row is pending its own qualification. | Use the declared WFO target, endpoint and admitted scorer together. Qualify each runtime and retention tuple separately before turning on RI. |
| Mode 4 reactive W3 | The separate Mode 4 gate admits the scalar signal/notional and percent-equity routes under `reset_flat`. The completed W3 reader requires the original segmented reset-flat marker and rejects continuous accounts and ambiguous envelopes. | Use the W3 reader for retained segment diagnostics. A future continuous policy needs its own execution owner, authority and evidence. |
| Mode 5 diagnostics-first reset calibration | `optimization_config.mode5_calibration` exposes the sealed Mode 5 global original-endpoint route. Reset environments are independent. The selected full-development rerun is a separate original account using one fixed selected dictionary. The legacy global path remains available through its existing config. | Reuse the existing sampler registry and the frozen selection channel, reference and supported environment panel. |
| Mode 5 diagnostics-first continuous calibration | `ContinuousMode5Calibration` binds a fresh carry account per effective query, explicit preload/scored scope and calendar-year attribution with zero annual resets. Calendar years share the account. The handoff advertises quarter, regime, transition and temporal-regret as report-only views requiring retained authorized evidence. Archive donors may supply explicitly qualified coordinates. Archive scores stay under the original scope. | Keep the development calibration and its attribution profile. Any executable regime-aware panel needs explicit admission for channel/reference, support and account scope. |

The public compatibility matrix has 13 rows. The QMS registry has 16,
including W3 and the separate native financial and options entries. The
registry distinguishes existing, opt-in software, pending and future routes.
Its financial, options and Nautilus rows do not pass the generic active
registry gate. The audit covers endpoint construction and route preflight.
Full financial lowering and activation remain open.
[Public WFO matrix](../../../src/quantbt/walkforward.py) ·
[QMS registry](../../../src/quantbt/optimization/meta_selection/domains/registry.py) ·
[Typed execution validator](../../../src/quantbt/wfo_execution.py) ·
[Mode 5 calibration contract](../../mode5/PUBLIC_CALIBRATION_V1.md) ·
[Handoff capability](../../../src/quantbt/diagnostics/calibration/__init__.py)

## Retained decisions and access

- **Mode 4 observer.** Both `active` and `shadow` can pass current source
  admission with `label_observer=False`, the default. The completed R/Q reader
  requires observed original typed task revisions and the original active or
  shadow decision roster. It rejects current outer-OOS use and inconsistent
  effective parameters, preserves absent fold evidence, and fails explicitly
  when all revisions are absent. The observer emits independent reset
  counterfactual diagnostics. Its attempts, failures and mature labels have
  separate meanings from switches and fills. For any future RI request that
  promises R/Q, enforce the observer/retention requirement at that request
  boundary. [Mode 4 admission](../../../src/quantbt/optimization/meta_selection/config.py) ·
  [Observer and sidecar](../../../src/quantbt/optimization/meta_selection/runtime.py) ·
  [Completed fold reader](../../../src/quantbt/diagnostics/decisions/adapters.py)
- **Mode 5 decisions.** The original `DecisionReport` verifies terminal
  ledger and sampler states, effective dictionary, formula/reference,
  compared candidates and retained selected audit. The shared completed
  accessor joins a typed full-development witness and matching permitted
  role/manifest/cutoff. It marks the report `NOT_BACKDATABLE` and rejects a
  prefix view. A pre-decision failure supplies no selected dictionary.
  Distinct reset and continuous sidecars encode separate semantics for raw
  Sharpe and observations. [Mode 5 reader](../../../src/quantbt/mode5/decision_report.py) ·
  [Completed result dispatch](../../../src/quantbt/diagnostics/decisions/completed.py)
- **History and reuse.** The caller-owned `MetaHistoryContext` defaults to
  its own corpus, historical counterfactual outcomes and research-only
  exposure. History selection joins exact family, corpus, origin/exposure
  and an authorized publication frontier. At equality QMS requires an
  earlier ordered publication for the revision and labels. Frozen views keep
  their original revision. A current report or archive repeats access checks
  on roles, source manifests and cutoff. Cross-mode reuse also checks
  transitive source identity and clocks. A readable report supplies neither
  selection rights nor deployment authority. Qualification of independent
  validation carries its own declared purpose, and cannot be promoted to
  prefix advice. [QMS history](../../meta_selection/HISTORY.md) ·
  [Canonical access policy](../../../src/quantbt/mode5/diagnostics/access.py) ·
  [Archive owner](../../../src/quantbt/mode5/dossier)
- **Scheduling and retention.** Sealed Mode 5 supports `sequential_exact`
  with batch size one and a distinct `fixed_batch` schedule with ordered
  observations and one worker for the public callback route. The handoff
  advertises scoped resume only and no exact full WFO resume. Any RI
  schedule or context request needs a separate owner gate covering disabled
  parity, time and resource budgets, attempt/failure lineage and complete
  retained decision and score/audit identity.
  [Mode 5 admission](../../../src/quantbt/mode5/integration_contracts.py) ·
  [Optimizer schedule ADR](../../adr/ADR-RP-005-wfo-optimizer-schedules.md)

## Verification

The source probe compares public route inventory with the QMS registry,
checks endpoint construction and preflight refusals, and reloads the exact
RI-07 synthetic QMS decision and revision from their reviewed hashes. Its
W3 and shadow envelopes are synthetic controls over the same archived
records. For Mode 5 it uses literal reset and continuous fixtures with
selected and pre-decision-failure branches. Their hashes identify those
fixtures only. No Mode 5 runtime decision or rerun qualifies in this slice.
The probe guards execution, fitting, optimization and the selector.

| Gate | Result |
| --- | --- |
| Source inventory and synthetic readback | **PASS**. 13 public rows, 16 registry rows, 16 admitted configurations and 12 route/configuration refusals. Original RI-07 synthetic content pins, Mode 4 active/shadow and W3, Mode 5 reset/continuous and access controls passed. |
| Existing read-only owner tests | **210 passed**. Completed readers, RI-06/07 evidence, QMS publication and history, archive/reuse authority, and public preflight. |
| Canonical source layout and admitted paths | **PASS**. 25 source and contract paths matched the RI admission head. |

The first probe launcher used system Python 3.10. The shared runner needs
`hashlib.file_digest`, so verification used the existing Python 3.12
environment. Two later probe runs caught incomplete literal fixture fields
and an assertion on a redacted view. The successfully corrected probe and
all earlier dispositions are retained. The historical Q121 endpoint
source-pin check remains with Q121. This inventory verified the admitted
source bytes directly.
[Machine data and verification](ri-08-inventory-report.json)

## Parallel checkpoint and custody

RI started at `ebfb3b2` on Q121 `353fa51`. Primary Q121 `ed410fe`
and detached `f2636b3` were checked at entry and exit. The shared surfaces
are WFO route and financial profile identity, retained result and WFO capture
lineage, and the unified plan. Q121 owns live risk, protection, restoration
and work capture. RI owns the read-only inventory. The plan hunks are
disjoint. Integrate the accepted Q121 base first and rerun affected WFO,
archive, decision and RI gates on it. [Q121 handoff](../q121-16/SESSION_HANDOFF_2026_11_24.md)

The source verification used one worker and admitted 128 MiB peak with a
5 GiB reserve. Cleanup covers only the attempt's reviewed reproducible
scratch. Exact package artifacts, old evidence, the source probe and command
logs are retained. [Resource and custody receipt](ri-08-inventory-report.json)

## Debt, gaps and next decision

| Owner | Open item | Disposition |
| --- | --- | --- |
| RI-08 and QMS/Mode 5 | Actual RI opt-in config/context binding, required observer/retention, compatible candidate and channel identities, regime environment support | Propose the typed binding through the existing owners. Gate these changes separately. |
| RI-07/08 and WFO/runtime | Whole-procedure future-data and disabled-trajectory parity, optimizer/pruning/resume and selected score/audit parity, comparison arms and coverage | Run matched public studies after approval with equal budgets and complete attempt records. |
| RI-08/10 with Q121 execution | Schedule/trigger, fit readiness and fallback, migration with pending orders, costs, actual fill and account feedback | Qualify actual continuous-policy execution and fallback on the relevant accepted route. |
| Q121 and RI-12 | Historical endpoint source-pin discrepancy and integrated/installed evidence | Retain the known Q121 discrepancy. Requalify affected source and the exact later artifact. |

**Owner review requested.** Accept the scoped RI-08 inventory and separately
approve the initial [RI-09](../../../upgrade/implement.md#ri-09) read-only APF
context and risk-telemetry inventory. The full RI-08 track remains open.
[Next owner approval](../../../upgrade/implement.md#ri-next-approval)
