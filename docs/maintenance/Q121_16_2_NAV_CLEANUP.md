# Q121-16.2 NAV Component Cleanup

Status: **HOST_CLEANUP_COMPLETE / NAV_COMPONENT_ONLY**. This is not a whole
Q121-16.2, remote, manylinux or release certificate.

The registered serial lane is `.maturin/q121-16-2/attempt-001`.
All build/test owners ended; the Python sidecar was terminal and closed before
cleanup. The primary environment and unrelated notebook/services were untouched.

| Transaction | Host PID checks | Protected files | Hash mismatches | Observed available-space delta |
|---|---:|---:|---:|---:|
| `cleanup-nav.json` |161 |4164 |0 |+763,994,112bytes |
| `cleanup-nav-final.json` |158 |4182 |0 |+5,914,624bytes |

Both transactions verified host PID1=`systemd`, command lines, cwd, open FDs and
mapped files. Busy-owner lists were empty. Exact canonical ignored roots only:
first round cargo/native-import/native-import-v2/pytest/numba; final round the
restored native-import-v2 plus pytest/numba. No global cache/tree prune occurred.
The apparent directory size is not used as the reclaimed-byte measurement.
Host activity between transactions means these deltas are not a promised net
disk change over the entire phase.

The intermediate restoration was deliberate qualification: `--restore` verified
the same build/source binding, wheel and every extension member, preserved the
sealed candidate receipt, then the public example ran from that exact import.
The final transaction removed the restored staging again. A future rerun must
restore exact staging before using `--candidate --candidate-revision 2`:

```bash
python tools/q121_runtime/prepare_candidate.py --phase q121-16-2 --revision 2 \
  --build-receipt .maturin/q121-16-2/attempt-001/native-nav-build-v2/receipt.json \
  --restore
```

Retained: all source/private inputs, both exact native wheels, failed and passing
logs/JUnit/receipts/source-pin sets, old phase evidence, primary environment and
offline dependencies. No financial study or alpha source was deleted.

At final cleanup14,407,090,176bytes and6,217,544inodes were available. The later
[component reconciliation](../upgrades/q121-16-2/nav_component_receipt.json)
rechecks773production source members, all cited proof/artifact hashes and absent
scratch; retained bytes7,573,504 remain below64MiB. Terminal docs/metadata are
added after the hash transaction; production source remains unchanged.

No operational exception, running job, CI/push, publication or future-subphase
activation is hidden by this cleanup. Transport/report semantic freeze remains
pending, so the whole phase remains open.
