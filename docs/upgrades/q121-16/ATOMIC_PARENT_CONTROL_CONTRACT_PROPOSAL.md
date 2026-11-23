# Atomic Parent Control Contract Proposal

**Design only; not implemented or qualified.** This addresses the exact
guide ATM-10 gap inside existing Q121-16.8, under the
[cold admission](FINAL_SCOPE_AND_PARENT_CONTRACT_ADMISSION.md),
[completion contract](COMPLETION_EXECUTION_CONTRACT.md) and
[guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16).
No new account/Rust/build/venue work was executed for this proposal.

## Verified Gap And Existing Authority

`PackagePlan` has immutable per-unit ratios and `target_units`.
`PackageExecutionBundle` currently supplies plans, quotes, risk updates and
hedge updates, but no parent command channel. Native package actions include
wake/atomic/feedback/quote/hedge update, not a parent cancellation/replacement.
The algorithm external-cancel surface addresses an actual child, not its parent.
Reserved child identities cannot be used as an implicit parent-control API.

The existing atomic workspace is the correct authority to preserve: a committed
matched unit consumes its firm quote and creates real per-leg fills/fees once;
precommit rejection restores account/orders/queue/quote consumption. A later
cancel or replacement must not reverse those facts. Current `pending_atomic`
and feedback logic assume only one unchanged target/revision; adding a target
assignment alone would be unsafe.

## Minimal Recommended Public Scope

The proposed names below **do not exist yet**:

- `PackageParentCommandV1`: explicit logical command/package/account identity,
  expected and successor parent revisions, action `cancel` or `replace_total`,
  replacement TOTAL units where applicable, and bounded causal source clocks.
- `PackageParentControlPlanV1`: an opt-in bounded scheduled-command component
  attached alongside the existing package bundle. It is not a second scheduler,
  ledger or matching engine and does not add a generic live trading API.
- Capability `package_parent_control_v1`, negotiated before owner allocation.
  An old native wheel must reject a request that needs this capability before
  any mutation. V1 requests without the component preserve their contracts.

Limit the first profile to existing atomic policies: simulated account atomic,
modeled native spread and modeled RFQ. Reject controls for unsupported ordinary
package policies explicitly rather than silently treating them as child cancels.
Keep account, leg graph/ratios, product units, quote/profile revision, fee/net
limit, margin predicates, deadline and recovery policy unchanged.

Recommendation: retain stable economic `package_id` and advance a separate
parent quantity/control revision. `replace_total=8` after3matched units means
5remaining, not8additional. This is replacement of the accepted parent target
revision, not creation of an independent second package or reallocation of
previously consumed quote liquidity. Do not advertise arbitrary graph, account,
price or cross-venue parent replacement.

## Required State And Conservation

For original target O, accepted target A, physical matched M, currently eligible
remainder E and terminal-unfilled C, retain these separate values and units:

```text
A = M + E + C
M is monotonic and comes from committed native atomic transactions.
Before cancellation: C=0 and E=A-M.
After effective cancellation: E=0 and C=A-M.
Accepted replacement changes A only; previously committed M/fills/fees remain.
No new transaction may make M > A.
```

Original target and replacement-away quantity remain in provenance, rather than
rewriting the initial proposal. A new TOTAL below current physical M is a
business rejection, not clipping or rollback. Schema, unknown identity or
unsupported-profile errors fail at their appropriate preflight boundary.

Parent revisions are distinct from quote/profile revisions. Repeated logical
command/revision with exactly the same payload is idempotent; conflicting
payloads fail closed. Transport retries stay in actual-work/causal evidence but
cannot reset target, attempts, deadline, source capacity or knowledge clocks.

## Clock, Race And In-Flight Contract

Use the existing causal scheduler and declared submit/cancel/amend/feedback
latencies. Record request/submission, native effectiveness, and client receipt
separately. A cancel request is not effective cancellation. A committed match
before effectiveness is retained even if its feedback arrives later.

At the same timestamp, existing cause/source constraints take precedence over
phase tie-breaks. Native cancellation uses the registered CancelEffective
phase; target replacement is a command-arrival action; atomic commit remains
Execution. Expected traces must exercise equality boundaries, not assume list
insertion order or globally prioritize exits over every financial event.

