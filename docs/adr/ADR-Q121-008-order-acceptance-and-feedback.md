# ADR Q121-008: Order Acceptance, Quantities And Actual Feedback

Status: registered before Q121-08 implementation/test outcomes.
Owner approval: sequential Q121-07 ->08 ->09 overnight package. No10, remote
workflow, version bump or publication. Q121-07 closed at `0a05b27`.

## Authority And Compatibility

Reuse the existing generation-safe `OrderArena`, aliases and lifecycle indexes.
One run has one authoritative order state and one authoritative financial state;
a client projection is a knowledge-filtered observation, not another account.
Canonical transition/quantity primitives must be reusable by specialized storage
under guide31.6. Do not implement an independent callback-side order simulator.
The existing versioned bar command contract remains reproducible. Its historical
leaves-quantity amendment convention must not silently become total quantity.
New semantics require a version/capability check, explicit opt-in and actual
public-route proof. Enum presence, helper replay or a generated static tape is
not a reactive execution certificate.

The reviewed integration uses mutually exclusive session variants, not two
accounts synchronized in Python. The native-currency variant extends the existing
`CarrySessionV1` dispatcher with order/receive/decision actions; it owns the same
`FinancialAccountV1` and Q121-03 clock. The existing feedback FFI wrapper may host
that variant, but its legacy tentative-bar rewind MUST NOT rewind a committed
financial fill. Client state is a received-fact projection, never an unfiltered
read of exchange state. The actual public event-driven opt-in must call the user
strategy at those receive/decision frontiers; a prescribed fill tape is not enough.

## Frozen Modeled Profile

This is a deterministic synthetic/replay contract, not an OKX/Binance profile.
No venue field mapping is inferred. Orders, commands, revisions, tasks and fills
have separate numeric identities. IDs are never recycled inside a run. Command
retry with identical content is a no-op; conflicting reuse is an error.

Lifecycle and pending action are orthogonal. Submitted is not accepted;
acceptance creates working demand. A rejected submission cannot own a working
reserve. A cancel request preserves working demand/resources until effective
cancel, except quantities actually filled in the interval. Terminal state keeps
filled quantity and terminal remainder. A late report is eligible when its
execution precedes cancel-effective, even if received after the cancel ack.

The new amendment contract is TOTAL accepted quantity, not new leaves. Cumulative
filled quantity never decreases because of an amendment. A total below already
filled quantity is rejected and the old working revision remains. A same-price
quantity reduction retains priority; price change or quantity increase loses
priority at effective acceptance. Failed amendment retains the old revision.
Cancel-replace consists of distinct effects, not an implicit atomic transaction.

## Units, Fees And Budgets (ADJ-03)

Declare size unit (base, contracts, quote) and multiplier before acceptance.
Contract notional is `abs(contracts) * multiplier * price`. A quote-notional
budget caps only cumulative trade notional. A fee-inclusive quote budget caps
trade notional plus debits in that quote currency. A base-paid fee reduces net
base received, not quote spent; a third-currency fee needs its own available
balance/reservation and cannot be treated as quote by display-FX conversion.
Negative maker rebates remain signed financial facts, not negative quantity.
Anticipated rebates do not finance extra accepted size: fee-inclusive preview
counts positive quote fee debits; actual signed rebates still post once in the
financial authority. This conservative sizing rule is explicit, not venue mapping.

Use the shared instrument quantity quantum and shared native-currency rounding
policy. Quantities round down to tradable lots before preview. Reserve only the
unfilled accepted demand under the declared price/fee bound. Terminal dust and
unspent quote remain explicit; neither means 100% completion. Fee minimum and
per-fill rounding apply at each actual fill, so splitting is not presumed free.

The unreleased modeled profile explicitly chooses incremental or cumulative
source-report algebra. Synthetic matching emits that chosen representation;
recorded cumulative snapshots require the corresponding actual financial delta
before quantity can change. Repeated totals without a new execution reconcile
quantity only. A source cannot assign the native owner's economic ordinal.
Actual financial corrections retain original as-observed resource decisions;
the runtime first qualifies terminal lots-denominated orders and the latest
cumulative snapshot. Working-order/quote-budget/nonlatest-cumulative correction
combinations remain explicit errors until their additional unit/resource
reconciliation is qualified, not an assumed Cartesian capability.

Registered tiny oracles (prices/amounts in stated native units):

- Quote-notional100 at price10, multiplier1, fee1% in quote: base10, quote debit101.
- Total quote debit100 with the same linear fee and base lot0.01: base9.90,
  notional99, quote fee0.99, debit99.99, unspent0.01.
- Quote-notional100 with1% fee in received base: gross base10, fee0.10,
  actual available output9.90. The next leg may not spend10.
