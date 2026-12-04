# Q121-16.7 Process Worker Lifetime Cleanup

18 November 2026 UTC. **PASS_PROCESS_PUBLIC_HOST_CLEANUP**, scoped to the
[process scalar-pool lifetime](../upgrades/q121-16/PROCESS_PUBLIC_LIFETIME_REPORT.md).
Exact inventory, full protected-chain transition and cleanup receipt remain
local under `process-public-lifetime-01/cleanup`; the public
[index](../upgrades/q121-16/process_public_lifetime_result.json) binds their hashes.

Host PID/cwd/FD/maps checks cover 152 processes. Readback verifies 80,519 protected
paths and one exact plan transition against its archived preimage. Four inactive
scratch files and four internal pytest links are removed; links are unlinked
without following them. Scratch is zero. The exact extracted native targets are
disposable; future use must restore or independently verify exact staged members.

Observed filesystem available bytes increase by 12,472,320, ending at
5,464,993,792 with 5,859,562 available inodes. This is the measured free-space
delta, not a sum of linked path sizes. Current-image peak RSS is 81,932,288 bytes;
cleanup takes 17.112798s. Retained evidence before publication is 19,382,272 bytes
inside the 64 MiB allowance. The current 5 GiB reserve is preserved, but it does
not automatically admit a future build's additional peak.

All raw/native/public/IPC/error packets, three supervisor FAILs, source preimages,
exact wheel and build receipts, private alpha/data, current environments and
offline dependencies remain. There is no global cache deletion, environment
replacement, financial replay or repeated 429-group historical dedup. Final
metadata custody is checked separately after reporting; this cleanup does not
close other owners, full WFO, performance, Q121-16.8, CI or release.
