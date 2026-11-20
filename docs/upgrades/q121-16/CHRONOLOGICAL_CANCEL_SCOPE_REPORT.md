# Native Chronological Cancel Scope Qualification

20November2026UTC,baseline3344025.
**SCOPED_QUALIFIED_WITH_RECONCILED_OPERATIONAL_EXCEPTION / 16.7_AND_16.8_OPEN**.
[Admission](CHRONOLOGICAL_CANCEL_SCOPE_ADMISSION.md),
[machine index](chronological_cancel_scope_result.json),
[cleanup](../../maintenance/Q121_16_7_CHRONOLOGICAL_CANCEL_SCOPE_CLEANUP.md).

## Contract And Corrective Findings

The existing FullSession/request gains immutable creator-index CSR scopes for
tag/prefix/campaign/cycle/level CANCEL_ALL. Existing native filters remain ANDed
with actual live/waiting eligibility. Empty scope matches none;absent scope is
the legacy path. AMEND keeps creator metadata;REPLACE gets its new creator.
The relation is borrowed per dispatch or owned by the immutable typed request,
not persistent mutable account state. API0.4/ABI0.5 and default identities stay.
Old capability rejects before the unsupported dispatch;no Python finance replay.

Independent review/source/actual controls found and corrected:

- Unknown raw creator-1 could alias0 without journal retention. Chronological
  identity now retains the original source independent of journal;unknowns do
  not acquire a known creator's rights. Legacy nonchronological construction stays.
- Scope map allocation preceded the4096-row batch limit. Row/shape admission now
  precedes bounded scope-map work;invalid input leaves the owner unchanged.
- Python callbacks expanded scoped cancellation against a stale snapshot before
  REPLACE. V4 now resolves at dispatch on both owners;V2/V3 expansion is unchanged.
- Typed trace consumption had swapped CANCEL/REPLACE/AMEND completion codes and
  order-ID joins. Native constants1/2/3 and actual packets now drive strict joins.
  This was a consumer defect,not wrong native accounting or permission to edit data.
- Scope-compile rejection now preserves the original exception,owner and all
  unsubmitted commands without publishing partial projection changes.

## Verification

| Gate | Actual evidence |
|---|---|
| Current Python source/regression |1031unique collected/executed PASS,no skip;all eight registered files |
| Runtime harness |22current pure/negative PASS;no native import/account |
| Domain library |76PASS,own unchanged source dependency binding |
| Engine / execution / FFI |760/163/245PASS,full unfiltered library rosters |
| New Rust witnesses |18named scope/tape/retention/reset/future/FFI/budget cases |
| Architecture |PASS,unchanged limits |
| Exact artifact |One default offline0.4.4wheel,RECORD/origin/financial handshake and new capability |
| Current backend accounts |23logical bindings:12unchanged static accounts reused,11successor/untouched calls |
| Prepared accounts |Three original native outputs:tag cold-recovered;empty/absent live release checked |
| Full cold |Six exact Python/Rust static transition pairs,whole retained money and33raw packets |
| Public future metadata |Two more original accounts;three prior money rows/four prior transitions unchanged |

Library tests are not Python account counts. Domain's earlier global Rust hash
differs because engine/FFI changed later;its own crate/workspace inputs are exact.
Core/native source labels1.2.1/0.4.4 are unpublished candidate labels,not PyPI proof.

## Literal Account Results

These four-bar clinical fixtures start1000,leverage2,one-way fee.001,zero funding/
slip,one-unit lots and explicit OHLC clocks. They are not investment studies.

| Scope/control | Terminal equity | Fees | Position | Fills |
|---|---:|---:|---:|---:|
| Tag / metadataNone / AMEND |1004.905 |0.095 |+1 |1 |
| Present empty relation |1014.815 |0.185 |+2 |2 |
| Side AND tag |1009.890 |0.110 |-1 |1 |
| REPLACE changes creator |1016.817 |0.183 |+2 |2 |
| Absent scope,unfiltered prepared |1000.000 |0 |0 |0 |

The failed pre-fix Python replacement callback returned1004.905/.095/+1:
it wrongly canceled the replacement. Its complete original account stays a
red witness. Corrected successor returns1016.817/.183/+2;no failed-account
money was reconstructed or relabeled. Two earlier tag callbacks are historical
after source invalidation;their current successors are separate accounts.

Totals:31executed account attempts,28current qualified logical accounts plus
three superseded callbacks(including the real red witness). Public factories
returned18Rust/10Python owners;three additional prepared native accounts give
21Rust/10Python overall. These role counts are not extra accounts. No completed
optimizer/study replay or model fit occurred. Twelve static accounts were not rerun.

The two suffix cases append the same untouched limit80at source3;only tag
focus/other changes whether it enters the earlier cancel2's compiled relation.
Native pending state,not future relation membership,governs cancellation.
Earlier money/transitions match the original account;future limit stays pending.
This is fixed V4 metadata isolation,not whole learned-WFO causality or alpha edge.

## Failures,Limits And Resources

Seven guarded FAILs stay:two pure-loader issues,one compiler import,real callback
selection,real typed consumer,the cold receipt/bounds glob,and one source-roster
operational failure. Three prelaunch refusals are transcribed and charged. No failed
receipt is edited. The first prepared output passed corrected cold consumption
without finance;its original live runner-release assertion remains unobserved.
The other two same-class controls provide actual release/cache-clear witnesses.

For future-cold I added a preimage archive while the cold guard was live. The
process returned0and all original source bytes were independently verified exact;
only that new archive enlarged the pin roster. The original guard remains FAIL.
A retained fresh reconciliation binds its original result/no-finance/registration
hashes. This is an operational exception,not an original source-guard PASS or a
waiver of financial correctness. Final host/two-hash custody remains mandatory.

Maximum observed public archive38734B;all native domains stay below256arrays/
256KiBheader/4MiB. Across captured domains:max91arrays/2020arrayB/9682headerB.
Maximum guarded RSS1205485568B,within2GiB. Full command/preparation/metadata and
cleanup costs stay in the machine ledger;old failures and compiler warnings
remain. Exact wheelSHA256:
`b0e2074c0dcc83c27dcf85e2f7e89a1768845e7fedb5e79f1b8786541fcb0616`.
No speedup claim follows from these tiny fixtures or compiler times.

Final cleanup removes only inactive registered compiler/pytest/native staging;
all source versions,artifacts,full outputs,logs,data and environments remain.
Other partial-parent/venue/action/CountOnly/R04/R05/R07/16.7/16.8 requirements
stay open. No CI,push,release,default promotion or broad venue-fidelity claim.
