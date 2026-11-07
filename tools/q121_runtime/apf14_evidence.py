"""Produce bounded public APF controls and source-consumer proof, not optimizer runs."""
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT/".maturin/q121-14/attempt-001"


def save(path,value):
    with path.open("x") as out:
        json.dump(value,out,sort_keys=True,indent=2,allow_nan=False)
        out.write("\n")


def compact(report):
    a = report.to_dict()["analysis"]
    cells = []
    for c in a["contribution"]["surface"]:
        cells.append(dict(size=c["size"],status=c["status"],
            contrasts=c.get("contrasts"),metrics={name:c[name]["metrics"] for name in ("p0","pcash","pnew") if name in c}))
    return dict(result_id=report.identity,support=a["support"],return_novelty=a["return_novelty"],
        cells=cells,fit=a["allocator"].get("fit"),factor=a["factor_replication"],
        status=a["status"],scope="PUBLIC_SYNTHETIC_CONFORMANCE_NOT_PRIVATE_ALPHA_EDGE_OR_LIVE_ALLOCATION")


def main():
    import pyarrow
    pyarrow.set_cpu_count(1)
    pyarrow.set_io_thread_count(1)
    from quantbt.diagnostics.apf import DirectoryEvidenceSource, QuantBTDiagnostics, export_evidence
    example = runpy.run_path(str(ROOT/"docs/upgrades/q121-14/public_example.py"))
    request = example["request"]
    output = dict(schema="quantbt.q12114.controls.v1",controls={},null_controls=[],optimizer_runs=0,
        financial_runs_in_return_analysis=0,private_alpha=False)
    retained = None
    for variant in ("useful","cash","clone","harmful_tail"):
        service,options,full,prefix,train_plan = request(variant=variant)
        report = service.apf(**options)
        output["controls"][variant] = compact(report)
        assert service.work["financial_replays"]==0
        if variant=="useful":
            retained = report,options,full,prefix,train_plan
    for seed in range(731,739):
        service,options,_,_,_ = request(variant="noise",seed=seed)
        report = service.apf(**options)
        output["null_controls"].append(dict(seed=seed,result=compact(report)))
    output["null_interpretation"] = "EIGHT_REGISTERED_GENERATOR_SEEDS_ALL_RETAINED; BOUNDED_DESCRIPTIVE_CALIBRATION_NOT_UNIVERSAL_5PCT_ERROR_CERTIFICATE"
    report,options,full,prefix,train_plan = retained
    root = LANE/"scratch/pytest/cli-proof"
    root.mkdir(exist_ok=False)
    full_roots = [str(export_evidence(bundle,root/f"full-{j}")) for j,bundle in enumerate(full)]
    prefix_roots = [str(export_evidence(bundle,root/f"prefix-{j}")) for j,bundle in enumerate(prefix)]
    folder = QuantBTDiagnostics(DirectoryEvidenceSource(full_roots))
    folder_report = folder.apf(**options)
    assert folder_report.identity==report.identity
    configs = dict(plan=asdict(options["plan"]),recipe=asdict(options["analysis_recipe"]),
        mandate=asdict(options["mandate"]),baseline=options["baseline"].record.data,
        training=dict(roots=prefix_roots,runs=[asdict(b.manifest.key) for b in prefix],plan=asdict(train_plan)))
    for name,data in configs.items():
        save(root/(name+".json"),data)
    command = [sys.executable,"-m","quantbt.diagnostics.apf","--plan",str(root/"plan.json"),
        "--analysis-recipe",str(root/"recipe.json"),"--candidate",json.dumps(asdict(options["candidate"])),
        "--mandate",str(root/"mandate.json"),"--baseline",str(root/"baseline.json"),"--training",str(root/"training.json")]
    for source in full_roots:
        command.extend(("--root",source))
    for key in options["runs"]:
        command.extend(("--run",json.dumps(asdict(key))))
    completed = subprocess.run(command,cwd=root,env=os.environ,capture_output=True,text=True,check=True)
    assert completed.stdout.strip()==report.to_json()
    output["consumer"] = dict(scope="CURRENT_SOURCE_PUBLIC_FOLDER_FRAMES_CLI_NOT_INSTALLED_RELEASE",
        folder_frame_cli_parity=True,result_id=report.identity,command=command,
        stdout_sha256=hashlib.sha256(completed.stdout.encode()).hexdigest())
    report.export(LANE/"public-report",include_tables=True)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    for view in ("contribution","positioning"):
        for theme in ("light","dark"):
            fig = report.plot(view=view,theme=theme,size=.1)
            fig.savefig(LANE/f"{view}-{theme}.png",dpi=120)
            plt.close(fig)
    save(LANE/"apf-controls.json",output)
    print(json.dumps(dict(status="PASS_WITHIN_SYNTHETIC_SCOPE",controls=list(output["controls"]),
        null_seeds=len(output["null_controls"]),folder_frame_cli_parity=True,financial_runs=0)))


if __name__=="__main__":
    main()
