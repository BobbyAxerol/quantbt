# Financial OOS Undefined Measurement Amendment

Status: OWNER_APPROVED / IMPLEMENTATION_AND_QUALIFICATION_PENDING.

The owner approved this opt-in after queue v2 stopped with a typed
`ZERO_VARIANCE` during post-selection outer OOS measurement. Nine archived
origin revisions are retained evidence, not a persisted optimizer checkpoint.
TA Mode 4/5 remain completed; their optimizers must not be rerun for this fix.
The old failure and all source-bound receipts remain unchanged.

## Contract

`metadata["financial_undefined_oos_policy"] = "preserve_undefined_v1"`
is separate from IS search pruning. The default and explicit `"raise"` keep
the existing fail-closed behavior. The new policy applies only to original
financial endpoint scoring in causal per-fold Mode 1/4, after selection has
been sealed, in the `post-selection outer OOS realization` context.
It does not make undefined inner-validation/search scores rankable.

Only typed `ZERO_VARIANCE` and `INSUFFICIENT` scores with valid original NAV,
complete declared clocks, positive capital, matching provenance and no invalid
sample/bankruptcy may continue. Retain every fold, applied parameter dictionary,
account output, metric reason, daily NAV/returns and source/score identity.
Public unavailable Sharpe/decay values are null with explicit status; internal
numeric tables may use NaN as an unavailable sentinel, never score zero.

The original financial meta adapter retains NO_VARIANCE/INSUFFICIENT_SAMPLE
observations. Such observations do not become valid Ridge labels. R/Q uses only
pairs with the required valid measurements, with full denominators, missing
fold IDs/reasons and support shortfalls reported. Continuous deployment still
uses the actual native account; no reset, implicit flatten or lost obligations.
Bankruptcy, missing/stale mark/FX, malformed provenance and accounting errors
still fail; no exception-message matching or general catch-and-continue.

The opt-in is bound to history/provenance identities, not strategy RNG. Existing
estimators, objectives, selector, TPE/Ridge, trials, fees and native wheel do not
change. New scientific semantics, uncertified recovery or larger resource budgets
require separate owner approval.

## Verification And Resource Admission

1. Unit oracles: default/explicit raise, exact context and typed status gates,
   score mutation, invalid NAV/sample/bankruptcy rejection and strict JSON nulls.
2. Scheduled folds: undefined OOS retains selected params/output and continues;
   valid-only proposal/selection/RNG parity; research tables retain dispositions.
3. Original native controls: valid/flat daily NAV, meta off/shadow/active,
   mature label masking and future mutation under the existing causal contract.
4. Requalify affected source and immutable artifact dependencies before studies;
   do not relabel earlier source qualification as current or rebuild unchanged Rust.
5. Audit retained Carry evidence for reusable state. A fresh run, if required,
   counts all prior work/time; never claim checkpoint restoration from a seed.

Existing limits remain: one financial worker/numeric thread, RSS <=2 GiB,
scratch <=4 GiB, retained <=128 MiB, free disk >=5 GiB beyond forecast and
free inodes >=10,000. Ordinary commands <=900 seconds; study/queue ceilings
remain the approved amendment. Tests use owned `scratch/pytest` and candidate
005 import staging restored from its exact wheel. No environment replacement,
network, private alpha, push/CI/release or later phase begins in this round.
Cleanup must check host owners and protected hashes and retain failed receipts.

## Approved Fresh Carry Successor

The owner subsequently approves a fresh Carry Mode4study, not a checkpoint
restore or automatic retry. Preserve the old9eligible pools/144observer outcomes
and all1,152logged attempts (679COMPLETE/473PRUNED); eight applied folds advanced
before the ninth observer revision was written and applied scoring then failed.
The old run lacks a full structured attempted-trial/sampler ledger, selected
scheduler/model state and native continuous-account checkpoint. These retained
summaries cannot certify reconstruction of missing state.

Only Carry Mode4restarts with its full28x128attempts; Carry Mode5runs its first
256attempts. Completed TA Mode4/5are reused, never reoptimized. Count previous
queue6.561874931911007+4408.423982686014seconds against18hours, and prior Carry
Mode4wrapper3873.132801402011seconds against its12hour study-class ceiling.
The fresh Carry timing estimate3--4hours is an extrapolation, not an ETA or
worst-case guarantee. New failures stop with evidence; no retry loop is approved.
Re-admit current source/artifact/output/reserve and bound the exact old failure
and completed host cleanup before launching. Extra proof/account work remains
separate in the work ledger. No scientific contract or resource ceiling changes.
