# P0 Versioned Chronological Preparation Foundation

19 November 2026 UTC; baseline `57bc165`. Continue the
[approved P0--P3 plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan)
and [ownership contract](../../architecture/execution-plan.md).

## Contract

Keep `NativeExecutionTemplateV1`, request-v1 and legacy fingerprints unchanged.
Add immutable `NativeChronologicalTemplateV2` in the existing execution crate:
shared market/view, canonical instruments/account, explicit V4 profile and
minimum notionals. It creates no account at construction. A fresh session is
the existing `FullSession`, configured through its existing chronology API.
Do not construct a dummy V2/V3 financial contract to represent V4.

Extract the existing chronology market validation into one pure shared routine
used by the session setter and new template; retain pristine-session/account/
execution-model checks. Chronology clock subviews share immutable storage and
slice the permitted prefix/window, with content equality on the visible view.
No mutable account, order, RNG or strategy state is shared between candidates.
The validated engine preparation handle is reused by fresh sessions: exact
source Arc/range/slippage and pristine-state checks precede installation, with
no second full OHLC scan. Ordinary untrusted setters still validate. V2 alone
also requires finite nonnegative visible volumes; legacy setters are unchanged.

Version-2 fingerprints include protocol/schema, chronology bundle/path, every
opening and closing clock in the view, market values/funding, instruments,
account, minima and source range. Interior-clock, market/profile, account or
constraint mutations must change identity or reject. Nested windows retain the
correct absolute source range and cannot see outside it. No NaN/overflow or
invalid OHLC/clock data is accepted to make a window fit.

## Required Tests

Pure constructor and window tests: malformed clocks/OHLC/funding/minima,
overlap/empty/out-of-range windows, finite account/constraints, protocol/hash
separation, unchanged V1 identities and source ownership. Unit execution tests
use tiny hand-computable tapes on fresh native sessions: solvent next-open exit,
genuine opening maintenance failure, parent/funding/expiry where representable,
same immutable template with independent accounts, and reset/window preservation.
Compare configuration and financial facts, not only terminal equity.

Run the full affected engine/execution library suites offline on retained exact
test binaries after collection. These Rust tests execute synthetic financial
transitions, but there are zero external Python/native accounts, optimizer,
FFI/wheel producers or research study reruns in this lane. Public capability,
typed exact-expiry request, IR/WFO and final artifacts remain separate required
implementation: a V5 `expire_bar` cannot stand in for a UTC expiry timestamp.

## Resources And Exit

Wall limit two hours from lane initialization. Source commands <=600 seconds,
offline compilation/units <=1,800 seconds, <=900 per command; one worker/thread,
source RSS<=512 MiB, compile<=2 GiB, available RAM>=512 MiB. Scratch<=3 GiB,
retained<=96 MiB plus8 MiB publication; disk reserve>=5 GiB plus the entire
remaining3,176 MiB forecast. No network, feature expansion, wheel/build-runtime,
CI/push/release. Stop on new failure, preserve evidence, diagnose before any
bounded source/test recovery; no financial retry or discarded failures.

Before exit retain exact source preimages, executed binaries/rosters/logs and
all failures. Verify host PID/FD/maps and protected hashes; remove only this
lane's registered inactive scratch, keeping sources/data/artifacts/environments.
PASS is the library preparation foundation, not native/public/WFO/full-P0 PASS.
