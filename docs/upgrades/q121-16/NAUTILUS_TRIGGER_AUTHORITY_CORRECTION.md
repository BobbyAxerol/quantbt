# Working-trigger hypothesis correction

The two admitted original public accounts completed. Their literal fill,
quantity, fee, NAV and completed-outcome checks passed before the harness then
incorrectly required an ACK_UPDATED. Actual policy repricing uses cancel/replace,
so that ACK requirement was false. It is not evidence of a financial bug.
Keep both original returns and FAIL records; correct the oracle cold without
replaying either successful account. Source long tighten/loosen slots are
consumed and are not admitted for replay on the successor.

`architecture-01` was queued while the pure worker still held the serial
runtime lock. It was refused before spawning a child; its FAIL/debit remain.
Requeue only that unexecuted architecture command as `architecture-02` after
the pure worker exits. No financial or build work overlapped or is retried.

Pure deliberately changed-native-trigger cases expose the dependency on a
historical command, but do not prove that the current policy path reaches
such a mismatch. The source change is defensive native-authority hardening,
not a demonstrated repair of historical policy results. Accept either actual
modify ACK or cancel/replace ACK plus the new accepted native order. Preserve
the original predicted defect and record its refutation, rather than relabel
the old financial returns as failures or inflate bug counts.

Remaining actual roster is source short loosen/tighten and the two distinct
installed doubled-price controls: four new accounts, six total for this lane.
The two originals are read cold on current source/installed targets. All other
admission resource, original-capture, source/artifact/custody and broader OPEN
requirements are unchanged. No successful financial replay is authorized.
