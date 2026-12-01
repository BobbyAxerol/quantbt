# RI Phase 9 — Native lifecycle catalog byte limits

The public retained native lifecycle reader rehashes every registered source.
The former preflight checked the selected source size alone. Two synthetic
controls reproduced the gap with a granted auxiliary file. Either its
individual size or the total size exceeded the configured limit by one
byte, and the code reached the rehash in both cases.

The reader now checks the largest file and the aggregate before the rehash.
It uses the current catalog grants and preserves identical report bytes for
the selected lifecycle record at the exact catalog limits. No source role,
account fact or report field changes. The mechanism, opportunity, recovery
and lifecycle budget suites passed 40 local source cases. Peak RSS was
196,812 KiB. Two red failures and the accepted exact-limit control are
preserved in the local receipt.

The cleanup checked host process ownership for the two exact pytest roots,
removed 52 generated files and 25 internal links, and reverified eight
source, test and receipt hashes. Scratch is zero. The observed free bytes
increased by 643,072 during cleanup. There was no financial execution or
holdout access.

RI owns the reader and its budget. At this source checkpoint, Q121 /119
owns canonical account and receipt economics and OMA owns policy and
feasibility on its /112 foundation. The change affects only RI source,
tests and the plan. Installed qualification and the broader matched
workload and original evidence gates remain open.
[Machine receipt](ri-full-closure-p09-native-lifecycle-catalog-budget.json)
