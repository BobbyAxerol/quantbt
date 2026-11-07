# Q121-16.2 NAV Component Qualification

Status: **NAV_LOCAL_QUALIFIED / WHOLE_PHASE_OPEN**. The owner approved this
component's opt-in NAV semantics. Canonical transport/recorded-report semantics
are still awaiting their separate answer. No16.3..16.8, remote, release or
production activation is inferred.

## Delivered

- `FinancialObservationPlan` adds explicit opening, grid, event capture and
  finite capacity to the existing `FinancialReplayRequest`; default is None.
- The Rust replay/CarrySession account collects actual opening, committed-event,
  pre/post-capital, grid and closing observations. Static execution crosses once;
  no Python prefix replay, second ledger, strategy rerun or terminal-NAV synthesis.
- Native rows preserve exact wallet buckets, positions, valuation validity,
  per-account NAV, capital-flow prefix and mark/FX clock/revision witnesses.
  Invalid values are NaN plus reasons, not zero. Negative NAV is not discarded.
- Persistent immutable history shares checkpoint prefixes in O(1) history
  linkage; account/cache/cursor ownership stays independent. Destruction avoids
  recursion through a long history. Python adapts typed buffers on the cold path
  into immutable bytes backing, also after deepcopy/pickle.
- Callback strategies retain the existing received-fact context. Exchange-side
  NAV history is not exposed during the run. Grid collection waits through all
  same-timestamp generated actions before recording that timestamp's grid.
- Missing observation capability rejects the opt-in before financial execution.
  Local candidate qualification additionally checks the exact build/source,
  wheel and extension hashes and never falls through to installed native.
- Capacity exhaustion after commit preserves the account and partial history,
  returns `CommittedOutputIncomplete` and prevents session checkpoint/continuation.

API examples/column definitions: [usage](NAV_USAGE.md).
Domain contract and limitations: [contract](nav_contract.md).

## Independent Financial Witnesses

The public synthetic native account starts with wallet1000 and one linear
contract at100. A mark110 gives NAV1010 with no fill. The next mark90 gives990;
capital200 has explicit pre/post990/1190; interest3 and receivable5 give1192.
The terminal exact wallet is `[1200,0,0,0,3,5,0]` in its declared quantum.

The same native account/posting/state outputs match observation-disabled runs
under score/compact/audit. A separate capital-with-fee2 control gives1000/1198;
that pair is a financial transaction boundary, not an automatic exact TWR factor.
The delayed-flow fixture retains economic10/available15/sample15 and does not
post a second flow on retry. Future mark mutations leave earlier observations
unchanged. Future/stale marks remain invalid; negative NAV remains valid.

## Current-Source Tests

All receipts below are in `.maturin/q121-16-2/attempt-001/` and retain command,
source pins, source-unchanged status, timings, resource observations and logs.

| Proof | Result | Receipt / output |
|---|---|---|
| Immutable/strict-input/public financial/legacy-account/callback proofs |252PASS |`public-nav-final/receipt.json`, `public-nav-final.xml` |
| Exact source, tamper/unknown-path rejection, owner lock, APF independence |39PASS |`nav-source-safety/receipt.json`, `nav-source-safety.xml` |
| Native account unit regression |97PASS |`native-account-regression-final/receipt.json` |
| NAV goldens, existing carry, recorded-report and product integration |36PASS |`native-nav-suites-final/receipt.json` |
| Public documentation example on exact staged extension |PASS |`nav-usage-example/receipt.json` |
| Module ownership/import boundaries |PASS |`nav-architecture/receipt.json` |
| Consolidated final Python rerun after harness/source freeze |291PASS |`nav-stable-final/receipt.json`, `nav-stable-final.xml` |
| Recreate cleaned staging, preserve sealed receipt, verify extension/import and public example |PASS |`nav-restore-exact/receipt.json`, `nav-restored-import/receipt.json` |

The final sets contain **291Python +133Rust passing test cases**, without
adding counts from earlier reruns. The97Rust unit run explicitly filters278
unrelated unit cases; it is not a full-workspace Rust certificate. No optimizer,
financial study, private alpha, network or remote platform qualification ran.

Historical failures are retained, not relabeled: first Rust fixture omitted a
required reservation field; the first public fixture incorrectly supplied
unsupported fill-replay factory kwargs and omitted the position-order risk
profile. Corrected fixtures preserve the financial contracts. The earlier
190PASS candidate preceded the closing-capacity strengthening and is not the
final native artifact certificate.

## Source, Artifact And Cost

Production commit: `80530b883b8dfd63a768b0d327bbe176691f0d4e`.
The [source contract](current_source_contract.json) binds773members and exactly
18approved changed/new source paths, retaining the old767member contract and
historical receipts. This is exact current-source qualification, not a reissued
historical financial-invariance or public artifact claim.

Final local native: `native-wheel-v2/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl`.
SHA256: `b8207ede7e57ebf6a652db3aa49d4210d7cb1f638c02c7aa63237dd27ceac583`.
Extension SHA256: `68e755d7b38972f63c0a570b1cbfb7bb989b631045b245a92171bef9e1bd306b`.
Source-bound build: `native-nav-build-v2/receipt.json`; staging: `native-candidate-v2.json`.
This is a local CPython3.12 candidate, not portable manylinux/public qualification.

The252-case public shard takes3.84s; consolidated final291-case run9.68s;
final native build189.96s. Observed command-tree
peak across this component is1,171,050,496bytes; observed scratch high water is
827,322,368bytes, inside the2GiB/4GiB limits. Static opt-in collection crosses
the financial native boundary once and score retains zero audit posting/trace
rows. No end-to-end speedup, all-workload non-regression or universal optimization
claim is made. The27historical benchmark INCONCLUSIVE results remain unchanged.

## Remaining Scope

A/B canonical envelope and new recorded-report ingestion are **NOT_IMPLEMENTED**
pending the submitted semantic freeze; this report is not a Q121-16.2 exit.
Broader transport/result retention/ownership qualification follows those changes.
There is no financial-request WFO activation. No scalar Sharpe/CAGR/TWR is
invented from these observations; external flows and attached investment costs
still require the declared return-service contract. Existing plot defaults stay.

The [cleanup receipt](../../maintenance/Q121_16_2_NAV_CLEANUP.md) records exact
inactive scratch removal and zero protected mismatches. The first transaction
recovers763,994,112bytes; verified-restoration scratch is then released separately.
Exact wheels, both successful/failed evidence sets, source and the primary
environment remain. The [component receipt](nav_component_receipt.json) rechecks
current production source, proof/artifact hashes,291/133case counts and7.22MiB
retained. This closes NAV only, not the whole phase.
