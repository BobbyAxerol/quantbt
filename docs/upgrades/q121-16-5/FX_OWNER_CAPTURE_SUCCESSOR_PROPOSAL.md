# Financial Owner Capture Successor Proposal

12 November 2026, Asia/Saigon. **PROPOSED_NOT_AUTHORIZED_NOT_EXECUTED.**
[Current failure](FX_PUBLIC_SUCCESSOR_REPORT.md) and
[actual evidence](fx_public_successor_result.json).

## Narrow Scope

1. Add an explicit opaque-owner capture path. It must record constructor
   return/type and the pending terminal-result obligation without enumerating
   legacy session getters. Keep ordinary financial-output encoding strict;
   do not catch arbitrary getter errors and silently omit financial fields.
2. Add a pure regression using a fake owner with forbidden legacy getters:
   opaque capture must never touch them; financial packets must still retain
   their arrays/maps and fail visibly on unsupported data.
3. Change only the failing owner's capture call, not its constructor inputs,
   assertions, clocks or loop. Once it returns, persist the explicit financial
   result/owned buffers already requested by the test before assertions.
4. Cold-reconcile and reuse23passed cases with exact source/input/result and
   wheel identity. Preserve both historical FAILs, including attempt24's missing
   terminal output; do not turn it into PASS or reconstruct its financial state.
5. Register fresh context/paths, native-denied collect43 and exact-wheel
   staging/handshake; execute only the unqualified owner case and19package
   cases, then broad regression/architecture/cold cleanup when gates PASS.

This needs21new attempted calls (one owner +20package calls), bringing the
known cumulative new-control attempts to45of64. No rerun of the23passed cases,
no Rust test/rebuild, no optimizer or financial-policy change. A new production
issue or unapproved source delta still stops for review.

## Resources And Rights

Carry the final published charged seconds from this successor into the same
1800sledger, at most900s/command. One worker/numeric thread, RSS2GiB,
scratch512MiB, phase nonraw96MiB, disk reserve5GiB plus forecast and RAM
available512MiB. New immutable paths and retained forecast must be registered
before work. Old staging is cleaned and needs fresh exact-wheel installation.

New failure means retained evidence and stop, no automatic retry or budget
reset. Pilot, source/normalized/derived-checkpoint decode, build, HTTP, CI,
push/release and Q121-16.6 remain separate. This is an encoder/test-qualification
repair, not authority to add positive financial checkpoint/reset or broaden
public financial-session capability.
