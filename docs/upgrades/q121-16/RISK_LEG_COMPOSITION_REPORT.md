# Inverse Settlement Risk, Kink Greeks And Account Isolation

23 November 2026 UTC. Existing Q121-16.8, within the
[completion contract](COMPLETION_EXECUTION_CONTRACT.md) and
[detailed guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md).
[Preparation](RISK_LEG_COMPOSITION_PREPARATION_ADMISSION.md),
[runtime admission](RISK_LEG_COMPOSITION_RUNTIME_ADMISSION.md),
[structured evidence](risk_leg_composition_reconciliation.json),
[result and required custody](risk_leg_composition_result.json).

**Five new short public controls PASS within their registered synthetic scope.**
No optimizer, model fit, strategy study, build or successful account rerun.
No production/default/version change. Full Q121 acceptance and release remain open.

## HDA-05: Actual Inverse Wallet And UPL Before/After Settlement

One inverse short contract has multiplier100 QUOTE, entry basis100 and an
opening wallet1 BASE. Currency quantum is1e-12 BASE. Risk bumps change both
the BASE-to-QUOTE FX rate and inverse mark; holding either fixed would miss
part of whole-account risk. Independent rational arithmetic precedes outcomes.

| Observation | Before variation | After actual variation at110 |
|---|---:|---:|
| Wallet BASE counts |1,000,000,000,000 |909,090,909,091 |
| Realized settlement BASE counts |0 |-90,909,090,909 |
| Settlement basis |100 |110 |
| Original trade basis |100 |100 |
| Whole NAV QUOTE |100 |100.00000000001 |
| Native analytic delta |0 |9.08162434143378e-14 |
| Independent exact delta |0 |1/(11e12), approximately9.09090909090909e-14 |
| Native analytic gamma |0 |0 |

The residual is real quantization dust, not a new trading edge. The native
analytic delta error is approximately9.28e-17, inside the predeclared3e-16
absolute tolerance. Demanding ideal zero would certify the wrong post-settlement
state. Both calls use the same declared tape with as-of9/11; they are two
explicit independent snapshots, not an exact-recovery or continuous-session claim.

Three full revaluation pairs per snapshot reconcile NAV/delta/gamma. Before:
h10/1/0.1. After: h11/1.1/0.11. The post-settlement central quotients are
9.107865976561284e-14,9.043271182401275e-14,6.459479416000911e-14 respectively.
The largest bump resolves a positive residual; at smaller h, subtracting NAVs
near100 has unavoidable float64 cancellation. The registered ULP envelopes are
reported, not interpreted as tight relative accuracy for tiny epsilon.

## HDA-06: A Kink Is Not A Zero Greek

Two supplied payoff-mark laws are evaluated at strike100 before expiry. These
are fixed-state synthetic price maps, not Black76 calibration, market quotes
or the risk of an already fixed cash claim. Bump sizes1/0.1/0.01 remain inside
the positive underlying-price domain; zero/negative/out-of-domain bumps reject.

| Frozen position | Whole NAV | Left delta | Right delta | Central quotient | Public unique delta/gamma |
|---|---:|---:|---:|---:|---|
|Long2 calls |1000 |0 |2 |1 |null/null, NONSMOOTH |
|Short3 puts |1000 |3 |0 |1.5 |null/null, NONSMOOTH |

The three h levels reproduce the one-sided slopes within the declared numeric
envelopes. A central quotient is not promoted to a unique derivative. Public
valid masks are false; zero is not substituted for unavailable Greeks.

The public fixed-state replay accepts no strategy callback. An actual mixed
strategy request rejects at ingress with native and supplied-policy counters0;
each valid control records exactly one native batch call. This composes typed
ABI/source authority with actual ingress and fixed-state outputs. It is not an
internal Rust callback/model-call profiler or evidence for an arbitrary policy
endpoint. Oracle negatives explicitly reject policy-count/second-owner changes.

## LEG-09: Own Cash, Independent Commit

