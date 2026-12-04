# A121-21 Read-Only Attribution Contract V1

Existing Q121-16.8, [preparation](SLEEVE_ATTRIBUTION_PREPARATION_ADMISSION.md).
This contract precedes production edits and new test outcomes. It adds no
execution/account engine, allocator, financial default or automatic policy.

## Public Surface And Binding

Add immutable `APFAccountAttribution.from_dict(mapping)` using the shared Record
owner, and optional keyword-only `attributions=()` on the existing
`QuantBTDiagnostics.compare_joint_replays`. Empty tuple preserves exact old
result/default behavior. Nonempty input has one typed record per ordered replay;
RunKey, manifest digest, request digest, reporting currency, evaluation window
and knowledge frontier must match. No approximate-sleeve screen is promoted.

Exact record fields: schema=`quantbt.apf_account_attribution.v1`; `run` RunKey;
`manifest_digest`, `request_digest`; `start_ns`, `end_ns`, `available_at_ns`;
`currency`; `rule_id`; `role` (`supplied_execution_audit` or
`reconstructed_retrospective`); nonempty SHA256 `source_refs`; decimal-string
`opening_equity`, `closing_equity`, `external_flow`, `tolerance`; `components`,
`fees`, `resources` lists. Bounded2MiB/64components/10000fees/10000resources,
64allocations per row; no truncation. Decimal strings finite,<=96characters,
absolute magnitude<1e32 and precision no finer than1e-24; exact128digit local
arithmetic. Counts are signed64bit integers, not bool/float. Available>=end and
<=analysis as-of; retrospective reconstruction is not backdated into old policy.

Component fields: unique `sleeve_id`, explicit `capital_source`, signed
`net_pnl`, nonempty `source_refs`. Values are supplied **net** monetary effects,
not independently simulated returns or requested exposure. No weights-based
assignment or hidden subtraction of fees. Missing assignment is allowed and
stays unallocated, not inferred as no effect.

## Equations And Status

Account investment PnL=closing equity-opening equity-external flow. Existing
joint fixed-capital contract requires external flow0. Both monetary boundaries
must equal canonical full-account physical marks in the same reporting currency
within supplied tolerance (positive,<=1e-6). Conflicting same-time marks block.
Unallocated residual=account investment PnL-sum(component net PnL), including
its sign; never clip to0, silently distribute it, or confuse it with journal
mismatch. Report RECONCILED_WITHIN_TOLERANCE only with nonempty assigned
components and residual within tolerance; otherwise UNATTRIBUTED_RESIDUAL.
This is conditional supplied-provenance reconciliation, not source authentication.

Fee row fields: unique `fee_id`, `currency`, positive decimal `quantum`, signed
`count` (expense positive/rebate negative), SHA256 `source_ref`, `allocations`
of unique (`sleeve_id`,`count`) rows. Allocation signs agree with raw fee and
cannot exceed its magnitude. Remaining native counts are explicit unallocated
fees. No FX conversion of historical fees, second PnL deduction or theoretical
fee-saving estimate occurs. Same currency must use one quantum.

Resource row fields: unique `resource_id`, `time_ns`, `available_at_ns`, explicit
`unit`, nonnegative decimal `account_total`, SHA256 `source_ref`, `allocations`
of unique (`sleeve_id`,`amount`) rows. Same account/window, available after
observation and before analysis. Allocations cannot exceed actual total;
unallocated shared resource remains explicit. This is an observed allocation,
not collateral benefit. No netting/savings claim without matched counterfactual;
V1 reports those effects UNAVAILABLE, rejects extra claim fields and never
infers them from offsetting positions or terminal empty reservations.

## Output And Safety

Attach a versioned attribution section inside joint result, preserving original
statistics and data. Private JSON/Markdown show per-case net components,
residual, actual native fee allocation, resource support and effect limits.
Public summary uses case/sleeve ordinals and numeric aggregates only; no raw
IDs, capital-source labels, fee/resource IDs, source refs, paths or rule strings.
Same records affect result identity, never source normalization or source archive.
Deepcopy/pickle/from-dict/export preserve immutable binding. Default/cache,
score, account, RNG and supplied scientific verdicts are unchanged.

## Qualification And Work Admission

Implement only focused reporting contracts/reducer/views and existing service
wiring, with independent arithmetic, malformed/schema/identity/clock/currency/
privacy/ownership/double-fee/residual negatives. Public source tests may now
import the SDK under a fail-fast no-financial-execution guard; native imports
are metadata-only. No financial execution/build/network/model work is admitted
yet. Source commands remain<=600s including450booked, sourceRSS512MiB,
scratch64MiB/retained64MiB, original10:14:44UTC stop unchanged. Exact source
seal and valid source gates precede artifact/installed/any short-control admission.

Reuse five saved joint accounts only if pinned recipe/actual source joins
establish exclusive ownership and capital conversion. Terminal mark-valued
component attribution is not historical FX-at-fee-time costing. Missing mappings
stay unallocated; missing qualified collateral/risk remains unavailable. Do not
rerun accounts to repair a reporting gap or call post-outcome explanation OOS.
