# Q121-16.5 - Qualified Invocation Resolver Proposal

## Approval Required

The [closure attempt](COMBINED_CLOSURE_REPORT.md) stopped at a source-only
resolver error: two unrelated classes correctly expose a `backtest` method.
No post-failure fix or gate retry has been executed. This proposal does not
authorize native/account execution or phase 16.6.

## Narrow Change

1. Resolve registered methods by exact lexical owner and qualified name,
   not a bare-name search of the whole module. Runtime preflight must bind to
   the actual code object's qualified name/source location and reject a
   different class/function, ambiguous definition or unsupported callsite.
2. Preserve five registered frames, single target callsite per function,
   768-byte source-span bound, all original string/output caps and error
   custody requirements. Do not catch/truncate arbitrary Python/OS errors.
3. Add positive/negative synthetic source fixtures: two classes with the same
   method name; wrong owner; duplicate owner/definition; missing or multiple
   target calls; oversized span; source-location mismatch.
4. Create a separately sealed successor. Reuse the 225 passed cases only where
   dependencies are unchanged and the reuse identity is explicit; execute
   affected/new and 35 unrun cases, then architecture, docs and host cleanup.
   Do not relabel this attempt's one FAIL or 35 NOT_RUN as PASS.

## Admission And Exit

Carry source upper **667.7691012599156 / 900 seconds**, including all failures.
Do not reset the original 180-second successor allocation; at most 98 seconds
remain for a fresh bounded grant, including final custody/cleanup. One worker
and numeric thread, RSS <=512 MiB, scratch <=32 MiB, combined retained <=2 MiB,
phase nonraw <=96 MiB, disk reserve >=5 GiB+512 MiB. Inventory retained evidence
before seal; no output-cap increase, evidence deletion or silent budget reset
to fit a new lane. If capacity is insufficient, stop before launching tests.

Exit requires source preflight, explicit remaining-suite coverage, seven
request/source-bound output certificates, positive D04 complete-packet and
negative corruption proofs, architecture and cleanup. Other positive packet
routes stay unqualified. Native conformance remains NOT_EVALUATED; any future
native admission is separate. Stop at the first new failed gate, preserve all
costs and receipts, and report it rather than automatically retrying.
