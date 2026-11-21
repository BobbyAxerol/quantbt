# Native Intrabar Action Membership And Reporting Admission

21 November 2026; baseline ea72aaf, approved P0--P3/EXM04--05 within16.7.
The prior goal turn completed current static/R1/default-process dependency
controls and custody. This increment addresses actual missing closed-action
authority, not another lifetime soak or a new roadmap phase.

## Frozen Contract Before Source Edits

The existing specialized `intrabar_multi_tp_v1` owns one synchronous campaign
at a time, full-eligible next-open entry, actual-fill quotas, targets/runner and
immediate funding accounting. It has no external asynchronous child, debt,
claim, settlement or cancel-pending obligation. Native campaign IDs already
identify its fills. This profile can certify campaign action membership;
arbitrary generic orders, financial packages and venue attached orders cannot
inherit that claim. Keep their missing action authority unavailable.

Add a passive native `action_id: u64` to recorded intrabar facts, not account
state or matching. Fill facts retain their actual `fill.campaign_id`. Funding
facts retain the active native campaign ID only for nonzero actual inventory;
flat funding and non-trading zero-equity adjustments have ID0. Keep existing
executed-outcome V1 i64/f64 layouts and headers unchanged. Existing scalar
requests/output keys and financial predicates remain unchanged.

Only audit output with `multi_tp_policy_id=intrabar_multi_tp_v1` emits:

- `executed_action_membership_v1`: exact fields `schema`, `policy`, `closure`,
  `event_count`, `retained_rows`, `dropped_rows`, `invalid`.
- Schema `quantbt.intrabar.action_membership.v1`, policy
  `single_campaign_synchronous_v1`, closure
  `native_flat_fill_no_async_obligations_v1`.
- `executed_action_ids_u64`: exact uint64, shape(retained_rows,), one ID per
  existing native outcome fact, without conversion to float or signed int.
- Add capability `native_intrabar_action_membership_v1`; absence is not proof.

An immutable Python source binds these exact bytes/header to the existing
native outcome result/request/terminal identities. Copies/pickle keep readonly
storage. Missing/truncated/invalid/foreign/misaligned/nonfinite/extra fields or
incompatible owner/policy never become a complete empty action population.
Older wheels remain action-unavailable; no inference from user metadata alone.

## Attribution And Public Report

Reuse the already validated position-episode ledger and ReportingV1 action
reducer. Validate native membership against every ordered fill/funding fact,
native fill campaign/target columns and before/after accepted inventory. One
native campaign maps to exactly one position episode in this declared profile;
IDs cannot restart, overlap or change while inventory remains open. Closed
means a recorded native flat fill and no asynchronous obligations under the
above policy; open residual stays open. Liquidation is an actual fill closure
only where the existing owner records one. Non-trading account writeoff is
never assigned to action PnL, fee, funding or a trade win.

Create authoritative ActionRoster rows over the existing episode IDs; shared
net adjustment0 means all actual fees/funding are already allocated exactly
once in native episode net PnL. Embedded execution slippage is not subtracted
again. Validate complete population/cost reconciliation before reducing.
No candle matching, price replay, ledger engine or recomputed financial path.

Add `produce_completed_actions(result, produced)` to the existing cold producer;
do not change ProducedOutcomesV1's existing fields or episode semantics. The
completed report's existing `closed_action` group gains source/contract/support/
metrics when valid. Invalid action evidence is reported independently of valid
episode metrics. Official text adds a separately labeled Closed Campaign Actions
(Net) section only for this supplied authority; legacy/unsupported output is
not relabeled as action metrics. JSON retains explicit unavailable reasons.

## Verification Ladder And Allowed Work

This is SOURCE-ONLY admission: disjoint Rust/Python source workers, then seal,
pure/negative/architecture and touched-file format checks. No guarded command
while a writer is live. Before edits retain exact genuine preimages for every
existing touched file and five inherited plan/status documents. Pin all SDK/
Rust/tests/helpers. Source tests use recorded arithmetic only: no account,
native import/compile, optimizer, fitting, JIT, build, network, CI or release.
Rust tests are authored NOT_RUN until separately admitted compilation.
Existing reducer regressions may import Numba, but NUMBA_DISABLE_JIT=1 and a
compilation call guard are mandatory: those parameter cases exercise source
logic, not compiled-backend or JIT-performance qualification.

Required source cases: long/short and empty, partial TP then stop, open runner,
reversal/multiple campaigns, signed funding before/after partial exits,
liquidation writeoff, zero/huge uint64 IDs, duplicate/foreign/missing membership,
wrong dtype/shape/header, truncation/invalid, copy/pickle/immutability, same-ID
reopen, crossing owner/policy/scope, once-only cost allocation, strict finite
JSON and display units/support. Existing episode/report/ledger regressions
must stay unchanged. New native tests cover actual fill and all funding sites,
default scalar key absence, audit sidecar dtype/retention and truncated facts.

After source qualification, separately register offline Rust binaries/default
wheel, exact handshake and actual public controls including mirrored short
carried-gap policies. No pre-approval of unmeasured build/runtime forecast and
no current native/installed PASS from authored source tests.

## Budget, Cleanup And Claims

Fresh source grant: hardstop21Nov14:00UTC,1200commandseconds including120metadata
and360custody;180s/source test command,one worker/thread,RSS512MiB,
scratch64MiB/retained96MiBplus16publication,reserve5GiBpluswholepeak,
RAMavailable512MiB/inodes10000. Sidecar adds8bytes per retained fact plus a
constant header; declared control output caps remain256arrays/256KiBheader/
4MiBnumeric,financialJSON256KiB/public2MiB. No stripping or cap increase.
Preserve every FAIL/source version/native wheel/account/report/scientific result.
Host PID/FD/maps twice,two complete inherited hashes, exact ignored inactive
scratch archive/readback/cleanup and local commit before source exit.

This does not close arbitrary package actions, generic attached orders,
partial-parent campaign composition, all P0/P1/P2, whole R04/R05/16.7/16.8,
performance, CI or release. Those requirements remain in the original plan.
