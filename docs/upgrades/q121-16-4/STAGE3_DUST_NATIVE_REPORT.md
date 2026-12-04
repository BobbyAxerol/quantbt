# Pending-Dust Local Rust And Native Qualification

Date: 10 November 2026. Phase: **Q121-16.4**, not16.5.
Status: **PASS_LOCAL_PENDING_DUST_NATIVE_QUALIFICATION_AND_CLEANUP**.
This is not real-market acceptance or full Q121-16.4/guide PASS.

[Owner admission](STAGE3_DUST_NATIVE_ADMISSION.md) follows the preserved
[source-only receipt](STAGE3_DUST_SOURCE_REPORT.md). That earlier33NOT_RUN
status is historical; it is not rewritten. The new commands actually compile
and execute those tests. No real-market/shared campaign pilot is authorized or
run in this qualification.

## Actual Tests And Artifact

| Gate | Actual result | Evidence under `pending-dust-native/commands/` |
|---|---|---|
| Rust engine library/integration | **536PASS**, including33pending classifier/preflight cases | `rust-engine-01` |
| Other six affected Rust crates | **82PASS**, no repeated engine suite | `rust-dependents-01` |
| Qualification-owner/current build guards | **15PASS** | `owner-contracts-02` |
| New public synthetic opportunity/depth matcher witnesses | **21PASS**,27small native runs in this parametrized cohort | `native-dust-matcher-02` |
| Account/carry/product/risk/order/depth/algorithm/package/family/funding regression | **2,565PASS** | `native-domain-regression-01` |
| Offline locked non-profiling release build | PASS,214.696688seconds | `native-build-01` |
| RECORD, exact loaded module/version/API/ABI | PASS | `stage-candidate-01`, `native-identity-01` |
| Current source/artifact/history cold reconciliation | PASS,0native imports during cold readback | `cold-qualification-02` |
| Existing Python architecture gate / whitespace | PASS | `architecture-01`, final static checks |

Current coverage has **3,219distinct test IDs**, not3,219independent economic
experiments. There are **3,251actual test executions** including preserved
11-case initial guard and21-case initial matcher runs; repeated cases are not
added as new coverage. All executions pass;0failed/ignored/skipped. Four
existing Rust dead-code warnings concern shared integration-test fixture
helpers; they are retained, not suppressed or described as warning-free.

The wheel is CPython3.12/Linux local qualification only:

```text
native-wheel-pending-dust/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl
wheel SHA256: 7b0fc622079364bc9523fb3801eb3fa1d1352c1343afa817bc4c363ac7c1f19c
extension SHA256: 356c1e39e8194ec49468c9a63ec49dc6a99038766f522b032593a6f3736defc2
Rust manifest SHA256: e51678c1ee6ac6eadd59a2da1698d776ff20fbd6c64aec76447cada06f596113
native version: 0.4.4; native API: 0.4; core ABI: 0.5
```

Paths above are relative to`.maturin/q121-16-4/attempt-001/`. Build is bound to
the unchanged production Rust from`ae396bb`; no Rust/core financial patch was
needed during qualification. The exact six wheel members pass RECORD SHA/size
checks; the one loaded extension must have the staged path and expected hash.
Financial observation schemas1/2, carry/risk/order/risk-observation/effective-
rule/liquidity schemas1are verified on the actual module. The old observation-V2
wheel is preserved; it does not certify this changed Rust source.

This is **source core + clean staged exact native**, not a newly installed
core/native pair, PyPI proof, manylinux matrix or release certificate. No
site-packages/environment replacement occurred. A cleaned staging root must be
explicitly re-created and verified under the next admission before execution.

## Accounting And Lifecycle Conclusions

The new fixture starts with3,000quote units, two spot bindings and no debt or
credit. Prices/marks/rules are explicitly synthetic. These literal event and
integer-count oracles are checked through the public endpoint, not a fabricated
execution tape or terminal-NAV-only comparison.

| Witness, both opportunity/depth where applicable | Checked result |
|---|---|
| Quote target1,000; first999lots at1, reserve100 | Remaining demand1is working, cannot afford reserve-price block; its own reserve is absent, the other order's100reserve/token stays unchanged. |
| Another order while that no-op is pending | Actual1lot at100fills; it is not rejected because the first order has reserve-price zero completion. |
| Later price1makes remainder tradable | First order fills exactly1more lot; three fill reports have quantities999+1+1, cash1,900, base1,000, other base1; NAV3,000, fees0, committed volume1,117including opening17. |
|1%fee, quote-notional budget | Cash1,889, base1,000, other1; fees11and NAV2,989; volume1,117. Fees do not consume the trade-notional target. |
|1%fee, fee-inclusive budget | Initial989lots+10fee consume999budget counts; later1lot consumes the last count. Cash1,899, base990, other1; fees11, NAV2,989, volume1,107. |
| Cancel request25, effective27 | Demand remains working at26, then terminal-unfilled1at27; no fabricated final fill or early release. |
| Amend TOTAL1,000to2,000after999filled | New leaves1,001are checked/re-reserved under current terms; final base2,000, cash900, other1, NAV3,000; original fills are not duplicated. |
| Later stale risk or explicit cash withdrawal | No new fill, fee or fee-volume credit; no extra depth consumption; the unconsumed one-lot depth increment remains. Withdrawal is an external capital movement, not a fabricated investment loss. |
| Fee schedule1%to100% | First remainder cannot fund1principal+1new fee. It remains unfilled/working; an independent affordable order still fills. Fees111, cash1,700, base989, other2, NAV2,889; volume1,206only from actual fills. |
| Definition/tick change | Dust is canceled under the existing cancel-all policy; a new order uses the new tick. Old999lots are not replayed. Final cash1,899/base1,000/other1/NAV2,999reflects the declared mark/fill-price difference, not a fee. |

