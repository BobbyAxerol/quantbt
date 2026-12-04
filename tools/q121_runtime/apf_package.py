"""Offline source-exact APF core artifacts and clean-target consumer proof."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT/".maturin/q121-13/attempt-001"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(command, *, cwd, env):
    subprocess.run([str(v) for v in command],cwd=cwd,env=env,check=True)


def sources():
    files = {p.relative_to(ROOT/"src").as_posix():p for p in (ROOT/"src/quantbt").rglob("*.py")}
    for name in ("py.typed","benchmarks/README.md","benchmarks/phase7_thresholds.json"):
        files["quantbt/"+name] = ROOT/"src/quantbt"/name
    return files


def prepare(stage):
    stage.mkdir(parents=True,exist_ok=False)
    for name in ("pyproject.toml","MANIFEST.in","README.md","LICENSE","CHANGELOG.md"):
        shutil.copy2(ROOT/name,stage/name)
    for name,path in sources().items():
        target = stage/"src"/name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(path,target)
    uv = shutil.which("uv") or str(Path(sys.executable).parent/"uv")
    if not Path(uv).is_file():
        raise ValueError("existing uv tooling required; no new environment/network fallback")
    # Existing setuptools82 includes its build backend and vendored wheel code.
    # Use that backend directly rather than creating an env/downloading a missing
    # build frontend. Final PEP517 build-requirements qualification stays phase16.
    env = dict(os.environ,PYTHONPATH="",UV_OFFLINE="1",UV_CACHE_DIR=str(stage/"uv-cache"))
    return uv,env


def verify_artifacts(wheel, sdist):
    expected = {name:p.read_bytes() for name,p in sources().items()}
    with zipfile.ZipFile(wheel) as archive:
        actual = {n:archive.read(n) for n in archive.namelist() if n.startswith("quantbt/")}
    if actual != expected:
        raise ValueError("wheel is not exact current package source/resources")
    with tarfile.open(sdist) as archive:
        members = archive.getmembers()
        if any(m.issym() or m.islnk() or ".." in Path(m.name).parts or m.name.startswith("/") for m in members):
            raise ValueError("unsafe sdist member")
        prefixes = {m.name.split("/")[0] for m in members}
        if len(prefixes) != 1:
            raise ValueError("ambiguous sdist root")
        prefix = next(iter(prefixes))+"/src/"
        actual = {m.name.removeprefix(prefix):archive.extractfile(m).read()
            for m in members if m.isfile() and m.name.startswith(prefix+"quantbt/")}
        if actual != expected:
            raise ValueError("sdist is not exact current package source/resources")
        if any("/upgrade/" in m.name or "/.env" in m.name or "/alphas/" in m.name for m in members):
            raise ValueError("private or non-package material in sdist")
    return {name:hashlib.sha256(value).hexdigest() for name,value in expected.items()}


def consumer(uv, artifact, target, work, env, expected):
    run([uv,"pip","install","--offline","--no-deps","--no-build-isolation","--target",target,artifact],
        cwd=work,env=env)
    for name,digest in expected.items():
        if sha(target/name) != digest:
            raise ValueError("installed consumer source bytes differ")
    consumer_env = dict(env,PYTHONPATH=str(target))
    script = """
