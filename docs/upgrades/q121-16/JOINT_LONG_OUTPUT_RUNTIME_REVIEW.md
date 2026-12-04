# Joint Long Accounts - Full Output And Runtime Capacity Review

## Disposition

**SOURCE ROW BOUNDS AVAILABLE; COMPLETE BYTE/RSS ADMISSION REMAINS MEASURED.**

For the five frozen 730D requests, the dominant numeric output is below the
explicit 512 MiB decoded ceiling, conditional on the unchanged shared 4,096-order
contract. This is not a complete archive-byte certificate. No source proof in
this review guarantees 128 MiB encoded output or peak RSS below 2 GiB. Keep the
approved measured-output admission, preserve every field, and stop on overflow.

There is no newly demonstrated deterministic full-output overflow beyond the
old root-header problem. Archive V2 addresses that problem by chunking the full
metadata document, not by deleting issues, observations or audit rows. Remaining
gates are listed below; none justifies a Rust/order/observation capacity change.

This is a source/doc-only review. No Python, imports, tests, packet decoding,
native calls, accounts, optimizer, build or network work was performed. Only
this new document is authored. Parent source is concurrently changing; reconcile
the cited paths with its next seal rather than treating this document as a pin.

## Frozen Scope And Counting Basis

Use the exact identities and derivation in
[the tightened emitter review](JOINT_LONG_EMITTER_TIGHTENING_REVIEW.md).
The input witness is `joint-long-inputs-04/result.json`, SHA-256
`95bcfd42ee5f2c94e21da56ccfe7d26f0999b1b51708cb19025a7654caba920d`.
Opening is `1640995200000000000`, closing `1704067200000000000`;
there are 730 daily grids and one continuous owner per independent arm.

All bounds below retain full event capture and audit. They use unique-ID,
zero-latency, limit IOC orders only: no amendment, recorded reports, business
response plan, GTD, package, queue algorithm or liquidity-book profile. Define:

| Symbol / count | P0 | Pcash5 / Pcash10 | Pnew5 / Pnew10 |
|---|---:|---:|---:|
| `S`: history snapshots, upper | 72,273 | 72,282 | 122,568 |
| `N`: fresh orders/commands, upper | 2,920 | 2,920 | 4,096 |
| `R`: order report rows, upper `2N` | 5,840 | 5,840 | 8,192 |
| `K`: non-order account reports, upper | 2,191 | 2,194 | 2,194 |
| `L`: non-order source trace rows, upper | 43,067 | 43,070 | 43,070 |
| `A`: controller audit rows, upper | 0 | 0 | 122,631 |
| Maximum wallet / position keys per history row | 2 / 1 | 3 / 1 | 3 / 2 |

