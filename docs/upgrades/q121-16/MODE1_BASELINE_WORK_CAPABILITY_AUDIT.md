# Mode 1 Baseline Native Work Capability Audit

16 November 2026 UTC. Read-only sidecar under
[matched preparation](MODE1_MATCHED_PREPARATION_ADMISSION.md).
SOURCE/ARTIFACT INVENTORY ONLY: no new PASS, runtime authority or changed gate.
Main owns comparator-source/full-path preparation.

## Findings And Immediate Decision

1. Frozen B0 is identifiable by the exact published wheels below. Its core
   already preserves native command-count metadata and the native metrics
   mapping. The B0 binary contains the `native_metric_fill_count` key. Do not
   describe B0 as having no useful observations, or assign it zero native cost.
2. No inspected B0 surface establishes actual account-start or scoring-step
   counters. `boundary_calls=1` and `native_execution_passes=1` are literal
   adapter metadata, not observations. Native `sample_count` is a metric count,
   not automatically the number of visited scoring bars or account starts.
3. The later 1913 native wheel has a source-bound opt-in work-capture path and
   explicit counter commit sites. That does NOT give historical B0 or ENTRY
   this capability retroactively, or prove the full public path enables it.
4. N04's ENTRY native identity remains unresolved within this bounded audit:
   registration names `e54cdfb1...c16fa`, extension `b0f31794...6c65`.
   The inspected similarly named packet-A wheel is actually `d1ef6d3d...`,
   extension `7123f2dc...`, so it is NOT that comparator. No substitution.

## Exact Artifact And Source Binding

Paths in this report are relative to `/root/bobby/pool_alpha/quantbt`.

| Role | Identity and evidence | Limit |
|---|---|---|
| B0 core 1.2.0 | `.maturin/release120-20261023/public-core/quantbt_engine-1.2.0-py3-none-any.whl`; SHA `68331929bbb96a84401ab39632baffb10b8f687f8fa4495a4430347ccf03b659` | Exact match to N04 registration, not today's core. |
| B0 native 0.4.3 | `.maturin/release120-20261023/public-native/quantbt_native-0.4.3-cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64.whl`; SHA `475a7679714f6dca84b1fdd58e2fe137e12c8b976ebf382c7ba5b098028e3bee` | ELF member SHA `4e39d88ada3ba56602ba69fc461cf5a5217b6586c1926a4c7f40d556f4f55393`; never loaded. |
| N04 ENTRY/B1 | Registration explicitly defines core at N04 entry, NOT Q121-15's earlier B1; native abbreviated identity above | Complete native SHA/path/producer/source join NOT established here. |
| Later target-capable native | `.maturin/q121-16-7/attempt-001/legacy-target-public-01/wheels/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl`; SHA `1913a40caa649dfc866c134e4dad055bf95e3d5007ddc9c2f676d3e3fb43f4f0` | ELF SHA `9402f3dd55409ffd8610c642b08625e9a4b4ec8bae17589dab3257c56a60745e`; not N04 ENTRY. |
| Rejected identity candidate | `.maturin/q121-16-5/attempt-001/native-wheel-packet-a-v1/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl`; SHA `d1ef6d3d5656f08d70b2e58174a97e973694793d516799c416cd8c4f496b2eb7` | Different from ENTRY and 1913; its absent capture-name strings do not certify ENTRY's surface. |

Q121-15 `baseline.json` reproduces B0 wheel/member hashes. Its
`source_baseline=cd508830ba370de7a36a4558e7e48f77d8cad7ac` and
`B1_snapshot=.../q121-15/attempt-001/scratch/source-b1` are OLDER B1, not N04 B1.
B0's complete original Rust build/source binding was not inspected.

For 1913, retained `candidate.json` matches wheel/ELF hashes. Original build
receipt records offline locked release build, output SHA above and
`rust_pins_sha256=dc3620624d290738d58294f97a8648e307eae8978dfa1b350ff4950bc7cad1e5`.
Seal token `python_producer_revision=45310f9dff52e0c3ddf2e9409fa22e60b2df8db84f3611f6098ab439b5898ece`
is not asserted to be a Git commit. Reuse origin: `legacy-target-transport-01`;
`installed_proof=false`, `owner_whole_rust_unchanged=false`. Both inspected
Rust bodies match source/reused-FFI pins. Separate rust-pins file/full source
closure not reverified.