import json,sys,pathlib,runpy
import quantbt
target=pathlib.Path(sys.argv[1]); expected=target/'quantbt/__init__.py'
assert pathlib.Path(quantbt.__file__).resolve()==expected.resolve(),quantbt.__file__
example=runpy.run_path(sys.argv[2]); r=example['run_example'](sys.argv[3])
assert r['folder_frames_parity'] and r['financial_replays']==0
assert '_quantbt_native' not in sys.modules and 'quantbt_native' not in sys.modules
pathlib.Path(sys.argv[4]).write_text(json.dumps(dict(module_origin=quantbt.__file__,result=r),sort_keys=True))
"""
    result_path = LANE/(target.name+"-installed-proof.json")
    demo = work/(target.name+"-demo")
    run([sys.executable,"-c",script,target,ROOT/"docs/upgrades/q121-13/folder_and_frames_examples.py",demo,result_path],
        cwd=work,env=consumer_env)
    proof = json.loads(result_path.read_text())
    cli = subprocess.check_output([sys.executable,"-m","quantbt.diagnostics.apf","--root",str(demo/"archive"),
        "--plan",str(demo/"plan.json"),"--run",json.dumps(proof["result"]["run_key"])],cwd=work,env=consumer_env,text=True)
    from hashlib import sha256
    # CLI prints exactly the same canonical result JSON as the notebook service.
    canonical = (demo/"report/report.json").read_text()
    if cli.strip() != canonical:
        raise ValueError("installed CLI/notebook numeric/status digest differs")
    proof.update(cli_notebook_parity=True,canonical_json_sha256=sha256(canonical.encode()).hexdigest(),
                 installed_artifact=str(artifact.relative_to(ROOT)),artifact_sha256=sha(artifact))
    result_path.write_text(json.dumps(proof,sort_keys=True,indent=2)+"\n")
    return proof


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--round",required=True)
    parser.add_argument("--recover-build",action="store_true",help="Verify/reuse exact artifacts after retained path-wrapper failure")
    args = parser.parse_args()
    label = args.round
    if not label.replace("-","").isalnum():
        raise ValueError("bounded artifact round required")
    stage = LANE/"scratch/core-build"/label
    dist = LANE/("core-artifacts-"+label)
    work = LANE/"scratch/core-consumer"/label
    if args.recover_build:
        prior = json.loads((LANE/"installed-core-v1/receipt.json").read_text())
        if label != "v1" or prior["status"] != "FAIL_RETAINED" or not prior["source_unchanged"]:
            raise ValueError("only the exact retained v1 wrapper failure is recoverable")
        if any(work.iterdir()):
            raise ValueError("never reuse an installed/partial consumer target")
        misplaced = next((stage/"bdist_wheel").glob("*.tar.gz"))
        target = dist/misplaced.name
        if target.exists():
            raise ValueError("recovered artifact already exists")
        shutil.copy2(misplaced,target)
        uv = str(Path(sys.executable).parent/"uv")
        env = dict(os.environ,PYTHONPATH="",UV_OFFLINE="1",UV_CACHE_DIR=str(stage/"uv-cache"))
    else:
        dist.mkdir(exist_ok=False)
        work.mkdir(parents=True,exist_ok=False)
        uv,env = prepare(stage)
        run([sys.executable,"-c","import sys; from setuptools import build_meta as b; destination=sys.argv[1]; b.build_wheel(destination); b.build_sdist(destination)",dist],cwd=stage,env=env)
    wheel,sdist = next(dist.glob("*.whl")),next(dist.glob("*.tar.gz"))
    expected = verify_artifacts(wheel,sdist)
    proofs = {}
    for kind,artifact in (("wheel",wheel),):
        target = work/(label+"-"+kind)
        proofs[kind] = consumer(uv,artifact,target,work,env,expected)
    receipt = dict(schema="quantbt.q12113.installed_core.v1",status="PASS_WITHIN_READ_ONLY_APF_SCOPE",
        artifacts={str(p.relative_to(ROOT)):sha(p) for p in (wheel,sdist)},source_files=expected,
        consumers=proofs,private_data_included=False,new_environments=0,native_rebuilt=False,
        context="PRIVATE_1.2.0_SOURCE_CANDIDATE_NOT_PUBLIC_RELEASE_OR_FINAL_1.2.1_PAIR",
        build_method="EXISTING_SETUPTOOLS82_BACKEND_DIRECT_NO_NEW_DEPENDENCY_OR_FRONTEND",
        artifact_recovery="V1_SDIST_OUTPUT_PATH_VERIFIED_WITHOUT_REBUILD; ORIGINAL_FAIL_RETAINED" if args.recover_build else None,
        sdist_consumer="SOURCE_EXACT_ONLY_CLEAN_INSTALL_AND_FINAL_PAIR_Q12116",
        publication="NOT_AUTHORIZED")
    (LANE/("core-package-"+label+".json")).write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
    print(json.dumps(dict(status=receipt["status"],artifacts=receipt["artifacts"],
                         consumers=list(proofs),source_files=len(expected)),sort_keys=True))


if __name__ == "__main__":
    main()
