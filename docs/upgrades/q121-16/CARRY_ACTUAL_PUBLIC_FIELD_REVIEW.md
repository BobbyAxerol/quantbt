# Carry Actual Public Fields: Source Review

16 November 2026 UTC. **SOURCE_MAP_ONLY / ACTUAL_OUTPUT_COMPATIBILITY_UNPROVEN**.

This sidecar read `AGENTS.md`, the queue-capacity admission and the field-metadata
continuation report. Its sole write is this document. No imports, application
execution, tests, optimizer proposals, model fits, native/financial calls, builds,
process inspection or mutation, network access, cleanup, or commits occurred.
Source reads were bounded; the review is within the 20-minute wall/30-second
shell-command budgets. The main worker exclusively owns cache inventory/cleanup.
This is neither an endpoint qualification nor a financial acceptance receipt.

## Scope And Reading Key

The reviewed source route is `actual_inputs()` ->
`wfo163_study.make_endpoint("carry", "mode4", ..., preserve_undefined_oos=True)` ->
the public Carry strategy/provider. Its frozen contract is 28 monthly folds,
730D rolling training, 128 attempts per fold, seed 731, legacy TPE, causal Mode4,
active `ridge_origin_sum_v1`, full trial ledger and score financial retention.
The actual factory and validator are
[bindings:10-18](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/carry167_coordinator_bindings.py:10),
[study:52-69](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/wfo163_study.py:52),
[Carry:44-67](/root/bobby/pool_alpha/quantbt/examples/q121_public_carry.py:44), and
[contract:10-60](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/carry167_coordinator.py:10).
No private market/facts or actual long-study output was decoded in this review.

Source abbreviations below use **one-based inclusive line spans**, not runtime
observations. Each abbreviation resolves to the pinned file in the hash ledger:

| Abbreviation | Source |
|---|---|
| W | [walkforward.py](/root/bobby/pool_alpha/quantbt/src/quantbt/walkforward.py:1) |
| E | [endpoint.py](/root/bobby/pool_alpha/quantbt/src/quantbt/endpoint.py:1) |
| P | [carry167_public_projection.py](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/carry167_public_projection.py:1) |
| S | [carry167_study_provenance.py](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/carry167_study_provenance.py:1) |
| C | [core/research_audit.py](/root/bobby/pool_alpha/quantbt/src/quantbt/core/research_audit.py:1) |
| A | [core/research_audit_artifact.py](/root/bobby/pool_alpha/quantbt/src/quantbt/core/research_audit_artifact.py:1) |
| R | [financial_replay_adapter.py](/root/bobby/pool_alpha/quantbt/src/quantbt/backends/financial_replay_adapter.py:1) |
| O | [financial_order_adapter.py](/root/bobby/pool_alpha/quantbt/src/quantbt/backends/financial_order_adapter.py:1) |
| F | [financial_wfo_runtime.py](/root/bobby/pool_alpha/quantbt/src/quantbt/backends/financial_wfo_runtime.py:1) |
| M | [meta_selection/runtime.py](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/meta_selection/runtime.py:1) |

`PV` means `public_value`; `IT` means `input_tree`; `CC` means the research
canonical codec. Type statements are producer-specific source inferences.
`Covered` below means an existing test source contains a relevant assertion,
not that this sidecar ran it or proved every producer/type combination.

## Census Reconciliation

The inherited **115 WFO / 49 result** numbers are reproducible as counts of
**exported metadata fields**, not counts of all dictionary members. Treating
them as arbitrary dictionaries' universal upper bounds would be incorrect.

| Successful frozen path | Distinct keys | Reason |
|---|---:|---|
| WFO literal base, W:1482-1578 | 85 | Excludes the two `**` expansions. All keys mapped below. |
| Incoming config metadata | 22 | Two Carry policies, 19 endpoint defaults, one OOS successor policy. |
| Base plus config union | 106 | `prepared_wfo_strategy` overlaps and is replaced by a mapping. |
| Original WFO after audit/meta/finally | 109 | Add `research_audit`, `research_audit_summary`, `meta_selection`. `perf_01_profile` already exists in config; finally replaces its boolean with a mapping, not another key. |
| Public financial WFO mapping | 117 | Add seven attach keys plus `actual_work_lineage` under the enabled lineage capture. |
| `public_wfo_metadata` rows | 115 | S:170-171 excludes exactly `research_audit` and `meta_selection`, published through their owners. |
| Replay base plus order adapter union | 44 | 18 replay keys + 29 order entries - 3 overlapping entries. |
| Financial window result metadata | 49 | Add observation schema, request identity, and three window keys. |
| Attached public result metadata | 51 | Add `walk_forward` and `walk_forward_result`. |
| `public_result_metadata` rows | 49 | S:172-173 excludes those two references. |

Thus field partition adds `115 + 49 - 2 = 162` journal chunks relative to the
two old grouped metadata chunks, for this successful source path. It does not
add 162 per fold. This arithmetic is not a size, RSS, timing or actual-output
receipt. The authored fixture's 8 WFO / 2 result exported fields are a different
population, not a smaller sample proving the other 154 fields' producer types.

The seven attach keys are `params`, `fold_table`, `trial_table`,
`candidate_table`, `best_trial`, `report_scope`, `prepared_scoring_cache`
(F:122-125). `actual_work_lineage` is added only if both capture and snapshot
exist (F:116-121); without it the exported WFO count is 114. The actual ops
request `lineage=True`
([bindings:77-79](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/carry167_coordinator_bindings.py:77));
snapshot availability is still a runtime fact.

Conditional additions must not be silently folded into 115/49:

| Conditional source | Keys / effect | Frozen-path disposition |
|---|---|---|
| W:1175-1189,1581-1582 | `sampler_studies` (+1) | Absent: `sampler_config=None`, empty warm start, numeric tuple ranges, medoid, no constraint callbacks. Legacy TPE still runs at W:2000-2004; no Optuna Study/Sampler object is exported. |
| W:1391-1399; [assembly:203-219](/root/bobby/pool_alpha/quantbt/src/quantbt/wfo_execution.py:203) | `wfo_execution_assembly` (+1) | Absent: public Carry class declares only `build_signal` and version, no assembly hook (Carry:36-42). Shared assembler returns only schema/scope/adapter identity strings or null, not an arbitrary hook metadata dict. |
| W:1250-1252 | `mode5_diagnostics_first` | Absent in frozen Mode4. `mode5_continuous_accounts` is an existing WFO dataclass field, null here, not a metadata key. |
| E:2167-2171,2179-2194 | `prepared_wfo_strategy_static_config`, `native_prepared_wfo_resolution` | Not supplied / endpoint backend does not enter proxy resolution branch. |
| R:192-198 | Four `financial_transport_*` keys | Absent: Carry returns a bare `FinancialReplayRequest`, not an envelope. An envelope adds four exported fields. |
| R:199-206 | `bar_controller_schema`, `bar_controller_authority`, `bar_controller_product`, `bar_controller_timing`, `bar_controller_default_promotion` | Absent: Carry events are FX, mark, funding entitlement/payment, not `ta_bar_configure_v1/v2`. Adds five if activated. |
| Config `**` expansion, W:1480 | Any additional supplied metadata key | Not universally bounded. A different config or future key requires a fresh roster/type review. |

