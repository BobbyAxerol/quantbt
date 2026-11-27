# Actual financial clock and corrected funding attribution

27 November 2026 UTC. [Admission](FINANCIAL_CLOCK_AUTHORITY_ADMISSION.md),
[ADR](../../adr/ADR-Q121-019-actual-financial-clock-authority.md),
[result](financial_clock_authority_result.json). The existing native clock now
supplies detached actual dispatch and original fill/correction root bindings.
`FinancialFundedRevisionSourceV2` combines that evidence with the existing native
committed revised journal and shared episode/funding reducers. No account,
matcher, price path, scheduling law or serialized checkpoint field was added.
The broad outcome/restore/native execution requirements remain work.

## Fixed failure and immutable financial authority

The bust control exposed a real report bug: native correctly retained an empty
inventory storage slot, while the canonical episode projection had no fills.
An exact tuple comparison rejected the otherwise conserving book. The shared
revision reader now accepts an extra native slot only for an actually busted
original fill, with zero lots, zero cumulative realization and zero entry basis.
Missing projected positions, foreign keys, residual lots/realization/basis still
refuse. No zero-slot exception changes cash, fees, matching or trade support.

The original failed source report remains saved and invalid. All four completed
source accounts were read cold; none was re-executed. Bust cash994 is opening1000
minus retained fee1 and actually paid funding5. Trade count0/net0/winrate null;
the authoritative physical-account action closes at net−6/winrate0. Unallocated
observed funding and void fees remain separate from the trade population.

The sidecar uses persisted `EntryV1.dispatch_order`, not a timestamp sort. Raw
roots bind their actual input node, recorded roots their actual ObservedReport,
and generated roots their verified order cause. A recorded operation1000 binds
event3 even when an unrelated mark has ClockEventID1000. Identity, owner,
generation, source roles, complete root roster, actual ordinals and availability
are checked against original immutable pages. Two bounded reads must agree.
The adapter captures this binding before exposing the completed result.

Clock capture precharges all registered events, including pending ones, roots
and remaining carry/package dependencies before copying. Optional omitted,
over-budget, partial or invalid clock evidence never becomes a complete source
and never re-executes/discards a completed financial account. Audit schema1 and
the old funded V1 profile retain their contracts. Explicit capability
`financial_actual_clock_v2` requires its exact descriptor before execution.

Require this evidence on an existing audited request before calling an existing
endpoint by constructing the optional envelope (old wheels reject before money):

```python
from dataclasses import replace
from quantbt.core.financial_transport import FinancialExecutionRequestV1

envelope = FinancialExecutionRequestV1(financial=audited_request)
envelope = replace(envelope, handshake=replace(envelope.handshake,
    required_capabilities=(*envelope.handshake.required_capabilities,
                           "financial_actual_clock_v2")))
result = endpoint.backtest(financial_request=envelope)
```

Without an explicit required capability, older wheels retain their old report
scope; absent clock data never certifies order-generated corrected funding.

Funding membership uses original facts already committed at the entitlement's
actual dispatch and eligible economic clocks. Original payment counts stay
immutable; the current revised book supplies gross, fees and quantities.
This certifies the declared as-booked native inventory model. It does not prove
an exchange's complete economic history or retroactively recalculate funding.

## Original public controls and current artifacts

| Case | Actual fills | Final cash | Native gross | Fees | Paid funding | Closed trade net | Closed action net |
|---|---:|---:|---:|---:|---:|---:|---:|
| Recorded2@100 corrected1@90, close1@110 |2|1013|20|2|−5|13|13|
| Late fill econ5/available10, entitlement econ8/available10 after fill microstep0 |2|1013|20|2|−5|13|13|
| Same availability, FundingBoundary before fill at microstep0 |2|1018|20|2|0|18|18|
| Bust after original entitlement/payment |1|994|0|1|−5|0, no closed trade|−6|

Source and both isolated installed targets each have four original completed
accounts/seven fills. Total12public calls/12root sessions/21known fills. All
native book, actual clock, revised facts, before/after cash and position chains,
entitlement membership, payment units and trade/action reports are saved before
oracles. Both installed cold readers prohibit native imports and execution;
1088raw packet paths comprise1064inherited plus24new. The inherited missing raw
book and unknown prefixes remain explicit, never zero or PASS by aggregation.

2250pure tests/source and each corrected installed target PASS, including61new
strict clock/funding/zero-slot controls. Rust977engine+166execution+47product+
6recorded-order+12session-safety PASS; native bridge check and architecture PASS.
702old Python members and501old Rust inputs are hash-exact; existing clock
scheduling source is exact apart from two read-only getters. New native clock
tests include failure prefixes, pending-event budget and restored actual ordinals.

Retained failures include two source-test fixture/registration failures, a
pre-execution harness import error, the original source bust report and the
historical cold checker's same empty-slot assumption. The independent cold
checker now explicitly verifies this control's sole zero slot and unchanged
cash/posting chains; original packets remain identical. The
first core pair was valid for three source controls but exposed the bust report
gap; a corrected core wheel/sdist pair replaces it. Both producers and all logs
remain. One local offline native11 build; two core producers and two sdist-wheel
rebuilds; zero completed-account replay, new Nautilus accounts, optimizer/private
alpha work, CI, release or push.

Current714core wheel `ab25d7dc8bf222c546d4072e9b129744aa8b5a70863ebea1aecae265cbad7247`;
sdist `578da84808cbf2c010998bbb272f266deae771015e800ecbf5b8d0d6d9a4dc6f`;
native11 `ce66983bf7a53893bc37cd91d0cb7b12cfb2693009e3810805c93dc74000612f` / ELF `e6a636040f66edc4deb1154fba00bc09af7d84b574898ed6885d288e8e0b72d8`.
The [current matrix](OHLCV_EXECUTION_MATRIX.md) reconciles named successor scopes
and old artifact rows. Exact inactive19scratch, superseded18sites and the first
19consumer sites may retire only after host PID/FD/maps review and two inherited
protected SHA reads. Keep corrected19sites,06financial dependency, all artifacts,
source, raw/failed evidence, data/private alpha, offline cache and protected Codex
archive. The required terminal records cleanup and the local commit.

Complete imported funded/order/corrected/product lifetimes, general strategy/
package/FX-capital authority and general native margin/partial/async/FX/hedge
remain required. Existing immutable-request and FullSession restore certificates
remain scoped; this lane adds no general restore certification. Python V4/V5
static linear perpetual retains certification. Nautilus remains opt-in owned
stop. OHLC/OLHC are declared simulated paths; legacy reproduction and ordinary
portfolio close-target semantics remain separate. Whole completion is false.
