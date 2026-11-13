# N04 - Exact Request Encoder Qualification

**PASS_EXACT_STREAM_AND_FIXED_ACCOUNT_PARITY; no full-WFO speedup claim.**
One performance-only Python hotspot; no Rust/build/account/model/estimator/
sampler/default/identity-schema change. Source SHA256:

- B1 original: `7603199db677eda9a72db9a504b3ca747f4fdbb45fe1ade7bfbf7f21466c6211`.
- B2 candidate: `2aade2f06b8a0f5de6d55dbfe2931244d3949b4633ae12a4fcdc0fe25238408f`.

Per-call bounded immutable atom encodings and frozen field layouts are reused;
every occurrence/value is still visited/emitted. All five existing provenance/
scorer traversals remain. Nothing persists across requests/candidates; no
subtree/result hash or trusted mutable cache is introduced.

## Correctness

405-node source roster:139 retained unaffected PASS plus266 fresh PASS after
the owner-approved namespace fixture successor. The changed negative-test
family reran entirely. Exact AST mapping, test-source snapshot, JUnit and FAIL
remain under `night-n04-03/qualified-reuse.json` and prior02. Three additional
APF cold-source tests and architecture PASS.

Independent original encoder comparison covers complete emitted byte streams
and hashes, signed zero, UTF8, scalar tags, aliases, every request field,
V1/V2 observations, cache saturation, mutable/unsupported types, cycles and
rejection/error behavior. Existing financial scorer ownership/clock/invalid-
evidence/snapshot contracts remain in the roster.

Only then did financial control11 execute on the exact native wheel. All
native fields plus declared NAV/returns/status/grid/validity/measurement fields
compare bit-exact against saved carry-IS0. Measurement identity:
`31eff1f2e608d458bad125ad570abbb4efb8cf9eb4d078f032681955fb67f2df`.
54fills, NAV24071.724652369998 and VALID unchanged. Full returned packet was
retained before parity assertions. This is a distinct source-performance
control, not a retry of the previous successful account.

## Measurements And Limits

Exact same prepared request; one warmup plus five alternating observations per
encoder, no trimming. Hash-only median B1=0.755729018s, B2=0.514823327s, about
1.47x kernel throughput. All measured/warmup hashes match.

Single fixed-account execute/reduce5.121663665 ->5.024109945s; full archive/
report23.185947626 ->24.383949319s. These are single descriptive observations,
not p50/p95 or evidence of universal/end-to-end gain. New command additionally
decodes/compares the saved packet after its31.546910s account/archive partitions;
full guarded40.720341s remains charged. Peak owned RSS853970944B within2GiB.

Large profiled attribution did not directly become a large end-to-end gain.
Do not multiply kernel speedup into an optimizer ETA. Forecast keeps the slow
late control, not one favorable early result for every fold. Fresh full carry
study remains HOLD_FORECAST_EXCEEDS_REMAINING_N04; P-TA separately admitted.

Raw timings, pstats, pins, controls, full packets and receipts remain in ignored
runtime custody; no private alpha. Stage closeout/cleanup are separate gates.
