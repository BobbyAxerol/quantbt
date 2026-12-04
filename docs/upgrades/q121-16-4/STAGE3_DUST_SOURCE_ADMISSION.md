# Pending-Dust Source Implementation Admission

Date: 10 November 2026. Phase: **Q121-16.4**, not16.5.

The owner approves the [narrow contract](STAGE3_PENDING_DUST_DESIGN.md) and
production Rust implementation plus source tests. This is **not** permission
to compile/run Rust, build/restore/import native artifacts or run financial
pilots. Those require separate prospective admission. The old shared packet
and five financial intents stay unchanged; old native receipts do not certify
new source.

## Frozen Scope

- Private typed reserve-price completion disposition; no ABI/schema/endpoint change.
- Prove valid quote-budget affordability zero with the first positive exact
  lattice block; validate account/reservation ownership before omission.
- Retain logical capacity for every working order; dense executable masks.
- No state/ID/reservation/lifecycle/fee/risk-predicate mutation, permanent dust
  flag, tolerance change, rounded-up fill or altered recipe.
- Write positive/negative Rust tests, including capacity and later repricing.
  Tests remain **NOT_RUN** until native qualification is approved.

## Prospective Static Checks And Resources

One local worker, at most one bounded source-test/review delegate; no concurrent
financial work. Static-only validation: rustfmt parse/check (no Cargo/compiler),
Git whitespace/diff checks and stdlib-only source/custody checks. No pytest,
native import, network, optimizer, build or benchmark. Charge command runtime
additively; incremental static allowance300seconds within the existing1200second
stage ledger (last recorded183.895158seconds). No automatic financial retry.

RSS cap2GiB, scratch cap32MiB, retained whole phase128MiB, incremental forecast4MiB;
disk reserve5GiB+512MiB. Admission inventory: free13,560,475,648bytes;
6,209,146free inodes. Source work should create no test/build scratch and no
environment. Preserve all raw/evidence/logs/failed receipts and exact artifacts.

## Cleanup Inventory / Exit

No deletion targets or restored native root are planned. Use in-memory/stdout
static validation, no pycache or target tree. Verify old artifact hashes and
source status after work; report actual disk change without claiming it is
reclaimed bytes. Any unexpected scratch is inventoried before removal; do not
delete protected evidence. Exit is SOURCE_IMPLEMENTED_STATIC_REVIEW_ONLY,
not native correctness/parity PASS. Request build/native qualification next;
fresh shared pilots need their own successor grant (four new accounts,
five+four=nine cumulative, beyond the old eight-session cap).
