# Controller Unit Support Successor

First new-unit run retained9PASS/one FAIL: a missing-origin event-only account
had a correctly NOT_APPLICABLE per-unit range counter, but the global incomplete
guard obscured it as UNAVAILABLE. Preserve that distinction only when every
captured unit declares N/A and the original source population has no gaps;
unstarted/missing-source populations still block aggregate inference.

The test author also identified typed-but-uncertain opening prefixes. Keep them
UNAVAILABLE with raw evidence instead of rejecting valid unknown values; true
identity contradictions and known counter decreases still reject. Check every
applicable command-origin subtotal even when aggregate command support is
unknown. These corrections affect only the new explicit V4 path. Existing
923 V1-V3/default source cases retain unchanged reachable dependencies.

Requalify the whole60-node new mapper scope after these source changes; the
earlier9PASS are not added again. No account/native/optimizer/build execution,
statistical gate or resource/deadline change; all original FAIL/costs remain.
