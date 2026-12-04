# Quantity amendments on the live chronological owner

27November2026UTC. [Admission](EVENT_QUANTITY_AMENDMENT_ADMISSION.md),
[ADR26](../../adr/ADR-Q121-026-event-quantity-amendment.md),
[result](event_quantity_amendment_result.json). Scoped acceptance requires the
26exit-custody receipt. This does not close the full requested program.

A pending BUY LIMIT1at50was amended to0.9999999999999at99with lot/minimum1.
The prior Python owner accepted that request, normalized it to1at fill, then
closed at100: two actual fills, fees0.199and NAV1000.801. Under the declared
request law no admissible lot exists; the whole amendment must reject and keep
the old1at50. Rust accepted the invalid pending amount, then its journal getter
reported an invalid native transition. Source analysis points to normalization
producing a fill larger than that amount; the missing original boundary means
this exact failing row remains an inference, not a retained native fill fact. Three original
native steps remain through bar2; committed bar3payload, outcome header and
public return are unavailable. The unobserved boundary retains0..1fill bound,
not a certified zero. Both original FAILs remain; neither is rewritten.

Python and Rust now share the bounded requested floor at the actual resolved
pending target symbol, with minimum rules from that target and the existing
reducing-order waiver. Only after successful validation may quantity, price and
trigger change. INVALID_AMEND code4preserves all old fields, aliases, creator,
executed amounts and pending state. The quantity means remaining executable
leaves, not a new total including past executions. Price-only amendments and
frozen legacy clocks retain their prior behavior. Notional remains checked at
the actual eligible fill. Command identity is preserved for the audit journal.
This is the same financial/matching owner, not a replay or second account.

A new exact native descriptor binds the rule, target-symbol authority,
remaining-quantity meaning and atomic rejection. Missing native support refuses
before static owner creation or before a live callback mutation. Prepared
identity and outcome provenance bind the mutation law. FullSession emits
QBTSC003/quantbt.full_session_checkpoint.v3; valid-digestV1/V2bytes refuse before
mutation because old state could contain an invalid amended order. Historical
artifacts remain for their own restoration. General append/restore is still OPEN.

2545strict nonfinancial tests/source and both current installed targets PASS.
992engine+166execution+47product+6recorded+12session safety Rust units PASS,
including8new literal internal accounts across both clocks/paths. A first unit
compile failure in debug printing and one wrong UNKNOWN_ORDER fixture expectation
remain retained; neither executed a new financial account. Existing Numba and
Nautilus financial evidence is reused; no new account on those owners ran.

| Public oracle | Required actual outcome |
|---|---|
|Sub-lot or below-minimum amendment|Reject4; keep old1at50; no fills/NAV1000|
|Material0.29999999999999/lot.1|0.2at99then close100; net+0.1602|
|Canonical0.3/lot.1|0.3at99then close100; net+0.2403|
|Explicit continuous step0|Quantity1e−6survives; net+0.000000801|
|Price-only edit|Original valid lot1still executes; net+0.801|
|REPLACE alias / misleading symbolB|Resolve actual targetAand its lot/minimum; invalid request cannot mutate it|
|STOP_MARKET trigger100.5|0.2at100.5then close100; net−0.1401|
|STOP_LIMIT trigger100.5/limit99|Arm at100.5, fill later at99; net+0.1602|
|Reducing amendment with minimum1|Allow remaining0.2, then close0.8; total net+4.795|
|Named real callbacks on both clocks|Same literal tape through single-pass actual owners; no financial audit replay|

There are78public attempts/78physical account attempts. Seventy-six accepted
returns hold96known fills. The original complete Python counterexample adds2
known bad fills; one original Rust account is incomplete with the missing
boundary described above. The two exact failed requests now pass as changed-
engine numerical successors. No successful public account is repeated. The
original reduction fixtures used minimum.1; additional4source/2installed rows
explicitly prove minimum1waiver. Their monetary oracles are unchanged. A separate
erratum corrects an unused old expected-quantity metadata field to0.2; no finance
is repeated to repair that label.

Original output is saved before assertions. Future failing runs retain the last
native payload and independent getter results before reporting capture errors;
this cannot reconstruct the unavailable original Rust boundary. Each current
cold reader denies native imports and financial execution, compares raw typed
native fills/cash with literal oracles, and rechecks all76new results, both old
originals/unknown status,38old25returns,39old24returns plus its missing-header
cash witness,52old action views,6joined histories,6foreign authority views and
12FXviews. There are2164protected original paths. Earlier missing reference-
unit blobs, full book, headers and unknown prefixes remain explicit.

Core wheel/sdist-wheel SHA256 `d9df7f621fc1ac3d68a349647d0b30c9c03828e67b4452dedd91fcfaada7273f`; native14wheel SHA256 `daa0e0cac719ca0ab3cf303fc1fcc53f4929e07c47844e0b19f71fa441b75f2f`.
Machine result stores all full artifact/ELF hashes and two current installation
targets. One offline native producer and one core wheel/sdist producer plus one
sdist-wheel rebuild;737Python sources/515Rust inputs. Use the exact pair,
reprepare requests and restore historical byte state with its historical wheel.
Package versions alone do not bind this ABI. No global environment/default,
CI/release/push or unrelated main arb/orderbook/FFI phase is promoted.

This qualifies the named V4/V5 linear-perpetual order/callback envelopes. General
imported/corrected product/action/FX outcomes, arbitrary append/durable restore
and general native margin/partial/async/FX/hedge remain required. Ordinary
portfolio allocation stays close-target; Nautilus remains opt-in owned stop;
frozen V2/V3/DCA remain historical estimators. OHLC/OLHC remain modeled paths.
Finite regression does not establish absence of every possible matching defect.

Two inherited full SHA reads and host PID/FD/maps review gate exact inactive
26scratch/superseded25consumer retirement. Keep current26/06sites, exact
artifacts/raw/source/private data/offline cache/protected Codex archive. Actual
recovery and final free bytes are in26closure/cleanup.json after the terminal.
