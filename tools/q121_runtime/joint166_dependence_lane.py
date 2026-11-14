"""Cold successor: preserve main comparison, correct auxiliary orientation only."""
import ast
import json
from pathlib import Path
import subprocess
import sys
import time

from . import joint166_economics_lane as original
from . import qualify as q
from .controller_ingress_native import spent

OLD = original.BASE/"joint-economics-01"
ORDER = ("pure", "extract", "architecture")
TESTS = ("tests/q12116/test_joint166_dependence_view.py",)


class Context(original.Context):
    @property
    def lane(self):
        return original.BASE/"joint-economics-02"

    @property
    def tests(self):
        return TESTS

    def command(self, name):
        if name not in ORDER:
            raise ValueError("registered dependence successor required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.joint166_dependence_lane", "worker", name]


def resources(context, *, entry=False):
    value = original.resources(context, entry=entry)
    value["retained_bytes"] += q.retained_bytes(OLD)
    value["scratch_bytes"] += original.allocated(OLD/"scratch")
    if value["retained_bytes"] > 32*1024**2 or value["scratch_bytes"] > 64*1024**2:
        raise ValueError("combined economics successor resource cap")
    return value


def worker_scope(path):
    tree = ast.parse(path.read_bytes())
    for fn in tree.body:
        if isinstance(fn, ast.FunctionDef) and fn.name == "analysis":
            selected = []
            for node in fn.body:
                if isinstance(node, ast.ImportFrom) and (node.module in (
                        "quantbt.diagnostics.apf.research_inputs", "quantbt.diagnostics.apf.dependence", "joint166_dependence_view")):
                    continue
                if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "dependence" for t in node.targets):
                    continue
                if isinstance(node, ast.For) and isinstance(node.target, ast.Name) and node.target.id == "contrast":
                    continue
                selected.append(node)
            fn.body = selected
    return ast.dump(tree, include_attributes=False)


def verify(context):
    value = json.loads((context.lane/"seal.json").read_bytes())
    if value["commands"] != {n:context.command(n) for n in ORDER}:
        raise ValueError("successor command drift")
    for name, sha in value["pins"].items():
        p = context.root/name
        if p.is_symlink() or not p.is_file() or q.digest(p) != sha:
            raise ValueError("successor source/evidence drift: "+name)
    return value


def seal(context):
    prior = json.loads((OLD/"seal.json").read_bytes())
    changed = "tools/q121_runtime/joint166_economics_worker.py"
    preimage = OLD/"worker-before-dependence.py"
    if (context.lane.exists() or q.digest(preimage) != prior["pins"][changed]
            or worker_scope(preimage) != worker_scope(context.root/changed)):
        raise ValueError("fresh successor and unchanged non-dependence worker AST required")
    pins = dict(prior["pins"])
    pins[str(preimage.relative_to(context.root))] = pins.pop(changed)
    for name, sha in pins.items():
        if q.digest(context.root/name) != sha:
            raise ValueError("unaffected original qualification source/evidence changed: "+name)
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "tools/q121_runtime", *TESTS, "docs/upgrades/q121-16/JOINT_DEPENDENCE_COLD_SUCCESSOR.md"],
        cwd=context.root).decode().split("\0")
    pins.update({n:q.digest(context.root/n) for n in names if n and (context.root/n).is_file()})
    for p in OLD.rglob("*"):
        if p.is_file() and not p.is_relative_to(OLD/"scratch"):
            pins[str(p.relative_to(context.root))] = q.digest(p)
    receipts = [json.loads(p.read_bytes()) for p in (OLD/"commands").glob("*/receipt.json")]
    if len(receipts) != 3 or any(r["status"] != "PASS" or not r["source_unchanged"] for r in receipts):
        raise ValueError("complete original source/cold qualification required")
    if time.time()+60 >= prior["deadline"]:
        raise ValueError("original cold deadline exhausted")
    context.lane.mkdir()
    q.save(context.lane/"seal.json", dict(schema="quantbt.joint166.dependence_successor.v1", pins=pins,
        deadline=prior["deadline"], prior_seconds=sum(r["wall_seconds"] for r in receipts)+
            json.loads((OLD/"cleanup/receipt.json").read_bytes())["wall_seconds"]+2.,
        commands={n:context.command(n) for n in ORDER}, resources=resources(context, entry=True),
        reused_pure=26, financial_invocations=0, primary_bootstrap_reused=True))
    return dict(status="SEALED_COLD_DEPENDENCE_ONLY", pins=len(pins))


