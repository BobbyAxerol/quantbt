# P0 FFI Retained-Binary Harness Correction

19 November 2026 UTC. Both offline compiles PASS. The metadata-only retain
action then failed before copying or executing any binary because its new
harness omitted `from pathlib import Path`. Preserve that FAIL and all cost.
Add only the import, seal registration-03 and execute retain-02; reuse exact
compiled artifacts after Rust source/hash verification. No compile/account
retry or production change. The existing source/unit/build/account gates,
resource caps and02:54:34UTC deadline stay unchanged.
