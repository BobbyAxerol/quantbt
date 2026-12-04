# Preparation, Guard And Durable Debit Qualification

## Result And Scope

**Synthetic parity/profile PASS; one bounded normalized-read successor is
REGISTERED_NOT_RUN. Q121-16.5 remains OPEN.**

[Machine result](preparation_successor_result.json),
[pre-execution admission](PREPARATION_SUCCESSOR_ADMISSION.md),
[host cleanup](../../maintenance/Q121_16_5_PREPARATION_SUCCESSOR_CLEANUP.md)
and [unified phase](../../../upgrade/implement.md#q121-16-5).
This is input-preparation qualification, not native matching, economics,
observed calibration, all-algorithm acceptance or a later-phase grant.

## Implemented Changes

- Maintain sorted per-side price indexes instead of scanning all known levels
  for every query and sorting them again. The reference view still generates
  no fills or balances. Preserve source cursor/order, unknown bootstrap ages,
  intermediate crossed-book rejection, depth-before-freshness, deletion and
  re-addition, caps and gap poisoning.
- Replace the all-Python-call profiling hook with CPython 3.12 entry/resume/throw
  monitoring in an isolated research worker. Safe sites disable their own
  callbacks; forbidden execution sites stay armed on repeated calls. Runtime
  constructor identity and resumed generators are checked. Reinstall rearms
  events: `restart_events()` is process-wide, not per tool, so concurrent
  application instrumentation is not part of this qualification. Missing or
  occupied monitoring fails closed. See the official
  [Python monitoring contract](https://docs.python.org/3.12/library/sys.monitoring.html).
  This guard is not advertised as an operating-system security sandbox.
- Persist a create-only, hash-chained journal before each source/bootstrap/
  lowering/typed/seal stage. Each normalized read reserves its entire 16 MiB
  allowance before source open; failure or interruption retains that debit.
  At most two read intents and 32 MiB combined; no free retry after interruption.
- Checkpoint immutable parsed rows only after source hash, complete gzip CRC/EOF,
  row count, cursor, member and clock checks. Reload binds source/window/lineage/
  builder identity and validates bounded content again, without reopening gzip.
  Use bounded `zlib` output, not buffered read-ahead, to enforce decoder limits
  even on failure. Reject trailing members, truncation and exhausted allowance.
- Reuse K01/K02 request seals only after exact canonical request/lowering bytes
  match. No account/order/RNG/WFO checkpoint or financial restart is claimed.
  HELD FX invalidation and unknown output bounds remain HELD.

Production Python/Rust, public endpoints, matching, money, clocks, fee/risk rules,
policy and defaults are unchanged. All executable changes are research helpers
and their focused tests, not a new Python execution engine.

## Tests And Historical Failures

| Lane | Actual outcome | Charged command time |
|---|---|---:|
| Historical adapter 01/02 | Original fixture failures and source timeout retained | 423.929914 s |
| Preparation 03 | 162 PASS / 1 FAIL; monitoring DISABLE survived tool-ID reuse | 15.830592 s |
| Preparation 04 tests | 163 PASS + 9 subtests | 15.638835 s |
| Preparation 04 profile | FAIL; 256-row synthetic attribution crossed the unchanged 250 ms age limit | 24.735137 s |
| Preparation 05 tests | **164 PASS + 9 subtests**, 95 named functions, no skip/xfail | 15.142475 s |
| Preparation 05 profile | **PASS**, four matched cells and separate attribution | 25.826000 s |

Current pytest execution itself took 9.53 s; the enclosing guarded command took
15.142475 s including custody checks. The original timeout remains
FAIL_RETAINED, not retrospectively repaired by a synthetic result.

Coverage includes exact historical/new view and full descriptor equivalence,
normal/adverse/randomized updates, midstream snapshot, depth/cap behavior,
future mutation, all prior 91 cold cases, repeated forbidden calls, aliases,
runtime-self warmup, generator resume/throw, reinstall, and payload-open guards
including `dir_fd` relative access. Checkpoint tests include interrupted intent,
CRC/count errors, identity mismatch, tampered chain/blob, bounded reload,
publication/fsync failures, immutability, exact cumulative debit, and complete
pipeline failure after parsed rows were durably retained. A separate freshness
test now checks the same valid 128-row attribution workload.

Preserved failed source is hash-bound to its original entry. One preservation
copy failed before amendment because the destination was absent. Four preimages
were recovered by reversing the exact patch and verified against all four
immutable entry SHA256s before the next seal. This is disclosed custody recovery,
not original pre-edit capture or a changed historical PASS. No account existed.

## Matched Synthetic Measurements

Fixed public tape: 128 rows, 400 opening levels per side, delete/re-add schedule;
one warmup and three repeats per cell. Identical retained output and exact hash
`65625895cb3785ef375d3fec851accd158745c404f1f16fa727c91b0db2860b0` in all cells.

| Reference view | Guard | Median | Three repeats, milliseconds |
|---|---|---:|---|
| Historical | Historical all-call hook | 5,496.072 ms | 5368.706 / 5496.072 / 5571.047 |
| Historical | Entry monitoring | 49.467 ms | 47.500 / 49.467 / 51.436 |
| Indexed | Historical all-call hook | 12.113 ms | 11.914 / 12.113 / 15.029 |
| Indexed | Entry monitoring | 1.234 ms | 1.234 / 1.222 / 1.331 |

The historical scan generates hundreds of thousands of generator calls even in
this tiny workload; the old all-call hook amplifies that cost. Independent
cProfile under monitoring records 512 `quote` calls in both views: cumulative
quote time 0.069277 -> 0.000861 s; historical sorting alone takes 0.066582 s
cumulative. These attribution times are instrumented and separate from the
matched timings. Keep all samples and `.pstats`, not just a favorable number.

**No full-source or native speedup is measured or claimed.** Three descriptive
synthetic repeats are not a p95/non-regression certificate, nor proof that the
old real-source timeout is resolved. That requires the registered read below.

## Registered Next Read, Not Activated

Exact registration:
`.maturin/q121-16-5/attempt-001/preparation-successor-05/normalized-read-registration.json`.

- Reuse the original W0/W1 normalized book identities: 10,629 and 11,387 rows.
  One decoder/open intent per window, at most 16 MiB each / 32 MiB combined;
  no raw archive/trade decode or network.
- Historical decompression upper debit remains **1,798,934,685 bytes**; this
  turn adds zero real normalized decodes. Reserving both next reads would give
  an upper debit **1,832,489,117 bytes**, below the original 2 GiB cap.
- Total charged command time, including every failed attempt, is
  **521.102952301 / 600 seconds**. The future source command is capped at
  **78.897047699 seconds**, not a fresh 120/600-second allowance.
- Exact command: `python -B -m tools.q121_runtime.preparation165_control normalize`
  using `/root/bobby/pool_alpha/.venv/bin/python`. It requires a separate
  owner activation bound to the registration hash. No activation file or
  normalize intent exists at closeout; registration is not execution authority.
- Controller pre/post SHA custody does read retained compressed payloads;
  workers are denied real payload opens/decode in synthetic tests/profile.
  Hash reads are not represented as zero I/O or new gzip decoding.

## Resources And Remaining Gates

One financial-free worker/numeric thread. Current test peak sampled owned RSS
252,461,056 bytes; profile 56,807,424 bytes. These are sampled enclosing-process
measurements, not a matched memory performance claim. Cleanup checks 169 host
PIDs and 5,081 protected files, zero busy owners/hash mismatches. Only three
registered synthetic scratch roots were removed; observed free-space delta
**+11,968,512 bytes**. Retained combined lanes: 7,204,864 bytes at cleanup;
phase nonraw: 19,464,192 bytes; scratch zero; free disk 12,525,019,136 bytes.
Raw/normalized source, artifacts, all FAILs/logs/JUnit and environments remain.

Remaining: owner activation for bounded real preparation, actual source-stage
timings/request seals and output-bound review, then separate exact-wheel/native
execution admission. Strict source admission remains 0/6; declared row-order
model is not verified exchange sequence. Parent/package task/fill support and
identifiable-cost acceptance remain phase work. No staging, native import,
account, HTTP/build, optimizer, CI/push/release or Q121-16.6 was activated.