Client planning stops issuing additional attempts while its own parent control
is pending. It does not learn acceptance/rejection from the physical state
before the corresponding receipt. Native-locus matching uses the physically
effective accepted target and remains bounded by the same account/quote rules.

Every scheduled atomic attempt must carry a parent revision/generation token.
An attempt superseded before commit cannot consume liquidity, post money, clear
a newer pending token or mutate a newer revision's status. Do not simply clear
the existing boolean and let an old queued action finish the new attempt.

Already committed attempt feedback must still be delivered exactly once even
if cancellation/replacement supersedes its planning token. Preserve separate
physical matched and actor-known matched totals; old feedback cannot resurrect
a canceled parent, overwrite its final disposition or double-add matched units.
No attempt/step/resource budget is reset by a revision.

## Frozen Arithmetic For The Subsequent Test Admission

Proposed synthetic oracle: capital20,000QUOTE; per-unit ratios+2BASE spot and
-3derivative lots, lot/base quantum1, prices10, one0.01QUOTE fee per actual leg
fill. Mark/FX/risk are explicit and unchanged. The fixture is intentionally not
delta-neutral and is not an economic alpha study.

Firm modeled quote capacities3units at10,2units at22 and7units at28; no source
capacity can be used twice. Cancel/replace request20, effectiveness24, feedback
latency4. Native-locus quote matching makes the two pre-effect matches explicit.

| Expected case | Committed result; no run has been executed |
|---|---|
|Cancel during partials |3+2units commit before24; later quote cannot fill. M=5, E=0, C=5, BASE10, derivative-15, four fills/fee0.04, NAV19,999.96. Late match feedback is still delivered. |
|Replace TOTAL10to8 |The same5units exist at effectiveness; only3more may match at28. M=8, E=0, BASE16, derivative-24, six fills/fee0.06, NAV19,999.94; quote3 retains4units. |
|Replace TOTAL below filled |TOTAL4 at24 is rejected because M=5; original accepted target10 is unchanged. No previous fill, fee or source consumption is reversed. |
|Exact command retry |Same financial outputs and original logical receipt clocks as the corresponding control; transport work/provenance may differ and remains retained. |
|Cancel before queued commit |A client-locus attempt queued before cancellation but effective after it commits nothing: no fill/fee/quote debit. Keep the superseded attempt disposition; do not erase it. |
|Stale/conflicting revision |Reject without changing accepted target, parent generation, pending newer attempt or committed account. |

This table does not itself admit runtime. The exact requests must first pass
source/input/units/affordability/output tests, and quoted net prices must be
checked independently with the existing fee-included convention. Refine a
fixture prospectively if pure arithmetic proves it infeasible; never after
observing a preferred financial outcome.

## Mandatory Verification Before Qualification

Source tests must cover token supersession, delayed/duplicate feedback,
same-time ordering, below-filled replacement, canceled/completed parent,
unchanged original ratios/identity, finite budgets and no resource reset.
Native rollback/fault tests must compare full account/order/quote fingerprints
before commit and preserve all committed facts after commit/output failure.

Outputs need versioned parent revisions, requested/accepted/matched/known/
eligible/terminal quantities, command dispositions and all relevant clocks,
plus actual quote/resource consumption evidence. `score/compact/audit` must
agree on accounting; omission of optional audit cannot imply quantity0 or PASS.
Every variable collection must be charged before copy; no truncation or cap
increase merely to hide an unbounded output design.

Then qualify exact new native/core artifacts and the affected public
scheduled-control route. Establish the old absent-component contract separately;
do not rerun completed studies or falsely compare whole packets whose new
versioned metadata is intentionally additive. Only invalidated/bounded controls
are eligible for a prospective runtime admission. No default promotion, venue
native/observed claim, CI or release is authorized here.

The current cold lane may finish manifest/coverage joins and this design.
Library/Rust implementation, compile/build and financial controls require their
own finite admission within the original target, not an execution from this
proposal. The final source freeze and affected APF/core producer should follow
the actual implementation/disposition decision to avoid redundant builds.
