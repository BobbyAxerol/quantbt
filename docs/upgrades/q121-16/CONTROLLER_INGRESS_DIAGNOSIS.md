# Packet B - Actual Controller Ingress Failure

## Evidence And Scope

Completion04qualified215cold/pure tests, architecture, fresh RECORD-verified
staging and the exact twenty-capability zero-account surface. The first B01
public simulation then failed with
`order bundle: existing carry must contain external carry/product actions only`.
The original error/traceback and account-call intent are captured completely in
`.maturin/q121-16-6/attempt-001/completion-controls-04/cases/B01/`.
No result is certified and the remaining ten controls were not launched.

`financial_replay.rs::run_financial_account_v1` calls `lower_request` before
entering its detached financial execution closure. The failure is in
`order_request::merge -> guards::external_inputs`, before CarrySession/account
construction. It is one attempted financial boundary call, not a successful
account, fill or economic result. Keep its debit and failed receipt.

## Cause And Narrow Repair

The already-versioned public carry parser lowers the three permitted TA source
facts to `OrderActionV1::{ConfigureBarController,BarControllerOpen,
BarControllerRange}`. Existing ingress rejects every `CarryActionV1::Order`,
so it rejects these source facts as if they were internal exchange actions.

Under the continuing diagnosed-recovery authorization, accept only these three
typed source variants in addition to existing non-order carry/product facts.
Continue rejecting injected decision/match/feedback/command/internal setup
variants. Keep external IDs/source namespaces, ordered clocks, density, size,
fee, account, margin and price checks unchanged. Bind only controller facts to
the generated order setup and opted-in risk-observation setup, preserving
original source fields and existing dependencies; append dependencies only at
the successful merge commit so failed lowering leaves the caller bundle intact.

## Qualification And Resource Admission

Add Rust positive allowlist and negative internal-action tests, causal setup
binding/idempotence tests, source/public regression fixtures. Run offline Rust
tests and build exactly one default release wheel with a fresh output seal;
verify RECORD/origin/handshake before any successor control. Original wheel and
all failure/cold evidence remain unchanged. No economics or request changes.

The previous controls lane is stopped, not silently reset. Its source/cold
proofs may be reused only where the new bindings do not invalidate them. Register
new native build and actual-control successor separately before execution,
carrying all previous costs; no blind retry. A B01 replacement is an explicitly
diagnosed ingress successor, not a financial-run retry after accounting failure.
Build admission remains one worker/thread,RSS2GiB,scratch4GiB,1800commandseconds,
900s/command, disk5GiB plus whole predicted producer/consumer footprint. No
network, optimizer, CI/release, or automatic phase-complete claim.
