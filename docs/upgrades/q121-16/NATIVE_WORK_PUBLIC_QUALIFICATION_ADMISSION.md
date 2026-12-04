# Native Actual Work - Exact Wheel And Public Controls

15 November 2026, UTC. Authority: [completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[16.7](../../../upgrade/implement.md#q121-16-7) and detailed guide15.A-I.
First main read06:03:26UTC; hardstop07:03:26UTC. Existing earlier grants are not
reset. No CI/network/publish or full optimizer/research-account rerun.

## Source And Build Prerequisites

Current [native owners](NATIVE_WORK_OWNER_REPORT.md) have624engine/21FFI RustPASS;
[Python bridge](FINANCIAL_WORK_BRIDGE_SOURCE_REPORT.md) has717distinct coldPASS.
Reuse only after exact Rust/current dependency checks. No new Rust source is
planned. Seal all writers, qualify typed tiny fixtures/capture/oracle cold gates
and architecture, then build exactly one default release native0.4.4wheel offline.
No profiling flags, custom libpython link, main-environment install or rebuilt
core wheel. Stage native into an isolated target and verify RECORD, source,
origin/API/ABI/schema/capability before constructing any account. Core1.2.1 is
the pinned current source, not an installed-core certificate.

Generic full packet capture already traverses native scalar objects, so use the
existing shared publisher/reader rather than changing historical rosters/receipts.
Cold-test the new work subtree and complete repeated getter reads. Each fixed
control uses measured full output admission with unchanged caps:256arrays,
256KiBheader/4MiBpacket, financialJSON256KiB/publicJSON2MiB. Save full original
success/partial/error packet and telemetry before assertions. Overflow/failure
is retained and stops the lane, never truncates or silently reruns finance.

## Exactly Eight New Tiny Accounts

| Case | Expected independent financial/control law |
|---|---|
| FACTS_SCORE / COMPACT / AUDIT | Three separate retention witnesses of the same facts: opening1000USD, buy1BASE@100, sell0.4@110, fee0.01USD each; exact duplicate buy is not repeated. Explicit correction changes original buy price to90. End cash953.98USD/base0.6, FX100USD/BASE gives NAV1013.98; original fill count2, no order-command population. |
| STATIC | One buy100lots, lot0.01BASE, price100, two partials40/60 at2/4ns, taker fee0.001quote-notional. Cash899.90/base1, NAV999.90; fills2/static submissions1. |
| CALLBACK | Same two fills/economics, one actual user-submitted buy at first received decision. Actual callback count from real user dispatch log; no guessed fixed wake count. Fills2/callback submissions1. |
| CALLBACK_ERROR | Same first buy, but after first received fill stage cancel then raise. Cancel never submitted. Total owned cash959.96/base0.4/fee0.04USD; open-order reservations remain separate from available cash. Incomplete valuation stays null, fills1/callback submissions1. Capture before close, preserve original error and open obligations. |
| PACKAGE | Same cash/base/two-fill law via one sequential package trade, existing native coordinator. Package submissions1, no static/callback submission. |
| RAW_REJECT | One feedback owner, no opportunity fills. Submit exact tuple(None,None): two raw attempts, zero typed submissions/fills; end cash1000/base0, incomplete valuation null. Reject work reads while active; after failure read work, then close; saved scalar remains detached. |

All are synthetic, one account, two currencies USD/BASE quantum0.01; FX1/100
explicit at0 with age100ns, as_of10ns, no credit/funding/leverage proxy. Order
rules are modeled; price tick1, bounds1..125, finite lots/capacity; no venue claim.
No oracle uses newly measured native totals to define its expected amounts.
Compare STATIC/CALLBACK/PACKAGE monetary state, not owner nonce/callback clocks.
Native owner IDs are process-local, joined with run/case/PID, not globally unique.

## Schedule, Budget And Cleanup

`pure -> architecture -> native-build -> stage -> surface -> eight controls ->
reconcile -> host cleanup`, each only after PASS. Existing engine/FFI tests are
reused by unchanged exact source, not counted as newly run. Every account intent
is durable before constructor, including expected failures; eight sessions total,
one worker/numeric thread. Build<=900s; controls<=120s each; combined commands
<=1800s and source<=600s, within60minwall. RSS<=2GiB(build/account)/512MiB(cold).
Scratch<=4GiB, retained<=64MiB; forecast3GiB+64MiB, keep>=5GiBdisk plus remaining
forecast and>=512MiBRAM. The prior two default native producer receipts measured
2572963840/2573615104B scratch peaks;3GiB keeps about25% headroom above those
observed peaks, while4GiB remains the hard cap. Reusing Rust test proof avoids
a second debug build. This prelaunch reforecast replaces an unnecessarily
cap-sized4GiB allocation estimate; no guard/retention/financial limit is raised.
Recheck admission; never delete protected evidence to fit.

Lane `.maturin/q121-16-7/attempt-001/native-work-public-01`. Cleanup only its
registered cargo/import/pytest scratch after host PID/FD/maps checks; keep exact
new wheel, offline cache, environments, source, packet/logs/FAILs and all history.
Full physical WFO lineage, legacy counters, Mode1full-path cause/current Carry/
soak and16.8remain mandatory. These eight tiny accounts do not substitute for
the full study or release acceptance.
