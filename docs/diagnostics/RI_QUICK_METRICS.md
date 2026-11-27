# Regime Intelligence Quick Metrics

`QuantBTDiagnostics.analyze_quick` returns an immutable
`quantbt.ri.quick_analysis.v1` record. It rechecks current permissions and
qualifies requested outputs from the same sealed account snapshot before
reading the canonical APF period panel. It uses the RI-02 single-account,
no-flow, single-currency scope and one hard regime axis.
[Quick preflight](RI_QUICK_PREFLIGHT.md) ·
[Quick tape producer](RI_QUICK_EFFICIENCY_TAPE.md) ·
[Quick dossier and CLI](RI_QUICK_DOSSIER.md)

```python
from quantbt.diagnostics import DirectoryEvidenceSource, QuantBTDiagnostics

# Use a registered APF plan, run, context and current access.
service = QuantBTDiagnostics(DirectoryEvidenceSource(archive_root))
quick = service.analyze_quick(
    run=run,
    plan=plan,
    access=current_access,
    source_dependencies=account_source_access,
    context=published_context,
    path_kind="CONTINUOUS_ACCOUNT_ATTRIBUTION",
)
result = quick.data
```

The default request includes three outputs. Pass an explicit `outputs`
tuple to select a subset.

| Output | Record field | Meaning |
|---|---|---|
| `STATE_NET_PNL` | `state_net_pnl` | Sum of canonical net monetary increments by opening state, including `UNKNOWN`. Account and grouped totals reconcile over the observed PnL rows. Counts distinguish missing amounts from actual zeros. |
| `STATE_PERIOD_RETURNS` | `state_period_returns` | Arithmetic mean and population standard deviation of valid canonical simple net returns per observed period. The count for valid log returns is separate. |
| `EPISODES` | `episodes` | Consecutive known-state periods on the actual unit-NAV path. Each episode retains its opening NAV, observed return, local max drawdown and inherited global drawdown. |

`qualification` contains the per-output readiness checks and the original
`START_ASOF` bindings. A blocked or unrequested output stays null. The
`canonical` object identifies the source panel and retains its row validity,
closing physical equity and account max drawdown. Authorization is reapplied
even when APF has cached the numeric panel.

An unknown state or invalid unit path splits episodes. A known state
transition closes an observed episode at the shared valuation boundary. An
account start, unknown interval, invalid path, terminal loss or report end can
limit the observed duration. Boundary reasons and censoring flags stay in each
episode. Local drawdown starts at the episode's opening unit NAV. The worst
global drawdown includes the same opening mark and can carry an earlier
account peak.

For NAV `100→110→88→96.8` with opening labels `A, B, A`, the account
observed PnL is −3.2, with +18.8 in A and −22 in B. The two A observations
remain separate episodes. The second A episode opens at 20% global drawdown.
For `100→0→0`, the terminal period retains −100 monetary PnL and −1 simple
return. The terminal log return and the subsequent return from zero capital
stay unavailable with their canonical reasons.

All views are descriptive. The approved slice uses periodic moments, retains
original valuation clocks and keeps financial execution and policy replay
outside this interface. [RI-04 plan](../../upgrade/implement.md#ri-04)