One public order/package replay contains two actual physical account IDs and
two concurrently started one-node plans. Both can see two available base lots
at2 QUOTE/base; lack of liquidity cannot explain B's rejection. QUOTE quantum
is0.01; base quantum/lot1. Fee/debt/credit are explicitly zero.

| Physical partition | Opening QUOTE counts | Actual base fill | Closing QUOTE counts | Disposition |
|---|---:|---:|---:|---|
|A/account0 |1000 |1 |800 |FILLED |
|B/account1 |0 |0 |0 |INSUFFICIENT_NATIVE_CURRENCY |

A still has800counts, enough to pay B's200count cost, but that money is not
B's spendable cash. A's committed fill survives B's rejection. Exact order,
report, package, leg and request identities/clocks/masks join to both wallets.
Whole NAV10 and per-account NAV10/0 reconcile. This certifies the registered
synthetic custody-partition boundary, not observed venue latency/margin fidelity.
There is no shared-sleeve attribution or cross-account atomic rollback claim.

## Verification, Failure Custody And Resources

Four independent rational risk goldens/22 adversaries and LEG unit arithmetic
PASS before finance; the sidecar's12 literal decoder negatives are separately
retained, not new account executions. Complete saved-output audit reconstructs
all five raw owners, checks34 retained manifests and catches33 mutations of
actual packets. These include foreign cash, rolling back A, extra fills/fees,
wrong rejection, wallet/scenario changes, duplicate scenarios/extra or duplicate
wallet rows and forbidden owner/policy counts.

Exact core wheel19ff11cb and native d8f8c07a are reused with636current core
members/463Rust source pins, RECORD and fresh installed origin/handshake.
Five typed inputs and the real ingress negative precede finance. Financial
calls5/native calls5/physical account partitions6. All return/native/metadata/
summary outputs are retained before assertions; largest aggregate native packet
has134arrays/34,282header bytes/3,566numeric bytes, below unchanged limits.
Financial/public JSON caps are unchanged; no audit field was dropped.

Three harness failures are retained: formatting-dependent AST expectation,
an overbroad zero-finance guard around the intended ingress negative, and a
create-only source receipt destination collision. Each stopped before financial
execution, received a documented narrow successor, and kept its original cost.
The sidecar's missing-interpreter/initial-path preparation errors also remain.
Independent review reproduced two P2 holes in the initial risk oracle: dictionary
construction hid duplicate scenario IDs, and checking one wallet did not reject
extra rows. Actual outputs were correct. The sealed final cold consumer now
checks full raw cardinality/identity rosters first, with12 additional caught
counterexamples; the original helper/review are retained, not rewritten into
complete-roster proof. [Recovery](RISK_LEG_COLD_ROSTER_RECOVERY.md) and independent
follow-up do not require any account replay.
No financial control failed or was retried. Independent review and the required
host custody/cleanup receipts are linked by the result index; missing required
terminal receipts do not count as cleanup PASS.

Only registered inactive scratch/extracted consumer files are disposable after
host-owner checks and two full protected hash reads. All evidence, artifacts,
data/private alphas, environments and offline dependencies remain protected.
No speedup claim comes from these tiny controls. Actual costs/RSS/free bytes
are in the machine receipts, including failed preparations and cleanup.

## What Remains

These are three bounded current subclause joins, not three whole-requirement
or full-guide PASSs. Of the19 inherited follow-ups:10 now have bounded current
witnesses,5 exact historical witnesses still need applicability joins,1 retains
an existing unsupported boundary, and3 concrete compositions remain open:

- HDA-03: claim accrual/partial payout/risk with locked versus spendable custody.
- LEG-06: input/output/third-currency fee and next-leg funds, minima/rounding.
- A121-21: authoritative sleeve/capital/cost assignment and unallocated residual.

The five saved joint accounts are not rerun; previously recovered amounts do
not imply attribution residual0. Broader310-ID/96-WP dependency/public-route/
preset/privacy/migration/handoff consolidation remains. R04UNKNOWN and
R05INCONCLUSIVE, accepted observed-data/lifecycle limits and scoped16.6closure
are unchanged. No new research,16.6reopening, CI/push/release or default promotion.
