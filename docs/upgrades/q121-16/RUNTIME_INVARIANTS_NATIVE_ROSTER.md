# Fixed Native Runtime Roster

24 November 2026 UTC, prospective before any new account in this lane.
Existing [admission](RUNTIME_INVARIANTS_COMPLETION_ADMISSION.md), same hard stop
06:12:50 UTC. Main recommends the following bounded, auto-approved exact tests.

## R121-03: Actual Process Scheduling

Two public synthetic financial requests use independent `SeedSequence(731,
spawn_key=(scenario_id,))` / PCG64 streams for IDs 101 and 202. Draws are sealed
before execution. Each account opens with distinct finite cash and base assets,
then posts interest and a receivable. Native balances, postings, full retained
observation trace and NAV must equal the independent arithmetic oracle.

Three fresh process-pool plans: one worker in 101/202 order; two workers in
101/202 order; two workers in reverse order. Six account invocations total,
one per registered job, no retries. A two-party barrier and distinct returned
OS PIDs prove two actual workers, not merely shuffled list inputs. Each worker
owns its request/account/RNG state; only immutable exact wheel material is
shared. Numeric libraries remain one thread per worker. This is the explicit
exception to single-worker scheduling required to test worker invariance;
there are never more than two financial workers, total owned RSS <=2 GiB.
No claim about arbitrary native-IR, callback or all stochastic venue models.

## R121-11: Union Calendar And Prefix

Two symbols have completed bars at 10/30 and 20/40; availability is close+1.
Initial finite inventory is A=2, B=3, cash=1000, with explicit FX10/20. An
interest liability of 5 is committed at25, where neither symbol has a bar.
Actual native callback decisions at22/28 place one limit order, no future data.
One bounded modeled opportunity at35 may fill one A. Baseline final FX12/22
gives NAV1085 and one actual fill. The pre-registered suffix mutation doubles
only future prices/opportunity after28: expected NAV1175, no fill at limit20.
Both full source calendars, actual requests, decisions and complete outputs
are retained. Prefix decisions/commands/observations must agree through28;
the off-bar liability posting retains its source ID and exact25/25 clocks.
Two account invocations, one worker. No optimization, Sharpe or alpha claim.

## Gates, Output And Cost

Source fixture construction/negative tests, source-authenticated getter names,
source entry and architecture precede staging. Exact reused core ee1159e6 and
native d8f8c07a are RECORD-verified into one outside-checkout target. A separate
zero-account origin/handshake precedes finance. Every worker verifies origin.
No Rust/core build or OS installer claim.

Admission uses a conservative forecast plus actual complete-output checking,
**not a proved static bound on all external Python errors**. Retain request,
intent and full result before assertions; original exceptions and available
partial output remain failures. Native logical packet limits remain 256 arrays,
256 KiB header and4 MiB; complete financial JSON256 KiB, public JSON2 MiB.
No audit stripping, truncation or cap increase. Expected tiny packets are well
below these limits; excess/unknown capture is FAIL and stops the unopened roster.

At most eight financial invocations across these two groups, zero optimizer
proposals/fits/JIT; no study or valid original account rerun. Runtime commands
<=60 seconds each and240 seconds cumulative including zero-account staging/
identity and failures, inside the unchanged hard stop. Source600 seconds,
retained32 MiB, shared scratch/target64 MiB, RAM reserve512 MiB and disk
5 GiB+256 MiB stay unchanged. Retention/failure sidecar work remains source-only
until main explicitly adopts exact existing witnesses or registers a missing
control. All first launcher failures and source costs remain separately kept.
