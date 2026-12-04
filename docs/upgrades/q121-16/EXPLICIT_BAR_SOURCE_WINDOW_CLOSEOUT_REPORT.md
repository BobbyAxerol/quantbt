# Native forced and capacity closeout on an OHLCV source window

28 November 2026 UTC. [Admission](EXPLICIT_BAR_SOURCE_WINDOW_CLOSEOUT_ADMISSION.md).
[General requirements](GENERAL_COMPLETION_REQUIREMENTS.md).

The incumbent callback adapter rejected both explicit closeout policies
before constructing a native owner on a nonzero prepared source window.
Its corresponding full-source controls produced the original trades and
account paths. The scoped successor keeps one Rust FullSession and
accepts both explicit policies on its optional prepared input stream.

The matcher and checkpoint retain local window coordinates. The public
fill, system-order and modeled phase timestamps refer to the original
source calendar. The account audit receives only the interest window's
capacity and clocks. The completed-outcome source binds the original
finalized input generation, order facts, fees and restored work.

| Model | Actual forced fills and accounting | Restore |
|---|---|---|
| V1 immediate | At source bar 3 buy 2 at 100. Forced close 2 at 850/9. Fee 1.8888888889, episode net −13 and final equity 17. | Two inherited fills. Zero new fills after append. |
| V2 continuing | Buy 2 at 100 on source bar 3. Sell 1 at 85 on bar 4 and 1 at 75 on bar 5. Funding 0.75, fees 1.60, episode net −42.35 and final equity zero. | Two inherited fills with one long unit remaining. The suffix books one new fill and a separate 12.35 insolvency writeoff after the account is flat. |

The first capacity candidate exposed mismatched opening and closing
calendar spans. The native trigger had already committed on local bar 1.
The retained raw failure shows that the earlier decoder received full
source openings with the slice's closing calendar. The successor joins
matching spans and preserves local indexes for both order resources and
the system liquidation record. Its public timestamps still identify
source bars 3, 4 and 5. The passive checkpoint audit reconciles each fill,
fee and funding posting before restoring the owner's future work.

The pre-finalization controls keep completed outcomes unavailable, even
when forced liquidation has already occurred. The restored output rejects
a missing or unfinalized original input authority. Full-source and
nonzero-source paths agree on the exact retained prices, quantities,
cash and outcomes in the named OHLC scenarios.

The V1 and V2 names here identify explicit liquidation policies on the
existing chronological callback runtime. OHLC and OLHC remain declared
price paths. General imported ownership, margin, venue liquidity, FX,
async action and hedge remain OPEN. No default promotion, CI or release.

V5 OLHC close ingress enters on source bar 3 at its close. The adverse
bar 4 triggers the two explicit liquidation policies. Capacity reductions
occur on source bars 5 and 6. The same financial oracle and restore work
qualify on source, wheel and the wheel rebuilt from sdist.

Each target passed 3,319 strict regressions and two native source-window
closeout regressions. Cold readback verifies 26 original current and
comparator books, 35 physical fills, 24 inherited fill observations and
12 fresh restores. It starts zero new financial owners. Five stopped
candidate or harness receipts remain in custody.

The scoped software tests and local scratch cleanup are complete.

## Terminal custody and scratch cleanup

The terminal check removed 37,298,692 logical bytes in
3,506 inactive scratch files. It also retired
2 superseded core-only extractions,
covering 16,927,646 logical bytes in
1,522 verified files. Their exact wheel
archives remain available for reinstalls. Filesystem-wide available space
changed by 92,704,768 bytes during the measured interval. This observation includes
concurrent filesystem activity. Exact current artifacts, installed consumers,
original books and offline tooling remain available.
The second full protected read matched 509,410 paths.
It still recorded 15,988 inherited missing paths and
3 external changes. Those gaps remain visible
in both passes. Full inherited custody is OPEN.
The private `explicit-closeout-source-window-53/exit-custody.json` links the receipt.
