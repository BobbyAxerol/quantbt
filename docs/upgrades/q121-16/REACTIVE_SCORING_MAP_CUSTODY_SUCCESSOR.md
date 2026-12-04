# Per-Owner Custody Successor

Independent read-only review found a real gap in the new mapping before its
acceptance: aggregate totals were blocked correctly, but a retained calendar
from ERROR/missing reducer/incomplete physical custody could still export a
MEASURED per-account counter. The initial 50 PASS do not cover this gap.

Preserve exact used source/test/harness bytes and all existing evidence. Gate
the new per-account mapping on complete local physical/calendar/reducer
custody and valid original owners. Otherwise export UNAVAILABLE with reason,
retain the raw receipt, and do not claim complete account-unit capture. A
valid terminal failed prefix is still measurable; a planned-but-unstarted
other task must not erase the saved qualified account's local count.

Add negative cases for source ERROR/MISSING/open/errors/missing native receipt,
reducer absence, and absent/incomplete/invalid physical owners. Requalify the
affected new source suite and the existing regression roster; do not count old
PASS again as additional support. Default paths, accounting and native artifacts
stay unchanged. No financial rerun. Existing 600-second/08:00 UTC/resource caps
and all FAIL/cost apply; source/architecture gates precede the cold successor.

Final source review also gates explicit physical capture-error fields even if
another retained receipt is valid, and makes the new dataclass option keyword-
only, matching the already keyword-only builder/accessor contract. These are
covered by additional negative tests; earlier mapping-suite counts are not
added to the final current roster.
