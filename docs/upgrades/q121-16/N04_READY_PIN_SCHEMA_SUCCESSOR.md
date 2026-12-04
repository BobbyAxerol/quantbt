# N04 READY Pin Schema Successor

Owner separately approved this narrow cold-oracle exception after lane07 failed
before any startup/session/sample. The agent had incorrectly changed the
consumer's READY `pins_sha256` expectation to a merged map. The unchanged
worker actually emits `identity_hash(session["entry"]["pins"])`; arm bytes are
separately bound by `artifact_sha256`, source/member validation and entry hash.
Keep both checks, not a union or weaker equivalence. Preserve lane07 FAIL/cost.

Lane08 restores that exact producer schema. Synthetic entry pins must exclude
arm files, as real metadata does; reject the formerly conflated merged hash.
The48 preserved real READY/CLOSED records are the cold positive goldens, not
new accounts. Only the three missing plot startups execute after new source,
architecture and entry gates. Benchmarks follow only after all51 are certified.
No worker/production/accounting/economics/output/RNG change or account retry.

Original N0415:38UTC/22:38Asia-Saigon deadline and all budgets/caps remain.
This explicit exception does not reopen the exhausted2/2 shared schema/origin
allowance. N05 artifacts/consumer packets/source pins remain immutable; the new
registry/cold-oracle files are not packaged production members. No network,
CI/push/release or new financial scope. Keep all old FAILs and cleanup inventory.
