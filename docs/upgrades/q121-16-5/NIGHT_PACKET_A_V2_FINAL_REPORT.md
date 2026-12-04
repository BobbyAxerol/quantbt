# Packet A V2 Final Acceptance

**SCOPED_COMPLETE_WITH_RETAINED_OPERATIONAL_EXCEPTIONS.**
N06--N09 and the remaining Packet A/R01 software qualification are complete.
Q121-16.5 is closed in its already-approved bounded/modeled scope, not as full
observed/calibrated venue fidelity or whole-guide/release acceptance.
[Machine summary](night_packet_a_v2_final_result.json),
[approved package](NIGHT_PACKET_A_COMPLETION_PACKAGE_V2.md),
[current decision register](../q121-16/CURRENT_ACCEPTANCE_STATUS.md).
The earlier [partial report](NIGHT_PACKET_A_V2_REPORT.md) and its facts/FAILs
remain historical and unchanged.

## Completed Scope

| Stage | Result | Evidence |
|---|---|---|
|N06 |Complete fixed-request normal/partial/native-error wire and report bounds; lossless V2 transport |N06round50source certificate; legacy byte/custody regressions |
|N07 |Full authored event/journal/frontier/getter/history oracles, opaque-ID joins and negative controls |278current source tests, including both saved G01trees;45subtests |
|N08 |15unique actual accounts qualified:13direct and2cold |Full packets, reports and per-control receipts; no account rerun |
|N09 |Prefix/retention/default reconciliation, regressions, privacy and final host/resource custody |111compatibility tests;343distinct IDs across the two current collections; final architecture/cleanup PASS |

The two test collections overlap by46nodes; do not add278+111as389distinct
tests. Earlier238,302,144and685Rust cases retain their own historical scopes;
they are not newly executed native accounts or additional current tests.

All15requests were sealed before finance: G01/G02/G03each has literal audit,
future audit, plan-disabled audit, literal score and literal compact. There
were16financial-intent files but **15native financial invocations**: one score
intent failed deterministically before the financial owner. There were0native
feedback sessions,0account reruns and0account replacements. No optimizer,
build/install, download/decode, benchmark, CI, push or release ran in this package.

## Account And Lifecycle Results

Counts use the declared quantum1; opening quote2000/base0, terminal valuation
base100quote. These are tiny modeled execution controls, not alpha economics.

| Case | Literal terminal quote/base/NAV | Future terminal quote/base/NAV | Required behavior |
|---|---|---|---|
|G01/P04 |1000 /10 /2000 |2200 /0 /2200 |Rejected stop6 with TP4working; pending stop protection10and free remainder6are distinct |
|G02/P05 |1000 /10 /2000 |1000 /10 /2000 |Actual stop expiry5and bounded expired retries through horizon100; no shortened run |
|G03/P06 |1502 /5 /2002 |1742 /3 /2042 |At6TP2remains executable and stop3cancel-pending until8; received cancellation rejection retained |

Every native getter, requested history and canonical posting row is compared,
not only terminal NAV. Default controls have their own complete expected traces;
they are not falsely required to equal an opt-in rejection/delayed-response path.

Three future-prefix comparisons PASS through19, before mutation at20/match21:
G01has17frontiers, G02has53, G03has24. Every earlier captured actor/ID/clock/
state field is equal. Six score/compact pairs PASS accounting parity. All three
default traces PASS. Required native and public observation histories are kept;
only explicitly optional audit detail is absent under score/compact.

Ten actual controls PASS nonempty getter repeated-copy/nested-mutation checks.
Three default controls do not request frontiers. The two cold G01processes did
not reach live ownership assertions; this is recorded, not fabricated. G01's
remaining score/compact controls provide the same-case/class ownership witness.
Lifetime support also uses the exact compiled binding's owned frozen Clone
records/vectors and static strings; no separate after-parent-GC Python account
or actual out-of-i64 financial account was run. Wide-value numeric/FFI evidence
remains separately scoped.

## Bounds And Actual Output

The owner-approved financial cap is1MiBfor exactly these15request identities.
Legacy financial256KiBdefault and every other cap are unchanged.

| Output | Source upper | Largest actual | Cap |
|---|---:|---:|---:|
|Full financial JSON |1006340B |784732B |1048576B |
|Full public JSON |1006340B |784732B |2097152B |
|Normal native header |177516B |60489B |262144B |
|Normal native encoded wire |1168285B |104915Braw header+NPZ |4194304B |
|Array occurrences |193 |193 |256 |
|Partial/error header |189233B |Not a newly executed financial-error account |262144B |
|Partial/error raw wire |1046993B |Not a newly executed financial-error account |4194304B |
|Full writer quarantine |1894684B |Failure diagnostics retained separately |4194304B |

Raw/encoded wire are different measures; the actual raw total is not used as an
encoded upper proof. Bounds come from complete source layouts/cardinalities,
not successful point sizes. The constructor census covers436literal producers,
277literal helpers,637strings and29numeric error pairs; the pinned six-frame
CPython3.12traceback upper is1539B. This is the fixed batch/native error domain,
not arbitrary user exceptions, OOM or physical IO. Unknowns remainUNCERTIFIED
and stop. Runtime live-code binding passed before finance.

## Recoveries And Honest Exceptions

- Canonical release rows debit Reserved before crediting Available. SpotFill
  debits the spent currency before crediting the received one, including SELL.
  The old authored helpers had wrong row order. Independent Rust source, exact
  negative tests and cold comparisons justify the corrections; no sort, amount,
  clock, tolerance or raw packet was changed.
