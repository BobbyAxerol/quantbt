# QuantBT 1.5.0 · Capabilities and test evidence

Start with the [execution model](execution_capabilities.md) and
[migration guide](migration/quantbt_1_5_0.md). For an installed run, record
the distribution versions, resolved backend, instrument rules, fees,
account mode, signal availability and execution clocks. Keep the original
orders and audit output. An aggregate return cannot establish fill order.

## Choose a profile and an oracle

| Use case | Evidence to inspect | Boundary |
| --- | --- | --- |
| Intrabar, grid and protection | [Gap and retrace](../tests/q12116/test_p0_stop_gap_retrace.py), [trailing](../tests/q12116/test_p0_bar1m_trailing.py), [cancel race](../tests/q12116/test_p0_bar1m_cancel_frontier.py) | Use explicit V4 next opens or supported V5 close ingress. V3 execution is blocked. Avoid retired unordered candles, static DCA and legacy vectorized portfolio for new strategies. |
| Higher-timeframe signal with minute execution | [BAR1M rules](upgrades/p0/bar1m.md), [effective clock](../tests/q12116/test_p0_bar1m_effective_clock.py) | Opt in with complete effective minutes. Compare both path scenarios. Even a known high-before-low sequence permits an intermediate reversal. Neither path bounds PnL. |
| Shared inventory and multiple alphas | [Owner rules](upgrades/p0/shared.md), [receipt](../tests/q12116/test_p0_received_release.py), [liquidation](../tests/q12116/test_p0_shared_liquidation.py) | Check release rights by owner and revision. Reconcile actual liquidation fills separately. Dynamic reductions, protection and multiple mandates have limited joint coverage. |
| Spread and basket orders | [Package rules](upgrades/p0/arbitrage.md), [linear legs](../tests/q12116/test_p0_linear_package.py), [wallet](../tests/q12116/test_p0_firm_package_wallet.py) | The simultaneous linear MARKET IOC model requires distinct legs, one venue and one quote wallet. It cannot guarantee live atomicity. Verify reserves, liquidation and settlement for each other profile. |
| Options | [Short admission](../tests/q12116/test_p0_option_short.py), [valuation](../tests/q12116/test_p0_report_and_option_oracles.py) | Only the selected premium, margin and settlement rules apply. Internal venue stress and IV models remain unverified. |
| Walk-forward optimization | [Funding cutoff](../tests/meta_selection/test_p0_funding_cutoff.py), [QMS handoff](meta_selection/RELEASE_HANDOFF.md) | Recheck fold cutoffs, account resets, environment and retained results. No general speed or same-work claim. |
| Regime Intelligence | [Signoff scope](upgrades/ri/CONVERGENCE_SIGNOFF_GATES.md) | Use descriptive readers with receipt cutoffs. Production selection, holdout and account-specific data remain separate decisions. |
| APF and reporting | [Mark age](../tests/q12116/test_p0_apf_mark_age.py), [report oracles](../tests/q12116/test_p0_report_and_option_oracles.py) | Check missing valuations and the win-rate denominator. Only the tested aggregates have independent oracles. |
| NautilusTrader | [Contract multipliers](../tests/q12116/test_p0_nautilus_multiplier.py), [adapter limits](nautilus_backend.md) | Six FOK cases differed in remaining depth. Some routes warn about margin without enforcing liquidation. No paper/live parity claim. |

## Read the evidence by source and artifact

The [51-method inventory](upgrades/p0/ack152-routes.tsv) classifies
30 GREEN, 12 GREEN_PARTIAL and 9 SUPPORT_NO_LEDGER methods. These labels
describe the reviewed routes. They cannot certify an arbitrary combination
of arguments. The [P0 review](upgrades/p0/R094_PRE_CI_VI.md) preserves
earlier findings and superseded runs.

The release preparation used tree `180ede22c54c07c7fe0d488ad3044790b229c6cf`.
[PR 79](https://github.com/BobbyAxerol/quantbt/pull/79) passed 27 checks.
[PR 80](https://github.com/BobbyAxerol/quantbt/pull/80) passed 33 across
push and pull request. Both share this tree with
[main 5e26cd0](https://github.com/BobbyAxerol/quantbt/commit/5e26cd00c5fcf6900467b184b0b0d898cac3dffe).
The following links preserve their original scope through documentation updates.

| Check | Evidence |
| --- | --- |
| Local CPython 3.12, 1b62266 | 2,132 passed per core installation with the same local 0.4.7 ELF. The [complete test IDs](upgrades/p0/release150-installed.tsv) include [1,861 execution cases](upgrades/p0/r094-paired.tsv), [91 successor checks](upgrades/p0/r024-successors.tsv) and 180 additional cases. Shared test dependencies, JIT disabled. |
| Local Rust 1.101 | 1,996 passed, 12 ignored. Formatting and Clippy passed. |
| BAR1M cold restore | 24 states in each direction per installation with the earlier local P0 pair. Both mismatched pairs rejected. Public rollback 1.3.0/0.4.5 passed fresh install and handshake. |
| Historical archive | [268 IDs in 45 files](../tests/core_archive_roster.json) verified separately. Do not add them to fresh runs. |
| Hosted main | [Core](https://github.com/BobbyAxerol/quantbt/actions/runs/52120612137), [Native Gate](https://github.com/BobbyAxerol/quantbt/actions/runs/52120612080), [QMS](https://github.com/BobbyAxerol/quantbt/actions/runs/52120681543), [platform builds](https://github.com/BobbyAxerol/quantbt/actions/runs/52120685077). Platform builds include validation targets beyond the PyPI wheel set. |

## Verify a public installation

Use the [GitHub release](https://github.com/BobbyAxerol/quantbt/releases/tag/v1.5.0)
for the final tagged commit, workflow links, distribution hashes and public
consumer results. Confirm both [core](https://pypi.org/project/quantbt-engine/1.5.0/)
and [native](https://pypi.org/project/quantbt-native/0.4.7/) files before
upgrading. If either is unavailable, keep the working environment. The
local manylinux_2_34 binary is separate from published manylinux2014 wheels.
On supported glibc Linux x86-64 CPython 3.11–3.13, use a fresh environment.

```bash
python -m pip install "quantbt-engine==1.5.0"
python -m pip check
python -m pip show quantbt-engine quantbt-native
```

See [native installation](native/install.md) for other platforms and
[release order](testpypi_release_checklist.md) for the six public consumer checks.
