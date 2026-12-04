# Producer Source Cleanup - Path Metadata Recovery

The original failed source lane's first host cleanup stopped before PID scan
or deletion: its one-off historical verifier passed a string to the existing
Path-only digest helper. No file was removed, source tests/architecture and
every protected object remain unchanged. Preserve that FAIL receipt.

Within the owner's completion auto-approval, use Path objects in that verifier
and a fresh retained cleanup-successor receipt directory, keeping its deletion
inventory exactly the original four ignored scratch roots. Include every old
non-scratch receipt/preimage in protected hashes; do not retry test/account or
change the cleanup helper. Then clean the successful source lane normally.
Charge both cleanup attempts to the unchanged600s source budget; no cap/deadline
reset, no new financial/native/build or phase claim.
