# Supplied pending product claim total revision

27 November 2026 UTC. [Admission](PENDING_CLAIM_REVISION_ADMISSION.md),
[ADR](../../adr/ADR-Q121-017-pending-product-claim-revision.md),
[result](pending_claim_revision_result.json). This qualifies supplied actual
claim-total revisions through the existing FinancialAccount/CarrySession.
Automatic fill-price/quantity dependent remeasurement after settlement remains
required separately. Whole requested completion is false. No CI/release/push,
default promotion or unrelated arb/orderbook/FFI work.

## Existing endpoint and authority

Use the existing optional product bundle, with exact native count units:

```python
from quantbt.core.product_lifecycle import ProductEvent

revision = ProductEvent(
    event_id=205, kind="claim_revision_v2",
    payload=(original_settlement_event_id, revised_TOTAL_count),
    economic_at=110, available_at=110, source_id=205,
    source_sequence=0, revision=1,
)
```

The event supplies a new TOTAL entitlement, not a cash delta or a newly inferred
official fixing. Increasing revisions require exact prior claim lineage. A
claim originally20 with15actually received has remaining5. Revising total to10
leaves the same15cash and creates payable5. Actual refund5 later discharges it.
The reverse payable/receivable case is symmetric. Fully paid claims can gain a
new obligation. Zero/unchanged totals, repeated revisions and payments conserve
the same native values. Original payments and original settlement facts remain
immutable; current claim amount/remaining/revision and append-only operation
rows provide the effective view.

`PendingSettlementRevisionV2` posts only receivable/payable changes and the
currency-compatible realized settlement delta. It never pulses available cash,
changes quantities/basis, or creates a fill. Foreign coin payout counts never
add to quote-denominated realized counts. The same native preview commits
account effects and product metadata atomically. Stale/unknown/overflow/fee/
incompatible legacy lineage refusals retain the exact prior state.

The new required capability is `financial_product_claim_revision_v2`, with an
exact v2 descriptor. The existing product bundle/schema and bridge are reused;
old readers reject required support before financial execution. Product trace
action8 means claim total revision. V1 `adjustment` remains a fully paid,
retain-observed CASH delta. Mixing it with V2 total lineage refuses explicitly.
V1 requests/defaults and ordinary matching retain their original semantics.

| Qualified profile | Backend/retention | Authority | Default | Current artifact |
|---|---|---|---|---|
| `fill_replay(native_currency_v1)` with supplied `claim_revision_v2` | Rust/audit | same FinancialAccount + CarrySession | opt-in event |711core/d70bf155, native09/2d680136|
| immutable-request financial feedback continuation, pending received decision | same native owner/audit | full typed state, actual history, caller bytes | explicitly armed checkpoint | same pair, QBTFC001 appended enum variants |

This financial-fact profile does not certify a venue matcher, arbitrary partial
liquidity, native margin/hedge, shared strategy/package ownership or automatic
post-settlement fill repricing. Those remain required implementation work.

## Independent actual account and outcome controls

Source and each repaired wheel/sdist target execute five new positive accounts
and one expected legacy-mix refusal;15complete public accounts,3guarded prefix
errors. A source report initially returned invalid because its strict audit
reader lacked the new operation kind. Its complete native output, metadata and
invalid report remain untouched. The schema repair recognizes exactly the new
typed fields; bad/missing/extra/truthy/overflow rows still refuse. The original
account is read cold to repair its report, with no financial replay. One native
producer is reused; a second core producer is the registered reader successor.

| New complete public control, per target | Terminal reporting counts | Native fees | Closed action net |
|---|---:|---|---:|
| long, partial overpayment then refund; gross10, funding−5 |1003 USD units|2 USD|3|
| short, overpayment then receivable refund; gross−10, funding+5 |993 USD units|2 USD|−7|
| inverse coin claim, actual .2coin sale at125 |1022 USD units|3 USD|22|
| premium-paid option with revised foreign coin payout and actual conversion |100905 cents|45cents|9.05|
| two claims share one currency; revise only the first |1019 USD units|1 USD|19|

Every action is one predeclared complete physical-account lifetime. Winrates
are1/0/1/1/1 for these five separate single-action controls, not an asserted
trade-episode winrate. No equity statistic substitutes for closed PnL. The
legacy-mix prefix stops at cash1015, gross20, one original fill; it is not a
complete account or closed outcome. Native unit controls additionally cover
unpaid/fully paid/negative/zero/unchanged/repeated totals, overpayment sign
reversal, independent claims, coin rounding, foreign realization currencies,
expiry staying closed, duplicate events and atomic refusal paths.

## Actual received-knowledge and durable restoration

Three distinct two-process controls use entry3at100 with fee2, observed funding6,
expiry claim75, actual receipt50, and revised total40. At cutoff111 the actual
account owes10, while the strategy still knows receivable25; the source explicitly
declares the revision receipt at115. Restored pending views are bit-identical.
Receipt115 reveals payable10. Refund10 is known at125; another supplied total55
revision becomes known at135 as receivable15; receipt15 becomes known at145.
Terminal cash1047 reconciles gross55−funding6−fee2=47. Inherited fills=1 and
physical suffix fills=0. Product supplied receipt clocks override profile fallback
latency; the corrected fixture declared those clocks before any owner dispatch.
This is immutable-request restoration, not arbitrary appended future streams.

## Evidence, artifacts and resource exit

2158pure/source and each current installed target PASS, including30new claim
contract/reader nodes.966engine+166execution,36product,6recorded-order and12session
safety tests PASS. Architecture PASS.707existing Python members are exact; two
admission functions have default AST joins, the reader change is one strict
schema entry, and11native paths match preimages after removing only registered
opt-in branches. Existing payout/funding/matching numerical paths are unchanged.

Both installed cold readers block execution imports and validate all original
cash/position posting chains, no-fake-cash revision operations, immutable payout/
payment lineage, fee/funding vectors, all five action reports, received knowledge
and continuation work. 962raw original paths include887inherited paths.
New financial work is24owner attempts/27fills, including24complete and3refused-
prefix fills; no new prefix is unknown. All inherited failures/unknown debits
remain, including16's missing first-callback prefix0..1 and earlier failed
serialization bounds. These are not a program-wide exact fill census.

Current711core wheel `d70bf155aa4f66bb057362cc6969f2a4cca68d599ddeb4b72856bcfbefa2f71d`;
sdist `f39949652037ac6db5e874e76c7cb95255a24b2b492ce1d1bb8e0c8f90e07066`;
native09 `2d680136999a16ad80810859afa6d668798222c7179f06c29c08ef8770bcfcb1` / ELF `5b86dad31ebbcc4661efc3d9f93d31d453a0853e1333beaa01d0f5430fc9ebb1`.
One local offline native wheel, two core wheel/sdist producers and two sdist
wheel rebuilds; initial artifacts, source/output/reader/compiler failures remain.

Only the exact ignored inactive17scratch, superseded16sites and initial17sites
may retire after host PID/FD/maps review and two full inherited SHA reads. Keep
current repaired17sites, all artifacts/raw results/FAILs, source/private data,
offline dependencies,06financial dependency and protected Codex recovery archive.
The required terminal records actual reclaimed bytes and the local commit.

Next required work still includes automatic dependent fill/product claim
restatement, general imported trade/strategy/package/cost/FX-capital authority,
arbitrary append restore and native general margin/partial/async/FX/hedge.
Preserve Python V4/V5static linear-perpetual certification, Nautilus opt-in owned
stop, declared OHLC/OLHC paths, frozen V2/V3 reproduction and separate ordinary
close-target portfolio. This primitive does not close the whole requested program.
