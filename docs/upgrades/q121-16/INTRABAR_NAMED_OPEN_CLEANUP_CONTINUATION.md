# Named-Open Cleanup Continuation

18 November 2026 UTC. Cleanup stopped in the aggregate resource guard before
inventory or mutation. The failed guard did not retain the individual values;
the failed component is UNKNOWN, not retrospectively assigned to RAM. Keep
the original exception and conservatively debit 120 seconds.

A fresh host read found retained 2,555,904 bytes, scratch zero, available RAM
2,919,620,608 bytes and 5,936,060 free inodes; exact scratch still exists. Disk
is approximately 17.2 GB, above reserve plus the whole remaining forecast.
Recommend one continuation of the unchanged exact cleanup, after its own fresh
resource/source/host-ownership gates. No source, cap, economics or account retry.
Keep this failed attempt separate from any succeeding cleanup receipt.

Conservative budget: guarded commands 13.59620032319799 seconds + 11 seconds
earlier failed-preflight debit + 120 seconds failed cleanup + at most 120 seconds
each for cleanup and final custody + 60 seconds publication/check margin is
544.59620032319799 seconds, within the unchanged 600 seconds. Finalizer timings
are retained separately. Deadline remains the original admission +60 minutes.
On another failure retain evidence and stop; no blanket cleanup or finance.
