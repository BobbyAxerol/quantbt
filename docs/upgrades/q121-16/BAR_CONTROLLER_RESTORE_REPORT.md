# Durable callback controller qualification

This33lane advances the complete [requirements](GENERAL_COMPLETION_REQUIREMENTS.md)
under its [admission](BAR_CONTROLLER_RESTORE_ADMISSION.md) and
[ADR33](../../adr/ADR-Q121-033-durable-callback-controller.md). The
[machine result](bar_controller_restore_result.json) and private
`bar-controller-restore-33/exit-custody.json` govern final qualification. Source/installed tests and exact cleanup are complete; the full inherited
custody gate remains OPEN and this candidate has no default promotion. General outcome/restore/native
margin/partial/async/FX/hedge remains required; no CI/release/default promotion.

The existing RustReactiveSessionAdapter now provides:

```python
packet = owner.checkpoint_bar_inputs(
    caller_schema="my_strategy_state.v1", caller_state=encoded_strategy_state)
# Save packet and its original SHA256 in the same trusted artifact custody.
restored, caller_state = RustReactiveSessionAdapter.restore_bar_inputs_checkpoint(
    packet, expected_sha256=trusted_original_digest,
    caller_schema="my_strategy_state.v1", **original_known_root_inputs)
```

Use the same original full-source start0 V4/V5 root, economics and retention.
Do not preload a newly appended suffix into the receiving root. Existing native
QBTBS001 restoration recovers actual admitted inputs and financial state; the
factory rebuilds Python views from native columns and validates them before
returning authority. It creates a fresh owner, never changes an existing live
owner, replays inherited bars or consumes the restored last step again.

The outer QBTBC001 holds a bounded4MiB allowlisted controller graph plus unchanged
native bytes. Command/source/order aliases, scheduled commands, per-bar histories,
public cursors, ID namespaces, reducer state and owner names survive. Compiler
buffers preserve capacity/counters and are reallocated as scratch; uninitialized
storage is never exported. Explicit opaque caller state retains its separate
full1MiB native budget. Unknown objects, arbitrary pickle/import hooks, cycles,
nonfinite values, malformed records and excessive resources are refused.

Current financial readouts, positions, counters and working orders are reconciled
with native authority. Full retained histories also pass the existing accounting
audit and per-bar fill/fee/turnover and retained funding-event checks. Missing
histories remain missing. Typed equity-return reducers do not certify trade win
rates or an automatic closed-outcome population. Input sealing and action/financial
completion remain distinct; the existing stream outcome unavailability is retained.

The expected whole-packet digest must come from the original artifact. It is not
an authenticity signature for arbitrary rehashed metadata. Tests deliberately
rehash corrupt projections to check additional typed/internal validation. Five
of nine malformed projection cases fail before construction; four create a
private native-restored candidate which is rejected and poisoned before return.
No rejected candidate executes a bar or creates a new fill.

Two real implementation defects were found and repaired before final installed
qualification:

- A rehashed score snapshot with `bar_count=True` returned a usable owner. Native
  equity999/position1 stayed correct, but the reducer counter was invalid. Exact
  integer/float/array/clock/range and population validation now rejects the saved
  original packet before another owner is constructed. The original returned
  state, native bytes, source blob and FAIL remain retained.
- The restored shared input model retained pristine zero path buffers while the
  owner held `[1000,999]`. Rebind its immutable view to the installed owner paths;
  a separate current source restore and every installed restore assert shared
  buffer identity. Original mismatched views/financial bytes and FAIL remain.

Successful source financial accounts are reused cold after these repairs. No
completed finance is replayed for capture, reader, packaging or predicate repair.
The final installed target pair runs independent lifetimes. All540native inputs
and financial kernels remain exact. Three core producer pairs are retained:
the initial implementation, typed-score repair and final shared-buffer repair.
Only the last pair is current; earlier exact archives are not upgraded to PASS.
Their unused extracted consumers may be retired only by the recorded cleanup.