The financial branch returns at E:4065-4069. The later generic endpoint WFO
metadata reconstruction/cache/report additions at E:4180 onward are **not**
another producer on this path. Likewise `summary()` report keys in R:34-147
are not result metadata keys. Do not count family/product reports or generic
event/intrabar result dictionaries as Carry output.

## Serialization Contract

1. S:150-169 publishes every audit table chunk directly, a complete named roster
   including empty tables, and the three manifests. The opaque
   `ResearchAuditArtifactV1` itself is intentionally not passed through PV.
2. S:170-173 publishes each remaining WFO/result metadata value as one row
   `{key, payload}`. S:124-148 applies PV and creates a
   `ColumnarResearchTableV1`; public metadata uses one row per chunk. A whole
   field is still one object, not streamed by nested cell/element.
3. PV (P:25-64) recursively declares pandas containers, dataclass fields and
   mappings. Mixed/non-string mapping keys become `typed_mapping.items`, so
   integer fold IDs are preserved. Numeric ndarrays pass through; object arrays
   become shape plus recursive elements. NumPy scalars/dtypes and Enums use
   `carry167_score_supplement.declared`, preserving scalar dtype/bytes and enum
   type/value. Unknown leaves pass through PV; this is **not acceptance**.
4. C:64-131 accepts null, strings, bools, integer/float values (including
   NaN/inf/-0.0), Timestamp, Timedelta, range, bytes, non-object ndarray,
   list/tuple and string-key mappings. Unknown objects fail with
   `ResearchAuditSchemaError`; there is no repr/pickle fallback. C:369-434
   selects primitive/dictionary/encoded columns and computes a logical digest.
   The `payload` is not always encoded: scalar-only fields can be primitive
   int64/float64/bool or dictionary strings; nested payloads use encoded bytes.
5. P:98-122 separately exports **all ten** declared `WalkForwardResult` fields
   (W:874-886), with explicit account/WFO metadata back-references. Ordinary
   fields go through IT then `sink.value`/PV/CC. IT's special provider branch
   records callable module/qualified name and provider/economics/schema IDs;
   it never serializes the closure or executes it. The field-set guard is exact.
6. The archive revalidates/restores the chunk payload before storage
   ([archive:299-313](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/carry167_study_archive.py:299));
   [chunk_payload/restore_chunk:57-84](/root/bobby/pool_alpha/quantbt/tools/q121_runtime/wfo163_study_archive.py:57)
   retain encoded byte arrays and digest. The outer supplement codec sees the
   chunk, not every original nested cell as separate nodes. The complete reader,
   not a prefix, is required. No live Python/pandas/model object reconstruction
   or replay authority is promised by these cold declarations.

## Base85 Field Map

All fields in the following table go to `public_wfo_metadata` through PV/CC.
The final snapshot overwrites noted below take precedence over earlier values.
Primitive coverage is T1/T2; pandas, typed mapping, dataclass and dtype coverage
is qualified by T3/T4/T5 in the test ledger. This table names every concrete
base key, including inactive-method settings that still appear in metadata.

| W source | Concrete fields | Actual producer types / serialization detail |
|---|---|---|
| 1482-1493 | `engine`, `split_mode`, `split_frequency`, `window_mode`, `target_mode`, `optimization_mode`, `optimization_schedule`, `causality_schedule_v2`, `wfo_contract_schema`, `signal_causality_scope`, `fold_boundary_position_policy`, `fold_account_policy` | `str`; split Timestamp is explicitly converted with `str`, enum schedule uses `.value`. |
| 1494 | `intent_contract` | String-key mapping: `schema`, `kind`, `observation_phase`, `effective_phase`, `route_id` strings; `already_shifted`, `certified` bools. [contract:129-139](/root/bobby/pool_alpha/quantbt/src/quantbt/core/wfo_contracts.py:129). No contract object/callback. |
| 1495-1496 | `strategy_lifecycle_policy`, `strategy_fingerprint` | Strings, not strategy/class objects. |
| 1497-1498 | `strategy_lifecycle_table`, `strategy_lifecycle_records_dropped` | DataFrame and int. Finally rebuilds frame at W:1268. Lifecycle record fields are strings, bools, ints, null state fingerprints; optional warmup timestamps are Timestamp. W:3161-3174 and [lifecycle:310-330](/root/bobby/pool_alpha/quantbt/src/quantbt/core/wfo_contracts.py:310). Default ledger cap 2000 can drop records observably (W:3326-3343); serialization does not restore dropped records. |
| 1499 | `prepared_wfo_strategy` | Final string-key mapping, replacing config string `off`; actual non-prepared schema/requested_policy/resolved_adapter/reason strings (W:1118-1123,1267). No adapter object. |
| 1500-1501 | `calendar_plan`, `calendar_contract` | Mapping (or null fallback) and string. Exact-v2 metadata: schema/policy/missing_policy/fingerprint strings, primary_symbol string/null, symbols list[str], bars int, dropped_source_rows mapping[str,int]. [calendar:201-212](/root/bobby/pool_alpha/quantbt/src/quantbt/core/market_calendar_v2.py:201). Calendar object is not exported. |
| 1502-1506 | `label_horizon_bars`, `purge_bars`, `embargo_bars`, `warmup_policy`, `warmup_bars` | First three ints (zero here), policy string, warmup null here (optional int generally). |
| 1507-1511 | `validation_claim`, `causality_claim`, `full_sample_used_for_selection`, `oos_used_for_selection`, `params_semantics` | str, str, bool, bool, str. Learned meta may replace claim strings at M:505-509, no key/type change. |
| 1512 | `params_by_fold` | dict[int,dict[str,int/float]] for `funding_lookback` / `entry_bps`; PV typed mapping preserves int fold IDs. Actual sampled values are numeric, not arbitrary parameter objects. |
| 1513-1515 | `fold_selection_table`, `inner_fold_table`, `fold_boundary_table` | DataFrames; inner frame empty in this Mode4, selection has ints/floats/bools/strings/Timestamps/nulls and params mappings, final meta adds columns at M:457-491. Boundary targets/changed count are null for financial windows (W:5400-5421), not native holdings. |
| 1516-1517 | `account_execution`, `account_execution_plan` | String plus mapping: schema/policy/execution_mode strings; boundary_events list of dicts with previous_fold_id/fold_id/gap_bars ints, boundary_timestamp/next_test_start Timestamp, policy/event strings; all_boundaries_have_gap/final_accounting_supported bool. W:3415-3462. |
| 1518-1526 | `n_folds`, `n_studies`, `optuna_trials_scope`, `optuna_trials_configured_per_study`, `n_optuna_trial_rows`, `n_trials`, `n_candidates` | Six ints and one string (`optuna_trials_scope`). Counts describe different populations, not all successful independent economic trials. |
| 1527-1534 | `trial_ledger_mode`, `full_trial_metrics_retained`, `top_is_fraction`, `top_is_k`, `candidate_selection_metric`, `chronological_validation_claim` | str, int (0/1, not bool), float, null (optional int), str, str. |
| 1535 | `inner_validation` | Null for Mode4 (W:5424-5431); Mode1's optional mapping is not exercised here. |
| 1536-1539 | `data_hash`, `config_hash`, `random_seed`, `scoring_trading_days` | str, str, int, int. |
| 1540-1541 | `min_trades_per_year`, `trade_penalty_factor` | Both null for this financial route; optional floats normalized at W:862-870. |
| 1542-1547 | `sbb_simulation`, `sbb_samples`, `sbb_block_length`, `regime_count`, `regime_lookback`, `regime_weights` | str, four ints, null. General regime weights can be numeric mapping; this source does not supply one. |
| 1548-1553 | `stress_vol_multiplier`, `garch_p`, `garch_q`, `garch_dist`, `garch_vol_multiplier`, `numba_enabled` | float, int, int, str, float, bool; inactive method settings remain present. |
| 1554-1565 | `plateau_quantile`, `plateau_median_weight`, `plateau_std_penalty`, `plateau_size_bonus`, `is_subperiods`, `q25_weight`, `dispersion_penalty`, `temporal_weight`, `plateau_weight`, `use_bootstrap_penalty`, `use_complexity_penalty`, `scoring_backend` | Eight floats, `is_subperiods` int, two bools, backend str. None is a learner/kernel object. |
| 1566 | `proxy_validation` | Actual off mapping of mode/status/selection_scope strings and selection_mutated bool (W:1125-1129,3053 onward). Optional proxy validation `rows` DataFrame is not generated on this financial endpoint route. |
| 1567-1571 | `prepared_wfo_context` | Mapping: enabled/run_local bools; signature/data_signature/config_signature strings; bars/folds/prepared_cutoffs/prepared_inner_fold_groups ints; window_preparation mapping[str,str/int]; calendar_plan as above; stats integer counters. W:355-370 and [registry:192-201](/root/bobby/pool_alpha/quantbt/src/quantbt/core/wfo_preparation.py:192). No prepared context/market tape object. |
| 1572 | `required_computation_plan` | Mapping of schema/route/mode/schedule/backend/retention/fingerprint strings; required_observation_kinds/required_intermediate_paths/reducers/output_sinks/notes list[str]; requires_intermediate_checkpoints/opaque_custom_metric/native_score_eligible bools. [plan:200-220](/root/bobby/pool_alpha/quantbt/src/quantbt/core/performance_contracts.py:200). Finally refreshed, not an opaque plan. |
| 1573 | `performance_profile` | Actual disabled mapping: enabled bool, strategy_calls/score_calls ints (W:1104). Optional profiling adds numeric seconds/counts (W:3302-3310), no timers/functions. |
| 1574-1578 | `wfo_evaluation_runtime` | Final detached runtime mapping or unavailable mapping. See runtime expansion below. Finally replaces pre-close snapshot (W:1265-1272); no cached metric/account object is exported. |

