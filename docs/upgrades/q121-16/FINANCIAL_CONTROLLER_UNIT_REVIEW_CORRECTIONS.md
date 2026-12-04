# Controller Origin Review Corrections

The independent source review established the current/historical fresh-factory
zero-work contract, and found two P2 validation gaps in the new unqualified V4
mapper. Keep its original receipt/findings/source hashes unchanged.

COR-001: compare every applicable native command-origin subtotal and typed
callback subtotal across observed prefixes, not just aggregate commands. A
decreasing sticky subtotal contradicts same-owner custody even if total rises.
COR-002: reject wrong run/producer/request/native binding even when the original
native snapshot is missing; only owner/generation verification needs that snapshot.

Apply these two source validations and independent negative tests before new
mapper qualification. V1-V3/defaults, native execution, financial quantities,
fees, clocks and historical packets are unchanged. No account/optimizer retry,
Rust build or retrospective PASS. Original deadline/resource/cost caps remain.
