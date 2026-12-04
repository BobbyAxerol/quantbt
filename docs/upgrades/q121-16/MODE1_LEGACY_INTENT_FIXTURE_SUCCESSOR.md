# Mode 1 Legacy Intent Fixture Successor

16 November 2026 UTC. Chunk corruption detection now PASS. The separate added
legacy-intent fixture also encountered the store's read-only files before its
reader assertion. Preserve this FAIL/5.037587 seconds and source/fixture bytes.

Replace only the synthetic intent and synthetic manifest directory entries,
using unlink then create, just as the already qualified corruption fixture.
Recompute the explicit caller-pinned synthetic manifest; do not change production
guards, hashes or amounts. Reuse the 123 unchanged tests and one corruption PASS;
run only the legacy fixture, architecture and host cleanup. Same original
budgets and 18:57:11 UTC stop; zero financial/account/optimizer/build work.
