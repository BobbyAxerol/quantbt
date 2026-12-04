# Complete imported funded and corrected order lifetimes

27 November2026UTC. [Admission](FUNDED_ORDER_HISTORY_ADMISSION.md),
[ADR](../../adr/ADR-Q121-021-funded-order-outcome-history.md),
[result](funded_order_history_result.json). The existing `with_outcome_history`
API now selects a typed V2 history for native single-account/single-currency
linear imported lifetimes with paid funding, terminal orders and committed
fill corrections. Call `current.with_outcome_history(previous)` and then
`closed_outcomes()` or `closed_outcomes(start_ns=..., end_ns=...)`. For an
independent full physical-action report, additionally attach
`with_action_history(previous)`. The report exposes
`quantbt.financial-outcome-history.v2`; no endpoint/default switch is needed.
Plain static V1 behavior remains compatible. This qualifies
reporting from actual original native books; no matching, price PnL or account
execution runs during history joins, summaries or explicit scoped reporting.

Each segment retains original source identity, committed revised vintage where
present, actual clock V2 when retained, and actual terminal order boundary.
Complete history joins cash, exact native units/rounding, lots, imported f64
basis, cumulative realization and nonoverlapping knowledge frontiers. First
segment supplies the flat lifetime opening. Stable original root/event IDs
must be unambiguous across owners. Pending orders, reserved resources, future
carry, unpaid funding, opaque products/flows and backdated import ambiguity
are refused. Those states require their own full-owner restore authority.
Imported f64 basis retains its explicit request convention, not a new rational
basis checkpoint claim. Source cap16MiB/64segments and two million funding
membership work cells; each underlying source retains its own capture bounds.

Shared native linear fact and episode kernels retain current gross/fees/lots.
The shared integer membership reducer tracks original as-booked entitlement
rights across prior prefixes and actual current dispatch. Equal availability
without actual dispatch is unavailable. A later correction cannot recalculate
an observed payment. Native paid funding and correction revisions are validated
against original cash postings and allocated to the complete opening-operation
lifetime. Funding without a surviving episode stays explicit and unallocated.
Retained fees from a busted fill keep their established non-episode policy.
Whole-history cash law is episode net plus observed funding minus retained void
fees. Neither void fees nor funding are subtracted from authoritative net twice.

20new pure guards and all2298inherited nodes PASS:2318/source and each exact
installed target. Architecture PASS;706old Python members and all510Rust inputs
are hash-exact. Existing revision lineage, episode/cash/price/accounting kernels
are retained. Native977+166+47product+6recorded+12safety evidence is inherited
unchanged, not rerun. Atomic native batch generation is validated independently
from operation count; a multi-operation batch is no longer falsely invalidated
by the new history reader. This reader refinement required a second719core
pair; both original producer artifacts are retained. Native11 is reused exactly,
with zero native build and zero Nautilus/private-alpha/optimizer runs.

| Independent control, repeated on source/wheel/sdist | Native and reporting oracle |
|---|---|
|Prefix entry2@100 fee2, observed funding−5, import cash993; recorded add2@90 corrected1@80 fee1; observed funding−6; close3@110 fee1|Native gross50, lifetime fees4/funding−11, cash1035; one trade/action net35|
|Same funded carried inventory; add1@90 then bust0 retaining fee1 after funding−6; close2@110 fee1|Native gross20, cash1005, action net5; one trade net6 with fees3/funding−11; separate void fee1|

13actual public calls/native attempts:12complete original accounts/18fills and
one retained refused fixture prefix/one known fill, total19known fills. Source
first harness read the native actual-work object as a dictionary and stopped
after both complete prefixes; a cold-helper import omission then prevented
suffix execution. Original prefixes were reused from saved books. The first
recorded suffix fixture supplied economic23 against report economic20 and was
correctly refused by native at correction, after one actual fill. Its INCOMPLETE
book/cash991 and all FAILs stay retained. A distinct corrected request preserves
economic20/knowledge23 and qualifies once. No completed account was rerun.
The first installed wheel pure body passed2318nodes, but its sealed receipt
failed because the publication helper was edited during that command. The
original FAIL remains; the pure gate was rerun without any financial execution.
Initial12call forecast is superseded by this explicit13attempt debit; no failed
financial prefix is erased or promoted to a successful control.

Source and both installed cold readers deny native imports/all execution.
Each validates six new complete joined histories, full lifetime costs under a
current scope, and52inherited action report views over49saved accounts plus
three joined histories. All old metric rows remain exact; three standalone
imported suffixes retain missing-history unavailability. All1113original paths
are hash-preserved:1088inherited plus25new original result/metadata/failed-prefix
packets. The inherited missing raw complete book and unknown prefix remain
explicit; neither is replayed or counted as zero.

Current719core wheel `ae57b5840419c0ff6e61b3b3918b1c84e8454af925625774718a4b88869bc12d`;
sdist `f2ca35342fd6aa66be52aa2d9a44e09977e8d0a0c1a6eb36cc8ee3a09f8f4d7b`;
unchanged native11 wheel `ce66983bf7a53893bc37cd91d0cb7b12cfb2693009e3810805c93dc74000612f` /
ELF `e6a636040f66edc4deb1154fba00bc09af7d84b574898ed6885d288e8e0b72d8`. Exact source and isolated installed wheel/sdist
members are sealed. Two full inherited protected SHA reads and host PID/FD/maps
review gate cleanup of only inactive21scratch and superseded20/initial21sites.
Keep current repaired21sites,06dependency, all source/data/private strategy,
original and failed evidence, artifacts, offline cache and protected Codex archive.
Terminal records actual recovered bytes and local commit. No CI/release/push or
matching/default promotion; main arbitrage/orderbook/FFI phases stay held.

This closes the named imported linear funded/order/correction trade-history
gap. Product/FX/multiple physical-owner trade allocation, arbitrary strategy/
package ownership, general durable restore and native margin/partial/async/FX/
hedge remain required. Python V4/V5static linear-perpetual certificates remain
scoped; Nautilus is opt-in owned stop, and OHLC/OLHC are declared simulated
paths. Whole requested completion remains false.