## Config22 And Later WFO Producers

The 22 incoming config keys have no unknown leaf in the literal frozen factory:

| Producer | Concrete keys | Incoming types / final change |
|---|---|---|
| Carry:52-54 | `deterministic_is_shard_reuse`, `financial_undefined_is_policy` | Strings `no_rng_v1`, `prune_undefined_v1`. |
| E:2099-2104 | `use_prepared_scoring_cache`, `use_prepared_wfo_context`, `use_scalar_trial_scoring`, `compact_trial_ledger`, `profile_walkforward`, `perf_01_profile` | Six bools initially; scalar false, profiling false. Final `perf_01_profile` is mapping, not bool: schema/route strings, enabled bool, wall_elapsed_ns null when disabled, aggregate_worker_cpu_ns and activity counters int/null, exclusive_stage_elapsed_ns/exclusive_stage_calls numeric mappings, counter_semantics string mapping. [snapshot:412-438](/root/bobby/pool_alpha/quantbt/src/quantbt/core/performance_contracts.py:412). |
| E:2131-2136; study:58-59 | `financial_retention`, `research_retention`, `financial_retention_scope`, `research_audit_chunk_rows`, `research_audit_max_chunks`, `research_audit_max_materialized_frames` | Three strings (`score`, `full_trial_ledger`, `selected_final_execution`) and three ints (256,4096,3). |
| E:2144-2146 | `wfo_execution_reuse`, `wfo_execution_reuse_max_entries`, `wfo_execution_reuse_trace_limit` | String `auto`, ints 4096/2048. |
| E:2150-2153 | `native_prepared_wfo`, `native_prepared_wfo_workers` | String `off`, int 1. No native handle. |
| E:2165-2166 | `prepared_wfo_strategy`, `prepared_wfo_strategy_adapter` | Strings `off`/`auto`; first overlaps base85 and becomes mapping. |
| study:60-61 | `financial_undefined_oos_policy` | String `preserve_undefined_v1`. |

Later additions and nested same-type groups:

| Producer | Field/group | Types and exact path / evidence limit |
|---|---|---|
| W:1600-1612; F:111-114 | `research_audit`, `research_audit_summary` | Artifact object is excluded from PV; S copies all original chunks/manifests. Summary is mapping of schemas/codec/digests/IDs/space_completeness, retention/writer/financial/table metadata, record_families, materialized_frames, original_vs_reconstructed. A:375-434 and C:459-472,575 onward return strings/ints/bools/nulls and nested dict/list. Financial summary in score retention is a primitive mapping, not score/native/history objects: [financial audit:8-26](/root/bobby/pool_alpha/quantbt/src/quantbt/core/financial_research_audit.py:8). |
| A:791-834,838-912 onward | Audit manifests and tables | Manifests include config/data/strategy identities, method/intent/calendar/plan/runtime mappings, numeric search specs and optional declared instrument/symbol/execution constraints (null in frozen config). Tables retain trials, evaluations, analysis, objective_components, selection, deployment, replay, performance, financial. Rows are ints/floats/bools/strings/nulls, Timestamp, parameter/selection/fold-metric mappings and lists; already passed CC when authored. No manual assertion substitutes for consuming every original chunk. T1/T6 cover component behavior, not this actual full artifact. |
| [runtime:416-476](/root/bobby/pool_alpha/quantbt/src/quantbt/core/wfo_evaluation.py:416) | `wfo_evaluation_runtime` expansion | schema/requested_policy/resolved_policy/reason/cache_payload/cache_lookup_policy/intermediate_checkpoint_replay/run_id/selection_id/deployment_id/context_signature/data_signature/config_signature/strategy_fingerprint are str or nullable identities; run_local/cross_run_reuse/cache_entries_released bool; capacity/cache_entries/cache_hits/cache_misses/cache_stores/terminal_score_bars_reused/terminal_score_bars_executed/cache_evictions/adaptive_read_bypasses/unsupported_task_bypasses/transient_failures_not_cached/attempt_rows_retained/attempt_rows_dropped/cache_entries_before_release ints. semantic_contract null for financial scorer (its reuse contract returns None), attempt_ledger list[dict] with IDs/status/reason strings, ordinal/bars/study/seed ints, adaptive bool, nullable reused ID; mode_evaluation_matrix and streaming_reducer_contract contain strings/tuples/mappings. Source-derived portable shape, not a production-combination test. |
| F:116-121; [lineage:85-122](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/work_lineage.py:85) | `actual_work_lineage` | `asdict` then JSON encode/decode creates JSON types only: run_id/producer_revision/schema/scope strings, capture_closed/coverage_complete/full_study_qualified bools, reasons list[str], task/span/account/window/generation collections list[dict], numeric counters, IDs/labels/null links. Public scope explicitly ends through deployment, before external replays. Nested population is not paged by the single metadata row. T6 tests authored lineage; no actual snapshot read here. |
| F:122-125 | `params`, `fold_table`, `trial_table`, `candidate_table`, `best_trial`, `report_scope`, `prepared_scoring_cache` | `params` is last selected numeric parameter mapping, not params_by_fold. Tables are DataFrame, best_trial is dict, report_scope string `oos`. Trial rows have trial_id int, params dict, objective/mean_is_sharpe/mean_oos_sharpe/mean_decay/std_decay floats, pruned bool, conditional fold_metrics list[dict] and selection_metadata dict; optional promoted scalar fields from W:5705-5720. Fold table columns at W:5631-5667 are ints/Timestamps/None/strings. T3/T4 exercise constituent types, not all actual columns. |
| [scorer:71-78,170-171](/root/bobby/pool_alpha/quantbt/src/quantbt/backends/financial_wfo_scorer.py:71) | `prepared_scoring_cache` expansion | schema/context signature strings; financial_delegate_calls/financial_replays/market_cache_entries/scalar_placeholders ints, prepare_and_execute_seconds/metric_report_seconds floats, released_after_run bool; financial_selection_clocks tuple[dict]. Clock records: fold_id/cutoff_ns/completed_at_ns/first_permitted_action_ns ints and clock_policy string ([clock:22-26](/root/bobby/pool_alpha/quantbt/src/quantbt/core/financial_wfo_clock.py:22)). Attach captures cache metadata before release flips scorer state, so do not infer the published flag is true. |

