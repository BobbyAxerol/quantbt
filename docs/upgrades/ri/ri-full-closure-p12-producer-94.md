# RI-12 — Q121 /94 depth quote FOK handoff

Q121 `c66928d` follows `91a5ebc`. A quote-sized depth FOK with
an affordable residual now refuses the partial fill. A residual
too small to purchase another eligible lot keeps the qualified
completed fill. Q121 owns depth, quantity-unit, fee, and native
checkpoint semantics.
[Q121 producer report](../q121-16/DEPTH_QUOTE_FOK_RESIDUAL_REPORT.md) ·
[Machine receipt](ri-full-closure-p12-producer-94.json)

The sealed producer covers 105 cases and eight original predecessor
packets per environment across quote-notional and fee-inclusive quote
units. Two previously invalid partial-fill packets refuse publication.
Processed valid dust adds zero repeat fills. Both old-native mixed
routes refuse `order_depth_quote_fok_residual_v1` before owner
construction. RI reverified 43 paths with zero scratch, financial
runs or independent looks.

The installed RI rerun must pin the single changed core replay
module and exact /94 native. Exercise both depth quote units and
their earlier-module refusal. Preserve /93 modeled and no-order
default stream behavior, the existing /90 and /92 recorded gates,
V6 preflight, exact RI reports and rollback. Original, independent
and release gates remain open.
