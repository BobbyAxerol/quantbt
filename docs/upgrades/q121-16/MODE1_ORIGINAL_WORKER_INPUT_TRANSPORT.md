# Mode 1 Input Snapshot Transport Clarification

Prospective16November2026UTC under the unchanged
[source-only grant](MODE1_ORIGINAL_WORKER_SOURCE_ADMISSION.md).

Beyond retaining live config references, the worker snapshots full declared
engine/endpoint/scoring configs, market DataFrame, params/ranges/index and original
provided arguments before entering engine.run. The original benchmark strategy
function is a source-file/hash/qualified-name/line reference, not executable
serialization or an assumed opaque string. Existing declared-value/pandas/enum/
dataclass codecs are reused; unsupported values fail before account work.

Snapshot cost is an explicit instrumentation span. Post-call re-projection
compares both the small roster projection and full input bytes; changed inputs
retain entry and exit trees and block qualification. No second engine/scorer/
optimizer call. The original input, scalar/native owners and errors stay live
through cold failure publication; no replay repairs missing bytes.

Five new optional control-plane section names use the existing archiveV2source
chunk contract: original_engine_inputs, original_engine_exit_inputs,
original_engine_entry, phase_profile and worker_disposition. Each logical tree
remains<=64MiB with unchanged bounded pieces/index; financial/native/public wire
caps stay unchanged. Old archives without these optional sections retain their
same decoding path. Source/current-reader compatibility is tested; no claim
that an old reader accepts these new section names or a whole runtime was run.

Actual runtime still needs prospective complete owner/input/profile/failure
output/RSS admission and exact source/native/artifact/process isolation. The
fixed tiny cold fixtures are not static bounds for a real complete study.
Keep original14:47:51UTC/600seconds/proof76MiB/worktree152MiB/scratch4MiB,
one source worker/RSS512MiB and full remaining Carry reserve plus5GiB.
