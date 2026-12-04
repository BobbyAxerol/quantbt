# Native Campaign Action Source Qualification

21 November 2026; baseline `ea72aaf`. Continuing approved P0--P3/EXM04--05
within Q121-16.7. This is source qualification, not native artifact, whole-phase
or release acceptance. [Admission](INTRABAR_ACTION_SOURCE_ADMISSION.md),
[contract](../../contracts/intrabar_action_outcomes.md),
[index](intrabar_action_source_result.json) and
[cleanup](../../maintenance/Q121_16_7_INTRABAR_ACTION_SOURCE_CLEANUP.md).
The index is complete only with its referenced final custody receipt.

## Implementation

The existing native intrabar owner now records passive uint64 campaign IDs
alongside existing executed-outcome facts. Actual fill IDs, all three funding
sites, flat funding and non-trading writeoffs are covered in source. Only
`intrabar_multi_tp_v1` audit exports the versioned membership sidecar; existing
V1 integer/financial buffers and scalar payload shape stay unchanged by design.
The additional field is8bytes per retained native fact plus a fixed header,
not a measured RSS or performance result.

Immutable Python membership binds the complete source/request/terminal state.
The action producer revalidates current result/fills, requires complete native
coverage, and joins already validated position episodes to the shared action
reducer. It checks native gross/fee/funding/net separately, once-only allocation,
campaign closure and active terminal commitments. It does not simulate prices,
create accounts or subtract slippage twice. Invalid optional sidecars preserve
their full received content and report independently from valid episode metrics.

Official JSON has a supported `closed_action` population; text separately shows
Closed Campaign Actions (Net). Legacy/unsupported output is not relabeled.
`ProducedOutcomesV1` fields, episode meaning and execution defaults are retained.

## Source Evidence

| Gate | Result And Scope |
|---|---|
| Initial source suite |160PASS/1FAIL/58not-run of219collected; original FAIL retained |
| Focused successor |112PASS:59previously unqualified nodes plus53guard tests;160unchanged nodes deselected/reused |
| Distinct source total |272current nodes, not272new reruns |
| Architecture |PASS on the changed source |
| Publication |Four source/cold nodes required by final index; six complete recorded examples, no native execution |
| Rust |Five new tests authored **NOT_RUN**; existing affected Rust tests also require qualification |
| Native/build/accounts/optimizer |0in this source increment |

The initial failure was a source-only harness parent-package attribute missing
during pytest monkeypatch resolution, not a financial bug. Its full JUnit,
receipt and160PASS remain. The [guard successor](INTRABAR_ACTION_SOURCE_GUARD_SUCCESSOR.md)
links exact source reuse and archived guard preimages. Name-first profile
filtering preserves the same prohibited financial/JIT call predicate. The
successor takes8.833225s versus143.418198s for the failed initial command;
these have different selected workloads and are **not** a SDK speedup benchmark.
Architecture takes0.516829s. All command costs, including failures, remain in
the source grant. Actual suites imported no native, optimizer or Numba module
and executed no account/JIT. Source namespaces are not installed public routes.

Tests include actual-fill quantities, long/short, partial TP then stop, open
runner, signed funding, liquidation/account writeoff, multiple/reversal
campaigns, huge uint64 IDs, dtype/header/scope/terminal/closure failures,
immutability/copy/pickle, stale owner binding and once-only cost tampering.
Independent source review's stale-result and optional-sidecar failure cases
were fixed and covered before qualification.

## Readable Numerical Controls

These are **synthetic recorded facts reduced by current source**, not new
native accounts, strategy returns or market evidence. Full JSON/text examples
are retained under the index, without stripping fields.

| Recorded Control | Closed Actions | Net Wins | Net PnL Of Closed Actions | Meaning |
|---|---|---|---|---|
| Long partial TP then stop |1|0|-60.776|A profitable partial TP does not make the whole campaign a win |
| Short partial TP then stop |1|0|-60.824|Same once-only net-cost/population rule for shorts |
| Open campaign with funding |0|0|Not a closed-action payoff|Runner remains open; win rate unavailable |
| Liquidation fill |1|0|-1,140|Actual fill closes action; separate account writeoff is not double-counted |
| Two closed campaigns |2|2|148.74|Distinct native IDs/episode membership; shared costs not duplicated |
| Empty account |0|0|No closed population|Undefined win rate, not a fabricated zero or100% |

These controls explain the reporting population, not whether an alpha is
profitable, robust across regimes or superior to another recipe.

## Compatibility, Custody And Next Gate

Malformed optional action membership must not invalidate otherwise valid
episode accounting. Direct cold calls cannot reuse stale/foreign produced
ledgers. Old wheels lacking the two sidecar keys stay action-unavailable;
the old5860wheel is not qualification of this new Rust source/capability.
Native financial predicate/fill/clock parity is **NOT_EVALUATED** until offline
Rust tests, a new exact default wheel and finite public controls pass.

Exact pre-edit images exist for every changed inherited source and five status
documents. Final publication requires two complete inherited hash passes,
host PID/FD/maps twice, full scratch archive/readback and removal of only exact
ignored inactive scratch. Source, all FAILs, raw/examples, dependencies,
historical artifacts and scientific evidence remain. Cleanup reports actual
free-space change, not a directory-size saving claim.

Remaining work includes native/installed qualification, mirrored short MTP
carried-gap controls, partial-parent/late-fill composition, venue-supported
lifecycle and generic/financial action authority. Whole P0--P3, R04/R05,
Q121-16.7 and16.8 remain open. No CI, push, release or default promotion.
