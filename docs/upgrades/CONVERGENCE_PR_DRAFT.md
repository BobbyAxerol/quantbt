# Converge Q121 Economics/APF, RI V1.2 and OMA for QuantBT 1.2.1

**Gate E passed on `5903c73` for the modeled scope.** A206 qualifies
multi-minute funding, same-minute delayed maintenance on isolated
linear, and a single-market gross pool. A207 adds an installed
correctness review and repairs quote binding for one-way short
maintenance. Full BAR1M, physical hedge and release certification
retain their acceptance gates. Demo/live evidence follows the venue
claims it supports.
[A206 scope](oma/oma-12-report.md#a206--recommended-bar1m-routes-and-composed-maintenance) ·
[A207 exact pre-CI review](convergence-a207-pre-ci-correctness-review.json) ·
[Gate E report and residuals](convergence-gate-e-5903c73.md)

PR base `dev`, head `integration/q121-ri-oma-convergence`. A207's
read-only GitHub check on 3 December 2026 found five open issues
(#68–#72), no open PR, default branch `main` and latest release
`v1.2.0`. The local candidate
declares `quantbt-engine 1.2.1` and `quantbt-native 0.4.4`. The three
handoffs are ancestors of this branch.
[GitHub metadata](https://github.com/BobbyAxerol/quantbt) ·
[Latest GitHub release](https://github.com/BobbyAxerol/quantbt/releases/tag/v1.2.0) ·
[Live readback and installed issue evidence](convergence-a202-github-issue-pr-readback.json)

## Summary

This PR integrates the economics and execution producer, Regime
Intelligence readers and Institutional Exchange Simulation profiles on
one release-candidate branch. The native owner retains admission,
reservation, matching, fills, fees, cash, debt, funding and checkpoint
authority. RI/APF read committed facts at the declared cutoff. OMA adds
opt-in market and policy contracts through the same SDK and ledger.

## What users can run in 1.2.1

Once the core and native companion are public and the consumer matrix
passes, users can install the pair and use the qualified execution,
funding, ledger and APF routes through the existing SDK. The V4
chronological route is available for declared next-open execution.
Supported BAR1M profiles use explicit minute input and opt-in policy.
RI readers and diagnostics are available for the inputs, cutoffs and
artifact formats described in their receipts. [V4 and BAR1M](../ohlcv_execution.md) ·
[Release scope by track](convergence-gate-e-5903c73.md#phạm-vi-bàn-giao-trước-release)

The release gate covers the normal supported workflows through the
existing endpoints. For an ordered next-open backtest, select V4 with
explicit clocks and a price path. For a supported higher-interval
strategy with minute data, opt into BAR1M to resolve modeled limit and
conditional execution against the finer price path. Keep the declared
path and liquidity assumptions with the result. The release notes carry
these choices and the profile limits alongside the installation pair.

## Promotion review

| Claim | Required evidence and owner |
| --- | --- |
| Installed core/native package and qualified public execution | Release maintainer reviews the checkout and package identity, the ordinary PR/push matrix, the final tag certificate and the public consumer matrix. Q121 reviews the exact funding and symbol-binding controls for #68. |
| Opt-in OMA profiles | OMA and Q121 review the named modeled profile receipts and their public boundaries. Wider BAR1M, physical hedge and venue/paper/live authority remain claim-specific. |
| RI readers and diagnostics | RI-01/12 and Q121 review the exact included corpus, tuple and applicability of Step 58 #01/#11/#12/#29. The seven technical CI results belong to their recorded checkout. The 29 final RI signoffs and actual research and production claims stay tracked in the RI register. |

[RI guide §13.3](../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#133-acceptance-and-completion) ·
[OMA release checklist](../../upgrade/QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#194-release-candidate-checklist) ·
[Release sequence](../testpypi_release_checklist.md#production-sequence)

## Follow-up from the published tag

After publication, start a follow-up upgrade branch from the released
tag for the remaining profiles and authority checks. Carry forward the
exact issue clauses, acceptance fixtures, owner and exit test for each
item. Q121 retains 16.7–16.8 and R05, OMA retains the wider BAR1M and
venue claims, and RI retains its owner register and production gates.
[Q121 handoff](q121-16/Q121_CONVERGENCE_HANDOFF.md) ·
[OMA ledger](oma/oma-12-report.md) ·
[RI signoff register](ri/CONVERGENCE_SIGNOFF_GATES.md)

## Type

- [x] Bug fix
- [x] Feature
- [x] Engine/accounting change
- [x] Nautilus parity change for the registered synthetic IOC overlap
- [x] Documentation
- [x] Tests

## Backtest assumptions

| Area | Candidate behavior |
| --- | --- |
| Signals and sizing | Supplied decisions, explicit quantity and opportunity contracts, and public endpoints. BAR1M uses a qualified parent close, separate trade minutes and opt-in modeled execution. |
| Execution and fill timing | V4 uses verified opening clocks and executes an eligible scheduled exit at Open before later wick movement. A breach already present at Open takes precedence. OCO uses the first eligible modeled price. V3 execution fails early. BAR1M keeps its declared path, participation and client receipt frontier. |
| Fees, funding and borrowing | Native fill economics include the actual fill side, quantity, price, fee and residual position. Funding binds carried lots and exact symbols. Borrow interest accrues on the principal applicable to the elapsed interval. Spot inventory, principal, interest and repayment have separate authority. |
| Margin, liquidation and portfolio | A207 covers the applicable one-way close sides and A206 covers isolated delayed checks and one-market gross pooling. Independent mark/FX and executable depth retain their clocks. Coherent fixed-fact and V4 joint-path evidence cover their declared routes. Physical hedge sides and active multi-market portfolio liquidation retain separate exits. |
| Package execution | Executable triangular `FamilyExecutionSpec` spends the actual net output of each leg. The tested atomic rollback scope covers simulated two-leg packages. |
| APF and RI | Read-only qualified return, contribution and risk analysis with explicit roles, membership and cutoffs. Signed production facts and deployment retain owner gates. |

[Q121 guide](../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-02) ·
[BAR1M and V4 contracts](../ohlcv_execution.md) ·
[Three-track plan](../../upgrade/implement.md)

## Issue closure checklist

| GitHub issue | Evidence on the candidate | Disposition and remaining gate |
| --- | --- | --- |
| [#68 Funding on daily data and symbol binding](https://github.com/BobbyAxerol/quantbt/issues/68) | A202/A202D run 24 cases per installed core role. Both public arbitrage backends preserve three funding settlements per day in the fixed-position D1 fixture. The short receives 6 quote units over the two carried daily intervals and terminal equity is 1,006. Wrong or missing enabled-leg aliases fail before silently posting zero. Portfolio and native controls preserve explicit zero, actual carried lots and late entitlement. | **Propose closure after exact CI and the approved default-branch merge.** The causal scope uses declared funding events or bounded daily equivalence. Use true event inputs when exposure changes within a daily bar. Owner Q121 execution. |
| [#69 Margin on two spot legs](https://github.com/BobbyAxerol/quantbt/issues/69) | A202 has 23 cases per role for native financed spot–perp and the legacy LINEAR proxy guard. The native path retains spot balances, borrow principal, interest and repayment. Existing ordinary spot order quota controls supply a separate scoped witness. | **Keep open.** Qualify both financed spot legs in one Arb/TriArb workflow with finite per-asset credit, competing reservations, actual fills/fees, interest, failure or partial fill, remaining debt and repayment. The current ordinary spot quota guard excludes packages. Owners Q121 package/account and OMA policy. |
| [#70 Executable TriangularArbSpec and atomic execution](https://github.com/BobbyAxerol/quantbt/issues/70) | A202 has 13 triangular/net-output cases and two separate simulated two-leg atomic rollback controls per role. The native `FamilyExecutionSpec` fixture posts three fills and the modeled cycle 100 → 198 → 588.06 → 97.0299, including a partial residual oracle. | **Keep open pending scope decision.** The legacy `TriangularArbSpec` remains schema-only. Approve the executable native family as its documented replacement under the guide, or qualify a legacy adapter. A three-leg atomic claim needs a separately declared execution policy, fee and rollback oracle, and venue authority if venue atomicity is claimed. Owners Q121 package/SDK and OMA. |
| [#71 Rebase hedge drift and independent-wick liquidation](https://github.com/BobbyAxerol/quantbt/issues/71) | A202 has 27 receipt/rebase/debt hedge cases and six joint-risk or coherent-path controls per role. The native receipt family measures actual residual exposure and hedge fills. The V4 owner on both paths keeps opposing +10/−10 lots and equity 1,000 with two fills and no liquidation on a shared flat-return path. A201 covers a different, single-instrument maintenance profile. | **Keep open with two acceptance items.** For the reported legacy hedge, bind lawful Original inputs or approve a scoped migration to an explicit rehedge policy. For the legacy portfolio wick case, verify the public migration or fix the exact legacy path with a coherent common-shock and a real basis-breach control. Existing `freeze_on_entry` and independent-extrema behavior are distinct policies. Owners Q121 risk/execution, OMA, and original-data owner when applicable. |
| [#72 Correlation, mutual information and MPT](https://github.com/BobbyAxerol/quantbt/issues/72) | A202 has ten APF cases per role, including signed dependence, MI, cash-aware contribution, PSD covariance, signed risk contributions and shared-account comparisons. APF exposes equal-weight and inverse-volatility research allocations. | **Can close after CI if the maintainer accepts the Diagnostics scope.** The live issue has a title with no body or comments. If the expectation includes constrained minimum-variance, risk-budget or regularized mean–variance optimization, keep that feature open with an explicit separate acceptance case. Owners RI/APF and portfolio research. |

### PR routing and closing keywords

- The integration PR into `dev` references #68–#72 with the dispositions
  above and carries the exact CI receipts.
- The later promotion PR into the default branch `main` uses `Closes #68`
  after exact CI and promotion approval. Recheck the current issue state
  and bind both D1 backends and the alias controls to that promotion tree.
- Follow-up PRs for #69, #70 and #71 carry only their own accepted issue
  clauses. #72 remains referenced until the maintainer settles whether
  the requested MPT includes optimization.

[GitHub closing-keyword rules](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue)

Historical [#30](https://github.com/BobbyAxerol/quantbt/issues/30) and
[#41](https://github.com/BobbyAxerol/quantbt/issues/41) are already closed.
Their 6 and 8 A202 cases supply regression coverage.
[W04 clause register](q121-16/convergence-b6-q121-issue-clause-join.json) ·
[A202 and A202D receipts](convergence-a202-github-issue-pr-readback.json)

## Upgrade status

| Upgrade | Capabilities ready under local qualification | Debt and owner |
| --- | --- | --- |
| Q121 · Economics/APF, 16 phases | Native execution and account lifecycle, strict funding bindings, shared package currency flow, recorded V6 expiry/correction and rollback, named APF/reporting and Mode 4 evidence. | 16.7–16.8 and global ACC-09/12 remain open by clause. R04 historical shadow is `UNKNOWN`, R05 remains `INCONCLUSIVE_BENCHMARK`, and R06/R07 full-result and resource claims retain their gates. Q121, WFO/performance and venue/data own the corresponding exits. |
| RI · Regime Intelligence, 12 tracks | Opt-in causal tapes and cutoff/vintage readers, catalog, dossier, archive and membership checks, synthetic native cash/FX and APF/WFO readback. B8 qualified 60 installed cases, and seven Step 58 technical checks are `PASS_SCOPED`. | The 29 owner release signoffs remain open. Original A01/A04/A06 and Regime Lab, signed actual cash/FX, and real membership/archive retain claim-specific authority. RI-10 production is `PLAN_ONLY`. RI-F has zero holdout looks. RI-01/12, Q121 and custodians own the handoff. |
| OMA · Institutional simulation, 12 tracks | Dated OKX/Binance policy fixtures, native lifecycle and cash-spot C1.1/COR-12, amend/cancel with ActualFillBracket, modeled partial IOC, both feedback modes and restore. A206 covers multiple funding minutes, one isolated same-minute delayed action and one shared gross collateral pool. A204R/A205 retain the synthetic Nautilus IOC comparison. | BAR1M stays opt-in. Cross-minute arrival, coherent multi-market cross, physical hedge sides and multi-currency funded attribution retain their own oracles. The release registry has 23 evidence IDs plus three group exits. Owners OMA, Q121, RI/APF and the relevant data/venue owners. |

[Q121 handoff](q121-16/Q121_CONVERGENCE_HANDOFF.md) ·
[Q121 pre-CI review](q121-16/CONVERGENCE_PRE_CI_Q121_REVIEW.md) ·
[RI signoffs](ri/CONVERGENCE_SIGNOFF_GATES.md) ·
[OMA authority and A201](oma/oma-12-report.md)

## Tests and custody

A202 called `pytest.main` with `-q --tb=short -p no:cacheprovider`
and the exact node IDs below, one lane at a time on each installed
role. To rerun the combined issue roster from the repository root,
use the Python environment with the selected A201 core and native
wheels installed. The installed receipts record the separate import
origin, wheel RECORD and chronology checks.

```bash
NUMBA_DISABLE_JIT=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 OMP_NUM_THREADS=1 python -B - <<'PYTEST'
import json
from pathlib import Path

import pytest

root = Path("docs/upgrades")
register = json.loads((root / "q121-16/convergence-b6-q121-issue-clause-join.json").read_text())
receipt = json.loads((root / "convergence-a202-github-issue-pr-readback.json").read_text())
selectors = {
    node for issue in register["W04"]["issues"]
    for group in issue["selectors"] for node in group["a166_exact_ids_both_roles"]
}
selectors.update(node for group in receipt["additional_test_selectors"].values() for node in group)
assert len(selectors) == 119
raise SystemExit(pytest.main(["-q", "--tb=short", "-p", "no:cacheprovider", *sorted(selectors)]))
PYTEST
```

- A201 on runtime `8e3c039af5938fd9c4e7f256b21d4d0cd78e9b40`
  passed 1,066 Rust tests with 12 ignored, 578 source cases and 175 cases
  per direct and sdist-rebuilt core role.
- A202 ran the 105 registered A166/W04 cases and 12 selected controls
  per role. A202D ran two additional D1 arbitrage cases per role using
  the same A201 wheels and native ELF. Each role passed 119 scoped issue
  cases across both lanes. The two added regression tests provide direct
  CI coverage for the report's public arbitrage D1 route.
- The test roster, native hashes, installed origins, wheel RECORD checks,
  JUnit and cleanup receipts are sealed. The A202 lanes reclaimed
  177,451,008 bytes and 3,678 inodes. Legacy unordered-OHLC warnings
  remain visible in the test logs.

- A203 on runtime `bc10805868b03e01d8f5e1533c8d6333ce72d88d`
  passed 595 source cases and 192 cases per core role. Legacy isolated
  maintenance and repeat-capability refusal passed with the A201 ELF.
  The A202 issue roster retains its A201 artifact identity.
- A204 passed 210 cases per installed core role on the same native ELF.
  A205 replayed the one-sided IOC control on the A204 direct wheel and
  reproduced the recorded first divergence with Nautilus. A204R retains
  the exact two-sided IOC agreement and ten native cash audit rows.
- A206 passed 169 source checks and 169 on each independently installed
  core role. The rebuilt and direct core wheels are byte-identical. The
  candidate also passed 1,066 Rust tests with 12 ignored and replayed the
  two-sided Nautilus IOC comparison against the installed A206 pair.
- A207 on runtime `21b050d` passed 119 issue checks, 49 Python
  chronology checks, 179 BAR1M and boundary checks, and 15 price-grid,
  fee, borrow and FX checks on the direct wheel. The byte-identical
  sdist-rebuilt wheel passed the 24 #68 checks and all four new short
  controls in a separate install. Native V4 ran ten opening and OCO
  cases and refused four V3 identifiers. The predecessor A204 ELF
  refused all three new BAR1M capabilities and passed its original
  single funding pair.

[A201 source](oma/convergence-a201-active-bar-maintenance-source.json) ·
[A201 installed](oma/convergence-a201-active-bar-maintenance-installed.json) ·
[A202 issue roster and raw receipts](convergence-a202-github-issue-pr-readback.json) ·
[Installed A203](oma/convergence-a203-repeated-bar-maintenance-installed.json) ·
[Installed A204](oma/convergence-a204-bar1m-funding-installed.json) ·
[A204R Nautilus](oma/convergence-a204r-nautilus-ioc-rebind.json) ·
[A205 oracle and CI preflight](oma/convergence-a205-nautilus-gate-e-readback.json) ·
[A206 installed and oracle receipt](oma/convergence-a206-bar1m-composed-risk.json) ·
[A207 exact pre-CI review](convergence-a207-pre-ci-correctness-review.json)

## Checklist

- [x] This integration PR targets `dev`.
- [x] The commits are on the integration branch.
- [x] Issue clauses, scope and reproducible validation are recorded.
- [x] Public migration and execution assumptions are documented.
- [ ] Gate E dispatch approved and exact workflow evidence reviewed.
- [ ] PR checks and maintainer review complete.
- [ ] Issue closure eligibility reviewed before the default-branch merge.

The integration PR references #68–#72. Its base is `dev`, so GitHub
closing keywords take effect on a later PR to the default branch
`main`. After approved CI and review, use `Fixes #68` on that release
PR. Add other closing keywords only after their individual gates above
are satisfied. Creating the PR to `dev` also starts pull-request
workflows, including QMS candidate qualification when its path filters
match. Run the two exact Gate E dispatches on the approved integration
ref first and review their evidence separately from PR checks.
[GitHub issue linking rules](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/linking-a-pull-request-to-an-issue) ·
[Gate E and B7](../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_NEXT_ACT_V1_VI.md#b7--quyết-định-của-bobby-và-gói-trình-gate-e)
