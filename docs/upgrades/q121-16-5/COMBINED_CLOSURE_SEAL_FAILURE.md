# Q121-16.5 - Closure Seal Failure Retained

Command: `Q121165_ACTUAL_CONTEXT=g-combined-closure-01 python -B -m
tools.q121_runtime.actual165_control seal` after e53f006; exit 1,
0.220154440 seconds. No entry, scratch, collection, test, architecture, account,
native import/call, staging, build or decode was created/executed.

Terminal stack: `actual165_control.main -> seal ->
combined165_closure_context.predecessor`:

```text
ValueError: CLOSURE_UNREVIEWED_SOURCE_CHANGE: docs/upgrades/q121-16-5/COMBINED_SOURCE_REGISTRATION.md
```

Root cause: comparing every old pin through `pins.get(name)` assumes every old
registration is in the successor's new enumeration. Four unchanged old metadata
paths were omitted. Read-only hash review verifies 1,244 unchanged pins and
five explicitly reviewed source successors, with zero unreviewed deltas.
This is a harness metadata-enumeration error, not account execution or proof PASS.

A first read-only diagnostic also failed before mutation (0.047507257 seconds):
`ast.literal_eval` rejected the symbolic `REGISTRATIONS` tuple. Its exception was
`ValueError: malformed node or string on line 9: <ast.Name ...>`. The subsequent
different read-only diagnostic parsed only the literal successor map and
verified hashes (0.113544450 seconds). Neither executed a domain test/module.
Keep both costs; neither is a qualification witness.

Owner subsequently approves the narrow roster repair and gated execution.
Add only the four predecessor metadata paths to registrations; do not change
the comparator, economics, cap, traces, oracle tolerances or old receipts.
The source upper becomes 617.075622206938 seconds including all three command
costs and a 30-second final custody/metadata allowance. The successor command
budget is reduced to 149 seconds, so this approved 180-second work allocation
does not reset. Source cumulative cap remains 900 seconds, combined retained
2 MiB, native execution separate, Q121-16.5 OPEN/no16.6.
