# Joint Long Accounts - Frozen Inputs And Capacity Disposition

## Current Disposition

**PASS_FIVE_INPUTS_NO_FINANCE.** The five unchanged requests cover January 1,
2022 through January 1, 2024: 730 daily periods. Current source qualification
has 27 fresh passing tests, architecture PASS and four host-verified cleanups.
There were zero native imports, account executions and optimizer proposals.
This closes input preparation, not financial or whole-phase acceptance.

The [four actual pilots](JOINT_FOUR_PILOT_REPORT.md) remain qualified within
their short scope. No completed account was rerun. The five long accounts
remain **NOT_RUN / HELD_FOR_CAPACITY**, not failed economic observations.

## Exact Requests

| Account | Canonical JSON bytes | Initial combined events | SHA-256 |
| --- | ---: | ---: | --- |
| P0 | 14,300,075 | 46,719 | `bdecb2495489d064e9c84fa5aeab0a34c6053beff170b5099d393a79f19e4077` |
| Pcash5 | 14,301,067 | 46,722 | `00b00cafcff8d8fcdb749e19c556b324fede0bc07c1d1dc917f0439e381c36ea` |
| Pnew5 | 26,777,753 | 81,760 | `5a2230006ba16798b9ea2758637d4fccbfff00101b4bfb7bb755d03a3a6a9616` |
| Pcash10 | 14,301,067 | 46,722 | `c101ea520a98729e05285acc273b9aa3b1a65be5bde93a1e72c6a745193452b1` |
| Pnew10 | 26,777,753 | 81,760 | `a3ee2022c999bea0e0703830d10b0cb8399ac1ca7b0de148b7a4fa0e1a99db6a` |

All requests retain 48 reviewed native anchor rows, the same original market
facts and qualified FX references, one continuous account, finite reserve
conversion and mark-to-market without forced flattening. They are retrospective
shared-capital controls, not a new independent or causal deployment study.
The normal public runtime must regenerate and match these exact identities.

Funding has 2,191 entitlement events and 2,191 payment events at exact source
clocks. Initial events do not include every subsequently generated scheduler,
order, report or account-feedback node. They are not snapshot or fill counts.

Each Pnew arm retains 17,519 opening observations, 17,518 completed ranges,
one configuration and 495 active signals. Twenty-three transition opens are
neutral; the terminal range available after closing is excluded. The maximum
decimal distance transport error is 5e-17, within the declared 1e-16 grid.
The complete 495-row distance table is retained losslessly, not summarized away.
Pnew5/Pnew10 share only identical immutable witness bytes, never mutable state.

## What Blocks Long Execution

The independent [emitter review](JOINT_LONG_EMITTER_CAPACITY_REVIEW.md) and
[archive review](JOINT_LONG_ARCHIVE_CAPACITY_REVIEW.md) distinguish proved
constraints from forecasts:

* Root JSON currently retains both histories' per-snapshot issue lists. Even
  empty rows alone exceed the 256 KiB global header at 8,739 snapshots. The
  five input-derived lower counts are already greater; compression or a larger
  aggregate allowance cannot fix this decoded-header constraint.
* Native observation V2 separately limits snapshots to 200,000 and cells to
  2,000,000. Initial events alone do not prove the generated run fits these
  limits. A tighter source upper or a separately versioned budget is required.
* Under the permitted joint layout and current V2 budgets, two full histories
  may occupy up to 233,600,064 primitive bytes, before other outputs. That
  exceeds the current 192 MiB store bound. This is a layout upper, not a
  prediction that a particular account attains it.
* Chunk size does not bound whole-process RSS: native ownership, public
  snapshots, cold reconstruction and audit expansion have separate lifetimes.

Next implement and qualify an explicit lossless storage successor and settle
the emitter/resource admission. Keep existing V1/defaults, individual packet
caps, full fields, financial semantics and clocks unchanged. Do not drop audit,
shorten the horizon, reset the account or launch into the known header blocker.
No particular larger aggregate cap is certified by this report.

## Retained Stops And Preparation Cost

Lane 01 retained 17 PASS/1 FAIL: the new census omitted the existing observation
horizon check. The actual financial boundary already validates that horizon;
the repair added its explicit invocation to the source-only census.

Lanes 02/03 stopped at their 180-second preparation guards after saving P0 and
then Pcash5. Those authenticated inputs were reused, not reconstructed. All
original receipts, partial progress and costs remain. The final fixed producer
uses a qualified source import/I/O boundary rather than per-call profiling;
this boundary is not an arbitrary-user-code or financial-execution guard.

Canonical hashing avoids recursive dataclass copies and preserves the old JSON
recipe byte-for-byte. Its C encoder can emit a whole string; no claim of bounded
streaming memory is made. The final producer completed in 54.696362082 seconds,
peak owned RSS 249,384,960 bytes. This is source preparation, not engine speedup.
All eight guarded commands including failures total **440.601013015 seconds**.
The current 27 tests are a fresh population; historical passing cohorts are
not added as extra independent experiments.

## Custody And Cleanup

Authoritative result:
`.maturin/q121-16-6/attempt-001/joint-long-inputs-04/result.json`.
Request rows, immutable input blobs, test/JUnit/logs, source pins and failed
predecessors remain in `joint-long-inputs-01` through `04`.

All four host cleanup receipts PASS, checking 172 PIDs and up to 1,733 protected
files. Only empty registered pytest scratch directories were removed; no files,
data, distributions, environment or evidence were deleted. Observed disk changes
were 0, -4,096, 0 and 0 bytes, not a claimed space saving. Final combined retained
was 3,260,416 bytes / 16 MiB, empty scratch parents 16,384 bytes, disk free
9,847,103,488 bytes. Historical costs and the 21:36 UTC deadline are not reset.
No network, build, finance, CI or release occurred in this package.
