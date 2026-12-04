# Q121-13 - Phase Report

## 1. Status And Scope

Current authority: [source-final qualification](local_qualification.json) and
[latest pointer](latest_receipt.json). Status is **LOCAL_SCOPED_PASS** for the
read-only archive/return contract, not release-wide or full APF completion.
Q121-14/15/16, remote CI, default promotion and publication were not started.

## 2. Baseline And Identity

Entry baseline `b618ca6`, branch `feat/v1.2.1-economics-apf`. Final functional,
architecture, API-inventory, installed-core-v3 and public-cost-v3 commands share
source-pins SHA256
`0370fa882d6f885f90f2f6f660a67d76c12c8235acc69f433b388927b21124b6`.
The owner separately approved exact-only `net_mtm_twr_v1`, fail-closed scope/FX/
revision policies, and an offline clean-wheel-target consumer. Existing public
version declarations were not activated as the future1.2.1/0.4.4 release pair.

## 3. Planned Versus Actual

| WP | Actual Implementation And Evidence |
| --- | --- |
| W01 | Shared immutable `Record`, MET account/DD laws reused; typed RunKey, manifest, semantic table pin, parameter binding/schedule metadata and revision dependencies added. Missing runtime provenance remains explicitly unavailable. |
| W02 | Folder, frames and trusted resolver catalogs; bounded descriptor-relative no-follow reads, commit checks, prefix checks and immutable snapshots. Pinned-key selection only, no best-run/mtime policy. |
| W03 | Exact unitization with all supplied flow-boundary observations, separate physical funds, FX, crossing losses and explicit recapitalization. V1 no-flow rejection unchanged. |
| W04 | Per-purpose role/stage/economic/capital/clock/support qualification, exact coincident samples and separate descriptive versus eligible support. No sleeve fabrication or allocator certification. |
| W05 | One `QuantBTDiagnostics` service, APF alias, CLI, immutable results, JSON/Markdown export, pages and chart-ready data; installed folder/frame/CLI parity. |
| W06 | Minimal canonical-column adapters, metadata-first selected-run reads, prepared immutable evidence reuse, bounded LRU and source/flow/FX/role/universe invalidation. JSON format only; no claim of arbitrary Parquet predicate pushdown. |

## 4. Source And Financial Authority

[Contracts](apf_contracts.md), [API map](apf_public_api_map.json) and
[migration](legacy_archive_migration.md) identify actual public symbols.
Execution/account/WFO/optimizer sources and legacy scientific metrics are
byte-unchanged from this phase's entry. Rust was not rebuilt or invoked by APF.
The retained exact Q121-12 native candidate remains protected, not re-certified
as the future public0.4.4 package.

`BacktestResult` adaptation reads retained equity, not forward-filled daily
properties, and does not subtract fees again. A terminal
`NativeFinancialReplayResult.nav` alone is not a historical return panel; it
does not gain a fabricated performance path. Reporting units are not a second
account ledger or permission to replay execution.

## 5. Tests And Independent Oracles

**1,108 selected cases PASS**, including **91 APF cases**;0failures and0skips
in that source-final selected run. **31 historical MET source-lock cases remain
deselected/non-PASS**, explicitly enumerated in the qualification. Their earlier
failures are retained; they assert pre-Q121 byte identities, not current financial
behavior. Current phase isolation has a separate entry-baseline test. This is
not a claim that the full repository/CI suite is green. Historical-source-gate
reconciliation remains a final qualification obligation before release.

Source/security controls include namespace conflicts, traversal, parent symlink
races, incomplete commits, sealed-prefix append, duplicate/nonfinite JSON,
false row/byte budgets and resolver content relabeling. Copy/pickle and caller
mutations cannot alter retained evidence or reports. An optional-dependency
absence test imports Level R without optimizer, plot, native or portal packages.

| Independent Case | Actual Result |
| --- | --- |
| Opening100; deposit50 at NAV100; closing165 | TWR10%, one-year CAGR10%, unit NAV1 to1.1; physical funds growth65%. |
| Withdrawal50 from100; closing50 | Investment return/DD0; physical funds DD50%. |
| Held unit100 to110 plus cash900, no new fill | Account return1%, net PnL10; no no-fill-zero rule. |
| Pre-flow peak200; deposit100; closing225 from initial100 | Unit path1,2,2,1.5; return50%, investment DD25%. |
| Initial100 to equity-50 | Crossing simple return-150%, DD150%; log/CAGR null with reason. |
| Pre-recap equity-50; deposit150; new segment100 | Old segment's-150% crossing and150% DD retained; no stitched whole-period return. |
| Native NAV unchanged; FX1 to0.9 | Reporting-currency return-10%; absent/stale/future FX cannot become1. |
| Correct deposit50 to60, same terminal165 | Return10% to3.125%, new source revision/cache miss; old report unchanged. |
| Small-currency flow boundary and constant capital scaling | Relative-only reconciliation rejects a material mismatch even below a fixed currency epsilon; valid scaling preserves unit returns. |
| Positive NAV falls below floating-point resolution of `1 + simple_return` | Log derives from positive NAVs, remains finite; rounding simple return to-1 does not invent bankruptcy. |

