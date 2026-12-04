# Consumer Lifetime Preflight Successor

20 November 2026 UTC. The first cold collection stops before any node runs:
the source worker omitted root/core namespace isolation, so package initialization
attempts the forbidden Numba import. The retained no-finance record and JUnit
are not PASS. Inspection also finds that importing FakeArtifact's whole test
module calls its own broad namespace bootstrap during collection.

Recover only these two instrumentation issues: use explicit source namespaces
for root/core/diagnostics/mode5 parents without altering module bodies or removing
native/JIT/engine guards; use a local tiny authored chunk builder instead of
importing the side-effecting test module. Expected chunks/status/amounts remain
unchanged. Exact pre-edit bytes stay in the lane preflight archive. No prior
test PASS is claimed, no production source/account/build or scientific recipe
changes. Reseal and execute the original complete roster, then architecture and
host/two-hash cleanup within the original900seconds/20:45UTC/resources. All
failures and charges remain. No additional runtime, finance or release authority.
