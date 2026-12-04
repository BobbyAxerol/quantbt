"""The two newly captured public records and their finite chart page plan."""
import json

from . import qualify as q
from .domain166_producer_runtime import LANE as PRODUCER
from .domain166_result_transport import read_result
from .domain166_producer_oracle import check_result
from .visual166_inputs import view_digest

ROLES = ("intrabar","options")
HASHES = dict(intrabar="b3f67c311e057d3efe95811dce1b732e996257a9c9718a185da1588024fd96bc",
              options="a4961085beb98a0240c035a29bb5c0830832a605ab356f9e6003fb762a29a37f")


def load():
    result = {}
    for role in ROLES:
        root = PRODUCER/"cases"/role
        metadata = json.loads((root/"result.json").read_bytes())
        if (metadata["status"] != "PASS_PUBLIC_PRODUCER_FULL_CAPTURE_ACCOUNTING_AND_COLD_OWNERSHIP"
                or metadata["manifest_sha256"] != HASHES[role] or q.digest(root/"inputs.json") != metadata["input_sha256"]):
            raise ValueError("exact accepted actual public result/source identity required")
        public = read_result(root,"result",manifest_sha256=HASHES[role])
        inputs = json.loads((root/"inputs.json").read_bytes())
        if check_result(role,public,inputs) != metadata["oracle"]:
            raise ValueError("actual cold accounting proof changed")
        result[role] = dict(result=public,preset=role,manifest_sha256=HASHES[role],
            scope="ACTUAL_PUBLIC_RECORD_COLD_VALUE_STATE_NOT_LIVE_NATIVE_OWNER_OR_INSTALLED_CORE")
    return result


def input_pins(root):
    pins = {}
    for role in ROLES:
        for path in (PRODUCER/"cases"/role).iterdir():
            if path.is_file(): pins[str(path.relative_to(root))] = q.digest(path)
    for path in (PRODUCER/"result.json",PRODUCER/"seal.json",PRODUCER/"cleanup/receipt.json"):
        pins[str(path.relative_to(root))] = q.digest(path)
    return pins


def plan(sources):
    from quantbt.viz.domain_views import build_domain_view
    from quantbt.viz.domain_layout import plan_pages
    if set(sources) != set(ROLES): raise ValueError("exact two-public-result roster required")
    jobs,batches,current,used = [],[],[],0
    for role in ROLES:
        source = sources[role]; view = build_domain_view(source["result"],preset=role)
        for width,height in ((1440,1000),(720,1100)):
            count = len(plan_pages(view,(width/100,height/100)))
            if not 1 <= count <= 32: raise ValueError("whole public-result request exceeds32Figure admission")
            for theme in ("light","dark"):
                job = dict(id=f"{role}-{theme}-{width}x{height}",role=role,preset=role,theme=theme,
                    width=width,height=height,pages=count,view_digest=view_digest(view),
                    source_manifest_sha256=source["manifest_sha256"])
                if current and (used+count > 32 or len(current) == 4):
                    batches.append(current); current,used = [],0
                current.append(job["id"]); used += count; jobs.append(job)
    if current: batches.append(current)
    figures = sum(j["pages"] for j in jobs)
    if figures > 128: raise ValueError("full public-result page census exceeds128Figure admission")
    return dict(status="PLANNED_NOT_RENDERED",jobs=jobs,batches=batches,logical_requests=len(jobs),
        figure_instances=figures,expected_export_files=2*figures+len(jobs),financial_invocations=0)
