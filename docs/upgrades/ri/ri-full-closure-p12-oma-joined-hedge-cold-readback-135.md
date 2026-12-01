# RI Phase 5/12 — OMA cold hedge and client receipt readback

RI authenticates OMA `62c44d8b83fe8499450f9d1d6d4c5f354ac6eb49` on its
approved `e1842fa3db298be0bd66700a4f2263d7ae8a71b7` artifacts. Both fee currencies
are checked at restore cutoffs 23 and 24 on source and both
installed roles. All 12 checkpoint digests, ordered receipts
and retained final and prefix facts are verified. Each matched
same-owner control has three inherited fills and one subsequent
replacement fill. Changing booked funding is refused as an
existing external-event mutation.

At client cutoff 26 there are two distinct callbacks. The
funding report has original posting/availability 23 and receipt
26, and the cancellation has original effect/availability 24
and receipt 26. The report identities deduplicate cumulative
views. Known quote increases once by 20,000 counts under both
fee profiles.

The separate one-shot route differs at the absolute terminal
ordinal of three orders. The order IDs, relative terminal
order, other order fields, cash, position, fees and funding match.
The prefix at 24 already carries the hedge cancel ordinal
difference. RI's first read expected the cutoff-23 prefix
for both cuts. The corrected verifier keeps the exact differences
and retains this failure and the three original OMA nonpasses.

This qualifies the named same-owner restore for the joined
synthetic case. Q121 owns the distinct terminal-owner import
and OMA owns its feedback profile. RI-05 account/observer
authority, broader venue evidence and independent review stay
open. Cleanup rechecks 119 pins with zero scratch or new
financial executions.
[Machine receipt](ri-full-closure-p12-oma-joined-hedge-cold-readback-135.json) ·
[Original joined hedge readback](ri-full-closure-p12-oma-joined-hedge-readback-134.md) ·
[Q121 distinct-owner handoff](ri-full-closure-p01-handoff-modeled-terminal-owner-receipts-135.md)
