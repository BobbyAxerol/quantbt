# Financial Lifetime Pre-Finance Review Successor

20 November 2026 UTC.18pure nodes/architecture PASS, no stage/account yet.
Independent review identifies four instrumentation must-fixes before finance:

1. Match registered exception object and actual injection boundary, not merely
   any error after account success. Raw-submit error must be the original native
   submission exception; unrelated report/adapter errors must stop.
2. Persist available error/work/call trace before missing-output or packet-write
   failure propagation. Keep original financial error plus custody failure;
   do not rerun an account to produce a packet.
3. Add externally polled per-account120s watchdog, with durable activity/complete
   markers, in addition to the600s command guard and retrospective check.
4. Persist resource samples before gate evaluation so a plateau FAIL retains
   its observations. Do not change resource thresholds after seeing a failure.

The no-account preparation also adds exact PID to intent provenance and complete
cold/publisher helpers before the next seal. The initially used capture source
before that PID addition is reconstructed and verified against its original
registration SHA; this is not a claim of original stat metadata or a pre-edit
archive taken earlier. All original proof bytes/receipts and costs remain.

Preserve used source versions, qualify revised source/negative gates, seal and
only then stage/exact-wheel/zero-account surface. Pilot/ramp remains conditional
under the original441invocation/2400commandsecond/22:00UTC/resources, not a
renewed account grant. No SDK/Rust/recipe/estimator/gate or financial change.
