# Public V4 Opening-Liquidation Fixture Successor

2026-11-18 UTC, within the original22:10:15+3h/1200commandseconds admission.
First execution:8PASS/1FAIL,18complete public captures,0native/JIT/optimizer.
The failing assertion asks for a canceled exit order after opening liquidation.
That contradicts the registered open-risk-before-command order: the exit was
never admitted. Both static/reactive accounts have complete packets; do not
rerun them. Financial code and money expectations remain unchanged.

Fix only the fixture to require an account-liquidation event at OPEN and the
explicit `NOT_PROCESSED_ACCOUNT_LIQUIDATED` exit command disposition. Retain
the original FAIL/source/JUnit/18packets. Cold-execute all nine already visited
test nodes against their saved results with a hard no-account/no-public-call
stub. If PASS, qualify those nodes under the corrected fixture and execute
only collected nodes not covered by that cold proof. All attempts remain in
the global192cap,all costs in1200seconds and the same wall/resource/output
caps. Add a registration selector to the controller only; sealREG2 before cold
or runtime. Architecture after the exact union is qualified. New errors stop;
no production or economics correction, finance retry, build, network or release.
