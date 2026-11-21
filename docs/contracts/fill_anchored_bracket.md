# Actual-Fill Bracket

Research opt-in `ActualFillBracket(kind="bracket_actual_fill_v1")` composes the
shared `LevelSpecV1`/`QuantitySpecV1` contracts with the existing execution
algorithm owner. This is not another account, fill engine, or venue profile.
The unchanged `AlgorithmBracket` retains absolute-count levels and its existing
activation and quantity semantics.

## Explicit Inputs

`activation` is `first_fill`, `full_fill`, or `parent_terminal_with_fill`.
`anchor` is `first_fill` or `activation_vwap`. Trigger source, OCO cause,
rounding, stop and one to 64 TP targets are mandatory. A stop-limit or stop-child
expiry is optional. Each target declares its trigger, limit, quantity and
rounding; no implied market escalation is added.

First-fill and terminal-partial activation accept shares only. Fixed or mixed
quotas require strict-full activation. All shares and fixed lots pass the same
exact shared oversubscription checks; floors leave residual dust in the runner.
Unsupported combinations fail before account mutation. Existing spot-short,
base-denominated protection-fee and command-capacity guards remain in force.

## Actual Basis And Clocks

Only actor-eligible canonical entry execution details contribute to the basis.
The algorithm validates owned child/command identity; the basis additionally
validates task/account/symbol/side and exact report/detail identity. Exact
integer products accumulate in checked i128. Repeated reports are idempotent;
conflicting identities, overlapping detail intervals and regressive correction
bases reject transactionally. Legacy schema1 still rejects recorded reports
mixed with algorithms. The explicit `RecordedAlgorithmOrderBundleV2` variant
permits only its capability-gated original-fill contract; it does not remove
that legacy guard or admit corrections, synthetic matching or nonzero spot-base
fees. See the [recorded-policy contract](../upgrades/q121-16/RECORDED_ALGORITHM_SOURCE_ADMISSION.md)
and [actual public accounting/frontier controls](../upgrades/q121-16/RECORDED_ALGORITHM_PUBLIC_REPORT.md).

First fill means the earliest `(economic_at, report_id)` in the **complete,
currently available** execution prefix. It does not permit seeing an unavailable
earlier fill. VWAP is the exact sum of actual price counts times actual lots,
divided by complete actual lots. Requested limit, signal, last quote and hidden
account state never substitute for a missing detail. Missing detail/grid support
prevents activation and is visible in the output.

Levels use venue grid ticks. The exact price-count ratio is normalized by the
immutable encoding-count-per-tick multiple, resolved and rounded once with the
shared numeric rules, then checked and scaled back to encoding counts. Later
incompatible grid changes reject; active prices are never silently rescaled.
Metadata setup does not select a bootstrap grid. The first permitted
transactional policy decision binds the then-effective definition's multiple;
a valid definition installed before that decision is respected. Once bound,
the multiple is immutable even before price activation. This is not automatic
regridding of an existing campaign.

The [public account controls](../upgrades/q121-16/FILL_ANCHORED_BRACKET_PUBLIC_SUCCESSOR_REPORT.md)
qualify the existing financial order endpoint with first/full/terminal actual
entry, partial TP/stop, exact grid and short-side witnesses. They use synthetic
opportunities and explicit modeled rules, not venue-attached lifecycle or
observed queue calibration. Partial entry under strict-full can remain without
activated protection; this policy choice is reported, not silently repaired.
The [temporal lifecycle controls](../upgrades/q121-16/FILL_BRACKET_LIFECYCLE_REPORT.md)
also check late entry after partial TP, terminal cancel knowledge, rejection
deficits and cancel-pending budgets. Native-local cancel and client transport
may select different children at identical prices/quantities; matching NAV is
not proof of matching lifecycle. Neither profile adds continuously reserved
stop protection or venue-attached semantics.

The [relative expiry controls](../upgrades/q121-16/FILL_BRACKET_EXPIRY_REPORT.md)
add actual stop-child expiry and full requested history/frontier parity across
audit/score/compact. A TP retains its own expiry, but policy termination may
explicitly cancel it earlier. In the bounded expired-stop retry fixture,
`MAXIMUM_ACTIONS` cancels the remaining TP and leaves inventory open. Do not
describe that incomplete, unprotected residual as successful bracket closure.

## Activation And Late Fills

Prices and anchor freeze at activation. `activation_lots` is the actual prefix
then; `quota_basis_lots` is cumulative actual parent entry now. Later monotone
entry fills resize target ceilings, not active prices. The existing owner
subtracts actual exits and all working/submit-pending/cancel-pending commitments
before issuing new children. Partial TP or sibling fills cannot reissue a whole
target quota or consume more than actual entry.

Once prices are frozen, authoritative cumulative entry lots can resize quotas
even if a later fill lacks its price detail. No new price is needed for that
operation; `waiting_for_details` remains true and both the complete-detail lots
and current known lots are reported. A correction that reduces the basis is
unsupported, not silently clipped. Existing OCO, rearm, expiry, reject and
protection-deficit behavior remains with the same algorithm owner.

Example: actual entry 4 at 100 followed by 6 at 110. First activation freezes
100; strict-full VWAP activation freezes 106. Four one-fifth targets initially
have zero lots plus a four-lot runner, then two lots each plus a two-lot runner.
A terminal partial seven-lot parent produces one lot each plus a three-lot runner,
not quotas based on requested ten.

## Boundary And Output

Envelope and direct ingress require `order_contingent_bracket_v1` only when this
policy is requested; expiry additionally requires `order_protective_expiry_v1`.
Native version alone cannot grant either capability. Old policy requests retain
their previous requirements and default constructors.

Old numeric tables keep their layouts. A new read-only callable
`contingent_bracket_states()` returns a detached exact sidecar under schema
`quantbt.order.contingent_bracket_state.v1`. The public algorithm summary joins
it by exact policy ID, rejecting missing, duplicated or foreign task states.
It includes activation/current lots, exact frozen numerator/denominator, raw
price-lots sums, first-fill clocks/IDs, grid, quotas/runner, revision and waiting
flags. This reports actor-known resolution, **not** account/action closure.
An old policy does not call the new reader or gain an empty new summary key.

## Qualification

See the [source admission](../upgrades/q121-16/FILL_ANCHORED_BRACKET_SOURCE_ADMISSION.md)
and [current report](../upgrades/q121-16/FILL_ANCHORED_BRACKET_SOURCE_REPORT.md).
Source tests do not certify a compiled wheel, matching/accounting parity or
venue-native attached protection. Those require separate actual native proof.

The later [recorded lifecycle report](../upgrades/q121-16/RECORDED_LIFECYCLE_PUBLIC_REPORT.md)
qualifies named actual V2 spot/position and callback/error controls. Native-local
cancel is immediate; client cancellation uses declared latency/received state.
A pre-cancel execution reported after resources are reallocated stays an actual
fact and may produce an explicit transient CurrencyShortfall and safe algorithm
Incomplete. Complete account NAV is not complete policy/action protection.
Do not hide that discrepancy, discard the fill or call the two loci policy-
equivalent merely because final money matches. Attached venue lifecycle and
Close-All ownership still need their own qualification.
