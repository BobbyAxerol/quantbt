# Public Result Transport V1 - Index Custody And Temporal Columns

Prospective source-only addition within16.6; no producer/account is launched.
The authored raw FullCodec reader remains useful for captured value state, but
source inspection confirms actual producers contain empty RangeIndexes and
timezone-aware timestamp columns. A codec that rejects those forms cannot
certify the registered intrabar/options outputs. Do not weaken schema checks,
drop reports or call an inferred default index/frequency lossless.

The bounded wrapper schema `quantbt.q121166.public_result_transport.v1` contains
the original FullCodec graph and a separate `index_custody` mapping keyed by
graph ID. Capture records exact RangeIndex start/stop/step and DatetimeIndex
freqstr/None from the live completed result before assertions. No financial
execution/report/reduction callback is involved. Decode requires every custody
ID to match the declared graph type; wrapper custody is complete for those two
index types. Range values/count/type and frequency/ticks must reconcile; missing,
extra, stale or mismatched custody fails closed. Raw FullCodec inputs keep their
documented limited behavior and do not acquire uncaptured frequency metadata.

Timezone-aware Series/DataFrame columns use their exact declared dtype and
captured Timestamp/null objects. Preserve units/offsets/ticks and validate every
reboxed immutable temporal leaf by captured value, while retaining identity for
mutable graph-referenced object cells. No localization of naive indexes or
clock-through-float conversion. Other unqualified extension dtypes stay rejected.

Array strides/writeability and storage aliasing between distinct graph objects
are not in this wire protocol and are not claimed restored. Captured bytes,
dtype/shape, object-ID aliases, list/tuple/container types, public record fields,
index parameters/frequency, timezone and fresh ownership per decode are the
declared transport scope. Scalar ISO leaves retain their captured offset/value,
not an unrecorded named timezone class. This is transport, not accounting proof.

Before any producer: add pure positive/negative goldens and seal an exact source
roster, 30minutes/600commandseconds/180percommand,1worker/thread,RSS512MiB,
scratch64MiB/newretained16MiB,disk5GiB+80MiB/RAMavailable512MiB. No Figures,
realpackets/native/accounts/build/network/optimizer/CI/release. Record all
preparation costs, source identities, failures, future limits and host cleanup.
