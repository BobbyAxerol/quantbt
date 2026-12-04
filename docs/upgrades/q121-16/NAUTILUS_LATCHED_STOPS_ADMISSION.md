# Persistent stop activation over the actual Nautilus owner

**Current candidate:** the market-continuation successor below replaces the
failed trigger-pin candidate. Only the explicit new market policy may proceed;
the failed candidate and all original receipts remain retained.

26 November 2026 Asia/Saigon, base87b59e7. Owner requires completion of native
execution and correct matching, including intrabar/partial conditional orders.
Native1.230.0 retests STOP_MARKET trigger conditions after each partial fill;
the default V2 model correctly refuses recovery/empty-trigger prefixes instead
of pretending their residual is protected. Preserve those originals/defaults.

Add an explicit optional `stop_market_activation='persistent_native_trigger_v1'`
to the existing V2 profile. Once an active native stop is crossed at an actual
declared quote, irreversibly latch its original trigger. Pin the live native
trigger to the predeclared positive price envelope: SELL at its declared
ceiling, BUY at the minimum positive tick. Native remains the only source of
matching, liquidity consumption, fills, commissions and cash. This is a bounded
QuantBT activation policy, not a claim that unmodified native stop semantics
or venue execution are certified. Do not use future observed prices to choose
the pin. Require native modification ACK, preserve original trigger/activation
receipts, and refuse missing protection/inflight work after the pulse budget.

Retain latched protection through quantity synchronization and prevent AMEND
from rearming an already activated trigger. Stop-entry retirement follows the
declared owned-cycle policy. Empty capacity stays empty through quote pulses;
only the next immutable depth snapshot replenishes supply. Unfilled residuals
at the horizon remain live/open rather than an invented close. Add canonical
OrderSide preflight to prevent unsupported side values reaching native BUY/
SELL selection. Frozen V2/V3 event compiler behavior is unchanged.

Author/freeze pure source tests before execution, with financial/native entry
points denied. Test profile/default metadata compatibility, trigger side and
envelope, once-only latching/ACKs, recovery, empty supply, amendments and owned
quantity changes. Freeze four new actual public requests/oracles before money:
long/short recovery and long/short empty crossing followed by fresh capacity.
Recovery ends9997.8863/9997.8857 (net-2.1137/-2.1143); empty crossing with an
added final940/1060bar ends9991.88738/9991.88462 (net-8.11262/-8.11538).
Each has six actual fills, flat terminal inventory and one losing episode;
fees/capacity/ACKs and every bar must reconcile. At most4new accounts,
120s/account. Save original output/error prefix before assertions; no replay
of successful accounts. Register any recovery before another dispatch.

Before the first financial dispatch, source review additionally requires
retiring TP on owned-stop activation and preventing its recreation during
recovery. Otherwise a resting TP could compete with the already triggered
market obligation at the next fresh snapshot. Admit one fifth request: long
empty low crossing followed by close1050/next940. Its stop must fill1050 as a
native market exit, not the canceled TP1030; six total fills, fees.11442,
bar2equity10012.9025, terminal10001.88558/net+1.88558, one winning episode.
This is an explicit favorable-liquidity-gap control, not economic evidence.
The new queue cap is5public calls/5physical accounts; all earlier originals/
prospective four inputs remain unchanged. No financial call has run yet.

## Retained native rejection and prospective market continuation successor

The first long-recovery dispatch reaches five actual fills, then native rejects
the marketable trigger modification. Preserve its source/intent/native prefix/
FAIL/cost; it is not a successful backtest. The remaining four inputs were not
dispatched. Trigger pinning is unsupported and its candidate policy value must
refuse before owners; it is not qualified by the earlier pure controls.

Register a distinct `stop_market_activation='persistent_native_market_v1'`:
at an observed owned-stop crossing, latch the obligation, obtain native cancel
ACK for the original stop, retire pending entries/TP, then submit actual MARKET
IOC children only when a fresh vertex has observed side capacity. Children
use actual owned residual quantity and native fills/cash; quote pulses cannot
replenish or generate another retry at the same vertex. Keep the pending intent
across empty vertices; flat actual inventory discharges it. Capture root/child
lineage and cancellation ACKs, with unfilled horizon intent explicit. This first
policy supports generated owned GTC stop-loss orders; explicit standalone
STOP_MARKET/external generated-stop parents refuse before accounts. CANCEL_ALL
cannot silently cancel an activated mandatory owned exit; report its business
rejection. General async/standalone stop continuation still needs its own gate.

