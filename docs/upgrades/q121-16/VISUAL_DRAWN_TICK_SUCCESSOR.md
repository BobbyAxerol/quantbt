# Drawn-Tick Geometry And Bounded Runtime Continuation

Runtime-01 retains two APF desktop PASS and one mobile geometry FAIL, all
23 constructed Figures' complete published exports, intents and costs. No
financial call occurred. The two successful logical requests must not rerun.

Source review identifies a definite oracle error: `Axis.get_ticklabels()` can
return labels outside the view interval that Matplotlib does not draw. The
pinned `axis.py::_update_ticks()` explicitly returns the ticks actually drawn;
`Axis.draw()` uses that same list. Checking off-view labels as painted text is
not a valid clipping test. Keep all checks for actually drawn text unchanged.
Use the exact pinned draw-list, test visible/hidden labels on fake tick objects,
and retain ignored off-view labels and bboxes in actual-page diagnostics.
The mobile trace will confirm whether those labels explain its particular FAIL;
any remaining drawn-text violation remains a failure, not a tolerance waiver.

Run fresh source-04 with complete affected source tests, page plan and
architecture. Source-03's 82 PASS remain historical; requalify changed geometry.
Prospectively raise only the cumulative synthetic source-Figure allowance from
24 to 40 (22 already constructed, at most16 new; expected38). Keep the original
source hard stop00:30UTC/600 cumulative command seconds, RSS512MiB and all disk/
retained/output caps. This is test instrumentation allowance, not financial work.

Freeze a continuation plan reusing exactly the two unchanged desktop request
results after hashes, source preimages and original input identities reconcile.
The old geometry predicate checked a superset of drawn labels, so its successful
checks imply the corrected subset check; numeric/export/source checks do not
change. Record that implication explicitly; do not relabel the old failed batch
PASS. Only the unqualified mobile and thirteen not-yet-run requests may render.
Expected fresh runtime80 Figures; original23 plus80 =103, within128. No extra
diagnostic Figure is required. Runtime-02 keeps the original runtime-01 hard
deadline and 1,800 cumulative command seconds including failed/cleanup costs.
Maximum24 Figures/four logical requests per batch and8MiB/export remain.

Preserve every FAIL/export/source preimage; fresh gates precede continuation.
No account/native/optimizer/build/network/CI/release or phase transition.
