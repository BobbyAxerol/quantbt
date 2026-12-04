# Native Intrabar Campaign Actions

## Scope And Authority

`intrabar_multi_tp_v1` can report one native campaign as one action only under
`single_campaign_synchronous_v1`. This specialized profile enters at next open
with full eligible quantity, derives protection/targets from actual fills,
and has no asynchronous child, pending cancel, debt, claim or settlement after
a recorded flat fill. It is a modeled OHLC execution profile, not an observed
venue order lifecycle. Generic event orders, financial packages and attached
exchange orders do not acquire this authority.

Audit results from a supporting native artifact supply
`executed_action_membership_v1` and `executed_action_ids_u64`. Each exact uint64
ID joins one existing executed-outcome fact. Fill IDs must equal the native
fill campaign ID; funding belongs to actual open inventory. Flat funding and
non-trading writeoffs have ID0. Existing executed-outcome V1 arrays remain
unchanged. Scalar/non-audit results omit these additional fields.

`IntrabarActionSourceV1` retains immutable membership bytes, exact coverage and
the parent result/request/terminal identities. Reduction revalidates the current
result and its native fill/terminal witnesses. Missing support is unavailable,
not a measured empty population. Truncation, wrong units, foreign IDs, reopened
IDs, stale results or contradictory costs cannot become valid action metrics.
Malformed optional action evidence has a separate invalid diagnostic with the
complete received sidecar preserved; valid position-episode accounting is not
discarded. The diagnostic's pickle is trusted-native-output custody only, with
no automatic decoder or support for untrusted files.

## Population And Costs

The common action reducer uses an authoritative roster over already validated
position episodes; it does not replay prices or run an account. A campaign can
have multiple TP/stop fills but contributes once after a native flat fill.
An open runner remains open and is excluded from closed-action win rate.

Net action PnL equals allocated realized gross PnL minus recorded fees and
signed funding costs. Funding income therefore increases net PnL. Embedded
slippage is not charged a second time. Account writeoffs are reconciled
separately and are not trade losses. The action roster's shared adjustment is
zero because these costs are already allocated exactly once to the episode.

`win_rate = positive_net_closed_actions / closed_actions`. A zero-net action is
not a win. With no closed actions, win rate and expected payoff are unavailable,
not zero; a no-loss profit factor has a separate status, not JSON infinity.
Position episodes, campaign actions and period/bar returns remain distinct
populations, even when their counts happen to agree in this restricted profile.

## Public Reporting

Existing result `full_report()` integration retains the `closed_outcomes_v1` group;
its nested `closed_action` contains source, contract, metrics and support.
Official text adds **Closed Campaign Actions (Net)** separately from **Closed
Position Episodes (Net)** when the action authority is available or invalid.
Read the per-metric status/sample count, open residual and account reconciliation
together. An unavailable action group does not relabel bar hit rate as trade
win rate or silently turn generic campaigns into certified actions.

`produce_completed_actions(result, produced_outcomes)` is the cold producer;
the existing `ProducedOutcomesV1` fields remain unchanged. No new backtest
endpoint, account engine or default execution policy is introduced.

## Qualification State

The [source report](../upgrades/q121-16/INTRABAR_ACTION_SOURCE_REPORT.md) records
source-only tests and synthetic recorded examples. The later
[native qualification](../upgrades/q121-16/INTRABAR_ACTION_NATIVE_REPORT.md)
runs166execution/252FFI tests and verifies one exact wheel and its capability;
no external Python account is run in that artifact increment. The subsequent
[six actual public controls](../upgrades/q121-16/INTRABAR_ACTION_PUBLIC_REPORT.md)
verify net action reporting, open runner and two short carried-gap policies
without financial retry. Final installed consumers remain separate. An older wheel without the sidecar
remains action-unavailable. Neither source nor metadata success is full public
accounting parity, installed-consumer or release qualification.
