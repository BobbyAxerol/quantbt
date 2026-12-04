# P0 Intrabar Entry Margin After Costs

19 November 2026 UTC; baseline `b87f1d2`; continuation under the owner-approved
[P0--P3 amendment](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).
Follow [guide13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan),
[execution clock](../../contracts/v1_1_execution_clock.md) and
[completion authority](COMPLETION_EXECUTION_CONTRACT.md).

## Frozen Semantics

The preceding multi-TP core reproduces the legacy capacity gap: equity 1,000,
leverage 1, 10 contracts at 100, fee 0.0004 leaves equity 999.6 against initial
margin 1,000. This lane aligns an explicit corrected admission policy across
the existing Python reference, Numba kernels, Rust owner and request transport;
it does not change price paths, maintenance predicates, fee rates or sizing.

- Extend the existing `ExecutionContract` with `EntryMarginPolicy`:
  `legacy_pre_fee_v1` (frozen default/reproduction) and `post_entry_fee_v1`.
  Omit the legacy field from serialized metadata to preserve old identity;
  corrected metadata explicitly includes it. Unknown policies and corrected
  requests for unrelated engine contracts reject before execution.
- Corrected entry admission requires existing IM/buffer checks on equity minus
  the actual proposed one-way entry fee. A rejection charges no fee and commits
  no position. Reducing exits remain possible below initial margin; genuine
  maintenance/insolvency behavior is not relaxed. Reversal admission uses the
  equity after its actual reducing exit and exit fee.
- Keep current `intrabar_bracket_v1` clock/sizing and named legacy policy
  reproducible. This is a policy version, not a claim to have corrected all
  chronology issues or changed defaults. No new account engine or endpoint.
- Native ingress uses numeric codes 1/2, a versioned class-surface handshake,
  explicit rejection of unsupported wheels before request construction, and
  corrected-policy cache/fingerprint separation. Legacy kwargs/cache identities
  stay unchanged. New multi-TP always requires corrected fee admission; policy
  builders must yield a canonical fingerprint independent of construction order.
- Results identify the effective corrected policy. Default legacy output shape
  and request/terminal fingerprints remain unchanged in scoped controls.

## Controls And Acceptance

Source tests cover contract metadata round-trip and invalid combinations;
rejected/equity-preserving 10-at-100 and admitted 9-at-100 controls, both sides;
lot, multiplier, leverage/buffer, actual slippage and fee-zero boundaries;
session/non-session parity; reversal using post-exit funds; and old native
capability/cache identity guards. Small Python/Numba controls retain complete
outputs before assertions; compiled Numba must be distinguished from JIT-disabled
execution. Internal two-pass audit executions are reported separately from
interface calls and never described as one native session.

Run exact changed-crate Rust unit roster and native source/type boundary gates.
Reuse only hash-valid unaffected engine/domain/contract proofs, not changed
execution or Python kernels. Actual installed/native wheel accounts require
their own subsequent artifact/runtime admission; no public native claim here.
Any new failure is retained, diagnosed and addressed only by a scoped successor,
not automatic financial retry. No optimizer/study rerun.

## Resources And Cleanup

Opening read 04:37:23 UTC; wall ceiling 90 minutes from that read. Source commands
at most 600 seconds, offline Rust/JIT qualification at most 1,800 seconds;
900 seconds per command. Disjoint writers close before format/seal, then one
qualification worker/numeric thread. RSS at most 2 GiB (source-only 512 MiB),
RAM available at least 512 MiB, scratch at most 2 GiB, retained at most 96 MiB
plus 16 MiB publication, disk reserve at least 5 GiB plus the remaining whole
forecast. Register complete bounded controls before runtime. No wheel producer,
network, CI, push or release. Host-owner/hash custody precedes exact inactive
scratch cleanup. Preserve all evidence, source, environment and offline inputs.

P0 full chronology/backend/WFO/default migration, public multi-TP, P2/P3 and
remaining 16.7/16.8 obligations remain open; this admission does not reduce them.
