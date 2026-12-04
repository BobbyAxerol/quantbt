# Carry Closeout: Stream Past Non-Attempt Metadata

18 November 2026 UTC. Retain both failed joins and all original costs. The
second stopped because a non-attempt census line exceeds 256 KiB. Do not expand
the attempt decoder's cap or instantiate a financial payload to inspect it.

Use the standard JSON decoder only on the canonical top file/table/value
prefix, bounded to 8 KiB. For a non-attempt role drain the rest in bounded
chunks without decoding its value. Attempt lines remain limited to 256 KiB,
then pass the unchanged strict primitive parser. Validate prefix order and
types; malformed/duplicate/overlong attempt lines fail closed. Save read debits
even on failure. No price/native body or account object is decoded.

Prospective cumulative original-metadata/source analysis cap is 160 MiB, not an
output-cap increase: conservatively charge the second failed join's entire
31,383,390-byte expanded census plus its 10,717,102-byte fixed input roster;
keep the first 10,717,102-byte failure, 7,241,308-byte source audit and 8 MiB
planning allowance. Each new join remains at most 64 MiB. Retained/scratch/RSS,
600-second commands and 11:00 UTC hard stop are unchanged. No new finance.

Reuse only the unchanged standalone ledger tests from the complete PASS
registration-3 suite, with exact tool/test hashes and original JUnit nodes.
Run all affected private reader/source tests and architecture under successor
registration. Verify this join explicitly in qualification; do not count reused
nodes as newly executed or rerun the optimizer to obtain newer evidence.
