# Cold Wrapper Guard Successor

20 November 2026 UTC, within the original source-only admission, caps and
12:00 UTC deadline. Regression s02 retained 522 PASS and one guard FAIL.
The guard stopped the exact AST-extracted `run_financial_replay` wrapper in a
test whose native module is an explicit Python double. No account/native call
occurred; do not count this as a finance defect or clear its failed receipt.

Allow that wrapper only when its code equals the exact compiled source node,
its synthetic namespace/package are the pinned test's literals, and its loader
is the lambda from the pinned cold-test module. Real modules, changed code,
foreign loaders and unrecognized namespaces remain blocked. Native imports,
process/network/JIT/optimizer calls remain prohibited. Add positive/negative
guard tests. Reuse the 522 exact PASS nodes by JUnit identity and unchanged
dependencies; execute the 194 remaining nodes plus new guard tests. All other
source proof remains scoped source-only; native producer qualification is open.