- Several terminal reports from one dispatch share an economic ordinal. The
  oracle now binds dispatch identity and retains strict ordering across distinct
  dispatches. Both original G01account FAILs were cold-qualified, never rerun.
- Facade profiles are audit/optimize/research, resolving respectively to
  audit/score/compact. Both constructor and adapter preflights now check that
  mapping before an intent. The old score intent had0native calls, established
  by authenticated original source, unchanged adapter guard and a no-owner
  reproducer, not merely absence of a debit. Its original exception was masked
  by the old publisher and is **unavailable**, not reconstructed. Future returned
  errors are saved before publisher validation. Original FAIL/custody stay.
- Source seal/parser/fixture/subtest and owner-busy failures stay in the ledger.
  There are18failed registered command receipts, plus the two transcribed
  prelaunch refusals below. These are attempts, not18unresolved core defects.
- Two N07role inventories exceeded their then-current8/12MiBallocations because
  cross-role certificate and later archive overhead were missed. Global144MiB
  and phase256MiBwere never exceeded. Destination-role admission and final
  all-role checks now cover this. Historical role gates are **not** rewritten
  asPASS. Prospective transfers end at40/16/82/6MiB, still144MiBtotal.
- Execution was grouped by case after G01cold gates rather than the proposal's
  three-literals-first order. This used the package's safe scheduling authority;
  all identities/oracles were frozen beforehand, independent accounts were used,
  and no outcomes selected a new financial target.

The original256KiBcounterexample, all before-images, partial reports and every
source/account FAIL remain. This is scoped software acceptance with operational
exceptions retained, not a first-pass-clean or blanket full-guide claim.

## Artifact, Cost And Cleanup

Core1.2.1source-first/native0.4.4, CPython3.12/API0.4/ABI0.5. Exact native wheel
SHA256`d1ef6d3d5656f08d70b2e58174a97e973694793d516799c416cd8c4f496b2eb7`;
extension`7123f2dcd68dd6f8fe00f5f3b62f8386abc7ef154360da8d04bdb8a83922f34f`.
RECORD/origin/handshake/class surface and live source binding PASS. No current
core wheel/sdist or portable/public artifact claim is added;16.8owns that work.

Sampled peak owned RSS219164672B, below runtime1GiB. Registered measured command
debit1141.943596s, plus1.049991smanual prelaunch and60smetadata allowance gives
1202.993587supper at the recorded closeout snapshot, below7200s. This is not a
performance benchmark or a speedup claim. Original launch00:14UTC/hard stop
12:14UTC on14November2026never reset.

Final inventories: N0641619456/41943040B; N0715675392/16777216B;
N0827049984/85983232B; N094182016/6291456B. Sampled total88985600/150994944B,
phase173879296/268435456B, scratch0, disk free10447953920B. Snapshot precedes
its own small receipt files; their final guard also passed. Final host cleanup
checked178/176PIDs and4653protected files, removed7544832allocated scratch B,
observed free+7081984B. The preceding cleanup removed108982272allocated B,
observed free+92311552B. Source/data/artifacts/active environments and complete
packets/JUnit/logs remain; no service/kernel/cache/private-alpha deletion.
[Cleanup details](../../maintenance/Q121_PACKET_A_NIGHT_V2_FINAL_CLEANUP.md).

## Remaining Work

R01is closed for this fixed bounded software scope. G04--G09and earlier seven
controls remain under their original named witnesses; they were not rerun or
upgraded to new Packet A financial counts. Strict observed support remains0/6;
venue sequence/passive queue/ack latency/empirical costs/venue-native RFQ/spread
claims remainBLOCKED under the owner's existing decision. No new economics is
inferred from these tiny fixtures.

Q121-16.6shared-capital/numeraire/presets,16.7telemetry/Mode1regression/carry/
soak and16.8final artifact/handoff still need their separately approved work.
Performance6PASS/28INCONCLUSIVEand all previously accepted16.4limits remain.
No16.6execution, CI or release was activated by this closeout.

## Transcribed Prelaunch Refusals

These tool-output transcriptions preserve refusals emitted before a command
receipt directory existed; they are not newly recovered original exception files.

N06round42,0.362130963s, child/account0:

```text
Traceback (most recent call last):
  File "<frozen runpy>", line 198, in _run_module_as_main
  File "<frozen runpy>", line 88, in _run_code
  File "/root/bobby/pool_alpha/quantbt/tools/q121_runtime/packet_public/night_control.py", line 333, in <module>
    result = register() if a.action=="register" else seal(a.stage, a.round, a.args) if a.action=="seal" else command(
  File "/root/bobby/pool_alpha/quantbt/tools/q121_runtime/packet_public/night_control.py", line 248, in command
    raise ValueError("stage retained allocation exceeded")
ValueError: stage retained allocation exceeded
```

N08round04staging prelaunch,0.687860473s, child/account0:

```text
Traceback (most recent call last):
  File "<frozen runpy>", line 198, in _run_module_as_main
  File "<frozen runpy>", line 88, in _run_code
  File "/root/bobby/pool_alpha/quantbt/tools/q121_runtime/packet_public/night_control.py", line 336, in <module>
    result = register() if a.action=="register" else seal(a.stage, a.round, a.args) if a.action=="seal" else command(
  File "/root/bobby/pool_alpha/quantbt/tools/q121_runtime/packet_public/night_control.py", line 260, in command
    raise ValueError("failed lane requires a sealed successor")
ValueError: failed lane requires a sealed successor
```
