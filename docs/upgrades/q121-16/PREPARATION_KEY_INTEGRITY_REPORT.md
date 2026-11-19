# Shared Preparation Key Integrity

19 November 2026 UTC; baseline `bb815eb`.
[Admission](PREPARATION_KEY_INTEGRITY_ADMISSION.md),
[machine index](preparation_key_integrity_result.json),
[P0 correction plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).

## Confirmed Defect And Correction

The old private preparation digest concatenated JSON scalar encodings. The
different pairs `(1.0,23.0)` and `(1.02,3.0)` therefore had the same cache key.
A cold reproducer used the actual cache with fake immutable native handles:
after requesting the second pair, the cache returned the first account
template and had constructed only one template. This was an actual cache
selection error, not a cryptographic SHA-256 collision or a financial run.
The generic atomic-package key had the equivalent integer-boundary ambiguity.

The shared digest now has the explicit format
`quantbt-native-preparation-key-v2`. Namespace, JSON parts, array dtype/shape
and array bytes are typed and length-delimited. Non-JSON scalar objects and
unsupported nonnumeric array storage are rejected, not stringified or hashed
as process pointers. All 14 callsites use the same corrected helper; the
existing market/template/request tiers and immutable native owners remain.
Cold diagnostics expose `cache_key_format` separately from the unchanged
preparation container schema `native-execution-preparation-v1`.

## Actual Evidence

| Gate | Result |
| --- | --- |
| Old-source counterexample | Actual legacy cache returned the wrong fake account template; complete cold evidence retained |
| Current source/pure regressions | 636 PASS; key boundaries, array identity, legacy account/package caching, chronological consumers and wrapper work |
| Architecture | PASS, no threshold changed |
| Exact native candidate | Prior default 0.4.4 wheel reused, no Rust change/build |
| Reconstructed prior requests | All 20 have identical native request/template/policy fingerprints; zero executions of those accounts |
| New native capital controls | Two complete audit packets, independently checked flat accounts |
| Cold saved-packet readback | Both packets PASS, no account replay |
| Optimizer / research / financial retries | Zero / zero / zero |

The two new controls use two bars, one symbol, zero orders/fees/funding and
actual requested capitals **1.00 / 1.02**. Every retained equity observation
matches the respective capital; positions and fills remain zero. The paired
maintenance ratios **23.0 / 3.0** are deliberately unusual but valid at this
boundary, chosen to reproduce the scalar-key ambiguity. They are not a venue
margin recommendation or a market strategy test. The distinct atomic-package
command coordinates `(1,23,4,2)` / `(12,3,4,2)` are separately covered by fake
immutable request-cache tests, not claimed as newly executed package accounts.

The first cold reproducer stopped because its fake constructor omitted the
real keyword-only `event_contract_code`. Its FAIL and cost remain retained.
Only the fake signature was corrected; the successor then captured the old
production defect before the production patch. No financial attempt was
retried. The current 636-node suite passed on its first execution.

## Identity And Compatibility

The key format changes **Python market signatures**, and the aggregate
`package_market_v2_scenario_batch` request signature which directly uses the
Python digest. Those values can escape into intrabar/WFO/package metadata;
they must be compared with their source/key version. Do not describe every
exposed request signature as a Rust fingerprint. The actual native request,
template and policy identities checked above are a separate identity domain.

There is no persistent preparation-cache migration: these caches are in-memory,
and the WFO terminal-score reuse contract already disallows cross-run reuse.
Reconstruct preparation under current source; do not install legacy-key aliases,
relabel old evidence or rewrite historical benchmark fingerprints. The patch
does not change financial defaults, fees, margin predicates, timing, metrics,
sampler/Ridge/RNG or native account ownership. Stopping incorrect template
reuse is an intentional correctness change; no blanket claim is made that all
historical financial requests or results are unchanged.

The previous prepared-consumer report's **unframed-key review** is now closed
for these shared callers. This does not close the broader public/IR/WFO,
multi-TP, venue-profile, realized-outcome reporting, original 16.7 performance
or final 16.8 artifact gates. Performance is not certified by these controls.

## Custody And Cleanup

The machine index retains the baseline reproducer, exact source/artifact pins,
636-node roster, all complete input/output packets, the first FAIL and total
costs. Native staging/test scratch alone is cleanup-eligible after host
PID/FD/maps checks and two protected-hash passes. The exact prior plan content
can be reconstructed from `bb815eb` plus the preserved unrelated owner hunk and
verified against parent custody; this is content reconstruction, not original
filesystem-stat evidence. Actual resource/cleanup outcomes are in the index.
No CI, push or release is authorized by this result.
