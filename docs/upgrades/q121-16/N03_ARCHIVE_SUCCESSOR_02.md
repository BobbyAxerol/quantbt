# N03 - Historical Allocation Telemetry Successor

Retain the second preparation FAIL at `night-n03-02/inspect`. The first TA
account blob is exactly 768312 bytes and its SHA256 matches the sealed index
`5f79c4d34722cc1c42ecf7ea12ce3d2c23ad51840ee77ebf57cae9fb56204bb7`.
Current physical allocation is 774144 bytes versus historical 770048 bytes.
No payload restore or financial call occurred. Filesystem allocation is not a
content identity and can change without financial bytes changing.

Use the second/final N03 technical successor, fourth package-wide:
`night-n03-03`, same phase scratch suffix. Preserve historical index totals,
file size, compressed/raw/logical hashes and all limits. Validate current
physical allocation independently against the unchanged archive budget, rather
than require equality to old telemetry. Add positive historical-drift and
negative actual-allocation-budget tests, collect/run the affected cold suite
before the bounded two-account read. No core/Rust/economic/tolerance change.

All predecessor runtime/evidence/scratch remain counted in the original
5400-second, 90-minute, 96-MiB retained and 512-MiB scratch bounds. No further
N03 technical successor is authorized. Native joint replay stays HOLD, with
zero financial attempts. No old receipt or archive is edited.
