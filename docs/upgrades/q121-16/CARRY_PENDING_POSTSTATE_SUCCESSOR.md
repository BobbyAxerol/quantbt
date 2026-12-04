# Carry Pending - Read-Only Poststate After Retained Cleanup Failure

16 November 2026 UTC; unchanged21:58:18 hard stop/600 s aggregate/caps.
The first cleanup stopped before deletion at the producer-log pin difference.
The exact-log successor then checked all pins, removed only five empty
directories and saved its poststate, but failed the final512 MiB ru_maxrss gate
at575,373,312 B. Preserve that FAIL and nominal pre-assertion poststate; the
latter is not a whole-command PASS. No file/link/evidence was deleted.

Authorize one READ-ONLY poststate audit in a fresh monitored child process,
using the already-qualified streaming audit pattern. Verify host inactivity,
the successor protected manifest, all7977original pins, missing scratch root,
retained/free-space limits and whole child RSS. No rerun/deletion/data decode/
sampler/model/account/native operation. Do not invent a root cause or turn the
failed old peak into PASS. Keep the current live output log outside the new
protected manifest until its producer has finished; bind its final bytes in
the outer terminal receipt instead. No guard/cap/scientific scope change.
