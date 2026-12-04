# Foreign capital and fee activity require attribution authority

27 November2026UTC. [Admission](FOREIGN_ACTION_AUTHORITY_ADMISSION.md),
[ADR](../../adr/ADR-Q121-022-foreign-action-authority.md),
[result](foreign_action_authority_result.json). Two reporting authority bugs are
fixed in the existing physical-account action reducer. Native matching, cash,
accounting, current fees and authoritative net are unchanged.

The old reducer checked only aggregate foreign capital and fee counts. A foreign
capital receipt followed by withdrawal could net to zero and publish a closed
zero-return action despite lacking historical reporting-currency conversion
basis. Signed foreign fees/rebates could similarly net to zero and publish a
zero reporting-currency fee without its conversion basis. Both original literal
reports are retained under this lane before implementation, with native imports
and financial execution denied. This is an attribution/closure bug, not evidence
that native cash disappeared or a matcher created a fill.

`closed_action.source.foreign_activity` now records immutable source/operation/
flow/fee/payer/currency/count references under
`quantbt.native-action-foreign-activity.v1`. External capital is selected per
actual flow crossing the predeclared action boundary, before netting. Such
foreign activity retains `capital:foreign-flow-conversion-basis-unavailable`
even when its native aggregate is zero. A transfer between two physical accounts
within the same action is internal and does not become external capital. The
same transfer crosses the boundary of separately declared actions and therefore
needs their historical FX basis. Self-transfers do not create capital.

Any nonzero foreign fee activity, including offsetting signed costs and original
fees superseded by current zero replacements, leaves a reporting-currency scalar
unavailable without its fixing authority. Native current fee vectors stay exact.
The existing fee payer law and arithmetic are shared intact; no fee is subtracted
from native net again. Full imported action histories retain original activity
across owner boundaries. Missing history and unresolved obligations remain
explicit. The witness is immutable, identity checked and transport checked, with
200000source-row/16MiB provenance bounds. No display FX, NAV or equity-series
proxy is used to manufacture reporting-currency costs or trading outcomes.

21new guards plus2318inherited tests PASS:2339/source and each exact installed
target. They cover external offsets, internal/self/cross-scope transfers,
complete imported history, signed/revised fees, strict identities/types/payers,
transport and source references. Architecture PASS.717old Python members and
all510Rust inputs are hash-exact. Existing money/current-vintage reconciliation,
fee numeric body and payer law have exact joins. Native977+166+47product+
6recorded+12safety qualification is inherited unchanged, not rerun. One720core
wheel/sdist producer and one sdist-wheel rebuild; exact native11 reused, with
zero native build or Nautilus/private-alpha/optimizer work.

| Actual native control on source/wheel/sdist | Independent oracle |
|---|---|
|Receive100foreign units, withdraw100; reporting cash100000counts unchanged|Native deltas/capital/fees all0, no fills; action closed_count0/winrate null while historical capital FX basis is absent|
|Borrow100foreign, transfer7→8→7, fee2/rebate−2, repay100; one action owns both accounts|Native deltas/capital/current fees all0, debt/resources0, no fills; closed_count1/net0/winrate0; reporting-currency fee unavailable|

Six actual public calls/native attempts return six COMPLETE original books,
nine physical-account records and zero nonzero trading fills. Each book is
captured before any report oracle. Source and both installed cold readers deny
native imports and all financial execution, independently checking all six new
books. They also retain exact preexisting metric rows for52old action views and
six imported funded/corrected trade+action histories. All1125original paths are
hash-preserved:1113inherited plus12new original result/metadata packets. All old
FAILs, one missing raw complete book and inherited unknown prefix stay explicit;
no completed account is rerun and no unknown fill is counted as zero.

Operational FAILs retained: the first source characterization overblocked the
package's disabled-JIT Numba import; the first request-freeze harness called an
envelope validation method on a component. Both failures precede all new
financial execution. Guards and exact input rosters were corrected before money.
There are no new failed financial prefixes or financial replay.

Current720core wheel `6d3b8f915c02bd5e000d74b5007e38c2796c2b393eceb0ba94051bf02d2025b8`;
sdist `2590650fcb4c663bef41e6c75951a95b89a1667e36274dab72e092a7f4331fcc`;
reused native11 `ce66983bf7a53893bc37cd91d0cb7b12cfb2693009e3810805c93dc74000612f` / ELF `e6a636040f66edc4deb1154fba00bc09af7d84b574898ed6885d288e8e0b72d8`.
Two full inherited protected SHA reads and host PID/FD/maps review gate removal
of only inactive22scratch and superseded21current consumer sites. Current22sites,
06dependency, all source/data/private strategies/originals/FAILs/artifacts/offline
cache and protected Codex archive remain. Terminal records actual recovered
bytes and local commit. No CI/release/push/default promotion or main arb/book/FFI.

This repairs unsupported foreign attribution being reported as zero/closed.
Historical FX fixing/conversion authority is still implementation work where
absent; the new guard is not an FX valuation engine. General outcome, durable
restore and native margin/partial/async/FX/hedge remain required. Keep Python
V4/V5static linear-perpetual certificates, opt-in Nautilus owned stop, frozen
legacy reproduction, separate close-target portfolio semantics and declared
OHLC/OLHC paths. Whole requested completion remains false.