## Result49 Field Map

Every field here is exported once through `public_result_metadata` -> PV ->
columnar/CC, except the two explicit attached references described afterward.
Null values are retained as fields; an inactive schema does not remove its key.

| Producer | Concrete keys | Frozen types / values |
|---|---|---|
| R:170-178 | `funding_entitlement_policy`, `engine_id`, `financial_contract`, `backend`, `matching_certified`, `bar_clock`, `retention`, `valuation_asof_ns`, `reporting_numeraire` | Strings except matching_certified bool and valuation_asof_ns int; engine_id is overwritten by order adapter. |
| R:179 | `currency_units` | tuple[tuple[int,str,str]]: ordinal, quantum, rounding. Actual constructor supplies two `FinancialCurrency("0.00000001")` records, default rounding `half_even`. Exact decimal text, not Decimal. |
| R:180-184 | `carry_schema`, `product_schema`, `risk_schema`, `risk_execution_status` | carry schema int; product/risk schema null for this recipe; risk execution string overwritten by order adapter. A non-null order initial_risk does not imply a non-null request.risk_request. |
| R:185 | `risk_configuration_json` | **Null here**: [request:127-134](/root/bobby/pool_alpha/quantbt/examples/_q121_carry_inputs.py:127) sets order initial_risk but not request.risk_request, whose default is None. [reporting:5-8](/root/bobby/pool_alpha/quantbt/src/quantbt/backends/_risk_reporting.py:5) returns None. If supplied generally, it is a JSON **str**, built from explicit int/float/bool/str/null conversions with allow_nan=False (reporting:9-42), never a RiskRequest or Decimal tree in metadata. Non-null branch not proven for actual Carry. |
| R:186-187 | `instrument_units` | tuple[tuple[int,int,str,str,str,str]]: ordinal, settlement, quantity_quantum, multiplier, product, price_domain. Actual `FinancialInstrument(0,"0.001")` has string defaults `1`, `linear`, `positive`; [definitions:20-33](/root/bobby/pool_alpha/quantbt/src/quantbt/core/financial_replay.py:20). |
| R:188-190 | `correction_policy`, `performance_status` | Strings on Carry; correction can generally be null. performance_status is metadata's unavailable-contract string, not automatically the score's later status. |
| O:141-149 | `engine_id`, `matching_certified`, `matching_status`, `order_schema`, `order_profile_revision`, `order_report_mode`, `order_input_mode`, `callback_invocations`, `callback_ownership` | engine_id/matching_status/report_mode/input_mode/ownership strings; matching_certified bool; schema/revision/callback count ints. First two overwrite replay keys, no added rows for duplicates. |
| O:150-153 | `risk_execution_status`, `risk_observation_source` | Strings here (committed-price observation plan); [source:7-13](/root/bobby/pool_alpha/quantbt/src/quantbt/core/order_risk_observations.py:7) validates exact string `committed_carry_prices_v1`. Risk source null if no plan. risk_execution_status is third replay overlap. |
| O:154-158 | `economic_fidelity`, `recorded_report_schema`, `recorded_report_inputs`, `business_response_schema`, `business_response_fidelity`, `report_frontier_schema` | fidelity string; recorded schema null, input count int 0, business schema/fidelity/frontier null. General alternate schema values int and fidelity str. |
| O:160-164 | `liquidity_schema`, `liquidity_profile_revision`, `liquidity_model_id`, `queue_scope`, `empirical_model_calibration` | First three null in Carry; queue/calibration strings. When configured, schema/revision int and model ID str. No liquidity/model object is exposed. |
| O:165-167 | `algorithm_schema`, `algorithm_authority`, `algorithm_profile_scope` | Null, str, str. Provider disallows autonomous algorithm bundle; no algorithm object. |
| O:168-176 | `package_schema`, `package_authority`, `package_profile_scope`, `package_risk_execution` | Null, str, str, str. Provider disallows package bundle; no package plan object. |
| R:208-215 | `financial_observation_schema` | Int after requested original observation history validation ([history:265-282](/root/bobby/pool_alpha/quantbt/src/quantbt/backends/financial_observations.py:265)). The history/native buffers themselves are not a metadata value here. |
| [adapter:48-49](/root/bobby/pool_alpha/quantbt/src/quantbt/backends/financial_wfo_adapter.py:48) | `financial_wfo_request_identity` | String digest; this otherwise easily missed key is necessary to obtain 49 exported result fields. |
| F:98-107 | `financial_wfo_economics_id`, `financial_wfo_source_signature`, `wfo_execution_window` | Two string digests; window mapping schema/route/diagnostic_account/account_role/final_stitch/closing_decision_policy strings and opening_at_ns/closing_at_ns/first_permitted_action_at_ns/financial_replays ints. No window/provider object in this metadata value. |

The result union above is 18 replay keys, 26 net order additions, observation
schema, request identity, and three window keys: **49**. The attached
`walk_forward` is MappingProxyType of the 117-key WFO mapping; it is published
by its owner. `walk_forward_result` is the mutable WFO dataclass back-reference;
P:102-122 writes its full declared fields plus explicit account/reference
records, not a recursive result/native object traversal. Both are excluded from
`public_result_metadata`, not lost.

`Decimal` is used inside Carry input validation/tick conversion
([inputs:3,42,51](/root/bobby/pool_alpha/quantbt/examples/_q121_carry_inputs.py:3));
these computations do not produce Decimal metadata leaves on the literal route.
The definitions' annotations alone would not enforce that for an arbitrary caller;
the actual constructors are the relevant evidence here.

## Meta, Snapshots, Observed Revisions And Models

`meta_selection` is excluded from the one-row WFO metadata stream, **not from
publication**. M:434-455 plus domain finalize produce the following complete
top-level roster. S:181-200 publishes collections separately when meta_complete,
and S:313-376 captures original per-fold stages before final export.

