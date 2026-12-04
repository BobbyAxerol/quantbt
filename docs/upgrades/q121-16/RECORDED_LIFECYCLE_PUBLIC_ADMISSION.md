# Recorded Lifecycle, Callback And Partial-Result Public Admission

21 November 2026, baseline `0ce770c`. Previous goal turn PROGRESS: reproduced /
fixed financial feedback custody,67fresh source/cold nodes and local commit.
Continue approved P2/P3/16.7 under the [completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3) and detailed
guide [13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13),
[40](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-40),
[41](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-41),
[42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-42).

## Prospective Scope And Exact Artifact

At most16once-only TINY_DOMAIN public financial requests. Fourteen planned
lifecycle/callback/error controls plus two position long/short witnesses cover
the existing V2product types, not a new capability or research tournament.
Recommendation registered before outcomes under the continuing auto-approval.
No old completed account, optimizer/study, native build, JIT, network, CI or
release/default promotion. Native wheel91e5aa789fb252cb53b21781c83ebfc00075f1e34e54be629493728476635554
must be fresh-staged, RECORD/ELF/origin/capability verified; old staging was
removed. Current source, artifact and exact requests are sealed after all writers.
Source/oracle/negative/output gates and architecture precede actual execution.

Common quote capital20,000, spot base0, quantum/tick/lot/multiplier1, actual
quote fee1per fill, funding off. Valuation quoteFX1/baseFX100 and position mark100
are explicit synthetic references, maximum age1,000ns. GTC entry order100,
command base1000; generated placement ordinals determine child IDs, not output
guessing. Fill-OCO and profile cancel latency5ns in race controls; native-local
generated commands explicitly bypass that latency. Modeled commands /
caller-recorded fills, not authenticated venue or queue realism.

Clocks below are `(economic, available, received)`. Common entry facts3@100
at(10,11,15),2@110 at(20,21,25); full actual VWAP104, stop94/TP114, target2 /
runner3. Source sequences strictly increase at their ordered source frontier.
L09 retains the identity-preserving cumulative retry: its report/operation IDs
and three clocks repeat, only envelope event/source sequence advances. It is
not another fill, operation, fee or a strictly increasing economic timestamp.

| ID | Locked control and expected outcome |
|---|---|
|L01/L02 |Native/client partial TP/cancel race: TP1@114(40,41,45); stop1@94(60,61,65); late TP1@114(60,64,68); stop2@94(63,67,70). Quote/NAV19,984, base0,6fees. |
|L03 |L01prefix62: quote19,684/base3/NAV19,984,2actual exits; native remaining commitments3, no duplicate demand. |
|L04 |L02prefix65: quote19,797/base2/NAV19,997; actual exits3 but client knows2 until late TP receipt68. Do not compare actor commitments against unseen ledger truth. |
|L05/L06 |Native/client first-fill anchor: first3@100; TP1@110(17,18,19); late parent2@110; TP1@110(40,41,45); stop3@90(40,44,47). Observations110at16/90at30. Frozen anchor100, quota grows1to2, runner3; final19,965/base0/5fees. |
|L07 |Common full entry, stop-limit94/92, observation90at30, no exit fact, horizon40. Quote19,478/base5/NAV19,978; triggered stop child101working5, not a fabricated fill. |
|L08 |Terminal-with-fill entry; cancel requested18/arrival23; second parent fill available21before cancel. No observations/exits; full anchor104 at native21, quote19,478/base5/NAV19,978. |
|L09 |Actual no-op Python callback on saved R02S cumulative financial inputs, plus observational decisions12/22. Same cash19,986/4fees/fills/semantic commands as saved static baseline; generated feedback event IDs need not match. |
|L10 |After exact received Filled entry100/delta3/price100/(10,11,15), buffer cancel9003 then raise distinctive user RuntimeError. Buffer never submitted; partial quote19,699/base3/fee1, NAVnull/INCOMPLETE. |
|L11/L12 |After that same delivered fill, otherwise-valid buy1/limit100 command-order9001IOC or9002GTCpost-only. Native recorded-policy preflight rejects before new staging/reserves; preserve original ValueError and partial19,699/base3/fee1, NAVnull. |
|L13 |No-op feedback, first quantity-changing report has no actual operation. Native rejects; partial total quote20,000/base0/0fees, NAVnull; existing parent reservation is not free cash. |
|L14 |Valid first3, second incremental report delta2 but operation claims+3. Native quantity mismatch rolls back only that event, preserving quote19,699/base3/fee1 and no activation/second fill, NAVnull. |
|L15/L16 |Position long/short counterparts with actual3+2entry, TP2thenstop3,4quote fees: both final wallet/NAV19,986/flat. Long sells2@114/3@94; short buys2@94/3@114. Before exits wallet19,998, basis104; mark100 gives longNAV19,978/shortNAV20,018. Gross risk IM10%/MM0.5%, finite explicit collateral profile, no funding. |

