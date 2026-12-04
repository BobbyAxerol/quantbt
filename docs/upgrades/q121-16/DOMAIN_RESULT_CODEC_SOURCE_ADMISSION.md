# Missing Public Results - Source-Only Closed Codec Admission

Continue16.6 under the existing completion authority and
[read-only codec audit](DOMAIN_TWO_PRODUCER_CODEC_AUDIT.md). Author only a
finite safe FullCodec decoder and pure goldens for the four named public
record classes/three enums, primitive numpy/pandas/list/tuple/dict graph state.
Preserve raw bytes, fields, aliases, clocks/timezones, nulls and fresh mutable
ownership per decode; reject unsupported types/schema/capture instead of
importing arbitrary classes or invoking execution/report/normalization helpers.

Pure validation must cover exact17/30result fields, typed fills, references,
signed-zero/NaN/largeinteger bytes, naive/UTC and ns/us/ms/s indexes, duplicate/
dangling IDs, inconsistentshape/dtype/hash/fields/enum and resource bounds. Keep
unsupported pandas extension/stride/frequency state explicit. The existing
FullCodec wire does not capture it; optional producer-side custody metadata is
a separately versioned requirement, not information guessed by the decoder.

Disjoint new tools/tests may be authored while the earlier sealed cold-render
worker runs because they are not imported by its fixed roster. Do not edit any
file pinned by that active lane. No local test/import/decoder runtime during
that worker; source writers must finish before a later codec seal.

After code review, register an exact source test roster before running it:
one worker/thread, RSS512MiB, <=600commandseconds/180percommand,30minutes wall,
scratch64MiB/newretained16MiB, RAMavailable512MiB/disk5GiB+80MiBforecast.
This admission authorizes source/pure work only, no realpacket decode, Figure,
account/native/build/network/optimizer/CI/release. Restore/staging/two missing
public producers and actual render need their own measured output/runtime
admission after these gates; no rerun of completed finance/visual requests.