| Fields / producer | Types / path |
|---|---|
| `schema`, `config_digest`, `account_authority`, `observer_account_scope` | Strings. |
| `config` | `asdict(MetaSelectionConfig)`: mode/learner/native_batch_policy/schema_version strings; lambda_reg/q_hat_floor/tie_tolerance/reporting_lag_seconds floats; min_matured_origins/max_folds ints; label_observer/full_ranking bools. [config:14-27](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/meta_selection/config.py:14). No learner object. Active policy is validated by coordinator:46-49. |
| `elapsed_seconds`, `observer_attempts`, `observer_failures` | String->float timing mapping and ints. |
| `current_outer_oos_used_for_selection`, `past_matured_forward_used_for_selection`, `meta_proposal_uses_past_matured_forward` | Bools, even when all false. |
| `witness_reuse` | Null here (`FinancialWfoEndpointScorerV1._meta_witness=None`); otherwise telemetry mapping, not witness object. |
| `domain_adapter` | Mapping from [base:61-73,113-115](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/meta_selection/domains/base.py:61), [financial:62-67](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/meta_selection/domains/financial.py:62): schema/domain/input kind/scope/authority/status strings, numeric stats, bools, market_binding portable `wire` mapping/null. Retained closed telemetry may be updated by close, not an adapter object. |
| `records` (M:297-342,417-427) | tuple[dict]; fold/study/seed/count/trial IDs ints, IDs/policies/reasons/clock fields strings, explicit selection flags bools, raw metrics/objectives float/null, parameter and native_selection_reason mappings, training_revision_ids tuple[str], proposal dataclass, numeric_backend frozen mapping. Observer later adds revision ID, availability ISO time/count fields. Public table `public_meta_records`, plus original per-fold record in `meta_decisions`/`meta_origins`. |
| `tasks` | tuple[MetaTask], [records:182-204](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/meta_selection/records.py:182). Contains CompatibilityFamily string fields, timestamps, resolved seed, CandidateISRecord tuple, roles, provenance mappings. CandidateISRecord contains numeric params/objective/trial ID, MetricObservation, resolved Timestamp, optional IS features mapping (records:147-156). MetricObservation fields (records:76-91) are OutcomeStatus enum, float/int/null, strings and aware Timestamp. PV declares every field recursively into `public_meta_tasks`; no domain/evaluator/account object is a declared field. |
| `snapshots` | tuple[HistorySnapshot], [history:191-199](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/meta_selection/history.py:191): family string; permission tuples[str]; information_as_of Timestamp; revisions tuple[SealedTaskRevision]; optional snapshot_order int/null. Published as `public_meta_snapshots` with one complete snapshot per chunk and separately captured `meta_snapshots`. A snapshot can contain all matured prior revisions; one-row paging is not a bound on it. |
| `observed_revisions` | tuple[SealedTaskRevision], history:35-43: MetaTask, FrozenLabelPanel, outcomes tuple[CandidateForwardRecord], revision_available_at Timestamp, parent_revision_id/correction_reason str/null, publication_order int/null, verification str. Panel [panel:14-23](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/meta_selection/panel.py:14) contains IDs/member tuples/role-pair tuples, sealed Timestamp, cap int, policy str. Forward record (records:319-325) contains IDs, MetricObservation, Timestamp/null, reporting_lag_seconds float, publication_order int/null. `public_meta_observed_revisions` and original `meta_origins`, plus original retention chunks. |
| `models` | dict[str,MetaModelArtifact], [model:145-169](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/meta_selection/model.py:145). **Actual Ridge artifact differs from authored ndarray model.** family/snapshot/basis/clock IDs str, three Timestamp clocks; history_permissions/schema/scaler/diagnostics/backend frozen string-key mappings; revision_references/fit_row_references tuple records; origin_count int; settings RidgeSettings and numeric_limits NumericLimits dataclasses; coefficients/reference_b tuple[float], reference_gram tuple[tuple[float]]. Scaler arrays become lists in scaler_payload (model:129-142), then frozen portable tuples. `public_meta_models` uses PV dataclass declaration, while `meta_models` stores original `dumps_model` JSON str (S:331-339). No fitted estimator/solver/runtime object is exposed. |

Proposal type [selection:17-39](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/meta_selection/selection.py:17)
is `MetaSelectionDecision`: IDs/clock_mode/mode/status strings or nullable IDs;
proposed_params/guard/numeric frozen mappings; information_as_of,
decision_sealed_at, ready_at Timestamp; fit_completed_at Timestamp/null;
predictions tuple of primitive mappings (float/null metrics, bool eligibility,
ID strings), tie_set/ranked_ids tuples[str]. `meta_decisions` also stores the
original `dumps_decision` JSON string, not a callable prediction method.

For completeness, the `records` mapping's concrete same-type field groups are:

| M source | Concrete fields | Types |
|---|---|---|
| 297-342 | `fold_id`, `selected_trial_id`, `matured_origins`, `eligible_is_pool_size`, `auxiliary_is_evaluations` | Ints. |
| 298-342 | `task_id`, `native_optimization_mode`, `native_selection_policy`, `native_selection_information_scope`, `final_selection_policy`, `native_selected_candidate_id`, `native_selected_evaluation_id`, `raw_best_evaluation_id`, `meta_proposed_candidate_id`, `meta_proposed_evaluation_id`, `selected_candidate_id`, `selected_evaluation_id`, `clock_mode`, `training_snapshot_id`, `family_id`, `final_selection_reason` | Strings. |
| 305-307,331 | `current_outer_oos_used_for_selection`, `past_matured_forward_used_for_selection`, `meta_proposal_uses_past_matured_forward`, `live_equivalence_claim` | Bools. |
| 310-314,321 | `native_selected_params`, `selected_params`, `native_selection_reason`, `native_objective`, `native_raw_is_sharpe` | First three portable string-key mappings; objective float; raw Sharpe float/null. |
| 323-329,333-335 | `information_as_of`, `search_completed_at`, `fit_completed_at`, `decision_sealed_at`, `ready_at`, `effective_at`, `wall_generated_at`, `training_revision_ids` | ISO timestamp strings (fit_completed_at can be null); revision IDs tuple[str]. These record clocks have already gone through `wire`, unlike raw dataclass clocks. |
| 341-342,353-356 | `proposal`, `numeric_backend`, `panel_id`, `panel_members`, `panel_extra_union_members` | Decision dataclass, portable frozen mapping, str, tuple[str], tuple[str]. Nested-Mode1 sidecar additions are inactive. |
| 417-420 | `observer_revision_id`, `observer_label_available_at`, `observer_evaluations`, `observer_seconds`, `observer_lifecycle`, `observer_reset_accounts` | str, ISO timestamp str, int, float, tuple[dict] of the same lifecycle record family as strategy_lifecycle_table, bool. [observer evaluator:74-114](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/meta_selection/domains/execution.py:74) returns the auxiliary lifecycle ledger, not account/result objects. |

`numeric_backend` ([numerics:359-386](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/meta_selection/numerics.py:359))
is `freeze(...)` of requested_backend/fallback_reason/numpy_version/numba strings
(reason may be null), selected_backend_by_block and dispatch mappings, native
identity mapping/null, ffi_calls/input_owned_copy_bytes/qualification_calls/
dispatch_probe_ffi_calls/dispatch_probe_owned_copy_bytes ints,
dispatch_probe_seconds float, fast_math bool, thread_telemetry and
exact_work_cache mappings. The last contains identity/lifetime strings and
maximum_entries/maximum_bytes/retained_bytes/hits/misses/clears ints
([cache:53-65](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/meta_selection/work_cache.py:53)),
not its retained ndarray entries. Thread telemetry is configured numeric
counts, observed library string/int/null rows, worker counts/null, basis strings,
mismatch rows, inspection-limit strings and environment strings/null
([telemetry:7-47](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/meta_selection/telemetry.py:7)).
Those are source type groups, not an observation of this host's libraries.
RidgeSettings fields (model:18-27) are lambda_reg/epsilon/tie_tolerance floats,
min_matured_origins int and version/policy strings; NumericLimits
(numerics:18-24) contains five floats plus max_workspace_bytes int.

