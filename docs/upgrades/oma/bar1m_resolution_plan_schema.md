# Minute input resolution

`quantbt.contracts.minute_resolution.resolve_minute_data` prepares a declared data window from two byte-verified `QualifiedMiniBundle` inputs. Callers provide the stable instrument ID, an explicit UTC-nanosecond parent interval, the supplied parent signal role, the knowledge cutoff and any typed auxiliary requirements. The caller derives the interval from its calendar. The resolver requires close-labeled, final trade bars with `execution_observation` access and an exact minute for every interval in the parent. The parent signal must have `strategy_information` access and be available at the requested frontier.

| `MinuteResolutionV1` field | Meaning |
| --- | --- |
| `parent_signal` | Original verified row for the exact parent interval and signal role. |
| `execution_rows` | Ordered final trade-minute records on the declared grid, including rows with genuine zero volume. |
| `signal_consistency`, `mismatched_fields` | Exact OHLCV comparison when roles, units, asset IDs and scales agree. Incomparable inputs have a distinct status. The caller receives the supplied signal in all successful comparisons. |
| `role_evidence` | One vector per declared auxiliary requirement. Each record ID and status uses the corresponding trade-minute clock and its knowledge frontier. |
| `parent_source_sha256`, `minute_source_sha256`, `known_at_ns`, `fingerprint` | Identity of both verified bundle witnesses and their resolution. Revisions, the requirement tuple and knowledge frontier participate in the identity. |

`ROLE_NOT_QUALIFIED`, `OUTSIDE_REQUEST`, `MISSING`, `STALE` and `UNAVAILABLE` carry an absent record ID at the affected clock. `READY` carries the exact record ID. Mark, index, FX and liability evidence each use the requested instrument, data kind, units, role and permissions. A mark that becomes known at the second close stays unavailable at the first close. Trade bars supply the minute grid. Mark and FX records come from separately declared roles.

Duplicate, reordered, unfinished, missing and ineligible minute rows fail with the bundle or minute-specific code. Independent fixtures exercise a 60-minute parent starting at 01:15 across the New York DST fold, a 90-second non-divisor, conflicting parent and lower prices, incompatible quantity units, zero volume, separate mark/index/FX roles, a missing liability input and deterministic prefix behavior under an amended suffix. The result qualifies preparation and role evidence. Financial assessment, order execution, BAR1M runtime and public promotion use the subsequent route gates. [OMA-02 evidence](oma-02-report.md)
