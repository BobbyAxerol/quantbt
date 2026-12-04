# Mode 1 - Unprofiled Call And Complete Input Preparation

17 November 2026 UTC. **SOURCE_ONLY_PASS / ACTUAL_WORKER_AND_MATCHED_RUNTIME_OPEN**.
[Machine index](mode1_unprofiled_preparation_result.json),
[previous comparator qualification](MODE1_MATCHED_CONSUMER_AND_COMPARATOR_REPORT.md).
This does not execute a frozen public fixture or certify latency/work/economics.

## Concrete Preparation

Research commits `6eaa30a` and `20ec383` add two narrowly scoped components:

- A single-use, PID/thread-owned call capsule times only the original delegate.
  Source validation and complete input fingerprints occur before the start
  clock; persistence, after-hashes and engine-entry checks follow the stop clock.
  Ambient profiler/trace hooks are rejected. Original result/error references
  survive auxiliary failures; a public exception remains primary and no retry
  is offered. Caller-owned durable output bounds are still mandatory.
- Concrete callbacks bind the known frozen `make_case` closure at source line
  325, its source hashes and original Mode1 contract without calling the factory.
  They hash complete data, every stored endpoint/WFO/sampler field, all ranges,
  strategy code/default metadata and nested values with the existing lossless
  projector/codec. Missing/extra stored fields and unsupported opaque values
  fail closed. There is no small hand-picked fee/config subset or default repair.
  Actual engine-entry checks reuse the existing exact scorer-transformation
  contract: only the documented signal-notional mode/sizing changes, all other
  configuration references retained.

These are cold callbacks and a call boundary, not a new backtester, scorer,
model or work producer. Loaded runtime classes, artifacts, source-manifest
identity, complete output custody and execution admission remain external
obligations. Source-labelled evidence is not hostile-producer authentication.
Timing must not use the old profiled worker with input serialization inside
its interval. Nor may these authored tests be presented as actual public calls.

## Tests And Resources

The call capsule has 21 current source tests and concrete full-input callbacks
have eight additional tests. They cover original-error priority, raw custody,
hook restoration, nonreentry/single use, exact code/reference binding, nested
account/fee/sampler/data/range mutations, missing/opaque fields and rejected
scorer transformations. Cases use source-field dataclasses and definition-only
AST fixtures. **Zero public factories/delegates, financial/native executions,
optimizer proposals, model fits, builds or benchmark samples ran.**

The final eight-test process retains explicit one-thread numeric environment
and observes one live OS thread after tests. Prior functional PASS receipts
remain separate: one did not establish its thread setting; a later optional
`threadpoolctl` check attempted `ldconfig` and was denied before process start.
The successor uses in-process thread evidence, without relaxing the IO guard.
The delegated callback attempt also exceeded its 8-MiB source-read cap before
implementation; its failure and cost remain, not a resource PASS.

Host custody checked 152 PIDs, 30,545 protected files and all 7,977 original
Carry pins. No file/link/directory deletion or synthetic scratch was necessary.
New source-lane retained evidence is 114,688 bytes under 8 MiB; free disk at
receipt is 8,560,451,584 bytes. Production Python/Rust, original financial data,
artifacts and previously completed optimizer/account evidence remain unchanged.
The existing architecture result applies to unchanged production source;
these private tooling additions do not certify canonical integration.

## Required Next

Compose the actual original-owner worker and immediate durable output sink,
then qualify complete input/output/error custody and source/account work before
runtime admission. Keep the frozen factory, proposals, retention and economics.
Fresh staging must verify each exact B0/ENTRY/CURRENT artifact and origin.

Only then admit the registered matched samples. Preserve 20 ordered pairs,
five fresh-process cold samples per arm and the original statistical/performance
gates. B0/ENTRY lack the registered full-work capture interface: unavailable
counters remain null, not zero, and whole-work comparison stays INCONCLUSIVE
without valid authority. A latency subgate cannot close that gap or overwrite
the historical 1.106559 p50 regression.

Canonical source integration, remaining owners/reset/cancel/soak and Q121-16.8
remain open. No CI, push, release, activation or scientific scope reduction.
