# Callback bar-input continuation and retention correctness

Lane32 continues the [complete objective](GENERAL_COMPLETION_REQUIREMENTS.md)
under its [admission](BAR_CONTROLLER_CONTINUATION_ADMISSION.md) and
[ADR32](../../adr/ADR-Q121-032-callback-bar-continuation.md). Qualification is
governed by [machine evidence](bar_controller_continuation_result.json) and the
private `bar-controller-continuation-32/exit-custody.json`; until terminal custody
these changes are in progress. The whole outcome/restore/native margin/partial/
async/FX/hedge program is not complete. No CI/release/default promotion.

The existing RustReactiveSessionAdapter now has explicit `begin_bar_inputs`,
`append_bar_inputs`, `bar_input_status` and `finalize_bar_inputs`. Use its existing
constructor with a full prepared source starting at0, V4/V5 chronology and
`capture_executed_outcomes=False`; pass `BarInputPolicyV1` before its first bar.
Append an existing `PreparedMarket` (for example `preparation.prepared.market`)
and its complete chronology, with the expected input generation. The prefix,
symbols, path, capacity and constructor economics must remain exact.

Input preparation allocates immutable market views and retained paths before
native admission. Published native columns and the receipt must agree before
the Python view changes. Pending orders, source-command identities, inventory,
protection and cumulative costs remain in the same account. Latest exact retry
does not duplicate work/admissions. Native pre-admission refusal preserves the
previous callback view; a post-admission projection error retains the receipt
and poisons the owner. No admission executes a financial bar.

Common result projection now uses the current owner market and refuses an
unprocessed suffix, avoiding synthetic zero-equity rows. Metadata records native
input identities/generations/work and input finalization. A finalized input may
still contain open inventory; neither flatness nor an exhausted chunk establishes
action completion. Fixed-tape automatic outcome/ambiguity identities cannot be
silently rebound to appended input. These streams explicitly withhold automatic
closed-outcome certification.

An actual defect was found in capacity liquidation without outcome capture:
FullSession correctly committed a partial reduction and emitted
`trigger_fill_count=None`; Python's live decoder required an integer and stopped
after the committed native boundary. The decoder now preserves the optional
count. Automatic outcome validation still refuses a missing original prefix
count. Independent accounting requires the complete ledger to match the observed
native fill total, validates its forced suffix and fees/writeoff, and reports its
separate population authority. Missing source knowledge is never replaced by0.
All540native inputs remain exact; this repair changes no native fill/account kernel.

The fixed callback controls cover pending limit fills across two admissions,
funding, cancellation of an unfilled remainder, owned TP rights under OHLC/OLHC,
capacity liquidation through a negative-equity residual, finalized open V5 and
two-symbol V5 with distinct multipliers/lot/fee rules and short funding credit.
Their complete actual native boundaries are saved before money assertions.
Seven successful logical accounts per source/wheel/sdist target contain29steps/
16original fills;21successful accounts contain87steps/48fills. Including two
failed partial originals, actual work is23constructors/92steps/51fills. No
financial account is replayed to repair a reader, capture or package.

Literal money controls include:

| Control | Independent expected result |
|---|---|
|Partial limit + funding|1@100,1@90,−2@120; gross50, fees4.3, funding1.1, equity1044.6|
|Canceled remainder|1@100,−1@120; fees2.2, equity1017.8; canceled entry never returns|
|Owned TP / OHLC|95entry cannot reuse earlier110; next open105exit, net8|
|Owned TP / OLHC|95entry then104.5exit on the later path, net7.505|
|Residual liquidation|first exit1620/19, then70 and60; funding6.2, fees12.257894736842106; flat-only writeoff63.194736842105264|
|V5 finalized open|one entry, equity999 and position1; no synthetic exit/action completion|
|Two-symbol V5|short2contracts with multiplier2 at50, cover30; gross80, fees6.4, funding−1.6, equity1075.2|

Retain all original FAILs. The first funded harness failed after2steps/1fill at
report construction; the successor completed5steps/3fills before a reader import
error and is qualified by cold-only readback. Two subsequent zero-account reader
errors are retained. The original liquidation failure has all3native typed steps/
2known fills, but lacks its post-failure owner checkpoint and terminal return;
decoding its saved boundary does not invent those missing artifacts. A separately
admitted failed-account successor qualifies the repair. Original source/ELF bytes
and all old missing Rust boundaries remain preserved.

Source and installed gates must reconcile the current746core with retained
native16c,3,069strict-pure tests per target, every returned root/chunk/terminal
book and checkpoint inspection, exact wheel/sdist rebuild and two-read cleanup.
See the machine result for final gate/hash/count authority.

The ordinary29public pair remains named by its earlier certificate. This is a
qualified opt-in controller candidate, not a general endpoint/default promotion.
Nonzero callback source windows, durable complete Python/controller/alpha
restoration, stream automatic outcomes and general action/lineage/margin/partial/
async/FX/hedge compositions remain required. Nautilus remains opt-in owned stop;
OHLC/OLHC remain declared simulated paths. Ordinary portfolio close-target and
frozen legacy remain distinct. The complete goal stays active.
