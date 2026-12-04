# RI-12 development follow-up and custody through Q121 /144

The approved local development scope is complete. The direct and
sdist-rebuilt installs use joint candidate `17e890f` and the same exact
native ELF. Each passes the same 44 evidence/risk tests and 35 tests for
migration readback, callback scheduling and partial-result custody. The
new runs use scoped synthetic inputs registered before execution. The
earlier originals, admission proposals, Mode 4 pair and frozen confirmation
protocol remain pinned in the machine receipt.

| Scope | Verified development result |
| --- | --- |
| RI-05 mechanism and native account | The closed account fixture reconciles five periods, with 3 mature opportunities, 2 attempted and 1 filled. Gross PnL of 12 USD, fees of 0.22 USD and carry of 1.08 USD yield net PnL of 10.70 USD. The public percent-equity sizing call returns 0.50 and 0.25 lots, which the test passes to the native execution owner in separate matched calls. The actual modeled fills are 500 and 250 USD. The separate risk control observes zero shortfall at cutoff 23 and 91 at cutoff 24, with NAV 59, available 12 and due 103 at cutoff 24. |
| RI-06 capture and score | Six native `DIRECT_TARGET` capture rows join exactly to request, trial, fold and result. The same six-row crosswalk reproduces on both installs and keeps the original integer precision up to `18446744073709551615`. Two reset folds each have three eligible trials. |
| RI-07/08 paired Mode 4 | C0 and C1 use the existing Rust `order_commands` route, a common 20,000 USD opening, the same horizon, standard run costs and the registered origin roster. Per arm, 5 origins, 40 trial rows, 96 fills and 19 observer labels are retained. The decision, fit, seal, effective and label clocks bind each origin. Each evaluated label becomes available after that origin's decision is effective. The two installs reproduce the account arrays and fills for each arm. Both arms end at 20,001.99218640028 USD, for a zero net contrast on this cohort. |
| RI-10 slot control | The separate OMA `4b5be4d` /122 tuple changes the native campaign slot cap from 2 to 1. Both arms start with 2,000 modeled units, zero fees and horizon 25. Each retains seven origins with explicit fill, refusal, expiry or skip dispositions. Origin 20 expires with two slots and is refused with one slot. Both preserve the reduce-only fill of 10 lots and end at NAV 2,000. RI-10 production remains `PLAN_ONLY`. |
| Inherited custody | Revalidated 381 custody pins and projected through Q121 `740e667` /144. The overlay registers 119 new paths and 24 updated paths, reaching 544,693 paths. The index yielded zero exact aliases or restored originals for 15,988 missing and three changed historical paths. |

The Mode 4 observer resets diagnostic accounts while the owner runs one
continuous financial account. The reactive tests cover readiness, waiting
and failure behaviors as components. The full reactive liability pair
requires an admitted route that carries pending orders, liabilities and
activation outcomes across both continuous arms.

## Parallel checkpoint

RI started at `920739c`, Q121 was at `740e667` and OMA advanced from
`fabf80c` to review commit `73e0a04`. The latter is a report-only local
review of the exact OMA /122 candidate. The overlap is in historical
funding economics, receipt clocks and native financial feedback, even
where producer and consumer modules differ. The OMA funding review
records six text conflicts for /144 against the exact OMA candidate
and zero against the separate RI /143 composition. Integrate the Q121
producer first, then OMA feedback and policy where applicable, then verify RI
and APF readback on the approved successor. Q121 owns expiry adoption
and historical funding. OMA owns modeled slot policy and shares the
feedback boundary with Q121. RI owns scope, cutoffs and installed
parity. The /144 readback here covers custody metadata. Exact integrated
/144 runtime verification remains open. [Coordination handoff](../../../upgrade/QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md)

## Remaining gates and ownership

| Gate | Remaining evidence and owner |
| --- | --- |
| RI-05 original population | Q121, QMS and account custodians own the registered native and observer manifests, original 250 USD fill and cutoff-24 actor frontier. Workload qualification also needs broader currency, fee and FX profiles. |
| RI-06 producer identity | WFO/Mode 5 and capture owners own the historical capture → request → trial/fold → result crosswalk and grants for the corresponding labels. Multi-block cross-fit and wider panel profiles remain open. |
| RI-07/08 and RI-10 policy value | WFO, portfolio, QMS and native execution owners own the actual matched strategy cohort and the reactive wait-flat/liability contract. Broader reactive, Mode 5 and multi-instrument workload qualification remains open. |
| Custody | Guide, workstation and Q121 custodians own access to the exact historical bytes or signed path-level dispositions. |
| RI-F | Zero booked looks and zero outcome reads. All ten frozen fields remain unbound. Manifest and read authority, operator continuity and independent review still precede the separate first-look decision. |
| RI-12 delivery | The 29 owner signoffs remain open. An approved pinned successor and affected installed validation precede separate CI, merge and release decisions. |

Cleanup verified 352 retained paths and four unique exact wheels. It
removed eight reviewed reproducible paths and recovered 127,873,024
observed bytes and 3,010 inodes. The raw outputs, tests, logs, exact
registration and cleanup receipt are linked by hash in the machine
receipt. A rerun requires fresh offline installations.

[Machine receipt](ri-full-closure-p12-development-and-custody-144.json) ·
[RI-05 guide](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s05) ·
[RI-06 guide](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s06) ·
[RI-07/08 guide](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s07) ·
[Frozen RI-F protocol](ri-confirmation-protocol.json)
