# Static Public Owner: Capture And Bounded Lifetime

18 November 2026 UTC. **PASS_STATIC_PUBLIC_CAPTURE_AND_OBSERVED_RESOURCE_BANDS;
NOT_ALL_RC05_RC12.** [Admission](STATIC_PUBLIC_OWNER_ADMISSION.md),
[machine index](static_public_owner_result.json),
[cleanup](../../maintenance/Q121_16_7_STATIC_PUBLIC_OWNER_CLEANUP.md).
Existing Q121-16.7 under the [completion contract](COMPLETION_EXECUTION_CONTRACT.md).
No phase promotion, CI/release, method/account change or optimizer rerun.

## Source Change And Exact Authority

The existing `RustFullRunner.run_tape_typed` now joins the shared optional work
capture through one focused context helper. Disabled capture keeps the original
zero-keyword typed native call, without identity/count/capsule access. Enabled
capture checks the request/Core identity and records the original producer's
capsule. Diagnostics adaptation stays inside the same output/error custody;
an adaptation failure does not cause financial replay or lose its native owner.
No endpoint, ledger, cache, accounting formula or new native bridge was added.

Native is reused exactly: 0.4.4 wheel SHA256
`12f857650c8f7ed8ec3e65e5c559fd140425992019c3300cfd15decb22b2b4f9`,
ELF `2d2fe5ef8ca13b0f4edd86c1d0c429836c8b355de37d74329c34d834b7d461a3`.
Fresh staging checked RECORD/origin and runner marker1; constructor checks the
existing public ABI. This does not repeat the earlier 22-capability metadata
certificate or claim an installed core wheel proof. No Rust rebuild occurred.

## Actual Work And Accounting

The fixed fixture has 128 hourly constant-price bars, one filled market BUY1,
96 passive limits, capital1000, multiplier1, leverage5 and fee1/128. It retains
position1 and 96 working orders, with no terminal flatten or external flow.

| Measurement | Actual result |
|---|---:|
| Current pure tests / skipped |718 /0 |
| New static protocol / fixture-harness / shared protocol |66 /23 /629 |
| Financial execution calls |147 |
| Normal public returns / intentional post-native consumer errors |143 /4 |
| Additional closed-Core preflight rejects / financial retries |2 /0 |
| Capture-on original starts / commands / fills |146 /14,162 /146 |
| Capture-on scored bars / opening observations |18,688 /146 |
| Capture-off account work |1 account, UNMEASURED |
| Final equity / fee / turnover / position per account |999.21875 /0.78125 /100 /1 |

718 pure cases, architecture, fresh origin/startup, two off/on pilot accounts,
144 same-wrapper/Core calls, one fresh post-release account and the complete
147-packet cold census PASS. Four test-owned diagnostics errors at16/32/64/96
preserved the exact original error object and full native output/work. The next
scheduled invocation recovered; none replayed the successful financial account.
Literal money/count paths match independent expectations. All other payload
fields/dtypes/shapes/float bits equal the fresh reference, except two explicitly
excluded generation/run counters, which were checked against the actual Core.
The unused detailed fixture oracle is not an independent proof of every field.

## Lifetime And Resources

The same cached Python Core executes all144main calls. Real reset scopes are
result_buffers at32/128, scenario_state at64 and full_rebuild at96. Internal
generation/run count changes remain explicit, not subtracted across resets.
Escaped normal/error outputs remain unchanged across later calls, reset and
cache close. Both closed-Core execution methods reject before execution.

| Observation | Actual result |
|---|---:|
| Main current RSS, first /64--144 /released |177,414,144 /181,354,496 /181,354,496 B |
| Main64--144 RSS range / slope |0 B /0 B per cycle |
| Main file descriptors / threads / children, first and released |5 /1 /0 |
| Warm tape cache entries /bytes |1 /16,552 |
| Warm order arena slots /capacity |96 /128 |
| Tape/request/Core cache entries after close |0 /0 /0 |
| Source/runtime process-tree peak |195,743,744 /183,078,912 B |
| Retained at cleanup /cap |11,767,808 /100,663,296 B |

The arena may reset to zero at the declared reset samples; it is not assumed
constant through reset. Freed objects need not reduce allocator RSS immediately.
The predeclared RSS/FD/thread/child bands PASS. **Python request-refcount series
was not captured** (all null); cache counts and stable RSS do not replace that
observation or prove universal reference-leak absence. That required observation
remains OPEN, without rerunning completed accounts merely to fill metadata.
This is a bounded static-owner fixture, not every high-churn/liquidation case.

## Interpretation And Remaining Work

The new evidence closes the live static-wrapper capture and bounded recovery/
escaped-output/RSS-band questions, not all of RC05/RC12. Source review found no
actionable defect within its three-file remit; that review was not runtime proof.
Python reactive, Rust callback/numeric and persistent process lifetimes retain
their separate reset/cancel contracts. Financial/package/checkpoint/sink, full
public WFO leaf lineage, metric-calendar authority, strict matched performance,
clone policy and final16.8 source/artifact/installed qualification remain required.

The extra Python context in the disabled path has not received a matched latency
benchmark; bit parity is not a speed certificate. These controls do not establish
alpha profitability, regime robustness, observed fill realism or platform-wide
allocator/OOM behavior. Historical Mode1 INCONCLUSIVE and missing comparison
authority stay unchanged. The already completed429-group dedup was not repeated
and zero additional historical-dedup savings are booked here.
