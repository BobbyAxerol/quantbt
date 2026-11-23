# Pre-Runtime Claim Oracle Review

No SDK/account execution has occurred. Preserve the original independent review
and initial seven-golden/42-negative source receipt; these are not native proof.

Three findings are source-confirmed and corrected before sealing/runtime:

- CLAIM-01: planned error prefixes have no terminal valuation, so account_ids,
  account_nav and valid arrays are empty. Exact wallet/position ownership remains
  checked; do not invent terminal NAV from the retained prior risk snapshot.
- CLAIM-03: compare ordered atomic operation blocks; only bucket rows within
  one operation may be permuted. A global posting sort hides causal reordering.
- CLAIM-04: successful controls require COMPLETE and their declared outstanding
  lifecycle, not merely expected numeric fields. Partial remains INCOMPLETE.

CLAIM-02 is **not reproduced**: both actual initial files parse as strict JSON,
end with byte0a, and AST literal value is the one-character newline. No newline
code correction is justified. Add explicit parse/readback checks and retain
this counterevidence instead of silently treating the finding as a real bug.

The reviewer disclosed a discovery search with41,020,764eligible bytes, above
its32MiBread allowance; actual read bytes were not metered. This operational
gate remains NOT_CERTIFIED_READ_BUDGET_DEVIATION, not retrospective PASS.
Preserve the review/resource error and charge it within booked reviewer work.
Follow-up is restricted to exact changed files/goldens/review,1MiBread/15scommands;
no further broad discovery, SDK/native/account/build/network work. This recorded
operational exception does not waive any financial/source/output correctness
gate. All lane limits/deadline and exact short runtime roster remain unchanged.

The first expanded pure test stopped on an undefined loop-local `g` in its new
valuation-roster negative. Original source hash/error/cost are retained. Bind
the registered golden inside that loop and qualify the source again; no account,
SDK/native import, receipt or financial outcome existed. An early progress
message saying59PASS was corrected immediately; only actual final receipts count.
