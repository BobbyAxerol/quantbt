# Current Source And Optional Contract Reconciliation

This is a source/test successor, not a reissue of historical financial
invariance or native artifact qualification. Production source is unchanged
from entry `9a86be119667e99297ef7243f540ce9501d550e6` (767 exact members).

- `optional-baseline-red`: two original optional failures retained.
- `optional-explanation`: the 20,000 spread has preflight equity 19,970 and
  required initial margin 32,000; `POST_COST_MARGIN` and zero actual fills are
  correct. Preview order counts are not applied fill counts.
- `historical-locks-red`: interrupted by the registered 180-second guard;
  incomplete execution is not a fresh result for all 47 historical failures.
- `source-optional-green-v1`: 75 PASS / one FAIL because two unchanged oracle
  fixtures are outside production scopes. Their original hash checks remain.
- `source-optional-green-v2`: **76 PASS**, including all 47 exact migrated
  identities, optional cases and guard mutation controls. Pytest: 5.62 seconds;
  wrapper: 8.819 seconds; observed tree peak RSS 696,487,936 bytes.

Exact receipts, command logs, source pins and JUnit are retained under
`.maturin/q121-16-1/attempt-001`; the node mapping is
[source_lock_successors.json](source_lock_successors.json). Its registration
status stays immutable; the v2 receipt is its executed successor.

The original 20,000 rejection case remains unchanged financially. A separate
40,000 account supplies the positive spread control: actual premium fills
2,020/990, both settlement obligations 20,000/-10,000 and final equity 48,970.
The covered-call fixture now explicitly tests rejection of an unregistered
underlying. Quote-surrogate reconciliation is not independent Nautilus matching
or accounting parity. No margin law, estimator, API or production file changes.

Current guards batch immutable Git objects once, but re-read every live source
on acceptance. Unknown/extra/missing paths, source changes, manifest/version
changes, historical-input changes and symlinks fail. Two unchanged metric
oracle files keep the historical exact hashes. Historical receipts are not
rewritten, and performance against the interrupted old chain is not a matched
speedup benchmark.
