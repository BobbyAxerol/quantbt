# Canonical side preflight on current V4/V5

26 November 2026 UTC, baseab3d40a. Latest finite margin/current installed gate
is complete, with273pure/43original packets per target and40 actual owners.
Final source review identifies `_side_code`'s historical `BUY else SELL`
mapping: a raw string/non-enum side can be compiled as SELL. Actual qualified
controls use canonical enums. Prevent unsupported side values from reaching
any V4/V5 static Python/Rust account by validating exact `OrderSide` (or None
where allowed) in the shared chronological pre-owner binder. Preserve V2/V3
compiler/default/historical behavior per the owner's explicit legacy decision;
do not certify invalid-side legacy inputs or introduce string normalization.

One focused production-file change; no matcher/account/financial/native change.
Author finite tests for canonical BUY/SELL primitive preservation, invalid raw
side types, side-less cancel-all and an invalid last-strategy command rejected
before the first account. Freeze exact IDs before source/installed tests;
account constructors and native imports are denied in pure/cold gates.
Require unchanged financial dependencies for valid enum inputs:703 package
members identical, one binder file adds only an early rejection. Reuse actual
originals; do not rerun a successful account for this input-only guard.

Build one offline704-member wheel/sdist and one sdist-wheel, two exact native04
consumers. Run the expanded frozen pure roster and all44 prior original
packets cold per target (42 inherited plus both new installed originals).
Before public negative controls freeze four malformed-side requests: one static
Rust and one paired Python margin request per target, V4/OHLC or V5/OLHC.
Expected TypeError and zero financial constructors; wrap Python/Rust owner
construction to stop any regression before account work. At most4 new public
refusal calls/0 admitted financial owners,120s/call. Native descriptor/import
may be checked for Rust; its bytes/financial owner remain unchanged.

One worker/numeric thread, source/build/pure/cold RSS<=512MiB, public<=1GiB;
command600s/lane1800s plus600s host custody. Retained160/scratch96/publication16
MiB, peak272MiB plus5GiBreserve. Genuine preimages/bytes/inodes are in
`chronological-side-guard-07/opening.json`. Only scratch and the two superseded
`strategy-margin-installed-06/consumers/{wheel,sdist-wheel}/site` trees may be
retired after exact new qualification and host PID/FD/maps review. Preserve
all source, raw failures, originals, exact artifacts, current consumers/offline
dependencies/private data/Codex archive. Require two complete inherited reads,
cleanup receipt, current installed joins and coherent local commit. No CI,
release,push,default promotion, private strategy/account replay or arb/book/FFI.

Actual wheel paired-Python raw string refusal passes with zero owner attempts.
The static-Rust raw string instead raises AttributeError during earlier
quantity preflight (`side.sign`), also before any owner; preserve its original
FAIL because it does not match the frozen TypeError oracle. This is not an
observed wrong fill. To exercise the actual risky compiler shape, freeze two
new Rust requests with a sign-bearing non-enum object (`sign=+1,value='buy'`):
it survives sizing but historical `_side_code` would map it to SELL. The new
chronological binder must reject it before accounts. Supersede the unused
sdist raw-string request without dispatch. Reuse the completed Python refusal;
admit at most5 total public refusal calls/0 financial owners. No source,
native, artifact, money oracle or build change/retry; retain every original.
