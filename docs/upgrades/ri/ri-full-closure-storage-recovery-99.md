# RI Phase 12 — Storage recovery for candidate /99

Six closed RI direct and sdist-rebuilt wheel pairs retained their
original paths, file modes and exact producer-recorded hashes.
Each pair now shares one inode. Host checks found no active
descriptors or mappings to the selected wheels, and the 539,456
Q121 custody entries exclude all selected paths. The operation
recovered 15,409,152 bytes during its measurement window. Each
independent build receipt remains available. Treat both artifact
paths as read-only because an in-place write would affect both.

An unsigned generated RI survey was also compressed losslessly.
The archive decodes byte-for-byte to the original generated JSON.
The frozen inventory, grouped survey, deletion journal and receipt
retain their hashes. This recovered 3,334,144 additional bytes
during its own measurement window. The two windows are independent.
[Storage receipt](ri-full-closure-storage-recovery-99.json) ·
[Original sweep](ri-disk-maintenance-custody-sweep-2026-11-30.md)