def extract(context):
    from quantbt.diagnostics.apf.results import APFResult
    from quantbt.diagnostics.apf.recipes import APFRecipe
    from quantbt.mode5.dossier.records import Record
    from .joint166_documents import read_document, write_document
    from .joint166_dependence_view import dependence_view
    refs = json.loads((OLD/"analysis/documents.json").read_bytes())
    def read(name):
        return read_document(OLD/"analysis"/name, manifest_sha256=refs["documents"][name]["manifest_sha256"], binding=refs["binding"])
    result = APFResult(Record.of(read("canonical")))
    recipe_data = result.record.data["joint_replay"]["recipe"]
    for key in ("lags", "mi_bins", "factor_runs"):
        recipe_data[key] = tuple(recipe_data[key])
    recipe = APFRecipe(**recipe_data)
    if result.identity != refs["binding"]["canonical_result_id"] or recipe.identity != result.record.data["joint_replay"]["recipe_id"]:
        raise ValueError("original canonical result/recipe identity drift")
    data = dependence_view(result, read("footprints"), recipe)
    binding = dict(primary_result_id=result.identity, source_seal_sha256=q.digest(context.lane/"seal.json"))
    doc = write_document(context.lane/"dependence", data, binding=binding)
    if read_document(context.lane/"dependence", manifest_sha256=doc["manifest_sha256"], binding=binding) != data:
        raise ValueError("full corrected dependence readback mismatch")
    public = result.to_json(public=True).encode()
    if len(public) > 2*1024**2:
        from .limited165.packets import _publish
        _publish(context.lane, "public-overflow.json", public)
        raise ValueError("unchanged public summary cap exceeded; complete overflow retained")
    from .limited165.packets import _publish
    _publish(context.lane, "public-summary.json", public)
    value = dict(status="PASS_CORRECTED_COLD_DEPENDENCE_AND_PUBLIC_SUMMARY", financial_invocations=0,
        primary_bootstrap_reruns=0, reused_pure=26, document=doc, binding=binding,
        public_bytes=len(public), public_sha256=q.digest(context.lane/"public-summary.json"),
        superseded_orientation_manifest=refs["documents"]["dependence"]["manifest_sha256"])
    q.save(context.lane/"result.json", value)
    return value


if __name__ == "__main__":
    context = Context()
    if sys.argv[1] == "worker":
        from .joint166_full_inputs import isolated_packages
        from .packet_a_source import NoNative, no_runtime_io, IO_DENIALS
        isolated_packages(context.root)
        boundary = NoNative(); sys.meta_path.insert(0, boundary); sys.addaudithook(no_runtime_io)
        verify(context)
        if sys.argv[2] == "pure":
            from .packet_native.worker import pure
            raise SystemExit(pure(context))
        value = extract(context)
        if boundary.denied or IO_DENIALS:
            raise ValueError("cold successor runtime boundary denied")
    elif sys.argv[1] == "seal":
        value = seal(context)
    else:
        from .controller_native import run
        run.ORDER, run.WITNESSES, run.verify, run.resources = ORDER, (), verify, resources
        run.spent = lambda c,permit_failure=False:spent(c,permit_failure=permit_failure)+verify(c)["prior_seconds"]
        run.available_seconds = lambda c:min(180, 600-run.spent(c)-30, verify(c)["deadline"]-time.time()-30)
        value = run.run(sys.argv[1], context)
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
