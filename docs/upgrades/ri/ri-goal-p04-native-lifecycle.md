# RI-05 native settlement and closeout

Phase 4 has verified local funding, liquidation and installed readback.
The jointly registered funded opportunity roster remains open.
RI uses Q121's paid native outcome reconciler and original closeout
authority through the opt-in mechanism reader. The synchronized
candidate uses terminal Q121 /49 `4ec2901`. Q121 owns the original
posts, fills and closeout. RI owns the diagnostic projection and the
independent development state control.
[Phase plan](../../../upgrade/implement.md#ri-next-p04-mechanism) ·
[Public readback](../../diagnostics/RI_QUICK_PREFLIGHT.md#retained-funding-and-terminal-closeout)

| Original control | Verified RI result |
| --- | --- |
| Q121 /08 paid linear funding | Account 7 entitlement `2000` occurred at 15 and became known at 30. Payment `2001` posted at 31 through operation `4611686018427419920`. The state at entitlement was A, and the state before settlement was B. B carries the −20 booked and settled counts. Gross 1,500 less fees 14 and funding 20 gives net 1,466 and terminal available cash 101,466, with zero residual. |
| Q121 /12 opted-in Rust forced closeout | Two actual fills, terminal equity 60 and one completed liquidation episode. The outcome had fees 30, funding cost 110 and net PnL −140. |
| Q121 /48 non-fill termination | One actual fill, terminal NAV zero, liquidation bar 2 locally and 4 in source. The position outcome remains unavailable. |
| Independent earlier populations | The original RI account renders the same participation report with one filled entry, one rejected attempt and one skipped root. The V5 transition archive carries one competing native exit and one right-censored recovery. The Q121 /39 cancellation and partial-fill controls retain the original reason and execution sequence. |

The report allocates the eventual paid amount to the entitled episode
for the economic view and records booked PnL once on the native
settlement clock. A same-time state delivery is outside the event's
information set because the tapes carry no shared sequence. The readback
produces a testable clock-sensitivity hypothesis, and the cold reader
rechecks the exact grant on every call.

Source, the direct wheel and the sdist-rebuilt wheel passed 43 tests each.
Their four cold reports are byte-identical. No financial replay, optimizer
run or holdout look took place. The initial source test export omitted a
test import. Its failed collection log was retained, and the exact
matched import was present for all successful runs. Cleanup verified
154 protected paths, left zero scratch and freed 110,878,720 bytes.
[Machine receipt](ri-goal-p04-native-lifecycle.json)

**Debt and gaps.** RI and Q121 need an admitted shared sequence for exact
same-time ordering and an original revised-payment contract to extend
the funding view. The paid funded archive has the account and funding
identities. Joint rates and failed-origin economics require the Q121
owner's opportunity and intent roster tied to that same funded account
and its original fills. The independent controls qualify their own
populations. The in-flight Q121 shared spot-package owner remains outside
the admitted linear and V4/V5 closeout profiles.

**Review.** Phase 4 is partial against the wider evidence gate. The
verified local steps require no further approval. Phase 5 has advance
approval and starts with the retained common-bank admission.