All six feedback requests add explicit observational decisions12and22 before
either execution is client-received. At12client base knowledge must stay0
despite entry availability11; at22it must stay3until second receipt25. This is
a preregistered callback-observation change, not bit-identical request parity;
financial facts/policy/account are unchanged. One documentation patch was
rejected atomically for a stale context before this correction, no mutation.

Independent read-only review before accounts found the original fixture assumed
native cancel latency5. Native-local commands actually cancel at once. Corrected
economic times prospectively, before sealing/tests/accounts, while keeping all
prices/amounts/available/received times and literal cash expectations unchanged.
L01/L02 observations120at30/90at50: late TP economic60 precedes native cancel61,
despite its report availability64; final stop economic63 precedes native cancel64,
despite report availability67. L05/L06 final stop economic40 precedes native
cancel41, despite report availability44. Boundary eligibility uses economic time,
not report arrival. Native L03 commitment3 is remaining stop2 plus replacement
stop1 after TP cancellation, not a still-live canceled TP. The client locus has
its own later receipt/cancel windows. Never change expected
amounts, soften guards or retry an account to obtain a desirable trace.

## Complete Capture And Meaning

Use the actual public event_driven orders/strategy routes and original native
owner class. A capture-only wrapper at the adapter boundary saves the complete
raw return before adaptation/assertions; it delegates once and cannot add fills.
Debit each financial invocation before construction. Save every callback's full
readonly received observation before inspecting it, bounded at64callbacks/run;
any excess is retained as failure, not silently discarded. Check exact fill
identity/masks/clocks to trigger L10--L12, not acknowledgement counts. Test snapshot
immutability after owner close and semantic callback/static financial parity.

On expected failures preserve original exception, complete actual native partial,
all attributes/traceback and money journals before assertions. INCOMPLETE NAV
stays null; do not synthesize a valuation/return or force flatten/cancel. Unknown
failure retains evidence and stops. Native quantities, postings, fee totals,
child lineage, pending commitments and actual-versus-known views must reconcile.
Closed-action metrics remain unavailable without authoritative action completion.

Actual-output admission, not a universal static bound: native256arrays /
256KiBheader/4MiBpacket; financial JSON256KiB/public2MiB. Full failure custody,
no field dropping or truncation. Error partial duplication must fit the same
packet caps. Positional/callback witnesses do not certify attached venue rules,
Close-All, live reconnect, whole-WFO economics or all asynchronous action closure.

## Resources And Closure

New hard stop21November22:30UTC. One worker/numeric thread, sourceRSS512MiB /
native2GiB; RAMavailable>=512MiB, scratch128MiB, retained128MiB+8MiBpublication,
disk>=5GiB+264MiBwholepeak and>=10,000inodes. Commands<=3,120seconds including
source subtotal<=600; metadata120/host custody360 within3,600seconds all-cost.
Short account<=120seconds, other guarded command<=180seconds. Prior tiny
controls took about5seconds each, a forecast only, not a speedup/ETA promise.
Opening free disk11.76GB/5.84millioninodes; no data download/environment rebuild.

Only disposable inventory: new `recorded-lifecycle-public-01/scratch` containing
fresh native staging and synthetic pytest data. Retain wheel, all complete raw /
public/error/context packets, immutable inputs, FAILs and private/scientific data.
Genuine nine current document images before edits; two host PID/FD/maps and
inherited hash passes, exact inactive cleanup, receipt and local commit. Any
source/fixture/cold recovery is diagnosed and registered before unused controls
proceed; never rerun completed accounts or renew expired grants silently.
P2/async actions/R04/R05/16.7/16.8remain mandatory, no CI/release.

## L01 Cold Diagnosis Before Continuation

