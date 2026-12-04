# Visual Debit Directory Successor

Source-02 stopped before Figure initialization: the durable constructor intent
used exclusive `q.save` without first creating its `allocations` directory.
One test failed, zero Figures started/completed, zero financial invocations.
The original log, seal, source preimages and host cleanup remain unchanged.

Under existing in-scope recovery authority, add one small intent writer which
creates its exact owned directory before exclusive save, shared by source and
runtime callbacks. Add a source-only regression for a previously absent parent,
the saved debit and refusal to overwrite the same intent. No Figure is needed.
Use fresh source-03, requalify the full source roster, count both predecessor
command and cleanup costs, and retain the six original synthetic Figures.

All limits and the 2026-11-15 00:30 UTC source hard stop remain unchanged:
600 cumulative command seconds, 180 per command, one thread/worker, RSS512MiB,
24 cumulative source Figures, runtime128, retained128MiB/scratch64MiB. No native,
finance, optimizer, build, network, CI or release. All gates precede rendering.
