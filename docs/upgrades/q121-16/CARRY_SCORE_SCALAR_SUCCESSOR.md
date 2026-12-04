# Carry Score Scalar - Narrow Source Successor

15 November2026UTC. Parent study-writer pure gate retained256PASS/oneFAIL at
`test_numpy_scalar_bytes_and_dtype_metadata[0]`, value `np.str_('')`; no account,
optimizer or build. A zero-width Unicode scalar reports dtype itemsize0 but
its `tobytes()` carries one Unicode code unit; numeric fixed-width checks do
not describe that case. Preserve the exact original source and FAIL receipt.

Repair only zero-width string-scalar byte validation: Unicode U0 permits its
actual single zero code unit, bytes S0 permits its actual source bytes; fixed-
width scalars keep exact itemsize validation. Do not pad/clip/cast values or
change array/account/metric semantics. Existing empty/nonempty scalar tests
must retain their exact input and byte comparisons. No new financial work.

Retain/reuse only the236 old store/V1/V2/packed nodes with unchanged source/test
dependencies; all codec nodes are requalified after source invalidation and all
previously unrun study-writer nodes execute. Source successor
`carry167_study_writer_successor.py` preserves/validates the exact preimage and
same-code old receipts, then seal/pure/architecture/cold writer/host cleanup.
Parent pytest scratch must be host-cleaned before successor runtime. Combined
caps/deadline stay original600s commands/180each/13:26:12UTC,32MiBretained/
64MiBscratch,512MiBsource/1GiBcoldRSS,5GiBdisk plus remaining96MiB and512MiBRAM.
Native/account/optimizer/build/network remain zero. Any new failure is retained
and diagnosed before another documented successor; no blind retry.
