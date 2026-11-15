"""Explicit custody of a terminal interrupted cold-render controller, not PASS."""
import json
from pathlib import Path
import time

from . import qualify as q
from .cleanup import host_owners
from .domains166_visual_lane import Context,verify


def reconcile():
    context = Context("runtime")
    verify(context)
    path = context.lane/"commands/batch-02"
    output = path/"interruption-reconciliation.json"
    if output.exists() or (path/"receipt.json").exists():
        raise ValueError("fresh separate terminal reconciliation required")
    checked,busy = host_owners((context.lane,))
    if busy: raise ValueError("interrupted lane still has live host owners")
    entry = json.loads((path/"entry.json").read_bytes())
    first = json.loads((context.lane/"commands/batch-01/receipt.json").read_bytes())
    if first["status"] != "PASS" or not first["source_unchanged"] or entry["timeout"] != 300:
        raise ValueError("exact firstPASS and interrupted300s entry required")
    request = context.lane/"requests/triangle-dark-1440x1000"
    published = json.loads((request/"published-png.json").read_bytes())["files"]
    if len(published) != 18 or (request/"result.json").exists() or (request/"published-all.json").exists():
        raise ValueError("exact incomplete18PNG request required")
    for row in published:
        member = context.root/row["path"]
        if member.parent != request or q.digest(member) != row["sha256"]:
            raise ValueError("interrupted full PNG custody drift")
    debit = sorted((path/"allocations").glob("attempt-*.json"))
    if len(debit) != 18 or any(not json.loads(p.read_bytes())["allowed"] for p in debit):
        raise ValueError("exact18allowed Figure constructor debits required")
    pins = {str(p.relative_to(context.root)):q.digest(p) for p in path.rglob("*") if p.is_file()}
    pins.update({str(p.relative_to(context.root)):q.digest(p) for p in request.rglob("*") if p.is_file()})
    value = dict(schema="quantbt.q121166.cold_render_interruption.v1",status="INTERRUPTED_UNCERTIFIED_RETAINED",
        automatic_receipt=False,tool_session=82304,tool_exit_code=143,cause="UNKNOWN_SIGTERM",
        observed_at=time.time(),host_pids_checked=checked,live_lane_owners=0,pins=pins,
        prior_successful_command_seconds=first["wall_seconds"],conservative_command_debit_seconds=entry["timeout"],
        actual_interrupted_command_seconds=None,actual_interrupted_peak_rss_bytes=None,
        published_png_files=18,qualified_interrupted_requests=0,interrupted_figure_debits=18,
        financial_invocations_authorized=0,missing_final_boundary_receipt=True,
        no_account_or_successful_request_rerun=True)
    q.save(output,value)
    return value


def debit(context,*,permit_failure=False):
    first = json.loads((context.lane/"commands/batch-01/receipt.json").read_bytes())
    interrupted = json.loads((context.lane/"commands/batch-02/interruption-reconciliation.json").read_bytes())
    if not permit_failure or interrupted["status"] != "INTERRUPTED_UNCERTIFIED_RETAINED":
        raise ValueError("conservative debit is custody-only, not continuation authority")
    return first["wall_seconds"]+interrupted["conservative_command_debit_seconds"]


if __name__ == "__main__":
    value = reconcile()
    print(json.dumps({k:v for k,v in value.items() if k != "pins"},sort_keys=True))
