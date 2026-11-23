# Atomic Parent And APF Installed Qualification

23 November2026UTC. Existing Q121-16.8 scope, under the
[installed admission](ATOMIC_PARENT_INSTALLED_QUALIFICATION_ADMISSION.md) and
[completion contract](COMPLETION_EXECUTION_CONTRACT.md). Structured
[result index](atomic_parent_installed_result.json) requires terminal host custody
and final validation. This is a bounded qualification, not full310/96acceptance,
economic-edge evidence, venue-native calibration or release authorization.

## Actual Execution And Artifacts

All18presealed requests C01--C18 ran **once each** on the exact outside-checkout
core/native wheel target. No optimizer, financial replay, native rebuild,
new environment, dependency download, default change or remote action occurred.
Requests/prices/fees/risk/clocks remained unchanged. One core producer sequence
qualified635package members, wheel/sdist/derived-wheel member parity, metadata,
RECORD and privacy. Both fresh targets passed origin/capability and all18input
hashes before finance.

| Artifact | SHA-256 |
|---|---|
|Core1.2.1wheel and sdist-derived wheel |`511a103a5ed95453644401d7dbe3637ee0e170d69f7e1a6157ebe37e07a1ca3f` |
|Core1.2.1sdist |`cbb5854c2ec55dc112c1b541ea6881c1faac553531e2d3aa64dd2c3e7521c57e` |
|Reused qualified native0.4.4wheel |`d8f8c07a5393602cd45a7e644aedc67264738b176b8a3b129ae9ce0c6416d50c` |

## Parent And Account Results

Opening20,000QUOTE; long2BASE/short3linear contracts per matched package unit;
prices10, explicit FX/quanta, gross IM100%/MM5%, one cash count fee per actual
leg fill. Flat reference prices intentionally isolate lifecycle/accounting.
`M`=actual matched units; `A`=accepted target; `C`=terminal unfilled, which is
not always cancellation. Count identity `M+eligible+C=A` remains exact.

|Case |Observed result |M / A |Fills / fee counts |Closing NAV |
|---|---|---|---|---|
|C01 |Native RFQ cancel after two commits |5/10 |4/4 |19,999.96 |
|C02 |TOTAL8 accepted |8/8 |6/6 |19,999.94 |
|C03 |TOTAL4 rejected below matched5 |10/10 |6/6 |19,999.94 |
|C04 |Exact logical retry, no second effect |5/10 |4/4 |19,999.96 |
|C05 |Stale revision rejected |10/10 |6/6 |19,999.94 |
|C06 |Client queued attempt superseded before commit |0/10 |0/0 |20,000.00 |
|C07 |Client commit precedes cancel; late feedback kept |3/10 |2/2 |19,999.98 |
|C08 |Terminal parent cannot be enlarged/revived |3/3 |2/2 |19,999.98 |
|C09 |TOTAL5 equals actual matched, no extra fills |5/5 |4/4 |19,999.96 |
|C10 |Attempt budget exhaustion not reset by cancel |3/10 |2/2 |19,999.98 |
|C11 |Cancel effect wins same-clock later microstep |3/10 |2/2 |19,999.98 |
|C12 |Close23 prefix; cancel not yet effective |5/10 |4/4 |19,999.96 |
|C13 |Changed future quote leaves C12prefix unchanged |5/10 |4/4 |19,999.96 |
|C14/C15 |Compact/score preserve C01financial state |5/10 |4/4 |19,999.96 |
|C16 |Modeled native-spread control |5/10 |4/4 |19,999.96 |
|C17 |Sim-account atomic FOK, late cancel rejected |10/10 |2/2 |19,999.98 |
|C18 |V1without parent component, C17financial parity |10/not exposed |2/2 |19,999.98 |

Actual monetary counts, all seven buckets, derivative position journal, fees,
fill/knowledge clocks, quote-linked commits/capacity, revisions, masks and
public report were checked independently. C01cash=1,989,996counts, BASE10,
derivative-15, fees4counts and NAV19,999.96reconcile without rounded NAV equality.
158additional cold comparison checks cover retained actual outputs, retry,
prefix mutation, retention, modeled spread, V1/V2financial parity and ownership.
Future quote input inventories are not falsely required to be identical.

Sixteen actual parent snapshots passed readonly/caller-copy/owner-reference-
release checks. C18has no parent component. **C01ownership is NOT_RUN**: its
first oracle failure occurred before that assertion, and no ownership result
was invented from serialized bytes or by rerunning the account. Existing FFI
ownership witnesses remain separate evidence.

## Oracle Recovery And Limits

C01completed and saved every output before a cold oracle failed. The oracle
had compared financial operation source IDs with atomic event IDs, which are
different namespaces. [Registered recovery](ATOMIC_PARENT_POSTING_PROVENANCE_RECOVERY.md)
checks reserved operation/source equality, unique committed clocks, six-operation
groups, actual fills, all monetary/position chains and final state. Its proof is
**source-constrained namespace/clock/accounting provenance**; direct atomic
causation is not exported by the seven-column posting matrix. Arbitrary unrelated
same-clock financial flows are not certified by this fixed roster.

Three further operational FAILs remain: a legacy negative fixture missing its
operation counters; basename resolution selecting the old cold oracle; and the
strict worker hook blocking its own pre-owner source inventory. All were
source/cold/pre-owner failures, not new accounts. Exact successors preserved
the original FAILs and costs. The final guard permits one literal source
inventory before installed bootstrap and denies further subprocess/network use.

Initial52source/capture tests passed; the old raw-journal namespace portion is
superseded, not counted as a current actual-provenance proof. Current recovery
has29unique PASS (26unchanged named nodes reused and three continued/replaced),
plus four exact pre-owner guard tests. Original31preliminary tests were already
rerun in the52-node footprint and are not added again. Architecture/docs gates
and all successor seals are retained.

## Affected APF Consumer And Output

Both installed wheel and sdist-derived targets ran the same static APF fixture
at20,000and200,000USD opening model capital: **four analyses, zero financial
accounts or optimizer proposals**. Full JSON/Markdown preserve status, interval,
model/basis, units and signed components. At20,000USD, daily model variance is
2,179.3644439828927USD^2 and volatility46.68366356642217USD; multiplying capital
by10scales variance by100and volatility by10under the unchanged covariance/weights.
This is fixed-opening-capital model risk, not realized PnL, current collateral,
VaR, confidence interval or hedge-safety certification.

Measured complete account outputs remain within all original caps: maximum
143arrays,42,021header bytes and9,313numeric bytes in the aggregate logical
native+parent packet; financial return JSON57,120bytes, public summary17,090,
metadata3,244. These are actual finite-roster measurements, **not universal
static bounds**. Complete gzip/hash/readback records precede assertions; no
field, optional requested audit, error or overflow was stripped.

## Custody And Remaining Work

Terminal custody removes only the registered inactive lane scratch and two
installed targets, after host cwd/fd/maps ownership checks and protected-hash
reads. All artifacts, preimages, complete packets, four FAILs, logs and source
remain. Final receipt records actual disk delta, RSS, exact file/link census,
two protected reads, cost including prior failures/staging, and terminal hashes.
The supplemental provenance documents are checked before/after the same cleanup.

This closes the named public parent-control and affected APF artifact witnesses
for the stated contracts. Full expected-clause/current-dependency/route/preset,
310requirements/96work-package and handoff consolidation remains open, including
ACC-01/09/12and the final full-clause ATM-10disposition. R04UNKNOWN and historical
R05INCONCLUSIVE are not promoted. Accepted observed/fidelity limits stay. No
study rerun,16.6reopening,CI/push/release or automatic default promotion.
