# Long Input Census - Explicit Horizon Preflight

The first pure run retained17PASS/oneFAIL with0native/accounts and
6.367657722s charged. The negative fixture correctly showed that transport
`validate_components()`is a schema/component guard, not the full observation
horizon preflight. Existing actual replay performs that check at its native
boundary; this is a missing check in the new source-only census, not a newly
observed core account defect.

Call the existing observation plan `validate_horizon(as_of)`before freezing
the request hash. Keep the negative fixture and all source inputs/economics.
Preserve old source/log/FAIL, authenticate and reuse exactly12unchanged identity
nodes; the five passing census nodes are invalidated and rerun with the
corrected helper along with previously unexecuted tests. Then prepare five
full requests and run architecture only after PASS. Keep the original21:36UTC
deadline/600s cumulative command budget/RSS512MiB/scratch64MiB/retained16MiB,
all existing output/account limits, and0native/account/build/optimizer/network.
