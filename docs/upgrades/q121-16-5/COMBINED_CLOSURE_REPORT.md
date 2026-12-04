# Q121-16.5 - Combined Output Closure Attempt

## Disposition

**FAIL_RETAINED; source qualification incomplete.** The owner-approved
[pin-roster recovery](COMBINED_CLOSURE_SEAL_FAILURE.md) was applied exactly:
four unchanged predecessor metadata paths were added to the enumeration.
Fresh seal and collection PASS. Pure execution stopped at its first failure;
no repair/retry, architecture execution, native import/account, payload decode,
build, network, optimizer, CI, push, release or phase 16.6 followed.

See the [registration](COMBINED_CLOSURE_REGISTRATION.md),
[machine result](combined_closure_result.json) and
[host cleanup](../../maintenance/Q121_16_5_COMBINED_CLOSURE_CLEANUP.md).
Original pre-entry FAIL, every historical receipt and all costs remain intact.

## Implementation And Tested Scope

Research-only additions derive bounded scheduler/emitter cardinalities from
the exact typed requests and reviewed sources, refine static source literals,
and add checked printable-ASCII text domains to the existing wire codec.
Legacy UTF-8 domains/fingerprints stay unchanged. No getter, history, mask,
alias, audit branch or original output cap was removed or increased.

Cold-oracle changes distinguish order-report financial effects from standalone
account feedback. Same-clock history reconciliation keeps compatible monotone
journal frontiers instead of greedily choosing the greatest matching frontier.
Money/accounting tolerances and production Python/Rust execution are unchanged.
These are oracle changes, not new financial evidence; complete-packet tests
below have not yet run.

| Gate or suite | Result |
|---|---|
| Fresh seal | PASS; 1,262 source/metadata pins |
| Collection | PASS; 261 cases, seven test files |
| Typed requests / identity | 42 PASS |
| Oracle components / existing goldens / negative gates | 38 PASS |
| Existing combined output | 27 PASS |
| Existing wire regression | 88 PASS |
| Source literals / schemas | 11 PASS |
| New closure tests | 19 PASS, then one FAIL |
| Remaining closure and complete-packet golden cases | 35 NOT_RUN |
| Architecture | NOT_RUN, due to first-failure stop |
| Host cleanup / custody | PASS |

Total: **225 PASS, one FAIL, zero skipped, 35 NOT_RUN**. The 195 previous
cases passed again under the sealed successor; 30 additional cases passed.
Counts are case outcomes, not financial sessions or economic support.

## First Failure And Cause

Failing case:
`test_success_output_and_failure_callsite_are_separate_obligations[D01N]`.
`combined_invocation._span_bound()` searched an entire AST by bare function
name. `src/quantbt/endpoint.py` correctly contains two different methods:

- `QuantBTEndpoint.backtest`, line 2394, the required financial route;
- `QuantBTPreparedContext.backtest`, line 5086, a different prepared route.

The resolver therefore raised `actual wire: unique invocation function` before
issuing any closure certificate. This is a source-proof resolver defect, not
an account run, accounting divergence or evidence of an output overflow.

A read-only AST diagnostic, with no engine/native import or test retry,
identified one intended call at each of the five registered route functions.
Their diagnostic source-span bounds are 154/126/464/124/186 bytes, below the
unchanged 768-byte per-frame bound. This inspection is **not** a passed source
preflight or a complete exception-domain certificate.

The [proposed narrow successor](COMBINED_INVOCATION_SUCCESSOR_PROPOSAL.md)
needs approval. The sealed source was not changed after this failure.

## Claims Still Held

- Seven fresh closure certificates were not published: the post-tests writer
  is gated on the entire pure command passing. Earlier HOLD certificates remain
  historical, not silently upgraded.
- The new literal D04 complete-packet golden, unmocked shared writer/reader and
  full cold oracle, including its corruption tests, are **NOT_RUN**. A fixture
  existing in source is not positive packet qualification.
- No native conformance is claimed for D01N/D04-D09. Exact G01-G03/P04-P06
  tuples and other positive complete-packet cases remain unqualified.
- The fixed five-frame native-ValueError domain is not yet qualified. Arbitrary
  Python/OS exceptions remain outside that claim; a future approved native
  consumer still needs origin, source-span and durable failure-custody gates.
- Strict observed/calibration, liquidity/task support and prior domain
  limitations are unchanged. Q121-16.5 stays **OPEN**.

## Work And Resources

Measured fresh seal 0.450138 s, collection 5.396544 s and pure command
14.846797 s: **20.693479 s** in these gates. Peak owned RSS 256,745,472 bytes
(244.85 MiB). This is qualification cost, not a matched performance benchmark.

Carried source upper 617.075622 s includes the retained failed seal and its
approved recovery diagnostic/custody allowance. Adding current gates and a
bounded 30-second final diagnostic/metadata/cleanup allowance gives
**667.769101 / 900 seconds**. Original 180-second successor allocation is not
reset; costs since its predecessor are 81.074685 seconds. Native execution
debit remains **577.6772434144054 seconds**, with zero new calls here.

Host review checked 161 PIDs and found no scratch owners. Only the exact
registered ignored scratch was removed: 2,273,280 logical bytes; observed free
space increased 2,891,776 bytes. These are different measures, not two savings.
Scratch is zero; combined old+new retained 1,482,752 bytes / 2 MiB and phase
nonraw 63,889,408 bytes / 96 MiB. Free disk after cleanup 12,019,310,592 bytes;
6,201,945 free inodes. Data, artifacts, environments and all evidence preserved.