RECORD hash/size comparisons agree for B0's adapter and all hashed members of
B0/1913 native. Archive consistency is not installed/ABI/execution proof.
Native `__init__.py` only imports the extension, not a full surface stub.

## B0 Signal-Notional Public Outputs

Inspected wheel member `quantbt/backends/native_vectorized.py`, 80,189 bytes,
SHA `e1ad341ff27e984a5d7e462e1b1e0b6d19f7cb2897f2720dea63ae52287ca116`.
Source-side public15 route inventory, not execution or all-Mode1 route proof.

- `run_signals`, lines 962-1017: `signal_notional` scales signals into target
  UNITS with contract multipliers, then calls `_run_target_arrays`. It is not
  the direct-notional target-kind route merely because its public name includes
  "notional". Match intent kind as well as sampler/objective/config.
- `_use_rust_target_runtime`, 123-160: only explicit `target_runtime="rust"`
  requests Rust and checks capabilities. `auto` remains the Numba compatibility
  route. A `native_vectorized` label alone does not prove a Rust execution.
- `_run_target_arrays`, 697-741: ordinary Rust path requests compact profile
  (audit only for account-attribution request), retaining canonical equity,
  positions, fees, turnover, funding, IM/MM and rejection arrays. Do not change
  retention to audit simply to make a work proof easier.
- `_rust_target_execution_metadata`, 278-314: copies `typed_output.metrics`,
  `command_count`, fingerprints, profile, truncation, retained/dropped rows,
  runner count and other provenance. Literal `boundary_calls=1`,
  `python_callbacks=0`, `native_execution_passes=1` are declarations.
- Scalar return, 812-826, preserves this mapping under
  `metadata["native_target_execution"]`; full result does likewise at 874-879.
  Native fields remain distinct from recomputed public score metrics.

B0 ELF contains `NativeTargetExecutionRequestCore`, `execute_typed($self)`,
`command_count`, `fill_count`, `native_metric_fill_count`, `runner_run_count`;
no found `NativeActualWorkCaptureCore`, `execution_work_capture`, `work_capture`
or `account_starts`. Strings alone prove neither callable compatibility nor
semantics. No B0 account packet was read; actual values remain UNKNOWN.

## Authority Matrix And Counter Semantics

| Quantity | B0 exposed/externally observable | 1913 bound source | Missing or unsafe inference |
|---|---|---|---|
| Commands | Native `command_count` copied to `native_execution_command_count` | `target.rs:1154-1163`: increment for nontrivial resolved delta, BEFORE rejection checks | Not requested matrix size, accepted-order count or fill count. Confirm exact B0 producer semantics before interpreting equivalence. |
| Fills | `native_metric_fill_count` available through native metrics mapping; ELF corroborates key | `target.rs:1215-1244`: increment after live quantity/cost commit | Position differences, public trade count and order requests are not fill authorities. Getter/metric availability is not a measured value. |
| Scored steps | Native metric sample count/returned array sizes may be retained | `target.rs:803-814`, 881-898: explicit entry/completion probes, including opening snapshot separately | Neither metric sample count nor tape length proves completed scoring work; internal probe wire schema was not inspected. |
| Account starts | External FFI attempted calls can be observed with a diagnostic boundary wrapper | `target.rs:836-845`: `record_account_start()` only after validation and account initialization | FFI calls, returned packets, proposed trials and reserved slots are NOT account starts; failed calls can start zero or one account. |
| Callback/FFI | Actual observed wrapper entries/returns/exceptions; identity and outputs can be retained | FFI `lib.rs:5800-5818` accepts opt-in capture and dispatches observed/unobserved executor | Constants in returned metadata do not measure actual crossings or failure-path work. Unobserved callbacks remain unknown/not applicable per contract, not invented zero. |

Current `target.rs:474-483` begins a caller-owned observed invocation and
finishes it with success/error. `lib.rs:5800-5842` forwards optional
`NativeActualWorkCaptureCore` to direct execution; module registration is at
9868. No capture is implied when `work_capture=None`. The capture module's
full ownership/schema/error-publication behavior was outside this file budget.

