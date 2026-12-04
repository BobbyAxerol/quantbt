# Pending-Cancel Cold Oracle Recovery Proposal

Status: **PROPOSED_NOT_APPROVED_NOT_RUN**. Q121-16.4 remains open.
See [saved facts and source analysis](STAGE3_SHARED_CLOCK_REPORT.md).

## Recommended Narrow Change

Repair only the research cold oracle and lifecycle consumer: a fill's latest
command may be the registered cancel of that same original order while its
economic execution is strictly after cancel request and before cancel effect.
Require exact submitted command ID/action/parent/masks, original task/order/
revision/account/symbol/side, native command request clock and registered latency.
No arbitrary foreign/cross-order ID, future/effective/retroactive cancel, amend,
changed amount, missing provenance or new tolerance may be accepted. Original
place-command fill checks remain strict. Explicit cancel responses must be
filtered by response kind, not confused with a late fill carrying that command.

Add positive saved/handwritten witnesses and negative one-field corruptions,
then rerun full independent snapshot/wallet/posting/FX/fee/interest/reservation
and received-policy/command/lifecycle checks on the retained financial packet.
No raw facts are rewritten, no result is synthesized, no financial account is
rerun, no core/Rust/wheel/request/recipe/economics changes and no rebuild.

## Continuation If Approved

Preserve the original financial/owner FAIL and all source/input/packet hashes.
Bind any new passing cold successor to the exact failed packet/receipt and new
oracle source, with an explicit owner recovery authority; never rewrite FAIL to
PASS or bypass a different error. Refresh current-source pure/preflight/native
identity gates after registered cleanup/restoration if necessary.

Only when all gates PASS: execute **one** as-yet-unrun adverse/generic account,
with the identical corrected request and wheel; compare complete outputs with
the independently recertified family account. Cumulative Stage3 remains maximum
10, all previous9intents stay spent. Count all old/new work within the original
600s/2GiB/64MiB/128MiBbudget; no reset/automatic retry, finance on new failure,
HTTP/build/optimizer/service action, CI/push/release or16.5. If budget/resource
admission cannot hold, report rather than silently increase it.
