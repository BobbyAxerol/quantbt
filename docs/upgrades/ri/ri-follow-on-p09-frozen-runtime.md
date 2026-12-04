# RI follow-on phase 9 — Frozen Mode 5 reduction and recovery

The reader registers one existing four-attempt study with its exact
source, legacy pct-equity evaluator, retention, cohort and TPE trace.
It reduces the three retained continuous account paths via the shared
daily returns owner. Original trial order, attempted candidate
identities, scores and winner come from the sealed bank. The fourth
attempt remains a duplicate prune.
[Approved phase](../../../upgrade/implement.md#ri-follow-on-p09-runtime) ·
[Public workflow](../../diagnostics/SHARED_ALPHA_DIAGNOSTICS.md#bounded-reduction-of-a-retained-mode-5-bank) ·
[Original bank](ri-mode5-continuous-readback.md) ·
[Machine receipt](ri-follow-on-p09-frozen-runtime.json)

Serial and two-worker execution retain the same ordered checkpoint and
input ledger. The two workers overlap in a controlled barrier and release
before the caller receives a result. An interruption before the first
batch produces an empty checkpoint. Cancellation after the first batch
keeps both completed rows. Resuming that exact prefix reads trials 2 and
3 only. Invalid worker count, altered provider/evaluator tuple, changed
checkpoint identity, stale cutoff and absent grants fail before reduction.

The original sequential ask and tell pairs reconstruct digest
`63825c83ae8115792249456a3165b41218220d446b8dbbc964be930393c6987c`.
The archive retains TPE seed 731 and zero optimizer draws added by the
geometry path. The read-only consumer preserves Python and NumPy RNG
states. The original Optuna metadata scopes trajectory continuation to
the owning in-process study. A frozen reduction prefix contains read-side
rows and supports checkpoint recovery for that reduction.

## Verification and custody

RI `bf166f3` on terminal Q121 /57 `2a4ddcc` produced candidate
`05e9be9`. The shared plan hunks were disjoint. The work is entirely
in the retained-study reader and leaves native financial receipt changes
with Q121. The exact source, wheel and wheel rebuilt from sdist each pass
160 cases and reproduce five cold readback files byte for byte. Each
profile uses four attempts, 2,304 marks and a 4,579-byte checkpoint.
Five matched warm calls per target have serial medians of 34.0–41.1 ms
and two-worker medians of 30.0–34.9 ms. Cold process peaks are
184,224–184,804 KiB. These timings describe this bounded readback.

The initial synthetic test exposed an internal tuple versus JSON-array
representation difference at the resume boundary. Consistent array
representation fixes it. One subsequent collection run lacked the exact
committed test-support namespaces. Its successor verifies 25 unchanged
files before running. Both failure logs remain retained. Cleanup verifies
100 protected paths, observes +103,763,968 free bytes and leaves zero
scratch.

## Remaining work and owners

- RI-03/06/12 owns wider reducer tuples, worker and checkpoint limits,
  and multi-provider profile qualification. One immutable continuous
  legacy profile is qualified here.
- Mode 5 and the WFO runtime owner retain sampler state, accounts,
  callbacks, scheduling and trajectory continuation. Serialized
  live sampler and evaluator state still needs original compatible
  evidence and separate execution approval.
- Q121 owns actual accounting and financial receipt changes. Q121 and
  original custodians also own inherited missing and changed artifacts.
  The locally verified scope requires no additional approval. Phase 10
  has advance approval. Holdout, new replay, CI, merge and release have
  separate gates.
