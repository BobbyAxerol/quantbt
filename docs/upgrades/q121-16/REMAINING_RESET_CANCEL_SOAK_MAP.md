# Remaining Reset, Cancel And Soak Witness Map

16 November 2026 UTC. **READ_ONLY_INVENTORY / FUTURE_VERIFICATION_NOT_EXECUTED**.
Admission: [bounded sidecar](REMAINING_SOAK_WITNESS_AUDIT_ADMISSION.md).
This document is the only sidecar write. No imports, tests, runtime/native/
account execution, builds, network, process inspection, cleanup, commits, source
or plan changes were performed. Existing `upgrade/implement.md` owner changes
are outside this sidecar. No `.maturin` path was written or decoded.

## Scope And Current Meaning

This is an independent future-verification inventory, **not a gate on staging
or launching the separately admitted full Carry study**. Carry's sealed source,
native wheel, dependency tree and resource/clock/admission controls remain the
main owner's responsibility. Do not change that tree, replace its wheel, start
a competing runtime worker or borrow its runtime grant for the work below.
The study need not wait for an unrelated legacy owner implementation. Conversely,
launching or completing it cannot close every reset/cancel/soak owner below.

Authority and dependency order:

- [Current 16.7](../../../upgrade/implement.md#q121-16-7), especially tasks C/E
  and Tests/Acceptance, requires sustained reuse, reset, cancel, failed output,
  reclamation, memory plateau, cold/prepared identity and full-study resources.
- [Completion contract](COMPLETION_EXECUTION_CONTRACT.md) and
  [Packet C](REMAINING_ACCEPTANCE_COMPLETION_PACKAGE.md#packet-c---actual-work-mode1-carry-reuse-and-sustained-resources)
  require mapping existing proof first, then prospective finite admissions for
  genuinely uncovered paths. Reuse unaffected evidence by exact dependency
  identity; do not rerun completed accounts or optimizers for newer timestamps.
- [Guide 42.1-4](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-42)
  separates TINY_DOMAIN, SPARSE_LONG_HORIZON, SHORT_OBSERVED_PILOT and
  BOUNDED_RESOURCE_SOAK. Sparse economic events are not permission to discard
  path-dependent market/risk events. A noncrashing soak is not economic proof.
- Guide 42.2 specifically requires the next fixture after liquidation,
  exception or high churn to agree with a fresh session. Guide 42.3 requires
  supported checkpoint equivalence with full relevant state and explicit failure
  for unsupported serialization; no equity-only or arbitrary-strategy resume.
  Guide 42.4 requires frozen host, threads, per-case/suite time, RSS and output
  budgets before execution. Timeout, OOM, skip and incomplete output are not PASS.
- [Remaining-route reconciliation](LEGACY_REMAINING_ROUTE_RECONCILIATION.md)
  retains every required owner. The [original implementation map](LEGACY_NATIVE_OWNER_IMPLEMENTATION_MAP.md)
  remains useful for non-target hook ownership, but its *proposed* target/bar-zero
  mapping is not the final contract. Subsequent target owner/transport/public
  reports below take precedence for implemented target behavior.

Names below are exact source test names, not tests run by this sidecar. Paths
are repository-relative. Inspection confirms the named definitions and selected
assertion bodies; historical PASS scope comes from the linked reports, not a
fresh validation of their complete pin sets, artifacts or raw runtime payloads.
An existing definition alone is not a current-artifact PASS receipt.

## Concrete Findings

1. There is substantial reusable reset, retained-output, exception, cancellation
   and checkpoint evidence. The missing work is not a blank slate and is not
   justification to replay the completed P-TA/P-EXEC or Carry optimizers.
2. `test_native_event_repeated_score_rss_plateaus` actually checks Python
   `tracemalloc` current/peak allocation after 30 scores. It does **not** measure
   process RSS, native allocator growth, FDs or workers, nor compare a series of
   plateau checkpoints. Its name must not become a process-RSS soak claim.
3. Current target capture has source/offline-FFI reset/close/frozen-snapshot and
   failure proofs, plus tiny exact-wheel/public controls. Those controls do not
   exercise actual in-flight public cancellation, post-poison repeated recovery,
   or a sustained RSS/FD/worker plateau. The reports explicitly leave these open.
4. Prepared cancellation is checked before task execution. A request already
   running is not interrupted by this flag. The real worker drops its binding
   before sending the outcome. Do not substitute process-worker termination,
   order cancellation or a fake failed-row zero for this contract.
5. Phase73's 11-request fixture is not every workload enum/owner. It includes
   static, IR, four direct target kinds, two portfolio request implementations,
   two package implementations and intrabar. It omits the declared
   `pct_equity_transition` workload. More importantly, an owned shared-target
   row does not qualify `portfolio_target_market_v1`, and target probes do not
   qualify the static/IR/package/intrabar rows beside them.
6. Short arena/capacity tests, two scalar resets, four owner-reference repeats,
   one worker death/cancel, high-water RSS and cleanup receipts prove different
   things. None alone establishes the missing public sustained-lifetime gate.
7. The original owner map's executable-bar-only proposal is superseded:
   implemented target `scored_bars` includes real opening-bar metric work, with
   separate opening-baseline metadata. Do not restore the proposal or derive
   this count from sample count, retained path length or requested calendar.
8. No required owner is waived. R02 observed-fidelity limits do not excuse
   missing software producers. Financial event-only bars are N/A; financial
   bar-controller calendar work remains separately unqualified. Unavailable
   counters stay null with reasons, not guessed zero or universal N/A.

## Older Economic And Lifetime Witnesses

These remain useful on their declared contracts. Re-pin only affected source,
native, data, callback, retention and platform dependencies in a later lane;
do not label all of them current on the strength of a shared version number.

| Exact existing witness | What its body checks | Applicability and limit |
|---|---|---|
| `tests/test_perf_02_session_reuse.py:96::test_perf02_prepared_runner_reuse_has_no_residual_state_or_output_alias` | A fresh baseline, retained audit output, 128 reuses of a request with 96 passive orders; equity/position/fingerprint parity, reset/run counts, arena slots; `reset("result_buffers", max_capacity=0)` leaves saved arrays unchanged. | Real prepared runner reuse and owned output transfer; explicitly forbids carried-account reset. No cancellation/exception sequence or RSS/FD/worker time series. Native-availability skip is not PASS. |
| `tests/native_event/test_phase48e_reuse.py:81::test_phase48e_full_command_buffer_reuses_capacity_and_clears_explicitly`; `:101::test_phase48e_full_runner_reset_and_tape_cache_are_exactly_reusable` | Named command-buffer and full-runner reset/tape-cache conformance. | Local buffer/runner ownership, not all WFO caches or process-resource reclamation. |
| Same file `:203::test_phase53a_terminal_arena_release_preserves_full_contract_parity` | 192-bar tape, 191 terminal orders, independent Python/Rust equity/position/fee parity; zero live arena slots, capacity <=4 and terminal removals equal commands. | High-churn arena reuse in one run; useful discriminator, not sustained process RSS. |
| Same file `:262::test_phase53a_score_compact_and_audit_profiles_preserve_accounting` | Score/compact/audit money and fill/event counts, with omitted compact detail explicit. | Retention semantics, not proof that omitting requested audit is allowed during soak. |
| `tests/native_event/test_reactive_memory_lifetime.py:56::test_native_event_score_no_pandas_materialization`; `:67::test_native_event_score_does_not_retain_terminal_orders` | Score has no fills/orders objects or command/order-event/emitted-tape metadata. | Python score-retention shape only. |
| Same file `:76::test_native_event_consumed_queues_are_released` | Ten scores; metadata reports ten and last fill count <=2. | A weak bounded smoke assertion, not an inspection of every queue or a release/RSS proof. |
| Same file `:85::test_native_event_repeated_score_rss_plateaus` | 30 scores on 96 bars; traced current <2,000,000B and peak <8,000,000B. | Python traced allocations only. Preserve those thresholds for that test; do not adopt them as a native/RSS soak threshold. |
| `tests/test_phase77_3_kernel_resource_parity.py:19::test_phase77_3_prepared_scalar_reuses_resettable_hot_state_without_retaining_paths` | Two reset/run cycles on 384 bars; scalar accounting parity, empty retained path/command/callback/order arrays, two observation-buffer allocations, expected gap bars. | Numeric reactive scalar reset/retention, not long reuse or OS resources. |
| `tests/test_phase75_reactive_scalar_retention.py:193::test_phase75_scalar_liquidation_uses_full_tape_cagr_and_keeps_terminal_parity`; `:216::test_phase75_minimal_window_keeps_accounting_without_python_detail_reports`; `:255::test_phase75_scalar_gil_policies_preserve_metrics_and_keep_hot_state_bounded` | Existing liquidation, minimal-retention and GIL/hot-state discriminators. | Reuse as economic/retention witnesses when dependencies match; not every post-liquidation recovery or process plateau. |
| `tests/test_perf_03_reactive_boundary.py:397::test_perf03_exception_discards_unsubmitted_staged_rows_and_requires_reset` | Staged order followed by callback raise poisons runner, discards staged row, leaves zero scheduled buckets; reset then recovery strategy fills once and clears poison. | Exact numeric callback staging/reset boundary. No claim that staged commands were submitted. |
| Same file `:422::test_perf03_invalid_return_and_envelope_discard_the_entire_staged_batch`; `:455::test_perf03_business_rejection_remains_per_command_not_callback_atomicity` | Invalid return/envelope poisons and discards the batch; business rejection has a different atomicity contract. | Must preserve both paths; cannot collapse rejection, callback exception and execution failure into one cancel state. |

### Prepared And Process Workers

| Exact existing witness | Scope still useful | Missing inference to avoid |
|---|---|---|
| `tests/test_phase73_prepared_evaluation.py:271::test_phase73_all_certified_requests_use_one_native_batch_boundary` | Eleven requests, two workers, sorted output/label alignment, direct-score parity, one batch crossing, no per-execution market/intent copies, stable request reference counts. | One FFI crossing is not eleven crossings; successful rows are not the expected all-status work roster. |
| Same file `:312::test_phase73_worker_releases_request_owner_before_batch_result_is_observed` | Four two-worker batches; reference counts match their pre-execution baselines before result observation. | Reference release is not RSS/FD plateau and does not qualify absent owner counters. |
| Same file `:345::test_phase73_score_audit_parity_and_lifecycle_are_explicit` | Score/audit terminal parity, foreign-runtime and stale-generation rejection, reset/rebind success, cache invalidation rejection. | Not actual post-exception recovery or a carried-account checkpoint. |
| Same file `:401::test_phase73_cancel_budget_window_and_signature_guards` | Cancel before evaluate returns canceled/empty fingerprint; reset/rebind succeeds; local-window and row-budget checks. | Pre-cancel is not in-flight interruption or known native starts from zero score placeholders. |
| Same file `:478::test_phase73_ingress_detaches_source_arrays_and_keeps_request_identity` | Existing ingress/identity witness. | Detached request inputs alone do not certify terminal telemetry/output lifetime. |
| `tests/test_phase76_reactive_wfo.py:420::test_phase76_process_worker_matches_inprocess_and_tears_down_without_market_ipc`; `:652::test_phase76_batch_candidate_local_error_is_pruned_without_poisoning_peer` | Process/in-process and candidate-local isolation discriminators. | Not target/prepared Rust worker behavior or a persistent-worker plateau. |
| Same file `:774::test_phase76_worker_death_recovers_with_new_generation_and_no_market_ipc` | Terminates a test child, joins it, runs a replacement, compares Sharpe; checks pool/generation changes, zero task market IPC, positive child RSS and old PID disappearance. | One positive RSS sample is not bounded growth. A dead worker's unreceived account work remains unknown. |
| Same file `:822::test_phase76_worker_cancel_discards_active_child_without_leak` | Test-owned active child canceled via helper thread; typed `RuntimeCanceledError`, joined thread, no worker PID afterward. | Fork-safety skip applies; no all-platform certification, and this process discard is not prepared queued cancellation. |
| Same file `:885::test_phase76_fork_route_fails_closed_when_kernel_reports_extra_threads`; `:897::test_phase76_process_worker_certifies_in_clean_single_thread_subprocess` | Host/thread admission and isolated-process support. | Never fork from an unsafe multi-thread parent merely to fill a roster. |

### Checkpoint, Cancel And Failed Output

`rust/crates/quantbt-engine/tests/q121_session_safety.rs` contains these exact
complementary witnesses:

| Location/name | Contract and remaining boundary |
|---|---|
| `:61::cancel_is_local_and_reset_expires_old_tokens` | Cancel retains committed bar/equity/position; a second session is independent; reset expires the old token. This is session cancellation, not an order cancel acknowledgment or process kill. |
| `:85::deadline_does_not_create_phantom_bar_or_reset_account`; `:99::structural_validation_never_overflows_or_poisons_pristine_account` | Deadline/preflight leave the correct frontier; invalid pristine inputs need not poison an account. |
| `:113::failed_output_keeps_committed_fill_and_disallows_retry` | Output-incomplete retains committed finance; further stepping and checkpointing fail. Failed publication is not permission to replay the account. |
| `:132::tentative_step_is_not_durable_until_explicit_commit` | Retry restores tentative state; commit is the durability frontier. Tentative/replayed fills cannot be counted as live commits. |
| `:152::fresh_resume_preserves_inventory_funding_and_driver_bytes_at_every_boundary`; `:188::restore_refuses_wrong_market_codec_economics_and_nonpristine_target` | In-process certified caller state, same immutable market/economics, pristine restore and suffix equality. Durable bytes are explicitly unsupported. |
| `:236::same_owner_checkpoint_retains_pending_events_and_transaction_retry_restores_clock` | Clock/pending-event/transaction state participates in supported restore. |
| `:277::post_commit_reducer_failure_preserves_financial_facts_and_poisons_static_and_dynamic`; `:335::command_provider_failure_or_panic_does_not_authorize_resume_or_retry` | Post-commit and provider-error/panic custody are distinct; neither authorizes silent replay. |
| `:352::checkpoint_restore_preserves_target_lifetime_and_operational_deadline` | Restore does not roll back target reset epoch/count or operational deadline. |

Python transport witnesses in `tests/native_event/test_q12103_checkpoint.py`:
`:38::test_native_checkpoint_resumes_without_replaying_or_terminal_flatten`
and `:58::test_native_checkpoint_rejects_dirty_target_wrong_codec_and_tentative_state`.
They preserve driver bytes, suffix finance/events, prohibit pickling the
in-process checkpoint, and reject dirty/tentative/closed misuse. They do not
implement persisted whole-program or arbitrary Python/ML checkpoint recovery.

Sparse financial witnesses in
`rust/crates/quantbt-engine/tests/q121_carry_lifecycle.rs` include
`:319::simple_daily_120_days_retains_principal_and_unpaid_interest`,
`:343::native_daily_capitalization_120_days_uses_independent_1e8_count_goldens`,
`:1267::checkpoints_before_accrual_after_accrual_and_pending_redemption_match_one_shot`
and `:1305::score_and_audit_retention_keep_identical_financial_and_liquidity_results`.
These are guide-42 economic/checkpoint witnesses, not wall-clock soak or the full
Carry WFO study. Pending redemption cancel is not runtime cancellation.

## Implemented Target Capture Witnesses

[Owner report](LEGACY_TARGET_OWNER_REPORT.md): 620 offline execution-crate
tests, including 38 new named witnesses, plus 13 pure tests; no Python financial
runtime/wheel qualification in that lane.
[Transport report](LEGACY_TARGET_TRANSPORT_REPORT.md): 74 offline FFI tests,
including 35 capture and 18 prepared witnesses; retained parser/harness failure
and its finite recovery remain visible. Neither is a public soak certificate.

### Original Probe And Immutable Requests

Exact names in `rust/crates/quantbt-execution/src/target_work_tests.rs`:

- `:240::direct_flat_counts_calendar_metric_work_not_cells_samples_or_public_trades`
  and `:259::opening_only_accounts_complete_real_metric_work_without_submitting_the_first_target`
  freeze opening-bar/calendar semantics; the old executable-only proposal is
  superseded, not an alternative interpretation to select during measurement.
- `:632::every_direct_liquidation_branch_and_tail_completes_metric_work_without_clearing_fills`
  and `:661::every_shared_liquidation_branch_and_tail_completes_metric_work_without_clearing_fills`
  keep actual liquidation-tail progress without inventing fills for clearing.
- `:779::preflight_failure_is_unstarted_but_metric_initialization_failure_is_started`,
  `:824::metric_error_preserves_live_commits_and_entered_but_incomplete_bar`
  and `:844::guards_preserve_panic_progress_without_converting_unwind_to_a_result`
  distinguish no-start, committed failed prefix and unwind.
- `:886::immutable_request_reexecutes_with_fresh_probes_but_reuse_preserves_the_first_snapshot`
  is the direct-request reuse witness. A reusable immutable request must not own
  mutable last-work state; repeated execution creates distinct physical work.
- `:524::atomic_rollback_discards_preview_reductions_and_increases` and
  `:573::pro_rata_residual_lot_is_a_separate_commit_even_with_no_retained_rows`
  prevent preview/detail-row substitution for committed-fill work.
- `:718::direct_observation_preserves_exact_score_compact_audit_metrics_and_fingerprints`
  and `:745::shared_observation_preserves_exact_score_compact_audit_metrics_and_fingerprints`
  support unchanged default economics/retention. They are not overhead timing.

### Capsule And Prepared Transport

Exact names in `rust/native_event/src/execution_work_capture_tests.rs`:

| Names/locations | Witness meaning |
|---|---|
| `:99::ready_and_active_getters_deny_even_after_native_receipt`; `:180::publication_is_not_receipt_and_unreceived_future_values_are_fully_masked` | Terminal information rights; worker publication alone does not authorize parent disclosure. |
| `:209::queued_cancellation_is_received_nonexecution_not_an_unavailable_zero_guess`; `:249::native_failed_prefix_and_preflight_zero_survive_separate_call_failure` | Positively observed nonexecution differs from unavailable work and failed started work. |
| `:467::poisoned_lock_recovers_best_effort_and_cannot_mask_a_known_prefix`; `:507::unfinished_parent_drop_freezes_abandoned_and_unwind_freezes_unwound` | Capture poison/RAII cannot erase a known prefix or replace the execution error. |
| `:528::late_worker_publication_receipt_and_mapping_cannot_mutate_frozen_exports`; `:550::detached_batch_survives_capsule_ticket_and_reset_generation_lifetimes` | Saved frozen work survives late writes, release and generation changes. |
| `:768::direct_native_error_retains_original_error_identity_and_probe_without_retry`; `:814::direct_adapter_error_keeps_native_success_and_original_python_error`; `:920::direct_poisoned_telemetry_does_not_replace_original_native_error` | Native failure, post-native adaptation failure and capture failure remain separate, once-only invocations. |

Exact names in `rust/native_event/src/prepared_work_tests.rs`:

| Names/locations | Witness meaning and public gap |
|---|---|
| `:340::prepared_active_guard_resets_on_error_and_parent_unwind`; `:360::prepared_cost_sort_and_duplicate_candidates_keep_dispatch_ordinals` | Guard release, duplicate labels and physical input/output alignment. Need actual public path composition, not score-only inference. |
| `:442::prepared_queued_cancellation_has_no_native_probe_or_account_start`; `:468::prepared_mixed_unqualified_routes_remain_unavailable_not_measured_zero` | Queued canceled versus unqualified owner. No invented zero for static/intrabar neighbors. |
| `:508::prepared_target_native_errors_retain_original_error_and_started_prefix`; `:532::prepared_target_adapter_failure_preserves_native_complete_snapshot`; `:587::prepared_worker_panic_keeps_original_unwound_probe_and_legacy_error`; `:624::prepared_post_native_panic_does_not_relabel_complete_probe_as_unwound` | Native/adapter/panic frontiers; authored tiny units, not a current public repeated-use sequence. |
| `:643::prepared_receive_failure_freezes_received_prefix_not_unreturned_publications`; `:686::prepared_send_failure_keeps_full_roster_unknown_without_output_mapping`; `:712::prepared_recovery_failure_retains_receipts_before_returning_original_error` | Returned prefix plus explicit unknown expected roster; no lost-worker zero or replay. |
| `:756::prepared_frozen_matrix_survives_identical_reuse_runtime_reset_and_close` | Two target invocations have different call IDs; old generation rejects; saved capsule/matrix snapshots agree after reset/close. This unit constructs a channel runtime/matrix, not a public OS-resource soak. |
| `:928::prepared_python_allocation_failure_preserves_error_and_has_no_returned_mapping`; `:974::prepared_matrix_is_allocated_while_active_before_capture_freezes_success` | Python allocation/adaptation custody. Process-fatal OOM recovery is not certified. |

`rust/native_event/src/prepared_evaluation.rs:1448::poison_recovery_rebuilds_workers_before_the_next_batch`
is the older pool-recovery unit: force poison, rebuild two workers, assert a
second pool and one recovery, then close/join. It does not execute an account
before/after the fault. Current `run_worker_task` at line 600 checks canceled
before `execute`, captures the probe outside unwind/adaptation, drops the binding
before response send, and has no mid-execution cancel poll. Preserve that contract.

## Python Custody And Financial Ownership

These are narrow source/cold witnesses, often exact production bodies executed
against doubles. They must not be relabeled actual public native executions.

| Exact source witnesses | What is reusable / what is not established |
|---|---|
| `tests/q12116/test_work_capture.py:112::test_baseexception_cancellation_is_retained_and_scope_always_resets`; `:139::test_frozen_snapshots_detached_json_deepcopy_pickle_and_no_cross_run_state`; `:301::test_finalize_failure_without_execution_error_is_visible_and_context_resets`; `:410::test_finalize_failure_also_closes_handle_while_retaining_partial_record` | Run-local cleanup, cancellation and detached/copyable metadata; no native worker or OS reclamation proof. |
| `tests/q12116/test_legacy_work_capture.py:144::test_delegate_failure_preserves_original_and_does_not_retry`; `:208::test_adaptation_failure_after_return_preserves_execution_and_observations`; `:293::test_row_getter_failure_after_partial_parse_keeps_prefix_and_original_error`; `:438::test_snapshots_are_frozen_detached_and_retain_open_prefix_and_closed_state` | Once-only execution and prefix/error custody; final-row success cannot erase original failure. |
| Same file `:367::test_one_batch_crossing_shares_physical_ids_excludes_alias_and_reuses_generation` | One batch crossing, physical tasks, alias exclusion and shared generation reuse. Not a Mode1 census or repeated-use measurement. |
| `tests/q12116/test_legacy_bridge_wiring.py:140::test_prepared_failure_keeps_execution_and_releases_active_slot`; `:150::test_hot_getter_failure_is_not_zero_account_work`; `:177::test_prepared_cold_getter_failure_preserves_error_without_second_execution` | Both prepared adapters' slot/getter failure contracts; actual current-wheel lifecycle composition remains separate. |
| `tests/q12116/test_legacy_native_bridge.py:267::test_native_failure_keeps_known_prefix_and_original_exception`; `:283::test_post_native_failure_retains_opaque_owner_without_retry`; `:302::test_capture_failure_does_not_mask_original_native_exception`; `:313::test_reused_native_call_id_cannot_certify_two_invocations` | Original error/owner preserved, call identity not reused. Not all-route counter capability. |
| `tests/q12116/test_legacy_native_work.py:211::test_rust_queued_cancellation_and_unsupported_owner_have_different_knowledge`; `:564::test_queued_cancellation_requires_exact_zero_and_no_native_probe` | Observed nonexecution is a stronger fact than an unsupported owner; zero only when proved. |
| `tests/q12116/test_legacy_work_ledger.py:173::test_native_failed_prefix_is_authoritative_not_success_or_rerun`; `:305::test_pre_execution_cancel_keeps_source_outcome_without_guessing_exception_class` | Ledger consumption of failure/cancel; does not create an absent producer. |
| `tests/q12116/test_work_lineage.py:179::test_batch_failure_keeps_completed_failed_and_unstarted_prefix`; `:226::test_preparation_failure_and_account_complete_metric_failure_remain_distinct`; `:324::test_frozen_detached_metadata_preserves_actual_retention_and_orphan_failure` | Expected roster, phase and orphan custody; not sufficient if actual public leaves never reach the join. |
| `tests/q12116/test_financial_work_capture.py:135::test_failed_native_snapshot_retains_result_without_claiming_complete`; `:148::test_failure_recovery_does_not_mask_original_or_retain_exception`; `:232::test_feedback_failure_captures_before_close_and_preserves_errors` | Financial constructor/delegate/callback/submit/result/close frontiers. The last test parameterizes callback, submit, result and close; a close failure has incomplete capture and explicit cleanup error. |
| `tests/q12116/test_native_work_snapshot.py:386::test_getter_failure_propagates_original_without_retry_or_account_access`; `:403::test_frozen_slots_and_detachment_survive_native_source_release_and_metadata_mutation` | Frozen financial scalar getters and missing capability/error handling. No advancing account to obtain telemetry. |

Financial original-fill authority already belongs to native-currency transaction
commit, not the target probe. In
`rust/crates/quantbt-engine/src/account/native_currency/actual_work_tests.rs`,
exact witnesses are
`:325::previews_precommit_faults_and_stale_previews_never_publish_fills`,
`:380::output_faults_retain_committed_fills_and_readable_poisoned_prefix`,
`:409::checkpoint_inherits_history_but_discarded_work_and_reset_are_independent`
and `:427::counter_overflow_is_sticky_without_changing_financial_commit_results`.
`rust/crates/quantbt-engine/src/account/carry/work.rs:97::disjoint_attempts_are_not_unique_or_accepted_commands`
and `:114::overflow_is_unavailable_and_cannot_reject_finance_or_become_zero`
cover the disjoint command-origin/overflow contract. Do not rebuild these owners
as a new legacy counter or sum raw and typed callback attempts twice.

## Exact-Artifact Evidence And Limits

| Retained evidence | What already exists | What remains missing here |
|---|---|---|
| [Legacy target public report](LEGACY_TARGET_PUBLIC_REPORT.md), [index](legacy_target_public_result.json) | Native 0.4.4 SHA256 `1913a40caa649dfc866c134e4dad055bf95e3d5007ddc9c2f676d3e3fb43f4f0`; pinned source core 1.2.1, not installed core. Eight fixed invocations: direct score/compact/audit/default, prepared cold/hot, public unit endpoint, public post-native adapter error. Nine known starts; disabled default and two static rows unavailable. Detached prepared work after close is checked. | No actual public reset/cancel/poison-to-recovery sequence or sustained resource plateau. Twelve attempt slots are not twelve measured starts. Mixed prepared capture remains INCOMPLETE as expected. No all-route/installed-core/portable-wheel claim. |
| [Financial native public report](NATIVE_WORK_PUBLIC_QUALIFICATION_REPORT.md), [index](native_work_public_result.json) | Native SHA256 `e18239bc0f8637ba60c0805f7254e8cc9b73f4c94570ca2149a44807e4145903`; FACTS_SCORE/COMPACT/AUDIT, STATIC, CALLBACK, CALLBACK_ERROR, PACKAGE and RAW_REJECT successor. Original bad raw attempt retained; 6 complete and 2 expected-error cases qualified. | This is a different wheel identity, not automatic current1913 certification. Reuse unchanged financial dependencies only with an explicit artifact/source join. CALLBACK_ERROR/RAW_REJECT partial custody is not all reset/cancel/soak proof. Event-only bars N/A, not zero. |
| [Current Carry role](CARRY_ROLE_REPORT.md), [fixed pilot](CARRY_CURRENT_PILOT_REPORT.md), [dense role](CARRY_DENSE_ROLE_REPORT.md), current 16.7 | Current1913 account/score-audit/oracle controls and preparation/resource evidence are separately retained; the main owner is staging then launching the separately admitted unchanged full study. | This sidecar neither rechecks those full archives nor certifies the study as finished. No new Carry request/account/fit/build is proposed just to refresh lifecycle evidence. Full-study high-water RSS alone would still not prove every repeated-use/reset/cancel lifetime. |
| [N04 final performance report](N04_FINAL_PERFORMANCE_REPORT.md) | Actual latency/APF/full P-TA and scoped observed process-RSS evidence; its limitations explicitly say no new independent memory soak. | No RSS/FD/worker time-series plateau from a peak or a clean scratch directory. Original 6 PASS/28 INCONCLUSIVE and Mode1 regression remain unchanged; no duplicate Mode1 map here. |

The last Carry row is a dependency pointer, not authentication of uninspected
raw receipts. Later 16.8 must join final source/native/core/public/installed
evidence by the exact affected dependency set. Do not patch/backport B0/ENTRY
capabilities under their historical identities or claim every old wheel current.

## Required Owners And Dependencies Still Open

This retains all seven families in the reconciliation; none is waived by the
finite roster below. Each source change requires its own admitted, sealed source
gate before a later exact-artifact/public/resource gate. No such edit is admitted
while Carry's relevant tree is frozen.

| Required route/lifetime | Owning source and still-required closure |
|---|---|
| Mode1 scalar full-public | Existing planner/dispatch/legacy whole-work consumer and measurement adapter. Whole physical census, regression disposition and affected matched samples stay in the existing Mode1 maps; no duplicated experiment or sampler/deployment change here. |
| Prepared static/IR/portfolio/package and generic persistent WFO | `rust/crates/quantbt-execution/src/lib.rs` delegates to `rust/crates/quantbt-engine/src/session.rs` and its `session/runtime.rs`, `session/transaction.rs`; `rust/native_event/src/prepared_evaluation.rs` and `rust/crates/quantbt-batch/src/lib.rs` transport through `NativeWfoMetricMatrixV2`. Need starts after successful reset/preflight, actual submissions, commit-only fills and real observation progress, with failure/cancel/reset/recovery prefixes. `run_count`, tape inventory and returned rows are not producer authorities. |
| Native target-WFO bypass | `rust/crates/quantbt-batch/src/target_wfo.rs::run_active/execute_one`, native score/audit transport, `src/quantbt/backends/native_wfo_target.py::NativeTargetWfoRuntimeV2`. Forward existing target probes for each candidate/fold/retention execution. Construction failure/queued cancel has distinct identity; selected audit is a new account, not an alias. Prepared-target proof does not cover this bypass. |
| Numba units/portfolio/routed legacy kernels | `src/quantbt/core/vectorized.py::_engine_units_v2`, `core/engine.py`, `backends/native_vectorized.py`, `native_portfolio.py`. Need actual loop/admission/commit/failure producers and separate capture/ledger; preserve the twelve-value units return and fixed/equity economics. A Numba call is not an execution FFI crossing. Do not reroute it through Rust for coverage. |
| Event static/reactive/Python/numeric coruntime | Existing common session plus `strategies/driver.py`, `native_event.py`, `_native_event_rust.py`, native `reactive_numeric.rs` and process-worker transport. Callbacks counted at actual dispatch including raises, after context construction; staged and submitted commands distinct. Each coruntime owns its actual crossing/failure/release behavior. |
| Rust intrabar direct/prepared | `rust/crates/quantbt-execution/src/intrabar.rs`, direct native entry and `src/quantbt/backends/native_intrabar_rust.py`. Own state/commit path, seven fill sites, liquidation/terminal flatten and delayed scoring (`t-1`, final `n-1`). Explicit command applicability/calendar contract before counters; do not inherit target authority. |
| Portfolio/shared/atomic/bounded/scenario wrappers | `backends/native_portfolio_package.py` v1 and v2 wrappers; reuse actual target/common-session owners as appropriate. Capture each real crossing once, generated leg submissions versus previews, atomic rollback and error prefixes. Financial PACKAGE-origin proof belongs to another owner. A shared name does not certify the other portfolio implementation. |

Financial bar-controller calendar qualification is an additional distinct open
population, not solved by any legacy target/session count. Financial static,
feedback and package lifecycle/resource controls may consume existing qualified
financial fill/command authority; do not reopen their economics unnecessarily.
Raw callback ingress replaces its typed subtotal, never adds to it.

### Joining Invariants

The six-counter contract and ownership are unchanged: strategy evaluations and
callbacks belong to actual dispatcher delegation, execution FFI crossings to the
declared bridge boundary, and account/bar/fill/command facts to their declared
native or non-Rust owners. Account-start/progress lineage is not an additional
counter to add into the six-counter reducer. A call ID, dequeued task, request
constructor or successful metric row is not an account start.

Join disjoint terminal physical leaves against the complete expected roster.
Count a shared generation once across full-IS/shards, and one prepared batch
crossing once through its explicit physical-owner link; aliases/cache hits add
no account. Preserve unknown/unreturned identities and original failed prefixes.
Target callbacks are NOT_APPLICABLE/null, not zero. An unsupported or missing
producer is UNAVAILABLE/null, not N/A. A complete failed account can have known
work; an incomplete capture cannot certify its unknown totals. Neither this
inventory nor a passing resource control qualifies all six counters on all routes.

## Minimum Finite Future Public Roster

**PROPOSED_NOT_ADMITTED / NOT_RUN.** These are proposed control IDs, not existing
test names or receipts. The roster closes missing *lifecycle compositions*, not
every required producer or full performance acceptance. Reuse the named economic,
checkpoint and default-on/off parity proofs where dependencies match. A source
owner with missing counters may be exercised for isolation/reclamation, but its
work fields must remain UNAVAILABLE and its producer gate remains open.

The finite fixture family is small deterministic public input with unchanged
fees, timing, callback and retention contracts; retain independent expected
finance/decisions, original output/work and the expected physical task roster.
Fresh references and recovery invocations are separately debited physical
accounts, never hidden aliases. No optimizer, changed methodology, long-study
replay or matched Mode1 benchmark is needed for this roster.

| ID and exact surface/variants | Minimum missing actual control and expected work | Source prerequisite/owner |
|---|---|---|
| RC01 direct target immutable lifetime: `NativeVectorizedBackend.run_target_units`, `run_target_notionals`, `run_target_weights`, `run_equity_fraction_targets`, `run_pct_equity_transition_targets`, `run_static_dca_schedule` (six named routes) | One retained output/capture, a distinct second execution, then release/recovery per declared route; preserve the first output and disjoint identities. Reuse existing exact profile parity instead of three new profiles per route. No reset/cancel API is invented for a one-shot immutable request. | Existing direct target owner/bridge; static-DCA/common-session ownership must be determined, not inferred from the backend class. Unsupported counter routes remain unavailable. |
| RC02 prepared targets: `NativePreparedEvaluationRuntimeV1.evaluate` and `evaluate_score_columns` | Two projection paths over the five direct workload enum values (units/notional/weight/equity_fraction/pct_equity_transition) plus `shared_portfolio_target_v1`: six named request variants. One positively observed queued cancel, one positively observed running-task cancel per projection, then reset/rebind/recover and close; old binding rejects, prior output/work unchanged. One batch crossing per invocation, not per row. | Existing target capture; actual public wrapper + Rust worker/parent receipt composition. Running account may finish under current semantics; only tasks positively observed before start can have known nonexecution. |
| RC03 prepared unqualified owners: `command_tape_v5`, `strategy_ir_v1`, `portfolio_target_market_v1`, `package_atomic_market_v1`, `package_market_v2` through both prepared projections (five variants, two transports) | Same public reset/queued-cancel/failed-output/recovery lifecycle, preserving original matrix and explicit unknown work. These plus RC02 and RC07 enumerate the existing 11 fixture request implementations and add the omitted pct workload; do not call all 12 owned. | Common-session producer and per-result/worker custody are required before measured counter promotion. Runtime/retention checks do not waive that implementation. |
| RC04 persistent batch runtimes: `NativeWfoRuntimeV2.score_prepared_batch`; `NativeTargetWfoRuntimeV2.score_prepared_batch` (two owners) | One fixed two-candidate/two-fold batch per runtime, cancellation frontier, failed outcome, reset and recovered same-input batch; detached matrix survives close. A selected audit replay is separately identified/debited. No optimizer or new selection schedule. | Generic common-session versus target-WFO bypass probes/transport are different prerequisites. Incomplete/lost-worker leaves stay unknown; recovery never replays the failed account to recover telemetry. |
| RC05 event lifetimes: static event, Python reactive, Rust numeric reactive, persistent reactive process worker (four routes) | For each actual owner, high-churn or liquidation predecessor, callback/provider exception after staging where applicable, then a fresh-equivalent recovery fixture. Add active process cancel/discard only on the process route and supported session cancellation on session routes. Preserve original error plus submitted prefix; no staged-command inflation. | Common-session and actual callback/coruntime authority; existing PERF03 and Phase76 semantics. Reuse existing fork-safety gates; no process claim where host safety is unsupported. |
| RC06 portfolio/package egress: `run_portfolio_target_market`, `run_shared_portfolio_target_market`, `run_atomic_package_market`, `run_bounded_package_market`, `run_bounded_package_market_scenarios`, and their five `_v2` counterparts | Ten explicit wrapper branches: one original captured execution and retained-output/release check each; scenario case has exactly two scenarios, preserving row identities. Compose one atomic rejected-preview and one post-commit adaptation failure with the relevant owner; do not replay a completed account for custody. Share economic proof only with an explicit delegation/dependency certificate. | `native_portfolio_package.py`, common session or shared target as actually delegated. v2 aliases need source/argument-flow proof, not automatic inherited PASS. |
| RC07 intrabar: `run_rust_intrabar_kernel` direct and prepared `single_symbol_intrabar` (two transports) | One terminal-flatten/liquidation predecessor and following fresh-equivalent request; retained output/work across repeated preparation/release. Prepared queued cancellation/reset uses its real batch contract; direct one-shot calls have no invented interruption API. | Intrabar seven commit sites, delayed calendar and command applicability, then direct/prepared transport. Counter certification waits for that owner; existing economic oracle can be reused. |
| RC08 non-Rust lifetimes: `_run_target_arrays`/Numba units, `NativePortfolioBackend.run_signals` fixed/equity branches, `NativeVectorizedBackend.run_signals`, `run_basis_arbitrage`, `run_stat_arb_pair_arbitrage`, `run_package_arbitrage` (seven explicit branches) | Each uses its actual routed production owner: churn/exception predecessor where supported, retained output and a following independent fresh-equivalent call; distinguish immutable preparation from mutable account state. No Rust substitution, invented cancel API or cross-study RNG/model reuse. | Numba/legacy owner producers and capture/ledger still required; exact units return/parity gate first. Additional backend dispatch variants discovered at seal must be explicitly registered, never silently excluded. |
| RC09 financial lifetimes: static replay, feedback callback, package (three origins) | One tiny repeated-use/release sequence per origin; feedback adds callback/submit/result/close failure custody and a following independent account. Consume retained CALLBACK_ERROR/RAW_REJECT finance when unchanged; add only missing lifecycle composition, not repeats of qualified economic controls. | Native-currency commit/carry command origin, `financial_order_adapter.py`, `core/financial_replay.py`, existing scalar snapshot. Current artifact/source join mandatory; bar-controller scored bars still unavailable. |
| RC10 supported checkpoint composition (one parameterized boundary roster) | At six declared cut types: before funding; after primary fill/before hedge feedback; pending cancel; accrued interest/before payment; expiry/before settlement; before report flush. Reuse applicable existing one-shot/resume results; only uncovered supported cuts execute, paired with one-shot reference. Unsupported strategy/persistence fails explicitly and remains a capability limit, not a fake resumed run. | Guide42.3 full state/codec/market contract and affected domain owners; no auto-flatten/settle at chunk end or account reset at carried-deployment boundaries. Persisted whole-program recovery is not newly required by this roster. |
| RC11 output/report/APF retention (one fixture per distinct output owner: native retained result, Python public adaptation, StudySink archive, APF/report cache) | Four bounded owner branches: retained output stable after producer reset/close; one original post-commit output failure; complete required archive/publication or explicit uncertified prefix; release/eviction and subsequent independent success. Reuse retained failed packet/account rather than finance replay when only the consumer changed. | Existing result adapters, study writer and report/cache ownership. Current Carry writer is frozen; consumer-only checks of saved output are separately admitted after identity checks. No dropped requested audit, silent truncation or extra live study. |

The rows are a finite source/transport inventory, not a promise that one binary
or one common-session test closes every branch. Before runtime admission, expand
each listed variant into explicit control IDs, expected attempts/starts/tasks,
status/retention and fixture hashes. Exact alias/dependency equivalence can reuse
one physical result for multiple logical references only if demonstrated before
dispatch; absent proof, all listed branches remain required. Do not silently
remove a branch to fit an account, time or output cap.

### One Bounded Sustained-Resource Pass

RC12 is a proposed parameterized resource pass over the *distinct persistent
lifetimes* exposed by RC01-09/11, not every wrapper alias or another full study.
The main owner first freezes the concrete lifetime list and exact reuse links;
different owners cannot be merged merely because their metrics look alike.

Finite proposed cycle shape per admitted lifetime:

1. Warm preparation once; record immutable market/cache baselines and retained
   output budget. Keep one saved output/work snapshot alive for alias checking.
2. Run 128 bounded fixture cycles with the same declared retention. Insert the
   already registered high-churn/liquidation, exception, supported cancellation
   and failed-output cases at cycles 16/32/64/96, followed immediately by the
   same fresh-reference recovery fixture. A fault inapplicable to a particular
   API is explicitly linked to its actual owning lifetime, not faked there.
3. Sample at cycles 0/1/4/8/16/32/64/96/128, release only test-owned live objects
   using normal lifecycle APIs, then run 16 settling cycles with a final sample
   at 144 and an explicit close/join sample. Keep the requested retained outputs
   identical across the compared samples; growing required audit is budgeted
   separately from accidental retained state.
4. Compare every recovery with its independent fresh expected finance/decisions,
   status and retention, and prove the saved original output/work never changes.
   Exceptions retain original class/message/cause and available committed work;
   no automatic retry, getter-induced advance or extra telemetry execution.

This is a finite *proposal*, not an authorized runtime loop or a numeric bound
on account work. Register exact account/FFI/callback attempts and maximum output
for each case before running; requested loop counts are never counter evidence.
Reuse existing successful conformance nodes and authenticated source evidence
instead of appending their whole suites to this soak.

Required observations in the later resource receipt:

- Current and peak process-tree RSS separately, including child generations and
  numeric workers; Python traced allocations are a supplementary series only.
  Native allocator retained capacity must be distinguished from live-object
  leakage. Never subtract account counters across reset/generation boundaries.
- FDs/handles, child processes, worker threads/pools, request reference counts,
  cache entries/bytes/evictions, arena slots/capacity, scratch/retained output and
  owned native/Python buffers, with pre/post-reset and post-close baselines.
- Freeze the host/thread plan, RSS/FD/worker baseline bands and plateau/slope
  criteria, sample attribution, repetition/checkpoint schedule, timeouts, output
  caps and cleanup inventory **before** the measured ramp. Any calibration is
  a separate finite diagnostic, not post-hoc threshold selection from a failure.
- Ownership baselines count only test-owned resources and include children
  spawned from nonleader threads. Supporting source tests already exist in
  `tests/contracts/test_q121_runtime_owner.py:245::test_child_descriptor_keeps_owner_until_child_reaped`
  and `:260::test_resource_owner_includes_children_spawned_from_nonleader_thread`;
  these helper tests are not themselves measurements of the future public run.
- A public cancel, timeout, worker loss, output cap or telemetry failure preserves
  its original evidence and expected roster; complete known prefixes remain
  readable, unreceived work remains unknown. A killed/failed run is not soak PASS.
  Process-fatal OOM survival and every platform's allocator are not certified.

RC12's exact numeric time/RSS/FD/output limits and native/build/account allowance
must come from a later prospective main-owner admission, with a fresh finite
clock and measured feasibility. This sidecar's 20-minute/30-shell-second allowance
grants **zero** runtime slots. The existing p50<=1.05, p95<=1.10, RSS<=1.10 matched
performance limits remain unchanged; they are not a substitute plateau threshold
or permission to run concurrent latency samples beside Carry.

## Handoff And Receipt

Minimum next sequence: main-owner dependency/source admissions for the still
missing owners; exact affected-artifact reuse/build decision after Carry's frozen
lane permits it; explicit RC01-11 missing-branch manifest; then a separately
budgeted RC12 resource measurement. Keep supported conformance, actual public
integration, sustained resources, matched performance and final16.8 installed/
coverage/claim acceptance separate. No plan edit or phase transition follows
from this document.

Read work was limited to bounded `sed`, `rg`, `wc`, `pwd`, file-metadata reads and
non-locking Git status reads. Summed tool-reported shell-command elapsed is
below one second, within the 30-second cap; this is not a runtime/RSS resource
measurement. No background shell session was started. Inspection and the
single-file write completed within the 20-minute wall allowance. Small metadata
verification of this file is read-only and adds no runtime/native certification.

Only `docs/upgrades/q121-16/REMAINING_RESET_CANCEL_SOAK_MAP.md` was authored,
under 64KiB. The owner's unrelated `upgrade/implement.md` hunk was observed and
left untouched; no plan/source/receipt/account/native artifact was edited. The
sidecar closes after this deliverable; all runtime/source work remains with the
main owner and its separate admissions.