The portable `wire`/`freeze` boundary
([common:34-98](/root/bobby/pool_alpha/quantbt/src/quantbt/optimization/meta_selection/common.py:34))
rejects nonportable/nonfinite values in frozen mappings and converts NumPy
scalars. This is useful producer evidence, **not** proof that PV's distinct
dataclass/enum/type declaration and maximum nesting match every actual mature
snapshot. Computed IDs/immutable memo caches are not dataclass fields; their
identity references are retained by the surrounding keys/records, not arbitrary
attribute dumping. T7 covers native model/revision artifact codecs; it does not
cover the complete actual public PV/IT/StudySink combination.

### Original WFO Fields Outside Metadata

The ten fields are `folds`, `oos_output`, `fold_table`, `params`,
`backtest_result`, `trial_table`, `candidate_table`, `best_trial`, `metadata`,
`mode5_continuous_accounts` (W:874-886). Ordinary fields pass IT then PV/CC:
folds are dataclasses with UTC DatetimeIndex calendars/Timestamps/integers,
tables use pandas declaration, params/best_trial use recursive mappings,
mode5_continuous_accounts is null. Metadata/backtest_result use explicit
reference records rather than following cycles (P:102-122).

`oos_output` is the real `FinancialWfoWindowV1` dataclass, not a numeric target
Series. Its base fields are route/index/intent/session/commands/strategy_factory/
parts/schema; financial fields are provider/params/source_signature/interval_ns.
For Carry: strings, UTC DatetimeIndex, null intent/session/strategy_factory,
empty commands, 28 child windows, provider, numeric mapping, string digest, int.
[window:22-60](/root/bobby/pool_alpha/quantbt/src/quantbt/financial_wfo.py:22)
rejects legacy callable/window payload mixing. The provider's **build callable
is real**, with captured facts; IT:80-88 explicitly replaces it by source
identity/scope. Calling PV directly on that provider would leave a function and
CC would fail. Correct IT dispatch is therefore required, not optional.
T4/T6 exercise a provider with a forbidden builder, but not this actual closure.

## Existing Test Evidence And Gaps

All entries are **source inspection only**, not new PASS claims.

| ID | Existing test source | What it demonstrates / limit |
|---|---|---|
| T1 | [perf audit:404-452](/root/bobby/pool_alpha/quantbt/tests/test_perf_06_research_audit.py:404) | Exact Timestamp/nextafter float/NaN/nested tuple/range roundtrip, string dictionary order, immutable buffers, rejection of opaque object. Does not test PV on every pandas dtype or actual Carry metadata. |
| T2 | [field chunks:135-219,279-327](/root/bobby/pool_alpha/quantbt/tests/q12116/test_carry167_metadata_field_chunks.py:135) | One-field flush ordering, null/empty/false/zero distinction, numeric ndarray dtype/shape/bytes (endian, strided, empty, 0-D, NaN payload), real archive exhaustive readback for authored rows. Not a base85/config22 result roster test. |
| T3 | [provenance:454-482,849-868](/root/bobby/pool_alpha/quantbt/tests/q12116/test_carry167_study_provenance.py:454) | Default PV + columnar roundtrip for mixed int/string mapping keys, DataFrame, column/index names, UTC DatetimeIndex, nullable Int64/pd.NA, python StringDtype/pd.NA, float -0.0/NaN, attrs and duplicate-label flag. No specific assertion for every real lifecycle/selection/fold/trial table schema; categorical/MultiIndex/Period/Interval/tz variants are not established by these assertions. |
| T4 | [provenance:404-482](/root/bobby/pool_alpha/quantbt/tests/q12116/test_carry167_study_provenance.py:404) | All declared fake WFO/fold fields including init=False additions, typed references, full audit chunk roster/manifests and future metadata fields. Much of this harness uses injected `project()` (lines 34-48), **not default PV**. Only explicit default-sink assertions at 475-482 transfer to production projection. |
| T5 | [supplement:148-178,287-300](/root/bobby/pool_alpha/quantbt/tests/q12116/test_carry167_score_supplement.py:148) | Primitive ndarray/NumPy scalar/dtype byte preservation and declared special records; unsupported masked/object/structured cases rejected in that codec. Not blanket support by PV for every object-array element or pandas extension dtype. |
| T6 | [whole fixture:185-284](/root/bobby/pool_alpha/quantbt/tests/q12116/carry167_whole_metadata_fixture.py:185), [whole tests:18-73,85-99,125-169](/root/bobby/pool_alpha/quantbt/tests/q12116/test_carry167_whole_metadata.py:18) | Authored original WalkForwardResult/Fold/FinancialWfoWindow/provider shapes; bounded lineage/work and nested-column byte wrapping. Fixture substitutes custom Decision/Model/Snapshot and fake Artifact; public fixture has only 8/2 exported metadata fields. Cannot certify production MetaModelArtifact or HistorySnapshot through the full export. |
| T7 | [Ridge:396-424](/root/bobby/pool_alpha/quantbt/tests/meta_selection/test_qms04_ridge.py:396), [history:628-656](/root/bobby/pool_alpha/quantbt/tests/meta_selection/test_qms03_history.py:628) | Actual production model/decision bundle roundtrip and revision/retention roundtrip with identity/witness policy. Different codecs from public PV; Ridge's `trained` fixture fits, so it is not a zero-fit preflight to rerun as-is. |
| T8 | [provenance:222-310,871-881](/root/bobby/pool_alpha/quantbt/tests/q12116/test_carry167_study_provenance.py:222), [field chunks:222-238](/root/bobby/pool_alpha/quantbt/tests/q12116/test_carry167_metadata_field_chunks.py:222) | Poisoned sink/prefix preservation and actual tap refusing injected serializer/clock. No early full actual field/type validation is added by those guards. |

## Unresolved And Smallest Preflight

No definitely unsupported leaf was found in the **literal frozen producer
shapes**. That is a manual source result, not a broad compatibility PASS.
The following remain unresolved; source annotations are not a substitute for
the actual projected values.

1. **No complete actual-type export witness.** The default projection has not
   been exercised here with the final 115/49 fields, actual pandas column
   dtypes, production Ridge artifact/decision, mature HistorySnapshot and
   observed revisions. Final export occurs after endpoint.backtest returns,
   before selected replays (coordinator:142-147). Final-only type, dtype, depth
   or object-cap errors can therefore waste a long study even with earlier
   model/revision dumps succeeding. Earlier per-fold taps mitigate, but do not
   prove the final table/config/cache/lineage combination.
