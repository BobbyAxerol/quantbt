# Carry Consumer Cold Recovery And Unused Audit

Existing Q121-16.8 installed-consumer remainder, not a new strategy or study.
The owner explicitly approved a full financial JSON cap of 1 MiB for the two
already registered consumers. Native caps remain 256 arrays / 256 KiB header /
4 MiB raw. The score account is never executed again, and its 256 KiB overflow
receipt remains FAIL_RETAINED.

Cold recovery must validate complete saved bytes and all capture-error fields,
the original actual request/source identities, original score/account assertions
and the newly approved cap. It must issue a separate recovery disposition rather
than alter the old result or failed manifest. Audit uses the unchanged original
fixture once, with score/audit daily/physical/account parity and the original
independent actual-fill/fee/funding/wallet/NAV oracle.

Fresh staging is necessary because the previous disposable target was cleaned.
Use only the retained exact core `8eeb1d3f...` and native `d8f8c07a...` artifacts;
validate RECORD, installed origins, sources and the original request hashes
before audit. No build, environment replacement, network, optimizer, fit or
completed-account retry. The cumulative financial ceiling remains two accounts.

## Time Amendment Pending

The first runtime window ends 24 November 2026 00:00:09 UTC and custody has
already used 199.385347 seconds. The owner was separately asked for a successor
window ending 00:25 UTC and cumulative custody at most 500 seconds. Neither is
implicitly granted by the cap amendment. Native execution/cleanup under the
successor requires that explicit response. Until then only cold preparation
within the original preparation deadline (00:24:36 UTC) is allowed.

Keep cumulative source <=300 seconds (including the original 180-second
preparation/reviewer reservation), runtime <=180 seconds and total <=780 seconds.
No old cost or deadline resets. One worker/numeric thread; source RSS512 MiB,
runtime2 GiB; combined retained16 MiB and scratch128 MiB for both consumer lanes;
disk reserve5 GiB+144 MiB and available RAM512 MiB. All historic FAILs/evidence
remain protected. Only this lane's scratch and its exact temporary staging root
may be removed after host ownership and two protected hash reads.