The fixed matrix per source/wheel/sdist target contains six logical lifetimes
(one pristine and five economic),12process owners,7native restore publications,
20new committed steps and13original fill executions. Across targets:36main
owners/21restores/60new steps/39new fills. Twenty-four common root/chunk/terminal
books and36controller packets are read cold;117additional native snapshots give
153distinct main checkpoint views. Other guards/counterexamples are counted
separately by the machine result, including native restoration of rejected
Python candidates. Inherited fills are never counted as new executions.

| Economic lifetime | Independent expected result |
|---|---|
|Three-process partial limit/funding|1@100,1@90,−2@120; gross50, fees4.3, funding1.1, net44.6, equity1044.6|
|Pending owned TP across processes|95entry cannot reuse earlier110; next open105exit; fees2, net8|
|Pending liquidation across processes|retain3units and negative equity; later70/60 reductions; funding6.2, fees12.257894736842106; flat-only credit63.194736842105264|
|Queued V5 close command|Python exit already scheduled before export is restored, not resubmitted;100entry/120exit, fees2.2, equity1017.8|
|Scalar V5 retention|same native money/queued execution, no invented ledgers; observed reducer count2continues to3|

Final source and installed gates use3,127strict-pure tests per target, original
packet rejection, nine corrupt projections per target, literal money, current
import/artifact origins and native work-debit checks. The final exact wheel and sdist-rebuilt wheel are byte-identical (7fc7c064),
with sdist73b16f2a; native16c remains356003d0/ELF3b3d5026. Installed cold readback
completed36role returns/24books and117additional native snapshot inspections.
Docs/status/requirements, two full inherited SHA reads around host-reviewed
cleanup and a local commit remain terminal gates recorded in the result.
Any externally missing/changed inherited owner/tool path is recorded separately
and cannot pass that full inherited custody gate merely because finance passes.

Count-label correction: older `core modules`/`source_python_modules` labels counted
all packaged inputs.32has746package inputs:743Python files plus benchmark README,
threshold JSON and `py.typed`. The mixed Python/native map omitted those three
resources; exact producer/package maps and inherited archive evidence retained
them.33joins all resources explicitly and reports753package inputs/750Python
modules/3resources. This correction does not alter financial work or historical
receipts, and old records are not rewritten.

The scoped controller is not complete general restoration. Nonzero stream
windows, arbitrary user-object codecs, large artifact-backed controller histories,
general imported/corrected/shared-action outcome lineage and actual native
isolated/cross margin, arbitrary partial/async/FX/independent hedge composition
remain required. Caller alpha serialization remains caller-owned. Ordinary
portfolio close-target, frozen legacy, opt-in Nautilus owned stop and declared
OHLC/OLHC retain their separate contracts. The complete goal stays active.

Publication reader correction: its first zero-execution join incorrectly indexed
an actual native step dictionary as a tuple. `publication-01` remains FAIL;
reading the saved dictionary correctly performs no financial execution and does
not replace or replay any successful account. There are four retained command
FAILs in total: one collection path, two actual controller defects and this
publication reader error.

Terminal host comparison and cleanup: two complete inherited comparisons read
all existing protected files. Each retains the original expected digests for
15,988missing paths (one unrelated owner V1guide and old VS Code extension/cache
paths) plus three changed VS Code log/PID/extension-registry files. Neither
comparison is a full inherited SHA PASS. No financial/source/evidence mismatch
was accepted, no missing file was reconstructed and no external gap was removed
from the custody chain. The current owner V1_2guide is preserved separately;
its presence is not proof of the absent V1body. Full inherited custody remains
OPEN; the terminal receipt records this independently of passing software tests.

Only inactive33scratch and its two superseded extracted consumer trees were
removed after exact hash/archive and host PID/FD/maps review. All three producer
archives, failed originals, current consumers and shared native16c remain.
Actual filesystem free-space change is in `closure/cleanup.json`; logical tree
sizes are not substituted for reclaimed bytes. A final installed sdist reader
also audits all24actual returned books with the shared independent accounting
auditor: equity, fill/position and gross/net identities pass each bar. It creates
no financial owner, step, fill or closed-outcome population.
