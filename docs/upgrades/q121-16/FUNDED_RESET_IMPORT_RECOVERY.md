# Funded Reset: External-Control Import Recovery

24 November 2026 UTC. Under the existing completion auto-approval and
[bounded control admission](FUNDED_RESET_CONTROL_ADMISSION.md).

The first offline compile failed with E0603 because the external test imported
five private constants from `session`. Its full compiler output, 17.915165984
seconds and source-unchanged FAIL_RETAINED receipt remain. No test binary or
account executed. This is a test transport/import error, not an engine failure.

Before edits retain genuine Cargo/control/controller preimages. Add the already
local `quantbt-domain` as an explicit dependency and derive command constants
from its public `CommandAction`, `OrderType`, `Side` and `TimeInForce` enums.
Keep their registered numeric values, requests, expected amounts and every
production byte unchanged. The controller selects a separately sealed successor
source entry; preserve the original entry and its failed compile.

Only after new source/resource gates pass compile one successor binary into
the existing isolated scratch target, then execute the sole unused control once.
Do not rerun any financial work, which has not started. Original opening/hard
stop, at most900seconds combined, 600seconds per build, 120seconds control,
two owners/three epochs, RSS2GiB and all storage/output caps remain unchanged.
Any new unexpected error is retained and diagnosed before further execution.