- Cumulative execution reports1,2,3,3 produce total3, never9. Changed content
  for the same logical fill requires an authorized increasing correction revision.
- Accepted total10, actual3, amended total8: filled3/leaves5. Amendment total2
  is rejected, preserving the last valid accepted revision and filled3.

Exact money counts, quantity counts, IDs, masks and timestamps compare exactly.
Floating analytics retain abs1e-8 + rel1e-12 from Q121-07, not a new tolerance.

## Admission, Matching And Atomicity

GTC retains eligible remainder; IOC cancels immediate unfilled remainder; FOK
previews the entire eligible request against price, risk, fee and shared liquidity
before any commit; GTD expires at its explicit effective boundary. The
boundary-first policy resolves ties unless a registered source/cause edge wins.
Post-only crossing is rejected, never silently charged as taker. Reduce-only
cannot increase or reverse inventory. Self-trade prevention is cancel-taker for
the same explicitly identified ownership scope; no self-cross fills or fees.
An arriving taker is checked against its own older resting orders whether or not
an outside level is available. With bar liquidity an eligible bar is still needed.
Unsupported combinations, reference levels, trigger feeds and market-to-limit
profiles fail explicitly. An unsupported venue-native OCO is not synthetic OCO.

Reduce-only does not redefine the requested denominator: accepted target10 with
only3 reducible units may execute at most3 and must retain terminal remainder7,
not claim10 filled. Under FOK, inability to execute the whole accepted10 means
zero commit. Original task demand and accepted order demand remain separately
reported if a declared admission policy revises the latter.

One FOK's preview failure leaves account, reserve, order demand and simulated
liquidity unchanged. Two independent FOKs are NOT an atomic package. A successful
callback with one business-rejected command keeps other accepted command effects;
a raising callback discards its unsubmitted staged batch. Committed fills are
never rolled back to manufacture a successful result; corrections compensate.

## Clocks, Corrections And Feedback

Exchange execution/effective time, local availability and client receive time
remain distinct using Q121-03 causal-clock frontiers. Account state follows
actual facts; client strategy/getters see only facts available to that actor.
As-observed decisions stay immutable when a correction arrives. A restated
analysis is labeled as such and cannot replace historical causal decisions.
Price corrections delegate monetary/basis/entitlement effects to Q121-04/05/06.

A cancel acknowledgement may overtake an execution report. For this modeled
profile it exposes terminal status and the execution-detail watermark, not
unreceived fill prices/fees or an unfiltered account snapshot. Client cumulative
quantity/remainder fields remain explicitly unavailable until that execution
prefix is received; unavailable is not zero. Known inventory is labeled as
received-execution knowledge, not a guarantee of current exchange inventory.
The final audit keeps authoritative physical quantities separately. This avoids
both leaking an unreceived fill through acknowledgement totals and encouraging
replacement sizing from a falsely complete client position. A later venue
profile that includes executions inside acknowledgements must declare their
logical identities and reconcile their eventual separate reports exactly once.

For the new opt-in order profile, external event IDs are below2^56 and external
source IDs below2^63. Setup/decision nodes use the2^56 namespace, generated
order/feedback events the2^57 namespace, and order financial operations start
at2^61 (carry financial operations retain2^62). Capacity checks prevent overlap.
This reservation avoids assigning earlier generated IDs by scanning unseen
future IDs. Existing legacy/carry contracts keep their old ID bounds. Numeric
order IDs stay within the existing nonnegative int64 alias-index range; command,
task and revision identities remain distinct uint64 values, never float IDs.

Required public/reactive golden trace (guide39.2): primary target10 fills3 at10;
client learns at12 and requests hedge-3; actual hedge fills-2 at16; cancel requested
at20; actual hedge fills-0.5 at22; cancel effective24 releases only0.5; replacement
fills-0.5 at28. Actual residual integral is27 BASE*seconds, primary completion30%.
Receive times for each later report are explicit fixture inputs. A delayed report
must not disappear, appear early, double-charge fees or fabricate a full hedge.

## Certification And Bounds

Tiny independent amount/transition goldens precede targeted property tests,
public static/generic/reactive/intrabar overlap, affected regressions, then matched
short controls. Score/compact/audit must preserve financial results and safety
counters. Capture actual backend, native hash, source identity, clocks and first
divergence; unsupported downstream package/book algorithms retain their owners.
Detailed queue/liquidity09, parent algorithms10 and N-leg/native-spread11 are not
certified by an08 enum or single-order fixture.

One OS-locked build/test owner, one numeric thread, aggregate RSS2GiB,
scratch4GiB, retained64MiB and disk reserve5GiB. No optimizer/private alpha runs,
new environment or network. Cleanup only registered inactive reproducible
scratch after host checks, preserving exact artifacts, all failures and source.
