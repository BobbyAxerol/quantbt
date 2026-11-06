# Q121-12 Admission And Contract Freeze

OWNER_PHASE_APPROVED / IMPLEMENTATION_ADMITTED / TESTS_NOT_RUN.
Baseline134c69e, branch `feat/v1.2.1-economics-apf`. Preserve the unrelated owner
hunk in `upgrade/implement.md` near34716; never stage or revert it.

Read the [unified phase](../../../upgrade/implement.md#q121-12),
[authoritative detailed guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-12),
chapters15/16/29/30/34/35/37-43, companion data requirements, architecture ADRs
and cleanup runbook. The frozen scope source is
`docs/upgrades/q121-01/evidence/release_capability_matrix.json`; this admission
does not rewrite that historical matrix or demote any RELEASE_TARGET row.

## Scope And Information Rights

- Complete W01-W06 with actual existing public facades and one common opt-in
  typed family binding to the Q121-11 native financial request. Do not add a
  family-specific matcher, account engine, per-leg capital or equity surrogate.
- Funding, basis, spot/perp, actual dated calendar, stat pair, basket, triangle,
  prefunded partitions, receipt/debt and European option/hedge each require
  literal independent golden amounts plus a registered behavioral public pilot.
  Synthetic public policy pilots are labeled GENERIC_POLICY_PILOT, never private
  alpha validation, observed venue execution or profitability certification.
- Existing provided price/ratio/mark/fixing/rate vintages remain explicit.
  Strategy owns ratio/factor estimates; prefix mutations cannot affect earlier
  decisions, quantity activation or cash availability. Financial events cannot
  be suppressed by a missing market bar or reporting cadence.
- Reuse quantity/resource, net fee, floor-lot, cancel-pending and atomic/RFQ
  contracts approved in Q121-11. No cross-account atomicity, implied transfer,
  free repayment, automatic market escalation or silent short-spot credit.
- Reuse approved supplied European cash-settlement and linear/inverse product
  conventions; American/physical/quanto, AMM/chain/gas/bridge and complex corporate
  actions stay explicit fail-fast profile/extension boundaries.
- Preserve as-observed correction rights. Source-linked postings may append
  approved reversals/replacements; supplied independent funding/reward/settlement
  facts are not inferred from corrected trades or rewritten retrospectively.
- Keep physical NAV/flows separate. This phase does not introduce TWR/unit-NAV:
  existing UNAVAILABLE performance status remains until canonical return support
  in Q121-13. Preserve negative NAV and undefined statuses, no clipped metrics.
- Independent common-contract arithmetic/reference is separate from production
  execution. Old optional Nautilus failures are retained, not patched by changing
  fees/epsilon/instrument guards or advertised as engine parity.

## Execution Ladder And Budget

Tiny literal oracles -> targeted boundary/property/prefix/retention tests ->
bounded family public-policy pilots -> affected regression -> matched retention
cost -> host/PID/custody cleanup. MAIN alone owns tests/build/import. Delegates
may read and author only; all must terminate before source-pinned final gates.

One numeric thread, one build/test owner, RSS<=2GiB, scratch<=4GiB,
retained<=64MiB, disk reserve>=5GiB, per command<=900seconds. Initial free bytes
15,657,455,616 and free inodes6,221,666 admit this forecast. No environment/dependency
install, market acquisition, optimizer, private alpha run, push/CI/merge/tag or
publication. Restore the exact Q121-11 candidate005 wheel only when current Rust
source matches its build pins; new native build only for an actual Rust change.

Failed/intermediate receipts and exact artifacts remain immutable. No count of
310guide records or96work packages is an executed-test count. Mandatory skipped,
blocked or missing inputs remain explicit, not PASS. Family/observed/calibration,
public façade/installed/render/remote and issue/release maturity remain separate.