First actual account returned COMPLETE/NAV19,984 and was fully captured before
the oracle stopped on CurrencyShortfall(account0,base1). Preserve FAIL and the
one invocation; no account retry. Prospectively admit one source/cold diagnostic
of the saved packet: wallet buckets/postings, orders/commands/reports, algorithm
commitments and reservations. No SDK/native import or account; within existing
source600/allcost3600seconds and caps. Distinguish recorded authoritative fills
from resource discrepancies; do not waive the risk check or claim clean risk.
Only after the source and money explanation is established may unused controls
continue or a narrowly registered oracle/source successor be implemented.
The diagnostic's broad optional object inventory was not JSON-serializable;
retain that instrumentation FAIL and rerun only the cold diagnostic without
that optional inventory. All original full raw fields remain in the packet;
required cash/postings/order/algorithm tables are not dropped or modified.
The first diagnostic left a partial create-only JSON, so the second diagnostic
correctly refused to overwrite it. Retain both FAILs/partial file. A unique
successor output is encoded fully before create-only publication; no account
or packet changes, same cumulative budget.

### Explained Recorded-Fact Discrepancy, Not Clean-Risk Promotion

Cold money/source reconciliation establishes L01: canceled TP reservation is
reallocated to replacement stop103 at61; authoritative late TP economic60 /
available64 therefore moves available base0to-1 while reserved3 still exists.
Total physical base remains2, then cancellations free it and final stop closes
exactly2; terminal buckets all0, quote/NAV19,984. RecordedFact admission retains
the real fill and cumulative CurrencyShortfall(base1); task safely stops with
KNOWN_PROTECTION_CORRECTION_EXCESS / known status Incomplete. This is not a
margin-gate bypass, extra physical sell, valid synthetic policy success or new
execution bug requiring a ledger rewrite. Original risk-clean assumption FAIL
remains. Cold successor checks this exact discrepancy, -1 posting, full money /
fill clocks and safety stop; missing/extra warnings or wrong stop must fail.
No rerun L01. Native L05 has the analogous source-derived -3 reservation-race
expectation registered BEFORE its first execution; other controls still require
no discrepancies. Native/client money parity does not imply policy/risk parity.
New oracle tests, source identities and cold L01 audit must PASS before unused
15 controls continue. Financial input/runtime/Rust/wheel unchanged; same caps.
Cold recovery passed all financial checks but receipt construction collided on
`status` (financial status versus qualification status). Preserve FAIL; rename
only the oracle output field to `account_status`, add receipt composition assert,
requalify cold tests and publish recovery without rerunning L01. This metadata
fix also prevents the same collision in unused controls; no financial changes.

## L09 Instrumentation Successor Before Unused Callback Controls

L02--L08 PASS; L05 independently confirmed exact -3 transient warning and safe
policy stop. L09 returned a preserved original FileExistsError with actual
partial after the second callback: the harness tried to overwrite create-only
contexts.json. Keep that account/output/contexts/FAIL UNCERTIFIED for no-op
completion, not economic failure. No completed account is rerun. Replace only
the callback index publisher with immutable contexts-index-NNN.json per
delivery, add a two-delivery regression and cold reader of the latest complete
index. Raw contexts remain unchanged/full; original source archived before edit.

Prospectively admit exactly one L09S replacement with identical financial facts /
recipe. Max owners/invocations17 (16qualified controls plus1instrumentation abort),
same wall/commands/source/output/RSS/scratch/retained/disk caps; no other retry.
Case roster replaces L09 with L09S, retains original L09 folder and old plan.
Requalify typed roster/oracle/ownership, fresh zero-account surface and input
identity for all eight completed accounts before L09S and seven unused controls.
This is a bounded interrupted-control replacement, not exact owner recovery or
clean risk/policy promotion. Production/Rust/accounting unchanged.
Pure roster caught one stale test-ID branch treating L09S as the latency5
controls, despite its preserved baseline latency0. Fix that test only to include
both original/successor IDs, keep 8PASS/FAIL and requalify the changed parameter
function plus remaining nodes within the same source600second cap; no account.
The added cold callback fixture initially mislabeled SimpleNamespace as actual
native output; codec correctly rejected it (18PASS/FAIL kept). Fix fixture
provenance to synthetic_test without weakening the encoder; add a cold audit of
the real aborted L09 packet and both retained contexts. Surface-s1 was launched
prematurely after that pure FAIL; it performed only constructor/identity checks,
zero accounts. Preserve receipt, do not count it as overriding failed gates;
tighten driver surface/control admission to require current pure+oracle+
architecture PASS. Existing requests/artifact identity unchanged; reuse that
metadata witness only after current source gates pass. No finance after FAIL.
All sixteen required controls have now returned and passed individual money /
actor/error checks (17invocations including interrupted L09). Before aggregate
cold comparison, normalize in-memory tuple rows to the saved JSON list shape;
this is representation only, not altered fills. Add actual L09S/static cold
parity test; requalify oracle then aggregate cold. No financial rerun or changes.