The33Rust cases additionally cover first-block base/quote/fee overflow,
subquantum rounding, fee-role exclusions, malformed budgets, owner/token checks,
logical seven-plus-candidate versus eight-plus-candidate capacity, interleaved
dense/reduce-only masks, joint IM and stale/missing risk. Margin predicates,
positive packet construction and financial authority remain unchanged. No
permanent dust flag, auto-cancel, rounding up or empty public commitment exists.

These conclusions remain conditional on the qualified fixed-reserve-price
ordered completion contract. They do not certify every price/permutation,
arbitrary strategies, exchange queue realism or the separate package factor/
adverse pending-submission diagnostic, which stays fail-closed.

## Review And Source Reconciliation

Independent read-only review found a qualification guard omission:
`--features=...`and separated/attached`-F`could bypass the original role check.
The recorded build used none of those flags. The guard now rejects those
forms plus`--no-default-features`; current15helper and21matcher cases pass.
The exact two-file delta is retained in`cold-qualification-current.json`:

- `tools/q121_runtime/dust164_candidate.py`
- `tests/tools/test_dust164_qualification.py`

No financial/Rust/matcher-test source or wheel changed. The earlier guard,
matcher, broad-regression and cold receipts remain immutable. No pointless
rebuild, full-regression repeat or old-pilot rerun was used. Both delegates are
closed; the reviewer confirms the guard finding is closed within that scope.

The first and current cold receipts verify logs/JUnit/source/build identities,
**4,024historical artifact/evidence files**,0mismatch and exactly five original
pilot intents. Native staging cannot fall through to an installed old module.

## Resources And Remaining Gate

Thirteen immutable command receipts allPASS:387.349294seconds combined,
including compilation/build/test/stage/cold checks. Peak observed owned RSS
1,234,878,464bytes, scratch1,948,934,144bytes; both below2GiB/4GiB. These are
qualification costs on this host, **not** a matched speed benchmark. Final
cleanup/custody and external metadata charges are additive below.

**Still open:** the original shared account remains behavior-FAIL on its old
artifact, and three original cases remain NOT_RUN. The new synthetic proof
cannot supply missing market fills. A fresh four-account shared base/adverse
family/generic successor needs its own writer/source/output/resource admission;
oldfive+newfour=nine, beyond the old eight-intent grant. Other16.4family/data/
activity limitations also remain. No16.5, network, optimizer, CI, push or release.

## Cleanup

Host-verified cleanup PASS: **164host PIDs**, **8,205protected files**,
0busy owners and0hash mismatches. Removed only the three registered inactive
`pending-dust-cargo`, `pending-dust-import`, `pending-dust-pytest` roots.
Observed free-space increase **1,949,306,880bytes**; the shared filesystem delta
is reported as observed, not inferred from directory sizes. All old/new wheels,
source, data, receipts/logs/JUnit and environments are retained. No service or
environment was stopped/removed. Native staging is now absent and cannot be
implicitly reused.

Cleanup records4.684003seconds; measured commands+cleanup total392.033297seconds.
Final read/doc/commit/metadata work is conservatively charged30seconds separately,
not represented as a measured speed benchmark. New grant charge422.033297/1800s;
prior Stage3charge303.895158is retained, combined725.928455seconds across those
two scopes. This does not reset the old pilot's session/time grant or claim to
total every earlier16.4subproject's cost.

Retained phase bytes at cleanup **107,147,264**, below128MiB; disk free
**13,516,587,008bytes**. Cleanup receipt:
`.maturin/q121-16-4/attempt-001/pending-dust-native/cleanup/receipt.json`.
Cold readbacks and immutable command logs remain in the same qualification lane.
The subsequent report/plan/runbook metadata updates are intentional; financial/
Rust/test/qualification sources and both artifact generations remain unchanged.

**Next approval:** a separate shared-account successor admission, preserving
the original four requests/recipe and writer/accounting/parity checks, using
this exact new artifact. It may request four fresh base/adverse family/generic
pilots after all preparation gates; none is activated by this report.
The [bounded successor proposal](STAGE3_SHARED_SUCCESSOR_PROPOSAL.md) is
**NOT_APPROVED / NOT_RUN**; it is not charged as financial execution here.
