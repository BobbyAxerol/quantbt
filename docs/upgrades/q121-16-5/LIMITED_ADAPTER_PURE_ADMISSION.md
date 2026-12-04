# Limited Adapter And Cold Proof Admission

Owner approval: implement adapter/request writer and independent pure/cold
gates under [the frozen pilot admission](LIMITED_PILOT_ADMISSION.md).
This is NOT approval to stage/import a native wheel, handshake, open an
account, or execute the eight proposed financial cases. No HTTP/build/16.6.

## Execution And Custody

- One serial worker and numeric thread; RSS <=2 GiB; tests plus normalized
  preparation <=600 seconds, including failures; metadata/cleanup <=60 seconds.
- Scratch: only `.maturin/q121-16-5/attempt-001/scratch/limited-adapter-01`;
  <=64 MiB, inactive synthetic fixtures only. No environment creation.
- Retained lane: `.maturin/q121-16-5/attempt-001/limited-adapter-01`;
  <=16 MiB including source pins, requests, logs and failed receipts.
  Whole non-raw phase <=96 MiB; raw+scratch <=512 MiB. Keep >=5 GiB+512 MiB
  free and >=512 MiB RAM available. Check bytes AND inodes.
- Read each of the two already-normalized book gzip files once, CRC verified,
  combined expanded bytes <=32 MiB; charge all bytes to the historical
  1,765,380,253-byte decompression debit (2 GiB cap). No raw archive/prefix or
  trade decode. A failed decode is retained and never retried automatically.
- Freeze exact executable inventory, test roster, source/data/admission hashes
  and current historical pins before execution. Preserve the old README bytes
  when its current pointer moves. No exemption for runtime or test changes.
- Test worker denies native imports, account/endpoint execution, network and
  subprocess spawning. Core typed constructors may be imported cold from this
  checkout; record their origins, no native module or fallback is permitted.
- Source materialization is not a liquidity/financial replay. Persist each
  bounded source/request disposition before asserting acceptance. No truncation,
  price repair, crossing repair, reset-after-gap or trial-and-error retuning.

## Required Proof

Exact units/overflow; null source clocks versus modeled local clocks; cursor
and CRC/count checks; unknown bootstrap age/reconfirmation; global and per-price
freshness; whole-timestamp closure with ordered zero/readd; intermediate native
crossing fail-closed; snapshot/depletion algebra (independent oracle only);
depth-cap-before-consumption; poisoned gap; fee-inclusive sizing and shared
pair references; prefix/future mutation; strict typed ingress; lossless request
seal and complete output/failure packets; independent cold money/report joins.

Actual native group ordering, matching, rollback, fees/accounting and K01/K02
golden amounts remain NOT_RUN until a separate execution approval. Synthetic
cold packets are writer/oracle fixtures, never actual native evidence.

## Cleanup

Keep all requests, source lineage, manifests, packets, failures, artifact and
source pins. After the worker exits, acquire the common runtime-owner lock,
check host PIDs/FDs/maps and protected hashes, then remove only the registered
ignored scratch root. No deletion of data, environments, wheel or old evidence.
Record measured free-byte delta, resource peaks and any remaining blocker.
