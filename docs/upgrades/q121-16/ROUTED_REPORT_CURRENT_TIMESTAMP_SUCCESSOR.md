# Routed Timestamp And Cold Output Successor

21 November 2026. Bridge-s04 failed in saved calendar metadata: original public
transport contains Timestamp values with unit `s`, despite the explicit `ns`
field carrying their exact nanosecond value. The decoder admitted only `ns`.
Bounded six-pilot inspection found2338ns/UTC and2s/UTC tags; no timezone or price
conversion is needed. Preserve FAIL/source/cost and all original packets.

Admit only the observed ns/s UTC dialects, reconstruct with exact as_unit and
round_ok=False, require full transport roundtrip; reject sub-second truncation
and foreign timezones. Add positive/negative source witnesses. Also bind cold
readback to the existing gate resolver, not a hardcoded failed action name.

Earlier cold-view computations before the exception had no individual current
report receipts; do not manufacture them. No financial output was lost or run
again. Prospectively save each full current/historical report before report
assertions under a closed five-stage callback and unchanged caps. Pure gates
then full cold successor are permitted; no SDK/native/economic/default change,
finance/JIT/optimizer/build, cap/deadline reset or false old PASS.
