# APF Evidence And Return Contracts

Status: implemented; current certification is in [the phase report](phase-report.md)
and [source-final qualification](local_qualification.json). This specification
is not itself an execution receipt.
Authoritative scope: [Q121-13](../../../upgrade/implement.md#q121-13) and
[guide Q121-13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-13).

## Authority And Migration

`quantbt.diagnostics.QuantBTDiagnostics` is the canonical service; `APF` is its
class alias and `service.apf()` delegates to `prepare_returns()`. Existing
`AlphaDiagnostics`, Mode 4/5 selection, execution endpoints and raw accounting
are unchanged. This phase does not implement Q121-14 statistics/contribution,
Q121-15 certified rendering or Q121-16 release qualification.

Reused owners: `mode5.dossier.records.Record` for immutable canonical JSON;
`ReportingContractV1`, `AccountObservations`, `reduce_account` and its drawdown
scan for compatible flow-free unit-path metrics. Existing `ArchiveReview`
continues to own Mode 4/5 research reuse rights, not the account return ledger.
Its schema is not repurposed into a physical-account archive. `MetricSupplement`
is deliberately not used: its drawdown bound cannot represent losses above100%.

New contracts represent previously absent semantics, not a second account:
`RunKey`, `EvidenceManifest`, `EvidenceBundle`, `APFPlan`, `APFResult` and
`FlowAwareReportingContractV1`. Every run binds namespace/producer/run/revision,
alpha code/lineage/parameter digest or schedule, physical reporting scope,
source revisions, stage, data role, observation vintage and committed watermark.
Resolved source manifests require a semantic `table_digest`. Frame admission
creates it from canonical table content; a retained digest cannot silently be
replaced when data changes. Resolver outputs must match their admitted manifest.
An unbound manifest is an explicit frame-admission template, not a certified
catalog entry. Revisions preserve old bound inputs.
Explicit `data_role_intervals` preserve mixed IS/OOS roles; folder names never
grant causal rights. Content hashes establish identity, not external truth.

## Owner-Approved Exact-Only Policy

The additive reporting basis is `net_mtm_twr_v1`. The old contract still rejects
`ReportingContractV1.cashflows != "none"`. No implicit Modified Dietz, return on
margin, guessed capital, peg, alpha attribution or normalization-triggered
execution is allowed.

For ordered external flow boundaries, quantities are issued/redeemed at the
pre-flow unit price: `units += external_flow / (pre_flow_NAV / units)`.
`post_flow_NAV = pre_flow_NAV + external_flow` must reconcile. A period's simple
return is `closing_unit_NAV / opening_unit_NAV - 1`; log is defined only for a
strictly positive gross return. Total return, elapsed CAGR and investment DD
use that same unit path. A nanosecond year is explicitly `year_days * 86400s`;
the default registered here is365 days, not an unstated trading-day conversion.
Boundary reconciliation uses relative tolerance only, not an absolute currency
epsilon. Log returns derive from positive unit NAVs directly, so simple-return
rounding near-1 does not turn a tiny positive NAV into bankruptcy.

Flows at an observation timestamp use explicit microstep `sequence`; beginning,
middle and end of period are not interchangeable. A scope-entry baseline is a
valuation, not a synthetic zero-return row. Flow quantities use the manifest's
fully valued NAV currency; other-currency flows need authority-provided native
valuation, rather than an inferred conversion at a later timestamp.

Externality follows the declared scope. Internal transfers require two linked,
balanced legs within that scope. An allocation can be external for a sleeve and
internal for its containing fund. Fees, funding, interest, rewards, PnL and loan
principal are never neutralized as investor flows; loan proceeds must already
have their liability in full economic NAV. This service does not construct it.

Equity0 or negative is retained. The crossing simple loss and DD above100%
remain visible; invalid log/CAGR fields are null with reasons. Further returns
cannot divide by nonpositive capital. Explicit recapitalization segments restart
units without stitching a single performance track record. Unknown flow history,
missing boundaries, stale marks and calendar gaps block the affected claim;
there is no epsilon clamp, future backfill or missing-return zero fill.

## FX, Revisions And Rights

Reporting currency and risk numeraire are separate declarations. Caller-provided
FX has source/revision, event time, availability time and maximum staleness.
Eligible observations satisfy both clocks; no future nearest join or stablecoin
peg. Whole economic NAV is converted before returns; this is not a replacement
for valuing each balance/liability in the financial authority.

Source dependency rows bind valuations/fills/fees/flows/carry/settlement/rewards.
A dependent fact must reference the actual source revision; independently sourced
facts retain separate provenance. Unknown reconciliation, stale dependencies or
cycles block normalization. No derived payment is silently replayed. Original
and revised snapshots remain separate; a new revision cannot enter an older
as-of catalog merely because its economic timestamps are old.

Comparability is purpose-specific: exact coincident intervals, sample counts,
roles/stages, risk/capital/economic differences and remediation are disclosed.
Account-only evidence is not an alpha sleeve. No Level E/X certification comes
from a return panel. Pairwise support and complete joint sample planning remain
separate; covariance/allocator work is explicitly Q121-14, not performed here.

## Storage, Cache And Output

Directory inputs are manifest-first and committed-only, with checksummed bounded
JSON table artifacts. Frame inputs and trusted caller resolvers lower into the
same immutable `EvidenceBundle`. Unknown formats, pickle/alpha execution,
traversal/symlinks and conflicting identities are rejected. Source roots are
read-only. Resolvers are trusted caller code, not a sandbox for arbitrary Python.
No built-in HTTP, database, live credential or deployment dependency is added.
Current storage is bounded JSON tables, not a universal Parquet/CSV reader.
Legacy/result adapters project the declared canonical columns; catalog discovery
reads metadata before selected-run artifacts. A JSON prefix must itself be a
complete table. Producers must retain immutable revision files/chunks; mutating
an earlier JSON array in place is not append-only evidence. Pinned RunKeys are
required; automatic best-run/latest-representative selection is not activated.

Cache identity includes the entire evidence and plan, including flow/FX/role/
revision/clock/view versions. Cache hits do not bypass source admission. Sample
plans bind the complete universe and valid intervals; changed universes cannot
reuse a stale optimizer matrix. The bounded LRU retains immutable records only.

`APFResult` contains canonical chart-ready rows, statuses and finite JSON;
explicit pages do not silently truncate the original result. Export creates a
new output root outside source archives and commits only after durable files.
Public disclosure omits private account/run detail. Chart consumers read fields;
they do not recalculate financial paths. Shared rendering certification remains
Q121-15/16.

Unit and physical boundary paths carry `available_at_ns` and inherit their
parent manifest's knowledge vintage and snapshot identity. Causal consumers
require permission from the parent and the published row clock. A return row's
`available_at_ns` includes the valuation and flow inputs and the unit NAV
state in its segment. Read `valuation_available_at_ns` for the closing mark's
receipt clock. Before receipt, the row reports `valuation_status=NOT_AVAILABLE`
and `VALUATION_NOT_AVAILABLE`. The source's eventual status appears when the
valuation is available. Recompute a previously materialized panel from the
archived inputs before relying on its derived row clocks under this contract.

Physical funds growth uses the qualified opening and closing NAV. Physical
funds drawdown also requires the full observed mark grid and admitted flow
boundary valuations. A pending or unvalued boundary makes full-period
drawdown unavailable even when both endpoint valuations support growth.
The physical metrics require reconciled full economic NAV and a compatible
capital basis. The panel can still display the source observations for review.
An FX conversion that rounds a nonzero amount to zero makes the converted
mark or flow boundary unavailable with `FX_CONVERSION_UNDERFLOW`.
Recompute retained reports from their source archives to recheck boundary
coverage.

`resample_returns` reads the opening and closing unit NAV of each exact
bucket within a single segment and data role. It preserves a terminal zero
or negative NAV and returns a log return only when all component intervals
support it. The bucket's `available_at_ns` is the latest readiness clock of
its opening mark and component intervals. A historical panel without
the corrected source clocks can supply descriptive values with a null
bucket clock. Recompute it from the source archive for causal use.

Exposure table presence alone never certifies Level E. Exact/full redemption
requires an explicit scope-end/segment treatment; the service preserves its
pre-redemption unit path and does not invent a100% investment loss.
