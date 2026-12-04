# Native Event Executed Outcomes: Source Qualification

19 November 2026 UTC. Baseline `e6dedf9`. This is a bounded P0--P3 / EXM-04--05
implementation result, not whole-phase, installed-endpoint or release acceptance.
See the [contract](EVENT_OUTCOMES_CONTRACT.md),
[admission](EVENT_OUTCOMES_ADMISSION.md) and
[machine index](event_outcomes_source_result.json).

## What Changed

The existing Rust `FullSession` optionally records actual accepted fill,
average-cost realized PnL, fee, funding and non-fill liquidation facts. It uses
the existing position accounting helper. It does not run a second account,
re-match prices in Python, change order admission or alter economic policy.

An immutable typed source joins these facts to the completed public result.
The shared position-episode reducer groups scale-ins and partial TP exits until
flat; reversal closes one episode and opens another, splitting the actual fee
by quantities. Official reporting can then calculate win rate from **net PnL
of closed position episodes**, not profitable bars, requested signals, or the
number of partial fills. Remaining open exposure/costs are retained separately.
Mode4/5 objectives, Ridge, samplers and metric estimators have not changed.

## Verified Evidence

| Gate | Current Distinct PASS | Scope |
| --- | ---: | --- |
| Python pure/reducer/reporting | 326 | No native import, account or optimizer entry |
| Rust engine library | 697 | Full unfiltered roster, including 20 new outcome controls |
| Rust FFI library | 211 | Full unfiltered roster, including seven new getter/schema controls |
| Architecture and Rust format | PASS | No threshold increase |
| Exact wheel/public financial controls | Not Run | Separate prospective admission required |

Earlier286 Python and697 engine passes are historical versions, not additional
distinct tests. Both compiler invocations and actual binary runs are retained;
compiling integration binaries is not claimed as running those integration tests.
FFI test-only libpython linkage is not a producer wheel build.

The engine witnesses cover long/short wins/losses/break-even, scale-in/partial
exits, reversal, contract multiplier, multiple symbols/open residual, funding
signs/timing, non-fill liquidation, capture off/on financial equality, reset,
abort/retry and passive snapshot lifecycle. Python negatives reject missing or
truncated facts, changed actual fills/account paths, nonfinite values, wrong
source/calendar, corrupted liquidation and unsupported authority.

## Review And Recovery

Independent review found two genuine source defects before first FFI compile:
a no-trade snapshot could acquire another same-length calendar, and changing a
termination reference price could still reach the reconciled disposition.
Both are corrected. Native template identity comes from the actual owner, not
an echoed caller string; the full calendar has an independently checked native
clock signature. Liquidation quantities, price, clock and equity adjustment
must agree with the existing liquidation witness. A fixed cross-language clock
golden passes in Python and Rust. Follow-up read-only review found no further
reproducible issue in its specified scope; that is not a universal proof.

Two failed source commands are retained: collection used a non-package sibling
import, and a padded synthetic fixture omitted its updated calendar signature.
Only fixtures/harness were corrected; producer validation was not relaxed.
No Python financial account, optimizer, old study replay or producer wheel ran.

The first final-custody attempt also stopped before cleanup: two intermediate
admission versions were missing from the source-history archive. Their exact
bytes were reconstructed and matched to sealed hashes, with no invented
historical file metadata. The operational FAIL is retained and conservatively
charged at its full240-second guard; it is not changed into a PASS. A second
custody stop identified one missing baseline `native_event.py` version, recovered
from HEAD only after matching the protected hash. Its180-second guard is also
charged. A full preflight then verified43,007 used command pins and all protected
history before cleanup. The bounded custody-only source allowance is explicit
in the admission; economics, tests and output caps are unchanged.

## Boundaries And Next Step

The new capability is `native_event_executed_outcomes_v1`; ABI/default contracts
remain unchanged. The first reporting authority is full chronological V4,
Rust, memory-audit, linear quote-settled gross-cross/netting execution. Capture
is absent by default on score/compact and limited to16,384 rows when requested.
Old wheels, Python/Numba, partial windows and truncated capture remain explicitly
unavailable, not guessed from account returns. Audit preparation/getter work is
recorded separately; this lane does not establish a performance claim.

Non-fill liquidation reconciles all account economics but is not fabricated
into an executed closing trade. The whole closed-trade report is unavailable
with a reason; preceding profitable closures are not reported as an unbiased
whole-scope sample. Bar labels also do not establish exact intrabar holding times.

The final custody receipt and cleanup result are linked by the machine index.
Only this lane's inactive ignored scratch is eligible for deletion after host
PID/FD/maps checks and two complete protected-file hash passes. Test binaries,
rosters, logs, source preimages and every FAIL remain retained.

Next: prospective native-wheel/public-control admission, then exact installed
artifact qualification. Full P0--P3, Q121-16.7/16.8, remaining WFO/performance/
soak gates and CI/release are still open. This source result does not waive them.