`L` counts FX, marks, entitlement/payment and conversion events, not every
scheduler dispatch. In particular, the 35,038 TA configuration/open/range nodes
are order events, not another 35,038 carry-trace rows. See
[runtime.rs:657](../../../rust/crates/quantbt-engine/src/account/carry/runtime.rs#L657)
and [financial_output.rs:277](../../../rust/native_event/src/financial_output.rs#L277).
`R` is not `128N`: partial IOC cancels its remainder in the same fill report.
The configured 128 reports/order is a guard, not the row forecast for this route.

The order ceiling remains authoritative. An additional command beyond the
lifetime arena is a failed horizon, not a completed account with fewer actions.
The unresolved failed/nonfinishing TA-exit term in the emitter review remains
unresolved here. Observation V2 remains 200,000 snapshots / 2,000,000 cells.

## Full Field Cardinality Map

All widths below count primitive array payload, including validity masks;
they exclude JSON strings/descriptors, NPY/ZIP framing and Python/Rust objects.

| Output group | Row upper and primitive payload |
|---|---|
| Native observation history and public `observation_history.buffers` | Each has `S` rows; both are traversed and charged. Formula below. Each issues list has `S` entries even when every entry is empty. |
| Financial wallet postings: `posting_metadata`, `posting_counts` | `W <= 15N + 2191 + 6I` rows; 72 B/row, with `I=0` for P0, otherwise 1. |
| Financial position postings: keys/lots/basis | At most `N` rows; 80 B/row. |
| Carry trace | At most `L` rows; nine int64 fields = 72 B/row. |
| Final balances / positions / account NAV | At most 3 wallet rows, 2 position rows, 1 account row; respectively 64 / 32 / 13 B before separate liquidity columns. |
| Final liquidity / carry liquidity | At most 3 rows each; five / ten int64 fields per row. |
| FX validity | At most 3 current asset rows, not one row per historical FX event; five int64 plus four uint64 fields = 72 B/row. |
| Financial reservations | Successful drained IOC execution has none. A retained prefix can have at most `N` reservations and `3N` resources; count BOTH signed and unsigned metadata (64 B/reservation) plus 24 B/resource. |
| Capital flows / transfer claims | Empty in this exact profile. Conversion is not external Capital and uses receivable/locked buckets, not a transfer-claim history. |
| Product trace, basis, claims, risk/scenario/profile arrays | Empty: no product bundle or managed product set. Do not multiply a product schema by `S`. |
| Financial final risk arrays | Empty/optional unavailable for this request without a separate financial risk request; order preflight `initial_risk` is not a final risk report. |
| Native TA controller | One optional report; full audit has `A` rows and 153 B/row plus string dictionaries. Configuration/status/position fields remain metadata. |
| Order commands | At most `N` rows; 96 B/row plus optional early-rejection text. |
| Order final records | At most `N` rows; 203 B/row. Final reserve resources add 30 B/resource, at most `3N` for a retained prefix. |
| Order reports / report-definition mapping | At most `R` rows; respectively 156 and 16 B/row. Text reasons remain metadata. |
| Order fees | At most one fee per actual fill, hence at most `N` rows; 20 B/row. |
| Non-order account reports | At most `K` rows and `K` operation IDs here; `49K + 8 + 8J` bytes, `J <= K`. Pointer has `K+1` entries. |
| Instrument definitions / fee rules | 3 bindings and at most 6 role fee rules; 100 B/binding and 32 B/fee rule, plus exact-value strings. |
| Rule history / fee-volume rows | At most 3 definition rows (36 B/row), 3 fee-volume keys (16 B/row), plus finite aliases. No revision-event history is requested. |
| Business responses / report frontiers | Both `None`; not a quadratic frontier table for these requests. |
| Package / algorithms / liquidity nested outputs | `None`; retain their presence/absence rather than omitting fields. |
| Other scalars, enum/array schemas, metadata, exception/capture errors | Retain all. Row bounds above are not bounds on their serialized text bytes. Getter errors are capped at 256 entries but still make full capture uncertified. |

Financial field authority:
[struct:14](../../../rust/native_event/src/financial_output.rs#L14),
[adapt:161](../../../rust/native_event/src/financial_output.rs#L161),
[carry attachment:257](../../../rust/native_event/src/financial_output.rs#L257),
[getters:288](../../../rust/native_event/src/financial_output.rs#L288).
Product basis requires an explicitly managed instrument:
[lifecycle.rs:247](../../../rust/crates/quantbt-engine/src/account/products/lifecycle.rs#L247).
Order column authorities:
[commands:106](../../../rust/native_event/src/order_output/commands.rs#L106),
[orders:144](../../../rust/native_event/src/order_output/orders.rs#L144),
[reports:171](../../../rust/native_event/src/order_output/reports.rs#L171),
[account:38](../../../rust/native_event/src/order_output/account.rs#L38),
[instruments:104](../../../rust/native_event/src/order_output/instruments.rs#L104),
[rules:51](../../../rust/native_event/src/order_output/rules.rs#L51).
Frontiers are conditional on the absent business plan:
[output.rs:95](../../../rust/crates/quantbt-engine/src/orders/execution_v1/output.rs#L95).

### Posting Bound, Not One Posting Per Operation

A fresh order can commit one reserve, one release and one fill operation;
immediate IOC termination does not re-reserve a residual. Three unique resource
currencies yield at most six wallet changes per reserve or release. Spot fill
has at most two principal changes plus one fee; derivative fill no more than
that. Hence the conservative `15N` wallet-posting bound. Funding adds at most
2,191 cash postings; conversion lock, acceptance and payment add at most six.
This gives `W <= 45,991 / 45,997 / 63,637` respectively. Accepted financial
operations are bounded separately by `3N+K`, at most 14,482, below 262,144.

This uses the actual change journal, not seven buckets times an operation count:
[resources.rs:155](../../../rust/crates/quantbt-engine/src/account/carry/orders/resources.rs#L155),
[fills.rs:81](../../../rust/crates/quantbt-engine/src/account/carry/orders/fills.rs#L81),
[operations.rs:260](../../../rust/crates/quantbt-engine/src/account/native_currency/operations.rs#L260),
[reserve/release:406](../../../rust/crates/quantbt-engine/src/account/native_currency/operations.rs#L406),
[transaction.rs:599](../../../rust/crates/quantbt-engine/src/account/native_currency/transaction.rs#L599),
[conversion:94](../../../rust/crates/quantbt-engine/src/account/carry/transfers.rs#L94).

## Dominant Decoded Payload Calculation

For one history, let `B`, `P`, `V`, `Q` be its total wallet, position, present
price and account rows over all snapshots. The exact primitive-width expression is:

```text
H = 106*S + 32 + 64*B + 33*P + 48*V + 13*Q
Q <= S; V <= 5*S
H <= (520*S+32), (584*S+32), (617*S+32) for P0, Pcash, Pnew
```

The four offset vectors each add one opening int64, accounting for `+32`.
Native field/row packing is at
[financial_observations.rs:114](../../../rust/native_event/src/financial_observations.rs#L114)
and its complete array roster at
[line 184](../../../rust/native_event/src/financial_observations.rs#L184).
The public adapter owns its own buffers; capture explicitly traverses both at
[joint166_archive_columns.py:159](../../../tools/q121_runtime/joint166_archive_columns.py#L159).
Blob deduplication may reduce physical disk, not these logical charged bytes.

Controller audit uses three uint64, seven int64, three int128, one float64,
one bool, two uint32 dictionary codes and eight validity masks: 153 B/row.
Two UTF-8 dictionaries/offset vectors are additional. No field is dropped:
[audit schema/codec:12](../../../tools/q121_runtime/joint166_archive_columns.py#L12).

| Conditional component upper, bytes | P0 | Pcash5 / Pcash10 | Pnew5 / Pnew10 |
|---|---:|---:|---:|
| Both full history numeric views `2H` | 75,163,984 | 84,425,440 | 151,248,976 |
| Controller audit row payload `153A` | 0 | 0 | 18,762,543 |
| Wallet postings `72W` | 3,311,352 | 3,311,784 | 4,581,864 |
| Position postings `80N` | 233,600 | 233,600 | 327,680 |
| Carry trace `72L` | 3,100,824 | 3,101,040 | 3,101,040 |
| Above plus command/order/report/fee/account-report columns below | **83,870,615** | **93,132,890** | **180,862,817** |

The last line adds `299N + 172R + 20N + 57K + 8`. It is a subtotal of the
named families, NOT a full financial archive upper. For retained prefixes add
at most `226N` for both reservation representations and resource groups; a
successful drained IOC account instead has zero final reservations. Also add
the small terminal/instrument/rule arrays, audit dictionaries, all metadata,
NPY/ZIP framing, segment records, intent, manifest and COMMIT.

Actionable interpretation: the dominant Pnew subtotal is about 173 MiB, not
512 MiB. This leaves substantial decoded room, but it does not turn the
unbounded-in-this-review residual terms into zero or certify their total.
The archive's `raw_bytes` is NOT just `sum(array.nbytes)`: it charges the larger
of NPZ length and expanded members, headers/records and global metadata too.

## Archive V2 And Remaining Gates

The [runtime admission](JOINT_LONG_RUNTIME_ADMISSION.md) prospectively sets
512 MiB decoded / 128 MiB encoded / 64 MiB metadata / 1,024 segments / 1 MiB
chunks per account. Exact code authority:
[V2 limits:13](../../../tools/q121_runtime/joint166_archive_v2.py#L13),
[segment accounting:98](../../../tools/q121_runtime/joint166_archive.py#L98),
[global envelope:235](../../../tools/q121_runtime/joint166_archive.py#L235).

1. **Explicit decoded override.** `Limits()` still inherits the 128 MiB default.
   The long worker currently explicitly supplies `max_raw_bytes=512*1024**2`;
   preserve that in the sealed entry. The shared store's 192 MiB per-blob guard
   is not a 192 MiB aggregate limit for this chunked archive.
2. **Metadata and segment census.** V2 chunks the complete canonical JSON tree;
   its 64 MiB metadata limit is separate, and repeated per-snapshot issues remain.
   Let `F` be the number of nonempty primitive arrays including the metadata
   array, `x_j` their raw sizes, and chunk size `c=1 MiB`. Segment count is
   `1 + sum(ceil(x_j/c))`, not simply `ceil(total/c)`. Enumerate the actual
   descriptor roster, include string dictionaries, and retain reader equality
   checks. Numeric totals alone do not prove the 1,024-segment bound.
3. **Encoded bytes are a measured gate.** No upper below 128 MiB is established.
   Arbitrary numeric bytes need not compress; gzip/NPZ framing can expand them.
   Pilot ratios or dedup cannot certify this threshold. Writer/reader both count
   logical encoded references and records, even if physical blobs are shared.
   Keep the cap; publish full chunks before assertions and retain failure custody
   on overflow. Do not truncate fields, rerun finance or raise caps after outcomes.
4. **Derived accounting JSON is separate.** `audit_history` can emit up to `S`
   unavailable rows and up to `S` equivalent-frontier rows, not just 730 daily
   summaries. Its separate 32 MiB document must retain both complete tables.
   Current source at
   [joint166_accounting.py:785](../../../tools/q121_runtime/joint166_accounting.py#L785)
   gives row bounds, not a 32 MiB serialized-byte proof. Keep measured document
   admission and the compact hash reference; never insert it into the financial
   header or discard detail to pass 256 KiB / 2 MiB report caps.
5. **Failure/partial output remains uncertified.** Exceptions, capture errors,
   partial native owners and incomplete manifests have distinct custody states.
   The 256-error count is not an error-text byte certificate. Existing chunks
   and owner must be retained if complete capture fails, as required by
   [failure handling:157](../../../tools/q121_runtime/joint166_archive.py#L157).

None of these is a newly proven deterministic overflow in the five inputs.
They are the exact remaining conditions for honest measured admission, rather
than an invented complete static output bound.

## RSS 2 GiB Is Not Implied By 512 MiB Decoded

Native linked observation rows retain valuations/maps alongside array adapters.
The native history getter re-adapts all rows; array getters then clone their
vectors. The public snapshot adapter separately seals byte-owned buffers:
[financial_output.rs:295](../../../rust/native_event/src/financial_output.rs#L295),
[native getter copies:172](../../../rust/native_event/src/financial_observations.rs#L172),
[public snapshot:264](../../../src/quantbt/backends/financial_observations.py#L264).

Capture additionally materializes a controller list of dictionaries before
column encoding. Cold `decode_audit` expands columns back into Python scalars,
lists and `A` dictionaries. Reader array reconstruction holds chunk byte parts
and joined bytes transiently; metadata decoding also materializes text/tree.
These object sizes are not bounded by the 153 B/row stored representation:
[audit decoder:79](../../../tools/q121_runtime/joint166_archive_columns.py#L79),
[reader:326](../../../tools/q121_runtime/joint166_archive.py#L326),
[metadata decode:45](../../../tools/q121_runtime/joint166_archive_v2.py#L45).

The current long worker retains the original result while reading the cold
packet and invoking ownership/deepcopy/pickle proofs. Thus original native
state, public buffers, cold buffers and temporary copies can coexist. Streamed
derived JSON removes an avoidable whole `asdict` copy but does not remove those
other owners. Source widths alone cannot certify RSS below 2 GiB.

Keep one worker/thread and measure the owned process tree through prepare,
simulate/adapt, capture, cold reconstruction, ownership checks and accounting,
not just around the native loop. Preserve stage peaks and polling limitations;
transient allocation between polls is not proved absent. Release only finished
temporary owners under the parent's ownership contract, never account history,
requested audit or custody needed after failure. No extra account or repeated
data decoding is requested by this review.

## Parent Handoff

Proceed only through the already approved source/identity/codec gates and
bounded measured runtime admission. Keep 730D, 48 anchor identities, economics,
clock conventions, all five arms, 4,096 lifetime orders and observation V2
unchanged. Before each unique intent, verify current source and exact input
hash; during capture retain complete output and actual raw/encoded/segment
counts. After capture, report accounting, resource and measurement support
separately. A capacity/accounting failure is not missing Sharpe support and is
not converted into a successful long-horizon result.

This review neither authorizes a new native budget nor claims financial PASS,
speedup, independent OOS or full phase closure. Stop writes after this document
is handed to the parent for source sealing.
