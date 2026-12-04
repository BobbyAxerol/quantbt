# European Lifecycle And Remaining Coverage

24November2026UTC. **E121-12/T61 selected profiles qualified;16.7/16.8 remain OPEN.**
[Result](options_lifecycle_coverage_result.json),
[register](effective_requirement_register_options_lifecycle.json),
[plan](../../../upgrade/implement.md#q121-16-8).

## Five New Actual Accounts

The retained option witness previously lacked full requests/results at the
separate expiry, publication and payment frontiers. Five prospectively admitted
synthetic controls now use the existing public options facade and exact current
core1.2.1`5fd2a1ea`/native0.4.4`d8f8c07a`, with no source/build/optimizer change.

| Cutoff | Free Cash | Receivable | Call Lots | Perp Lots | NAV | Status |
|---|---:|---:|---:|---:|---:|---|
|20, official fixing unpublished |989.80|0|1|-50|null|UNPRICEABLE |
|21, fixing125published |989.80|25|0|-50|1002.30|COMPLETE |
|25, first payment10 |999.80|15|0|-50|1002.30|COMPLETE |
|27, final payment15 |1014.80|0|0|-50|1002.30|COMPLETE |
|20, future fixing changed to180 |989.80|0|1|-50|null|UNPRICEABLE |

Perp quantity quantum0.01means-50lots is-0.50units. Cash starts1000quote,
call premium10and two actual fill fees0.10each leave989.80. Official payoff
is`max(125-100,0)=25`; hedge UPL is`-0.50*(125-100)=-12.50`. Thus net NAV
is`989.80+25-12.50=1002.30`. Payments only move claim to cash. Neither the
premium nor fees are subtracted twice; the hedge is not implicitly closed.
Every case remains an outstanding lifecycle, including after the claim is paid.

UNPRICEABLE is not zero payoff, a broken capture or an incomplete native run.
The official fixing is economically20but unavailable until21; the engine must
not substitute the earlier option mark or expose the future entitlement.
Changing the future fixing preserves all115native numeric buffers and the
complete actor received-view tape before publication. This is a finite causal
mutation proof, not a claim that arbitrary Python code is leak-free.

## Scope And Admission

The new fixture uses finite upper bands from opening marks known at0: call
mark10->13ticks and perp mark100->125ticks. The former100000tick band is not
certified by these runs: it would make the short risk envelope unaffordable
under the current gate. Bands were fixed before outcomes; prices, orders,
fees, capital, IM/MM and lifecycle clocks remain unchanged. No margin predicate
was relaxed. This is a declared new bounded fixture, not a replay/relabeling of
the old wide-band account or observed venue execution.

One source constructor/arithmetic test and five actual financial nodes PASS.
Five original NativeFeedbackSessionCore constructions are captured, no retries,
model fits, optimizer, market downloads, native/core builds or new defaults.
Full native/public/actor output is retained before assertions. Financial JSON
is43264--44994bytes; actor tapes68814--130663bytes. Each native packet has115
arrays,30913--31039header bytes and3526--4873array bytes, within unchanged caps.
Independent stdlib decoding verifies every buffer hash, all posting chains,
wallet buckets, fills/fees, positions, claim identity and received clocks.

## Remaining Coverage Review

Read-only review classified80behavioral fields across40OPEN T-records:
17reuse-ready candidates,33real proof gaps,23needing further review and7accepted
limits needing an exact join. These are field classifications, not40new tests
or17additional qualified requirements. Existing named successes are retained;
main adoption still requires exact assertion and current-branch evidence.

The public structural native-event protocol documents closed-bar callbacks,
not an`on_bar_open`API. A never-dispatched opening sentinel is neither opening
conformance nor a demonstrated silent-ignore bug. The existing native OHLC
controller does have an actual OPEN action and separate completed RANGE input;
its same-bar future-range/volume information rights need a dedicated joined
witness before extending CAU-02. No new endpoint/callback or invented getter
was added to satisfy a checklist. CAU-02and wider CAU-13remain OPEN.

Counts are147selected/3accepted limits/160OPEN, with every original310record,
734field,96workpackage and five manifests preserved. Accepted observed/options/
through-expiry limits are not changed by these synthetic controls. R05 remains
numerical INCONCLUSIVE.16.6is not reopened; final manifests/docs/privacy/
migration/handoff and CI/release readiness remain separate. Terminal host
two-read cleanup is required by the machine-readable result index.
