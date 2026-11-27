# Product fill revision and order correction authority

27 November 2026 UTC. [Admission](PRODUCT_FILL_REVISION_ADMISSION.md),
[raw-order admission](RAW_ORDER_CORRECTION_AUTHORITY_ADMISSION.md),
[result](product_fill_revision_result.json). This extends the existing native
FinancialAccount/CarrySession/order preview, not a separate account or matcher.
The requested whole program remains incomplete. No CI/release/push/default
promotion or unrelated arb/orderbook/FFI work has run.

## Confirmed accounting/order defect

An original recorded fill bought two lots of a three-lot GTC order. A raw
financial correction then changed that fill to one lot at a different price.
The old call returned Ok: the ledger held one lot, while the order still showed
filled=2, working=1. The original failing prefix/result is retained under
`native-raw-order-baseline-02`; it never becomes a successful account.

Raw corrections targeting an order-owned execution operation or its root now
refuse before financial preview/mutation. Authorized recorded-report correction
still reconciles both financial and order owners through their common prepared
packet. All three retention modes retain exact old cash/reservations/quantities
on refusal. Three new endpoint negative controls also preserve the real prefix:
available USD960, reserved10, base3, filled3, working1. They are expected errors,
not complete accounts or closed outcomes.

## Product and corrected-cost support

The old blanket correction refusal whenever a product profile existed blocked
independent instruments and fee-only changes. The new versioned capability
`financial_product_fill_revision_v1` permits unrelated corrections and managed
quantity/price changes before that account/instrument's first settlement.
Trade basis comes from the same validated financial preview/account position;
stale or foreign previews cannot publish basis/cash. Fee-only revisions after
settlement require the latest effective financial fill kind to stay identical.
They preserve the historical trade basis and all observed paid/pending claims.

`order_raw_correction_authority_v1` declares the bypass refusal. Both descriptors
are exact schema/type/capability checked before dispatch; old native wheels
cannot silently admit this new composition. Ordinary no-correction requests
retain their prior admission path, with two AST proofs and706exact old Python
members. Existing account numerical kernels are byte-identical; intentional
CarrySession guards/metadata changes are listed in the source join.

Managed quantity/price corrections after settlement still refuse. Remeasuring
dependent partly paid claims needs a separate explicit contract; it is not
implemented by treating an observed payout as a new fixing or inventing cash.

## Independent actual accounting controls

Each current source/wheel/sdist target executes five new positive requests and
one expected raw-authority refusal. The controls start flat with reporting cash:

| Control | Terminal reporting counts | Actual fills | Independent money law |
|---|---:|---:|---|
| Unmanaged correction beside a settled future |1014 USD units|4|gross30−funding10−fees6=14|
| Managed correction before settlement |984 USD units|1|gross15−old/new funding30−fee1=−16|
| Inverse settlement and actual coin conversion |107488 cents|3|coin1−fee.001−funding.05+settlement.45=1.399; actual sale125, half-even17488c|
| Fee-only correction after paid expiry |1009 USD units|1|immutable claim10−effective fee1=9|
| Authorized recorded-order product correction |984 USD units|1|same known-at funding/product law, with actual order filled1/terminal residual1|

A distinct durable fixture is saved with a pending received decision at12 and
restored in another process. Old/new funding is30+20, effective entry is two
units at92 with fee2; variation pays36 in installments10+26, final expiry owes10.
Terminal cash974 proves gross26−funding50−fee2. The checkpoint preserves the
pending view bit-for-bit; inherited actual fills=1 and physical suffix fills=0.
This certifies that immutable-request cut, not arbitrary appended input streams.

Native unit controls additionally cover bust/reopened inventory, partial claim
fee changes, latest correction lineage, settlement-before-correction at equal
clock, direct-settlement bypass refusal, harmonic inverse basis and four option
settlement conventions. Declared quantum rounding is tested without widening
the oracle tolerance. Product rights retain old funding vintage; later known
positions govern later entitlement. Equity is never substituted for closed PnL.

## Validation, artifacts and remaining work

2128pure tests PASS on source and each installed target;966engine,166execution,
23product,6recorded-order and12session-safety tests PASS. Module architecture
PASS. Original native/audit output is saved before every money oracle. Both
installed cold readers block execution imports, check all cash/position posting
chains, effective fees, funding, settlement claims, actual order quantities and
two-process continuation work. 887original paths include807inherited paths;
historical FAILs remain FAILs. Five additional public fixture/preflight errors
and one early private callback helper failure remain failures. Their two saved
account prefixes retain4and0fills. The first private view was not saved before
the failing assertion: its fill count remains unknown0..1, never reported as0.
There are40known physical fills, including33complete,3expected-guard prefix and
4failed-fixture prefix fills;29native owner attempts include the failed
admissions and private prefix. Partial headers stay PARTIAL, with only their
captured account posting chains checked. Missing carry audit is not filled in.
No completed financial account was replayed.

710core wheel SHA256 `e7b2618b727873d00f5612d0637c141f3813aaf1c59c9e7bdf0d9f9f25f49970`;
sdist `a28c3180cb7457879881a9811660971f941b28511c09bade651dd0becebd1a5f`;
native08 `defac09acc99a7cf52ad7bd980d1aa7ecf4b98843805b335d8f38fcf1a1db1e3` / ELF `6a1a49ea2ee62653b2a5c9d20fb6df37c126875194d259b7a62b96f1bf8de6fb`.
One local offline native wheel (two compile attempts), one core wheel/sdist
producer and one wheel rebuild from that sdist;496Rust inputs are sealed.
Fixture/compiler/old-oracle failures remain in the work ledger with successors.

Only this lane's ignored inactive scratch and two superseded15consumer sites
may be reclaimed after host PID/FD/maps checks and two full inherited SHA reads.
Preserve current16sites, all artifacts/raw results/FAILs, source/data, offline
dependencies,06financial dependency and the protected Codex recovery archive.
Actual reclaimed bytes and commit are in the named terminal receipt.

Still required: dependent settled-product correction; general imported trade
episode/shared-strategy/package/cost/FX-capital authority; arbitrary append and
durable restore; native general margin/partial/async/FX/hedge. Existing Python
V4/V5static linear-perpetual certification remains; Nautilus is opt-in owned stop.
OHLC/OLHC are declared simulated paths; frozen V2/V3 reproduction and ordinary
close-target portfolio retain their separate contracts. No universal absence
of execution bugs is claimed from this finite evidence.
