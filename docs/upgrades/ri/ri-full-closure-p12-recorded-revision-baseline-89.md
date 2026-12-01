# RI-12 — Recorded FX admission comparator for Q121 /89

This readback binds the retained Q121 /89 comparator to the qualified
/88 producer core and native ELF. The admission digest identifies the
comparator script. The first readback applied it to the result and
stopped. The corrected readback verified the script against that
digest and pinned the result and log separately.
[Machine receipt](ri-full-closure-p12-recorded-revision-baseline-89.json) ·
[Qualified /88 candidate](ri-full-closure-p12-installed-88.md)

| Quote availability | Isolated margin | Pooled cross margin |
| --- | --- | --- |
| 38, at order admission | One recorded fill at 40. Final available cash `[1269, 0, 1104, 0]`. | Same fill and balances. |
| 39, after order admission | Zero recorded fills. The partial result retains the rejected-order valuation reason. | Zero recorded fills. The partial result retains the shared collateral valuation reason. |

The late cases retain operation IDs 71 and 70, omit fill 210 and
preserve available cash `[1210, 50, 1104, 0]`. This is an exact
predecessor comparison from Q121's retained run. Both margin modes,
the wheel and native member identities, and the inherited prefix
hashes match. RI replayed zero original runs and verified 15 pins
with zero scratch.

The /89 revision-clock and checkpoint protections await the completed
producer receipts. Read-only source inspection identifies the same
timestamp economic ordinal, recorded execution against rejected orders
and restored report frontier as affected contracts. Q121 owns these
changes. RI-12 owns the affected package rerun after terminal admission.
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p12)