There are100 Decimal-reference subcases inside one property-style test, not100
additional independent pytest cases. IS/OOS straddles require a boundary
valuation. Future/revised evidence cannot enter an earlier committed catalog;
public disclosure preserves roles and eligible support, not only flattering
return statistics. See [mutation evidence](asof_archive_mutation_tests.json).

## 6. Cost And Work

One numeric thread, five repetitions on public synthetic data:

| Observations | Fresh Service P50 | Cached Service P50 | Directory Full P50 |
| --- | ---: | ---: | ---: |
|100 |40.31ms |25.37ms |55.21ms |
|2,000 |798.56ms |595.15ms |996.52ms |

[Raw timings, work and limits](performance.json) retain p95/max and all repeats.
Fresh means a new service over prepared in-memory evidence, not cold interpreter
or source creation. Canonical JSON encoding is inside the service request;
`to_json()` is immutable payload readback, not a claim of encoding2.6MB in10us.
The2,000-row result is2,683,275bytes. Cached requests still enforce current
budgets/rights;9hits and1normalization are observed per prepared cell,0financial
replays. Object materialization/report assembly still costs time. These are not
WFO, Rust, release-to-release or universal speedup claims.
The five final command receipts observe at most745,549,824bytes tree RSS and
67,366,912bytes scratch. These are sampled command peaks, not whole-phase
continuous telemetry; they remain below the approved2GiB/4GiB ceilings.

## 7. Installed Artifacts

The private current core candidate is still metadata-version1.2.0. Both artifacts
match440current package source/resource files exactly:

- Wheel SHA256: `93cd4dd18caac08aaf3b8002907d19e1c4a334a478cbd67ac8a584ed843c274f`.
- Sdist SHA256: `4f01eea86793d19d336fbcbd618350f59908523e434635795081a9e482308c79`.

The clean CPython3.12 wheel target ran the actual
[folder/frame example](folder_and_frames_examples.py) and CLI outside checkout;
module origins, installed source hashes and numeric/status digests matched.
No native module was imported. Sdist is source-exact; clean sdist installation,
full PEP517 producer requirements, final core/native pair, platforms and public
consumer proof remain Q121-16. Existing setuptools82 backend was reused directly;
no build frontend/dependency download or new environment was needed.

Earlier missing-build-frontend probes and a v1 wrapper output-path failure remain
FAIL_RETAINED. Its exact misplaced sdist was recovered and checked, not turned
into a passing original command. V3 is the current fresh successful producer/
consumer; v1/v2 artifacts and all failed/passing logs remain historical evidence.

## 8. Limits And Next Ownership

- Qualified Level R is not Level E/X, covariance/MI/contribution, policy parity
  or venue execution. Q121-14 owns those analyses;15/16 own shared rendering and
  final installed release integration. No #72 issue or cross-phase requirement
  is independently closed by these helpers.
- Scope uses exact-only TWR, full economic funded NAV, explicit flow knowledge,
  caller-provided FX and pinned runs. Unknown attribution/corrections/flows block
  affected outputs; unsupported capital bases do not become TWR.
- Full redemption needs a scope-end/segment policy; it is not invented as a100%
  investment loss. Recapitalizations and missing observation rights never stitch
  a single investment track record.
- JSON complete-table prefixes, POSIX no-follow folder security and trusted
  resolvers are the tested source scope. No arbitrary callback sandbox or every
  storage format is claimed. Unit/physical paths inherit their manifest vintage;
  a chart timestamp is not as-of allocation permission.
- Negative economic evidence is retained; this deterministic archive phase does
  not study alpha profitability, infer improvements from zero fills or promote
  any sampler/selector/meta-learning policy.

## 9. Cleanup And Handoff

The [cleanup report](../../maintenance/Q121_13_CLEANUP.md) and
[qualification receipt](local_qualification.json) record host-visible process/FD/
maps checks, exact registered inactive scratch, protected hashes and actual
free-byte change. Core/native artifacts, original receipts, source, private data,
the borrowed offline libraries and existing environments are retained. Disposed
consumer targets need fresh installation before reuse. No service was stopped.

Current source has no known unresolved in-scope correctness blocker. This
statement does not erase the historical31source locks or certify downstream
statistics, rendering, remote or release gates. Next implementation requires
separate owner approval of Q121-14.
