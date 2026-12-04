# U08 Checkpoints - Cold Canonical Return Proof

Date: 10 November 2026 UTC. **PASS_BOUNDED_COLD_CHECKPOINT_CANONICAL_CHAIN**.
Scope: [approved convention](U08_CHECKPOINT_PROPOSAL.md),
[admission](U08_CHECKPOINT_ADMISSION.md), original
[U08 contract](SUPPLEMENT_CONTRACTS.md#u08---saved-archive-to-canonical-returns-without-new-finance),
guide [Q121-13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-13).
Q121-16.4 remains **OPEN / NOT_FULL_GUIDE_PASS**.

## Implementation And Information Rights

Research tooling implements `requested_checkpoint_projection_v1`. Original
opening/requested-grid/closing determine samples, not NAV/activity/validity.
Missing, extra, unknown or conflicting boundaries fail. Coincident grid/
closing rows collapse only after equality of all recorded clocks, identities,
NAV/masks/issues, account/wallet/position/price slices and flow counts, excluding
kind. Equality uses exact dtype/shape/bytes, no epsilon. All source references,
nonselected event indices and invalid event reasons remain in the sidecar.

The complete original packet/tape is preserved by hash, not replaced or copied.
Invalid selected NAV stays null/status. Intermediate invalid events are not
hidden by a valid checkpoint path. Unknown flows, incompatible revisions,
bad FX/source clocks and incomplete histories remain explicit blockers.

The adapter calls actual source APF `normalization` and shared exact unitization/
reporting reducers. It does not recompute NAV, account, fees or debt. USDC and
USDT identities are bound to the retained calendar/shared source oracles; no
USD peg is assumed. A narrow fail-sticky guard admits only pinned concrete
source modules, using namespace parent packages without eager startup, and
denies native finance, JIT, network/process execution and unlisted QuantBT.
This is **source cold qualification**, not installed/public-service proof.

Core/Rust/API, estimators/defaults, C1 code and previous receipts are unchanged.
Producer/source, policy/request, market and distinct native artifact identities
remain recorded. Archive publication/knowledge time is actual, not backdated
to market time; roles are research/retrospective, not causal training or OOS.

## Actual Saved Results

| Field | Calendar Adverse Family | Shared Adverse Generic |
|---|---|---|
| Original snapshots / distinct times | 55 / 11 | 406 / 181 |
| Original boundary rows | 0, 26, 50, 53, 54 | 0, 21, 399, 404, 405 |
| Coincident rows retained together | 53 + 54 | 404 + 405 |
| Unique checkpoints / intervals | 4 / 3 | 4 / 3 |
| Nonselected events, all preserved | 50 | 401 |
| Invalid event sidecar | #27, `StaleMark(InstrumentId(1))` | none |
| Invalid selected checkpoints | none | none |
| Recorded opening NAV | 20,000 USDC | 20,000 USDT |
| Recorded terminal NAV, not recomputed | 20,096.731681100002 USDC | 19,565.40392921 USDT |
| Canonical total return | +0.4836584055% | -2.17298035395% |
| Canonical interval status | SUPPORTED_RETURN, 3/3 | SUPPORTED_RETURN, 3/3 |

Calendar interval returns (ratios): -0.000050007379999938983,
+0.004886835812855539, 0. Shared: -0.0005409972610000979,
-0.02120013279777644, -0.00000014586407692807057.
Independent `Fraction` ratios of **supplied NAV** and whole/log chaining agree
within the fixed 1e-12 bound. This is independent return arithmetic, not a new
independent account simulation; retained accounting receipts are checked by
exact hash/status first. Neither outcome is an economic acceptance test.

Intervals in ns: calendar 4,000,000 / 597,600,002,000,000 / 3,000,000;
shared 3,600,003,000,000 / 604,800,006,000,000 / 3,000,000. These are irregular,
including milliseconds, not daily samples. No Sharpe or adequacy claim follows.
Canonical short-horizon CAGR/DD fields remain existing reducer outputs, not
investment expectations. DD sees requested checkpoints only, not unseen event/
intrabar extrema. No comparison across these nonoverlapping runs is inferred.

Calendar lots [599,-199] remain. Shared quote locked/principal/interest counts
remain 1,500,000,000,000 / 50,000,000,000 / 48,230,594, with held base inventory,
all seven wallet buckets and obligations preserved. These already affect full
NAV. No flatten, repayment, second fee/debt subtraction or exposure invention.
Closed-trade PF/action win rate remain UNAVAILABLE without authoritative ledgers.

## Test Evidence And Failure Reconciliation

Final source: **221 PASS, zero failures/errors/skips**, plus 34 passing subtests,
not 34 additional independent market samples.

| Group | Cases |
|---|---:|
| Existing store / packet / archive / equations / trace | 136 |
| Checkpoint projection | 34 |
| Canonical adapter | 6 |
| Source cold boundary | 17 |
| Existing canonical APF return regression | 28 |

Tests cover state mismatch across recorded groups, exact grid/horizon, masks,
flows/revisions, prefix invariance under suffix mutation, currency binding,
forbidden imports, no false-zero returns and canonical copy/pickle isolation.
Tiny oracle 100 -> 110 -> 99 expects +10%/-10%, total -1%, log sum log(0.99),
DD10%. Existing regressions include 100 Decimal seeds, deposits/withdrawals,
bankruptcy/recap, FX/depeg/no-future joins. Synthetic flow regressions do not
activate projection of native external-flow packets.

First suite: 188 PASS/5 FAIL because the import guard omitted lazy shared
reporting dependencies. It correctly blocked import before archive proof.
Exact reporting contract/account/input/result modules were then admitted and
pinned; reducers did not change. Successor193PASS, then final221PASS add the
existing APF regression and same-source pure-gate enforcement. Never sum
overlapping suites or rewrite the first FAIL. Both cold readbacks have
byte-identical results and canonical identities.

Evidence root: `.maturin/q121-16-4/attempt-001/u08-checkpoints-01/`.
Final `execution-entry-03.json` SHA256:
`4285c5c963df61013ceacca204492c1765edd6b273430808038c7c05ab8198e1`.
Proofs: `commands/tests-03/{junit.xml,receipt.json}` and
`commands/saved-02/{readback.json,receipt.json}`. Calendar/shared bundle, panel
and projection JSON remain separate. [Machine summary](u08_checkpoint_result.json).

## Resources, Cleanup And Next Approval

Five new serial commands: 5.83494345s; including seven historical C1 commands,
12.26295123s qualification debit. Tiny cold workload timing is not a speedup
benchmark. Maximum child RSS55,396KiB (54.10MiB). Entry/custody/cleanup overhead,
including a failed cleanup, is recorded separately. Zero new finance/native
import/optimizer/build/install/HTTP/CI/push/publication; 57 old economic intents
stay unchanged, not 57 PASS.

[Host cleanup](../../maintenance/Q121_16_4_U08_CHECKPOINT_CLEANUP.md) checks165
host PIDs, zero busy scratch owners, 2,847 prior phase files, 2,260 original
source pins and67current pins. Only registered pytest scratch is removed.
The first cleanup stop on fixture symlinks stays FAIL; the successor reviews
internal targets and deletes without following them. Artifacts/data/private
alphas/envs/services remain intact; delegated boundary task is closed.

Only the **two-packet cold checkpoint-to-canonical tuple** is qualified. Not
all-event validity, genuine revised-vintage economics, paired dependence,
causal ML/WFO, executable allocation or installed/public artifact acceptance.
U01-U07/U09 native, full U10, D01/D02 activity/lifecycle decisions and U11 remain
separate. No16.5 or full-guide/phase PASS.

Recommend next approval: immutable request/case manifest and pure preflight
for U04-U07 under the supplement contracts, still zero native/restore/build.
Actual call counts, exact artifact, expected accounts and resource admission
must be submitted separately before financial execution.
