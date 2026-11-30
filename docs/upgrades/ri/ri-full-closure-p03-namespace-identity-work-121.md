# RI Phase 3 and Phase 9 — Retained namespace identity work

The public namespace review serialized and hashed the full immutable tape
once per output row in addition to binding the tape to its grant. It now
uses the exact tape and mapping identities already computed when checking
each recording's witness. Every observation and transitive dependency
still requires the current grant. Transition reasons, maturity, cutoff
and the canonical report remain identical.

| Matched observations | Full tape seals | Public review wall time | Exact report bytes |
| ---: | ---: | ---: | ---: |
| 128 | 130 → 2 | 0.211 → 0.015 s | 89,948 |
| 512 | 514 → 2 | 3.105 → 0.053 s | 359,900 |

These are four fresh-process observations on two synthetic recordings.
Both report SHA-256 values and all 258 or 1,026 dependency identities
match. For 512 rows the measured process peak RSS is
178,704 to 180,324 KiB, with
different import baselines. The change qualifies identity work on this
route. The existing transitive grant lookups and broader workload memory
and scaling remain open.

The red case shows 22 full seals on two recordings. The corrected case
shows two seals, two mapping hashes and the same 14,340-byte report.
Removing the last dependency grant still refuses the report. Related
source suites pass all 48 tests. The first green attempt had 18 pytest
setup errors because its scratch parent was absent. The rerun uses an
explicit parent and retains the earlier log. Cleanup rechecks 18
protected hashes and leaves zero scratch. No provider fit, native or
financial execution, or independent data access occurred.
[Machine receipt](ri-full-closure-p03-namespace-identity-work-121.json)
