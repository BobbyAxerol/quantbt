# Delayed native maintenance reduction /42

Use the existing audit-mode Rust orders endpoint and its durable financial
stream. Admit a static modeled maintenance check under committed gross risk
V2 with bounded linear-perpetual lots, a limit and incremental reports. The
configured submit latency is two clock units in these controls. The prior
native artifact must reject this capability before owner construction.

Establish ordinary order timing with three manual reduce-only IOC references
before running the candidate. Submit at 9 and arrive at 11. Current eligible
liquidity yields a real one-lot fill at 60. Expired liquidity and a later
replenishment at 12 yield no fill at 11. A mark recovery at 10 leaves authority
for an ordinary submitted order intact.

The maintenance candidate must use the native dispatch and arrival clocks.
A healthy committed mark at arrival must reject stale maintenance authority.
A pooled cross check for the other member while the first mandate is pending
must not generate a second order. Independent isolated checks can reduce
twice with separate observed opportunities. Check original fills, request
and report clocks, native balances, per-fill fees and realized PnL. A restore
before native arrival must retain the pending order and 1 MiB caller state,
then debit only new suffix work. The action report must count only completed
actions.

Use one offline native build and one core wheel/sdist boundary. Cap one
worker at 256 MiB retained evidence and 1,152 MiB disposable scratch with a
5 GiB free-space floor plus remaining budget. Keep exact request, artifact,
checkpoint and original ledger bytes. Consider only the exact inactive
`native-maintenance-latency-42/scratch` for cleanup. CI/release, push and
default promotion are held. General financial-owner outcome and venue async
requirements stay in the [completion register](GENERAL_COMPLETION_REQUIREMENTS.md).
