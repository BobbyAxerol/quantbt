# Algorithms V1

Author-only Q121-10 policy state. This module does not match orders, post fees,
read accounts, infer venue rules, manufacture fills, or claim test execution.

## Integration Contract

- `AlgorithmStateV1` and all public specs derive `Clone + Debug + PartialEq`.
  `new`, `on_report`, `on_observation`, `decide`, and
  `initialize_submit_latency` return the existing `FinancialResult`.
  `spec()` borrows the spec; `output()` returns `AlgorithmOutputV1` by value.
  `set_audit(bool)` controls trace construction only and returns `()`.
- MAIN filters reports and observations by actor availability. Client reports
  with unknown quantities are withheld in full. Supplied report snapshots must
  be canonical, quantity-complete and actor-approved, not audit absolutes copied
  into a received view. Received catch-up is allowed: `(available_at, report_id)`
  is the canonical publisher snapshot ordering, not receipt ordering. Report IDs
  have immutable contents; exact retries are no-ops and conflicts fail closed.
- MAIN schedules Decision at `starts_at`, Refresh at `submit_at`, and initial
  native Arrival at `min(submit_at + submit_latency_ns, deadline_at)` for BBO,
  chase or reference-priced slicing.
  Call `initialize_submit_latency` before the first input, even for zero delay.
  Arrival emits at or after that frontier using MAIN's physical as-of book, and
  sets `arrival_resolved=true`. MAIN stages these commands without additional
  submit latency. Other native commands are modeled local actions; client
  commands retain normal submit/cancel/amend latency. Arrival is native-only.
- Every decision stages a clone of bounded policy state and commits only on
  success. MAIN calls `decide` on its own candidate clone, stages commands and
  the returned timer in one clock batch, then installs that candidate. It never
  clones or rolls back a financial account on behalf of this controller.
- MAIN wakes on delivered canonical reports, selected price observations and
  returned timers. Native loops do not require per-market Python callbacks.
  A report becoming known evaluates the latest already-known selected price at
  the current frontier. The trace retains the old observation timestamp and the
  current evaluation/activation/trigger timestamp separately.
- MAIN guards task/order/command collisions over the closed reserved ranges.
  Order IDs are `template.order_id + zero_based_child_ordinal`; command IDs are
  `command_id_base + zero_based_action_ordinal`. Preflight reserves both ranges
  through `base + maximum_actions` within `i64::MAX`. Time is signed UTC ns,
  with an at-most `1e18` ns lifetime. At least two actions are required; chase
  attempts include initial submission and are at most `maximum_actions - 1`.

## Policy Semantics

BBO uses one-based price ranks, excluding zero-size tombstones before ranking.
Invalid/stale positive levels retain their rank and cannot reveal a qualified
tail. Only source displayed quantity is read; consumption overlays never leak
into reference selection. Offsets and prices are price-encoding counts, with
buy limits rounded down and sell limits up to the effective grid. Missing/stale
selected depth stops with an explicit incomplete reason. Arithmetic/structural
errors return `FinancialResult::Err` without mutating policy state.

Bracket prices and TP trigger/limit prices are absolute encoding counts. Partial,
full, and parent-terminal-with-fill activation are explicit. Activation creates
virtual guards, not orders or reservations. Actual entry lots alone determine
eligible protection; ordered split-TP quotas are capped by actual entry lots.
Exit orders are reduce-only and use GTD at the parent deadline. Triggering never
means filling. Exit fills, working orders, submit-pending and cancel-pending
orders share one lot ceiling; there is no simultaneous stop/TP shared reserve.

Fill-OCO cancels siblings only after actual exit fills. A stop trigger does not
cancel TPs before a fill: if TPs hold all eligible lots the stop remains waiting.
`pending_protection_lots` exposes the triggered stop quantity not committed to
stop children, including lots still held by TPs. Partial stop fills cancel TPs;
partial TP fills cancel working stops but retain residual virtual protection.
Trigger-OCO is a distinct generic modeled profile, not a venue claim. Residual
protection re-arms with a trace revision after winning TP execution/terminal
knowledge and actual stop cancellation reconciliation. Actual pending sibling
commitments remain reserved through every such transition. Entry remainder is
canceled on a stop trigger, without claiming to flatten any account inventory.

Trailing reads only ordered selected Last/Mark/Index observations. Activation
is an absolute favorable price threshold. Tick distance is an encoding-count
distance; PPM distance rounds upward to encoding counts. The previous stop is
tested before updating the favorable extreme. A stop-limit offset is adverse
from the latched trigger stop; a gap can leave an emitted limit unfilled. No
OHLC path, missing feed, fill price, financial history or account state is made
up by the controller.

Chase waits for canonical effective amendment knowledge; rejected amendments
retain accepted price/revision and demand. It declares cadence, distance from
the first resolved price and bounded attempts. No implicit market escalation.
Visible slicing has one live child, including submit/cancel-pending children.
Cancel acceptance, not cancel submission, releases its remaining budget. Fixed
sizes are default; explicit seeds use the documented wrapping LCG and inclusive
modulo size range. TWAP is start-anchored and skips missed slots without bursts;
non-TWAP cadence is measured from the last actual release. Below-minimum dust
is explicitly incomplete. Quote children keep their original demand mode and
canonical spent `filled_count`; actual fill lots remain a separate dimension.
The controller never derives native notional or fees from prices/lots.

## Output And Bounds

Output is `ActorKnown` even for native publication state. It is not a financial
completion certificate. MAIN may attach authoritative cold-owner actual totals
without replaying finances. Parent working/pending/unreleased/terminal buckets
are disjoint original-demand units; protective quantities are separate lots.
Deadline expiry cancels each eligible child once, retains pending commitments,
and returns incomplete without forced-flat account action. Cancel rejection or
authoritative correction excess is preserved and disclosed, never erased.

Actions and command/child journals are at most `maximum_actions <= 4096`.
Discretionary actions reserve one terminal cancel per uncanceled live child.
Reports are retained up to `min(16 * maximum_actions, 65536)` with at most 16
fee rows each; capacity failures are explicit, not evictions of retry identity.
Trace retains a tail of at most `8 * maximum_actions + 32` rows. `trace_dropped`
and `audit_enabled` disclose truncation/suppression; a dropped trace is not full
audit evidence. Non-audit mode constructs no trace rows or command trace clones.

The pure exact tests in `tests.rs` are source only until MAIN executes them.
No build, import, network call, test execution or commit is authorized here.