Freeze five successor requests with the same literal six-fill/cash oracles,
changing only the explicit policy identity. Do not execute the four unused pin
requests. Total allowance is6public/native owner attempts: one retained failed
prefix plus5new-policy accounts,120s each. No completed account is rerun. Author
and freeze the replacement policy's pure roster before financial dispatch.
All budgets/cleanup/installed/terminal obligations above remain in force.

One additional new-policy horizon control is required before acceptance:
stop crossing with empty supply, one later partial IOC, no further bars.
Expect5actual fills, terminal wallet9997.9043/equity9992.9043/.1open inventory,
fees.0957, zero closed trades and a pending market intent. Do not classify the
partial TP as a winning closed trade or invent a terminal fill. This is the
sixth successor; total cap7accounts includes the retained original failure.
Freeze its request/oracle with the five unchanged-money successors before
dispatch. Native full ACKs/partial facts remain the authority, not equity.

The first market-policy long-recovery account completed all six actual fills
and passed the literal/native accounting oracle. Its original return and oracle
were persisted before the harness attempted an unavailable result.summary()
method. Retain that post-oracle harness FAIL; repair reporting only by reading
the original with native imports/account execution denied. This is zero new
financial dispatches. Do not replay the completed account. The remaining five
frozen market requests retain their original allowance and money oracles.

Reuse valid prior accounts only on an explicit default-dependency join; old
guarded prefixes remain incomplete under their original policy. Require one
offline core wheel/sdist plus sdist-wheel, exact native04 and optional-engine
version/origins, frozen pure nodes and all prior/new originals cold per target.
Current source/report/installed qualification is pending, not implied by this
admission. General dynamic margin, async, FX/hedge/imported/product outcomes
and durable restore remain required subsequent work.

All six source market successors have now completed their literal oracles
(the five-fill horizon stays open). Before building, admit two distinct actual
installed controls: BTC+ETH simultaneous owned stops in one physical wallet,
long OHLC for wheel and short OLHC for sdist-wheel. Each has12actual fills,
two closed losing episodes/two stop intents, one native child per symbol.
Long terminal9995.7077/fees.2923; short9995.7043/fees.2957, shared entry
NAV9999.862. BTC/ETH actual fee schedules differ; retain symbol-specific native
fill authority, no cross-symbol cancellation. Freeze requests/bar/fill oracles
before execution;120s/account. Total cap9attempts/owners includes the failed
pin prefix, six completed source successors and these two new compositions;
no successful account replays. Both installed targets must cold-read55distinct
originals:46prior, one new failed prefix and eight new complete returns.

The first wheel cold command completed the44-prior read and five corrected
funding reductions, then hit a harness module-name collision (old margin
controls imported as controls). Keep FAIL and outputs. Load the new controls
under its explicit file identity; reuse the completed44 read only after joining
its sealed705 source pins and same exact installed target. No financial rerun,
no repeat of that completed prior consumer for another receipt. Other target
has not yet run. Subsequent cold outputs retain distinct filenames.

Cold-only repairs retain all additional failed gates: the initial preimage
join wrongly assumed non-Python package README resources were in runtime .py
pins; the prefix stores execution_facts rather than fills, and cash amounts
are canonical decimal strings. Join unchanged non-Python resources to08source,
verify prefix native capacity/five facts and parse its recorded wallet string.
Both targets completed their44-prior reads before final prefix checks; reuse
those sealed completed reductions on matching705source/target bytes. These
are harness defects and zero financial dispatches; retained native error and
all complete actual returns remain unchanged.

One worker/numeric thread; source/build/cold RSS<=512MiB, native<=1GiB,
command600s/lane1800s plus600s host custody. Retained160/scratch96/publication16
MiB,272MiB peak plus5GiBreserve; opening bytes/inodes/preimages in
`nautilus-latched-stops-09/opening.json`. Remove only its ignored inactive
scratch and the two superseded08consumer sites after exact qualification and
host PID/FD/maps checks. Preserve artifacts/source/raw FAILs/private data/
current dependencies/Codex archive. Two full inherited hash reads, cleanup and
local commit required; noCI/release/push/default promotion/arb/book/FFI.
