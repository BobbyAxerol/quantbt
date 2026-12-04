# Q121-16.7 Native Financial Work Owners

Registered 2026-11-15 04:46 UTC under the continuing completion contract.
Previous goal turn was progress: commit8f5028f qualified the bounded Python
capture foundation; it did not close native producers or full lineage.

## Owner Contract Before Implementation

Preserve the six WorkLedger V1 units. Add compact versioned observations to the
existing FinancialAccount/CarrySession owners, not a second ledger/executor.

| Population | Exact boundary and treatment |
|---|---|
| Original nonzero financial fills | Increment only for newly committed original SpotFill(base_count !=0) or PositionFill(lots !=0). No increment for fee/funding/settlement/correction, exact retry, rejected preview or precommit failure. After-commit output failure retains the count. Checkpoint copies its history count; discarded atomic workspaces cannot publish fills. |
| Static external commands | Count each dispatched Submit element before its existing frontier/namespace/feasibility guards. Future tape rows beyond the executed horizon are not submissions. |
| Callback commands | Engine API counts each submitted element before boundary checks. The FFI owner separately counts exact-tuple elements before decoding, including rejected/malformed elements and retries. A merged FFI snapshot replaces, never adds to, the typed callback subtotal. Unrepresentable container cardinality marks capture incomplete, not zero. Staged Python commands never submitted do not count. |
| Internal commands | Disjoint algorithm/package/bar-controller/atomic subtotals at actual submission preparation, before rejection/dedup. Failed atomic workspaces retain attempted-command work, but not discarded fills. Generated timers/financial operations are not commands. |
| Scored bars | Strict event-only native financial requests have no scoring-bar population: explicit owner contract NOT_APPLICABLE. Input with a bar controller stays UNAVAILABLE until its scoring-calendar contract is separately qualified. Events, NAV samples and hourly input lengths are not bars. |

Independent source review moved the static observation to the first popped
Submit dispatch boundary, before fallible observation-grid flushing. A clock-
dispatched request cannot disappear from work just because reporting fails
before business preparation. Controller snapshots with unavailable bar work
must not set complete capture. Both boundaries have dedicated negative tests.

The read-only work snapshot must not advance clocks, match, value an account or
require financial_result to succeed. Preserve known prefixes on poisoned/error
owners, and capture before close. Counter overflow marks the affected work
unavailable without changing financial mutation/admission outcomes. New owners
start fresh; checkpoint lineage and same-owner baseline are explicit. Native
snapshot/request association remains bound by the original request bridge and
exact binary/source manifest, not package version alone.

Expose a versioned native capability and detached immutable scalar snapshot;
unsupported wheels must not be advertised as qualified merely because they
report0.4.4. Python integration/full physical role/alias lineage and actual
installed/public-account proof remain required, not replaced by source tests.
No account amounts, risk/fee predicates, clocks, fills, selector, RNG, Ridge,
sampler, trials/horizons or historical receipt is intentionally changed.

## Work And Execution Admission

First implement/review source and deterministic tests with disjoint agents.
Seal only after writers stop. Source/cold gates use one worker/thread,
RSS512MiB, commands<=600s; no account from Python or native import. Tests must
cover partial/nonzero/zero fill, retries/corrections, rejected commands,
algorithm/package/controller paths, atomic rollback/committed-output failure,
retention, checkpoint/reset and snapshot ownership.

After source gates, a separately sealed continuation in this admission may
run Rust tests offline: engine and FFI lib (libpython linkage only for test
binary), one worker/thread, RSS<=2GiB, <=900s/command and<=1800s commands total.
No wheel build, Python financial pilot, optimizer, study, download, CI/release.
No blind retry; preserve output/debit and document a narrow successor on error.

Whole lane wall<=90minutes, hard stop06:12:20UTC from first read04:42:20UTC.
Retained<=32MiB, scratch<=4GiB, keep disk>=5GiB plus admitted remaining peak
and RAM available>=512MiB. Forecast cold64MiB/Rust4GiB plus32MiB retained;
recheck before compile and do not launch without capacity. If compilation
cannot fit, report it rather than deleting protected evidence or caches.

Lane `.maturin/q121-16-7/attempt-001/native-work-owner-01`. Scratch inventory:
its `scratch/pytest`, `scratch/cargo`, `scratch/ffi-tests`, unused `scratch/import`; inactive synthetic /
reproducible outputs only, after host PID/FD/maps and protected-hash checks.
Keep exact prior artifacts, data, logs, all FAILs and the working environment.
Final reports distinguish source, Rust, wheel, installed and whole-study scope.