2. **Opaque fallback is still a rejection risk.** PV's final `return value`
   (P:64) does not adapt Decimal, Python datetime/date/timedelta, set/frozenset,
   pathlib.Path, functions, arbitrary estimators, custom non-dataclass objects,
   or custom pandas extension scalar objects. IT only specially adapts the
   declared financial provider callable; other callables survive until CC
   rejects. `_assembly_params` permits frozensets and deep-copies arbitrary
   leaves ([assembly:123-134](/root/bobby/pool_alpha/quantbt/src/quantbt/wfo_execution.py:123));
   those are not generic serializer support. None is demonstrated as an actual
   unsupported leaf here: numeric Carry ranges, constructor unit strings and
   no hook narrow the real exposure. Arbitrary incoming config/assembly params,
   object-column cells/attrs or future dataclass fields must remain unqualified.
3. **Pandas/NumPy boundary gaps.** P:12-22 only declares specific dtype classes
   or numpy_dtype. Object cells recurse and can fail late. Categorical/MultiIndex
   branches exist but branch presence is not a tested real table witness.
   Period/Interval scalars, datetime-like NumPy scalar behavior, structured or
   metadata-bearing dtypes and pandas-version dependent inference must not be
   assumed equivalent to the tested float/Int64/string examples. The literal
   frames infer ordinary numeric/object/UTC datetime columns, but their complete
   runtime dtype/cell roster was not observed. Depth is capped at 32, and the
   code has no general cycle support.
4. **Single-field scale remains unbounded by the census.** Nested lineage,
   runtime ledgers, trial tables and history snapshots can dominate a field.
   One-field chunks prevent multiple fields sharing a page, not one large field
   or pandas projection from exceeding object/retained byte/RSS/time ceilings.
   CC materializes canonical bytes; Series projection materializes tuples.
   The authored storage measurement is not an upper bound on actual output.
   Default lifecycle/runtime trace drops are existing observable producer
   behavior, not permission to truncate newly encountered metadata.
5. **Count conditions require checking.** A missing lineage snapshot, an added
   sampler bridge/assembly hook/config key, an envelope or a bar-controller event
   changes these counts. `49` means exported result fields, not total dictionary
   members. An unchanged key name can also change type, as perf_01_profile shows.

The smallest useful **future, separately authorized zero-finance preflight** is
one focused default-serializer witness, not another stress-only publication:

1. Source-pin the factory/producers and declare the exact expected original WFO,
   public WFO and result rosters, exclusions and conditional-key predicates
   above. A source-only key assertion should detect drift before importing an
   endpoint. Do not force 115/49 by dropping keys or converting unsupported
   values with repr/str/pickle.
2. Assemble a small source-faithful object graph **without** calling backtest,
   make_provider/make_request, provider.build/prepare, Optuna, observer execution,
   scorer execution, Ridge fit, native loaders, or financial preparation. Use
   original dataclass types and numeric parameter domains; a provider builder
   that raises if called; real small UTC fold/window objects; source-shaped
   final lifecycle/selection/boundary/trial DataFrames; exact config22 with
   final perf mapping; calendar/plan/cache/runtime/lineage maps. Supply reviewed
   detached production model/decision/revision payloads, loading only through
   pure artifact readers, or constructor-complete source fixtures that do not
   fit. Do not invoke the existing fitting `trained` fixture just to get a model.
3. Feed every declared field through the **same** IT/PV route and
   ColumnarResearchTable/StudySink.export_public, with a minimal original-owner
   writer spy (and a tiny real archive roundtrip). Include empty and populated
   tables, null risk_configuration_json and a separately labeled non-null JSON
   string witness, units tuples, int fold mapping keys, cold-start empty models
   and one mature production model/snapshot/revision. Compare full typed payload,
   dtype, shape, scalar/array bytes, all fields and explicit references after
   complete readback; reject unexpected types with the full key/cell path.
4. Add negative leaves for Decimal, callable outside the provider exception,
   set/frozenset and opaque custom object. Demonstrate fail-closed prefix/custody
   rather than asserting broad support. Fail source/type/roster preflight before
   study admission; do not broaden finance authority to obtain a type example.

This closes a **type-dispatch** gap only. It cannot prove the long study's
values/chronology/economics or full-size limits. Actual writer-side field guards,
finite capacity admission, full original output retention and exhaustive
readback still require their owners' separate qualification. Any new preflight
implementation, new runtime guard or source change is outside this sidecar.

## Source SHA256 Ledger

Hashes are of the working-tree bytes read, obtained with `sha256sum`, not an
assertion that HEAD, installed wheels or a qualified receipt have these bytes.
Main's disjoint edits and pre-existing dirty files are not sealed by this review.
Repository-relative paths in this ledger are interpreted under
`/root/bobby/pool_alpha/quantbt`.

