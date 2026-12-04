# ADR-Q121-026: Quantity amendments at the actual pending owner

Status: scoped repair qualified; final26exit-custody required after34d25f2. This is required matching audit,
not a main arb/orderbook/FFI phase, CI, release or default promotion.

PLACE/REPLACE and owned target lot admission were repaired in25. AMEND follows
its own live-order mutation path. Characterize that actual path and retain
original public money before deciding whether it is defective. Committed-lot
normalization is not authority to round up a newly requested amendment.
Resolve lot/minimum rules from the actual target symbol and preserve creator,
alias, executed/leaves and protection ownership. Invalid mutations must have
observable rejection without partial price/trigger/quantity changes.

Preserve all1647original paths, historical missing unit blobs/full book/header,
unknown prefixes and every FAIL. No successful public replay. Frozen V2/V3/DCA,
ordinary portfolio and Nautilus scopes stay distinct; OHLC/OLHC are declared
paths. General outcome/restore/native combinations remain required.

One worker/thread; source/cold512MiB, native/build/installed2GiB, available512MiB.
Retained400MiB, scratch2GiB, reserve5GiB beyond peak. Initial disposable roots
are only ignored26scratch; keep current25consumers/06dependency, all exact
artifacts/raw/source/private data/offline cache/Codex archive. Freeze exact
additional financial/build/unit rosters before execution. Final source/current
artifact/installed/cold/docs, two inherited hash reads, inactive host cleanup and
local commit gate exit. Admission is not full acceptance.
