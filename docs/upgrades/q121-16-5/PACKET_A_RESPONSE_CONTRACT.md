# Packet A Response And Frontier Contract

**SOURCE CONTRACT V1 / NATIVE QUALIFICATION NOT_RUN.** Implements the approved
[Packet A](../q121-16/REMAINING_ACCEPTANCE_COMPLETION_PACKAGE.md#packet-a---exact-parent-report-and-lifecycle-boundaries)
under [source-only admission](PACKET_A_SOURCE_REGISTRATION.md). The original
[P04/P05/P06 goldens](parent_package_expected_traces.json) are unchanged. This
document does not turn cold fixtures, written Rust tests or an older wheel into
an exact public execution witness.

## Inputs And Defaults

`OrderExecutionBundle.business_response_plan=None` preserves the existing model.
An explicit `OrderBusinessResponsePlan` has schema1, immutable response tuple,
`capture_frontiers=True`, `maximum_frontiers=4096` (valid1--4096), and fixed
fidelity `declared_modeled_business_responses_v1`. An empty tuple supports
frontier-only capture, including genuine native expiry. It is never an observed
venue/cost/latency claim. The recorded-execution mixing guard remains intact.

Each response names `event_id`, `source_id`, `source_sequence`, `command_id`,
`order_id`, `revision_id`, `economic_at`, `effective_at`, `available_at`,
`received_at`, `microstep` and one of four outcomes below. There are no fill,
price, quantity, fee, account posting or callback fields. Exact retries dedup
through the existing clock; conflicting event/source/command identities fail.

All times are exact signed-int64 UTC nanoseconds. Require
`economic_at <= effective_at == available_at <= received_at`. The equality is
an explicit V1 limitation: the existing Exchange clock commits when a fact is
available. An earlier effective time with later exchange availability is rejected,
not silently backdated or treated as permission for an intervening fill. Client
delivery may be later. Microstep and combined event bounds remain enforced.
Declared V1 answers must be strictly later than local dispatch. Same-clock
declared acknowledgement is explicitly unsupported: setup dependencies alone
cannot prove it follows a dynamically generated local-preflight event. Existing
unselected immediate native acknowledgement remains supported and unchanged.

Selected commands perform the unchanged local price/lot/risk/funds preflight
at dispatch and await the declared venue answer. Their answer clock is not an
additional default latency. Unselected commands retain existing latency, local
native-locus behavior and acknowledgement rules. Runtime binds the actual
emitted command/revision, not merely a reserved numeric ID range. A local
rejection cannot be relabeled as a later modeled venue rejection.

## Transition Table

| Outcome | Required pending action | Canonical effect |
|---|---|---|
|`place_accepted` |Locally admissible Submit |Revalidate current native admission; accept/reserve through the existing financial journal, then matching may occur. Failed native admission is not reported as a successful declared acceptance. |
|`place_rejected` |Locally admissible unaccepted Submit, zero fills/reservation |Resolve the existing lifecycle rejection and emit a zero-effect report; no invented fill, reserve or financial reversal. |
|`cancel_rejected` |Locally admissible Cancel |Resolve rejection without removing executable leaves or releasing their reservation. Late actual fills remain canonical. |
|`cancel_accepted` |Locally admissible Cancel |Resolve the existing native cancel at the declared boundary and release only the actual remainder; never roll back committed fills. |

The accepted-cancel fact is necessary to express P06's corrective stop cancel
`6 -> 8`: native algorithms currently dispatch local actions without client
cancel latency. It is a named opt-in response, not a default clock change.
The TP cancel can independently be rejected at6. Future response schedules are
private execution configuration; neither schedule nor exchange audit snapshots
are fields of the strategy's received-only `FinancialOrderContext`.

Unknown IDs, wrong revisions, missing local admission, contradictory terminal
history or a rejected place after an accepted/fill history fail explicitly.
No missing answer becomes silent acceptance. A still-pending command is exposed
as pending in final observations, not treated as completed.

## Stop Expiry

`AlgorithmBracket.stop_expires_at=None` keeps the parent deadline for protective
orders. An explicit absolute expiry requires
`submit_at < stop_expires_at <= deadline_at` and may not exceed an entry-template
GTD when present. Only stop children use it; TP retains the parent deadline.
Expiry uses native GTD events, not a fabricated business status. Retries keep the
absolute expiry and existing action bounds. An already-expired arrival is
explicitly rejected by existing native admission; no no-retry or market rule
has been introduced. Actual effects and retry traces still require Rust/native
qualification.

## Immutable Frontiers And Reports

Requested snapshots are captured after actor report application, before the
next dispatched decision. Separate `native_report_applied`,
`client_report_applied` and `corrective_dispatch_completed` phases preserve
P06's two boundaries. Capture never schedules a decision, stops a runner early
or removes subsequent retries. Capacity is checked before affected dispatch;
overflow fails rather than truncating requested data.

Each owned snapshot includes event/report IDs, timestamp/microstep/actor/phase,
economic/available/received clocks, last committed financial operation identity,
separate dispatch clocks (report-applied clocks come from the committed report,
not the source event's possibly earlier economic timestamp),
actual balances/positions, received-client balances/positions, actual order
lifecycle/quantities/pending action/reserve resources, request terms/expiry and
terminal clocks/ordinal, plus actor-known parent/child quantities and reason.
Native and received counts are distinct. The operation ID is a journal identity,
not a promise that arbitrary operation IDs sort chronologically.

`OrderReportFrontierCore` is frozen; getters return owned copies. Exact wide
client counts remain integers, not float conversions or wrapped int64 values.
The existing public financial result's `summary()` includes the complete named
response/frontier explanation when requested, including support/omission status;
it performs no account execution, risk calculation or financial reconstruction.
Requested observations survive score/compact/audit; optional historical algorithm
trace retention still follows its existing contract. Defaults do not request
frontiers and add no snapshot work.

## Capability And Certification Boundaries

Content requires `order_business_responses_v1`, `order_report_frontiers_v1`
(when requested), and/or `order_protective_expiry_v1`. Both direct and versioned
envelope ingress require explicit capabilities before account mutation. An old
0.4.4 version string is insufficient: the already-certified wheel has none of
these new capabilities and must not execute these requests.

Source changes invalidate affected current-source/native-transport and raw-owner
getter-roster claims. Old artifacts, financial outputs, scientific evidence and
failed receipts remain unchanged. The old strict artifact-bound capture roster
must not be edited to pretend its wheel implements new getters. A successor
exact-wheel roster, full-output admission, native ownership/copy checks,
default parity, exact parent traces and suffix mutation are separate gates.
The cold input-envelope round trips and JSON report tests are not that native
packet qualification, engine no-leakage proof or economics evidence.

## Next Admission, Not Activated

Review source/pure results, then admit Rust tests offline and a sealed native
build with resource/output forecast. Only after exact-wheel qualification and
complete writer/cold oracles should the proposed at-most-three literal accounts
and three suffix variants be launched. List any additional affected default
controls explicitly. No pilot/build/native/benchmark/CI/release is authorized
by this source packet or by a source-only PASS.