```text
cf3b8eb0d660f96954c8dea0b1325fc152a1e0ede0b7a99eccfd38e4754221af  src/quantbt/walkforward.py
84a05be2ad7d3b338f7090bffbd53549793f839126b5c31340f27c6081cb9686  src/quantbt/endpoint.py
28526aa3692fd87b206b74a23451034a42e568d51b8ab9a77b15387e11e99859  src/quantbt/wfo_execution.py
21b28a7369aeae84d0e544567d37878b0752335ec7f1be418b6188df613bf821  src/quantbt/financial_wfo.py
79a58415b1254f66968f5b5b722e50bd1a059e6fc4c414cb64d308619920444f  src/quantbt/backends/financial_replay_adapter.py
9593824074590c981a597f9ac93b884d49e2ca9ca4604f0ebcc5b3a318005b38  src/quantbt/backends/financial_order_adapter.py
97729000a71e54815bf6dec5ae77c663715a0af1007f26326f235d494dc4d922  src/quantbt/backends/financial_wfo_runtime.py
ee126b5187ed0e2473c2a6e6e76f8bf6b1c21e5cb62d02e9e036a75754a379a5  src/quantbt/backends/financial_wfo_adapter.py
d87333dabb09973131d4c1e0941910058e09a800a16b56fb75f23c8881ab19a9  src/quantbt/backends/financial_wfo_scorer.py
b96bd4588fd55a76d753ca69b3cc72d54af9322bbaa1fb5ac5398dc76563b1df  src/quantbt/backends/_risk_reporting.py
58a51ddc7bf9626bf18bc69286cc826df565cf0a704d46a2fdbc3bc8fab7a3f5  src/quantbt/backends/financial_observations.py
aa57f45048750207555e5cf0cd96a6eb8ef76032ffca38778293fc914159e58b  src/quantbt/core/order_risk_observations.py
8130c4d919057d12d05cd011c9a89d788e39cdbe0f778da835c04a6214623dc8  src/quantbt/core/order_execution.py
df21aa214d875675cd51b79df857894f7f8a3532cc68175e87ae2f4d498c556c  src/quantbt/core/carry.py
b7347591cdc7b71b0def67a3417847c56dc33dabf311f6640a8a50633f13c70e  src/quantbt/core/research_audit.py
4cc291a1cb4a1ef3dae7947b53df88e912162ecb107b45854dfd4ac9a0ec05b6  src/quantbt/core/research_audit_artifact.py
e088b98365dc96405f439a8afdd47b11ca494cfbd70f77078b08119797707efd  src/quantbt/core/financial_research_audit.py
672beed42f7fbded071de366ab5d62b0d23ecbb32562739da57c25c5b315c01f  src/quantbt/core/financial_replay.py
056f6b4b7232f8d8a1c42152e2434f9191f1df09bafafdac92a80163242f70a4  src/quantbt/core/financial_wfo.py
0b7cb715f196ce82f95300aefa2099d8db53338acf1b49fa58327947ecb881c5  src/quantbt/core/financial_wfo_clock.py
75e64bd84189e22423c35f6f15c28566d3629bd9b17448dbf4f5d783ecd4b214  src/quantbt/core/market_calendar_v2.py
b629f7e4565f6aa1901d4c9e0975a3f9eb42ce6e51e3b8179681c1cdba26e675  src/quantbt/core/performance_contracts.py
9148c257954c1c29ee4484984cec15c058d5dbc5c93eb0b5bcd9e3187b5566e6  src/quantbt/core/wfo_evaluation.py
c675b1323e2396eafad9ebc26f74151758e5cd24d7a39417f480e5d2596cd551  src/quantbt/core/wfo_preparation.py
890d73813da6c5e5f464ccb6379e3fda7d6d4957ad645e54428c91956d83f9cf  src/quantbt/core/wfo_contracts.py
107552ed3abd54f787322718bdb35ec110af6b74db21a01b2ce9c5504c6906d6  tools/q121_runtime/carry167_public_projection.py
1576214166f354c8d005bb33f6542f9cbaa5f1467c56dbf8a345578475053c01  tools/q121_runtime/carry167_study_provenance.py
0cbfd5ea9a7323e2dcfaea58b2ff4fcadb5da2dc92b0049843f64ddd9402eac9  tools/q121_runtime/carry167_study_archive.py
f7cdf586228f9eb276aafed0ef5355473d8bad70ad2b3ed8ecf2e75a7d37618e  tools/q121_runtime/carry167_score_supplement.py
0f03cafbb76de533bf04912c2424d1b6e1d3b2ab818c4e00f0a31a8c44d0d036  tools/q121_runtime/wfo163_study_archive.py
4831b549db9cc2a0d08dbbe0fc06d28f8ea7eb14dad77e38d5a592faf8712952  tools/q121_runtime/carry167_coordinator.py
63d2618f6afd3a5c0654bd4bc120562fd6048230c69c49fd8c6106955ce4d1a7  tools/q121_runtime/carry167_coordinator_bindings.py
6491716c36ef32b1e497647046a764a54ed03aff80c931d5a3cc9924c13cd21d  tools/q121_runtime/wfo163_study.py
fd33931e1ca3ab0042bcebea3f2aa32f8cd2723893b119cca768a51b1099ba87  examples/q121_public_carry.py
60b57a145ff016e8896068866cd9ddd243c4ffb2e86959db2be56e6f496a4134  examples/_q121_carry_inputs.py
d1093e04dcba152e5aba188b262ef1fbc5ea98412ad1d69135b65005244a15df  src/quantbt/optimization/meta_selection/runtime.py
bb7fd176a307984327a474b53bf4ec3ef9b3375d6a69c9e07b19e963cbb27a66  src/quantbt/optimization/meta_selection/config.py
060741f97c5e94d1aff14590dbe00eac66d7dc0229f99596cd9e4c22d65607fe  src/quantbt/optimization/meta_selection/observer.py
b4ef4201a35fb53d8cc2dcac2eb99d82a6c3701515bc1cd5e4f1fb029a53a6e8  src/quantbt/optimization/meta_selection/domains/execution.py
0e08284b394031b5703f49d935bdd4eaf3157285466a96efb32966ce45ae894a  src/quantbt/optimization/meta_selection/work_cache.py
abf5021ec17e1dfce06bb8298fb03bced05bece095e74f647ffdc5b213fa2b60  src/quantbt/optimization/meta_selection/telemetry.py
8593c66442541779edd597ded08532ad7982bb1091f6e067f1f50ae85d063fa5  src/quantbt/optimization/meta_selection/model.py
8c1ab061a6eb7c62cbf33e41f6b3d288ab215c8f60b485ca778edc4f565e6c56  src/quantbt/optimization/meta_selection/selection.py
f14de2e18c84c58859acb28aa74d515a2644d2140dd25808215255ba5c0f8071  src/quantbt/optimization/meta_selection/history.py
4ea85cb7aafe1691982f9515a7509327e21afa0938222a6210a878f9e5402e31  src/quantbt/optimization/meta_selection/records.py
600b538224130c724fe75b163937c0f72297208c8e9f98e25ae2255369d4ca1d  src/quantbt/optimization/meta_selection/panel.py
ff2fa5e96c4aa72f0962a24eff398505375439c4058cd1195e9e549276a7fd51  src/quantbt/optimization/meta_selection/common.py
e171631931f74df341b30f78d95e0a34bcd0656713ac29daf1f14e27f27ab4bf  src/quantbt/optimization/meta_selection/artifacts.py
3e3a9dda7bf8a7880ec415e904595be9f1fbd916824acb43b6ba65ba58f91595  src/quantbt/optimization/meta_selection/domains/base.py
55ec020489df4dec54f05728bd2d568d0c76a221b330bca07fd2925405e6dfa6  src/quantbt/optimization/meta_selection/domains/financial.py
2dfb9ee439fd8c4714974c2eaff8d4e9f916f3c27021e9204a91570fbeb7d348  src/quantbt/optimization/meta_selection/numerics.py
ddd2f83d81be71596b27387a602f3e7e5f1e0df4f2437158c5ce8c8e3b75fb28  src/quantbt/optimization/config.py
05823cf9f4ba2d9a7befc5b7e17d0a12a5c57cb89714b3a557309345a83b7637  src/quantbt/optimization/wfo_study.py
81e57eb9431b901368646872f832b0a4b4bb52c00513dbf4fe0b92c59149ac03  tests/q12116/test_carry167_study_provenance.py
1584f2b0e78f1627ec76d7e9e13ffa066528ea756512378b2ace47c90da55968  tests/q12116/test_carry167_metadata_field_chunks.py
47e98b2ba1975a3825f3f9b6ef3b5be58737081b8bef1ed8839c528c97bcd394  tests/q12116/test_carry167_score_supplement.py
bae53243ee58733b1ffddce43a8f26a318745a29162412710da5ed98d1539e5d  tests/q12116/carry167_whole_metadata_fixture.py
14bdc28d67fb57ad4f14ffc626ef623d878e2b055a3509ac04492b2156e56fd5  tests/q12116/test_carry167_whole_metadata.py
5f5867cbd78f8cb56e89ecb41c843426dd03320ba20e9a7e4ec84019fb487cf0  tests/test_perf_06_research_audit.py
76b4dad33ac9a293a2b8b33876d33989f8cf341d687418414e2503208c95bea7  tests/meta_selection/test_qms03_history.py
f3c7f44fc8bf8deb9379b855223430419e28e6594be39f50b406a109f86fb231  tests/meta_selection/test_qms04_ridge.py
bbfe9a1a0446e0e3e4d6549079fef74fab67a82519345409fe2d05eee460c0bf  AGENTS.md
797d183e8e81fc1510702b9db6bfcda8f3f90cc7caaf3d9ee42bb33e6a4b3561  docs/upgrades/q121-16/CARRY_QUEUE_CAPACITY_EXECUTION_ADMISSION.md
79688ccddaadb78c44892d4f864fec617b5864e024c2c999b033df6ec1120c07  docs/upgrades/q121-16/CARRY_FIELD_METADATA_CONTINUATION_REPORT.md
```

Sidecar ownership ends with this document. No source/test/other-document write
or runtime/cleanup authority is transferred. WRITES_CLOSED.