`lib.rs:3471-3475` publishes fill/event/reject/cancel/sample metrics;
`direct_target_metadata` at 9176-9179 sets actual result `command_count` but
literal `execution_generation=0`, `runner_run_count=1`. Therefore even a native
getter with a convincing name is not automatically an account-start probe.
Current source also explicitly counts public initial position snapshots
(`target.rs:876-879`); public number-of-trades cannot replace fills.

## Smallest Next No-Account Controls

Recommendations only, not grants or completed tests:

1. Resolve N04 ENTRY's full core/native/ELF hashes, build seal and source map.
   Reject same-version substitutes and Q121-15 B1. No import/account needed.
2. Main's source-only boundary control should use typed authored outputs with
   different command/fill/sample values and a pre-output exception. Preserve
   the native metrics and original exception; prove absent start/step authority
   remains UNKNOWN, constants cannot become counters, and an FFI attempt is
   recorded separately from account start. This can use the exact adapter
   source and no native execution, not an alternative financial calculation.
3. Map capture schema versus B0/ENTRY getters separately. Any later actual
   diagnostic must keep the registered factory/retention, verify resolved
   runtime and retain native facts; exclude instrumentation from timed samples.

Missing comparator start/step authority stays unqualified/INCONCLUSIVE. No B0
rebuild, input-length work inference, relaxed gate or zero-cost claim. Mode1,
Carry, other owners, soak and16.8 remain required.

## Read Inventory And Operational Limits

Opened19:43:47 UTC; authored before20:00 (stop20:08:47, admission21:10).
Sixteen input paths including four wheels; ZIP reads stayed in memory.
Truncated exports were not separately byte-metered: cumulative512KiB export
cap is NOT independently certified. Do not label resource gates PASS.
Read commands <10s including initial metadata allowance; no accounts/tests/
JIT/native load/stage/build/network/Git mutation.

Hash inventory (full files hashed; phase/guide source text exported selectively):

| Input | SHA-256 |
|---|---|
| `AGENTS.md` | `bbfe9a1a0446e0e3e4d6549079fef74fab67a82519345409fe2d05eee460c0bf` |
| `docs/BUILD_TEST_CLEANUP.md` | `a9e745806244a8c50fc01b8253be96582268f4f186487980edc46672bb201041` |
| `docs/upgrades/q121-16/MODE1_MATCHED_PREPARATION_ADMISSION.md` | `d14490af1562a97eb10aac584c63c8cd06fc36cd78765bf98c09371bae6f76af` |
| `docs/upgrades/q121-16/N04_PERFORMANCE_REGISTRATION.md` | `4f15a5df053c8ecc03102317fb1ef510264ece3e240e1529d8226a482ae63911` |
| `upgrade/implement.md` (target Q121-16.7) | `6ba1e2e3df75ff151438816b1e2ca3a6b59a5cc2982b42291ff0770ad2388634` |
| V1.4 guide linked in admission, sections31.1-31.8/15.A-I/42 | `436752f1b60877f24bfe8453b9e99f9abdf34bade345839b4cb7ab3f633955bc` |
| `legacy-target-public-01/candidate.json` under `.maturin/q121-16-7/attempt-001` | `f80ffaed8bd1977676b33e3f26ead1f6fe59cd88edc50ec67cfadf3b0f775434` |
| `.maturin/q121-15/attempt-001/baseline.json` | `6221273c5c42a3b39329feb434fab10ddf951c8e10cae164351bf83ec8c2de03` |
| `legacy-target-public-01/commands/native-build/receipt.json` | `84806dd656b9c3a05b5700531baa8e4f7d6c42c342ebb6ae4ccf0b450545ad11` |
| `legacy-target-public-01/seal.json` | `c7166067bcc0d754dff1341879753429af32b05ecdb641dc0df2a8b09596dee9` |
| `rust/native_event/src/lib.rs` | `b781b02c1b9682f7866f4ab912126d536f925f0dfdd04fb358f5e6e20bca8451` |
| `rust/crates/quantbt-execution/src/target.rs` | `2805f79274393b944b80c416bbae5190d5e68e6bf78b961d494c0f49fc868d3e` |

Four wheel paths/hashes are recorded in the identity table above (16 inputs
total). No archive extraction or additional source-member execution occurred.

Only this report was written; no scratch created/deleted or protected data
modified. Main owns final host/protected checks and seal. Writer closes after
report-size/readback verification.
