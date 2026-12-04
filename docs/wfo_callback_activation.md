# Clocked Callback Activation

`WfoCallbackActivationPlanV1` is an opt-in host adapter for the existing
`WfoExecutionWindow` event-driven route. It consumes existing immutable
`DecisionHandoff` objects; it does not fit a model, choose parameters, create
an account engine or enable live trading.

```python
from quantbt.strategies.wfo_activation import WfoCallbackActivationPlanV1
from quantbt.wfo_execution import WfoExecutionWindow

def final_window(index, incumbent, pending, fresh_strategy_factory):
    activation = WfoCallbackActivationPlanV1(
        initial=incumbent,
        pending=tuple(pending),
        strategy_factory=fresh_strategy_factory,
    )
    return WfoExecutionWindow(
        "event_driven", index, callback_activation=activation,
    )
```

Use this full window from the existing `assemble_wfo_execution(request)` final
hook. Do not stitch separate activation plans or mix one with a no-argument
`strategy_factory`/diagnostic `parts`. Ordinary unbound windows remain supported
and unchanged. An old core without this field rejects the request; no fallback
to earlier activation is performed.

## Clock And State Contract

The initial incumbent must be ready and effective at account start. Every
pending handoff needs explicit `effective_at`, same compatibility family,
nondecreasing input cutoff and strictly increasing effective time. `proposal`
mode is not applied automatically; active/shadow must already identify the
actual candidate. Existing handoff validation checks model/snapshot lineage
and forbids activation before decision readiness.

The task's recorded backtest `first_forward_action_at` remains provenance,
not a new live activation bound. The supplied host effective time, actual
callback calendar and execution contract determine action. An off-grid
effective time activates at the next eligible close callback. Its command
still waits for the selected engine's first permitted execution phase. The
original effective time is retained alongside actual activation; neither is
backdated. A decision beyond the account horizon never constructs an actor.

The factory receives a detached selected-params dictionary only when the host
dispatches that eligible window. It must return a fresh callback actor. Reuse
of a live actor within the run is rejected before switching policy. Ordinary
actors are tracked weakly; slot-only actors that cannot be weak-referenced are
retained by identity until this finite run ends. This is an ownership guard,
not a performance improvement claim. Arbitrary hidden user state/I/O is not
made causal by the option.

The engine keeps one continuous account, including outstanding orders and
positions. A policy change does not import training state, flatten inventory
or retroactively rewrite an open bracket. Define campaign/position ownership
in the strategy contract. Independent diagnostic accounts still start from
their declared opening states.

## Audit And Limits

`result.metadata["wfo_execution_window"]["callback_activation"]` records actual
activation events: handoff/decision IDs, input cutoff, fit completion,
ready/effective time, actual callback time and selected-params digest. It is
not a claim that a proposed or beyond-horizon policy was activated.

This version covers the bar/callback final-account owner. The native-currency
financial WFO deadline and all other routes keep their existing contracts;
there is no automatic bridge. Model choice, sampler, objective, scoring and
Ridge defaults are unchanged. See [handoff clocks](meta_selection/HANDOFF.md)
and [qualification admission](upgrades/q121-16/WFO_ACTIVATION_BINDING_ADMISSION.md).

For an already retained wait-flat or replan trace, provide the registered
`quantbt.ri.policy_migration_trace.v1` catalog reference and current grant
to `ResearchDecisionReport.review_migration`. The report retains the
incumbent, actual activation or failure, pending orders, obligations, fills
and the original full-horizon account disposition. It checks the declared
incremental cost at the decision clock. A reactive outcome comparison needs
both original policy accounts and their matched opening state and horizon.
[RI migration qualification](upgrades/ri/ri-next-local-p05-reactive-migration.md)
