"""Pin unchanged B0 wheels and an immutable B1 source snapshot before patches."""
import hashlib
import io
import json
from pathlib import Path
import platform
import subprocess
import sysconfig
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT/".maturin/q121-15/attempt-001"
BASE = "cd508830ba370de7a36a4558e7e48f77d8cad7ac"
ARTIFACTS = {
    "core": (".maturin/release120-20261023/public-core/quantbt_engine-1.2.0-py3-none-any.whl", "68331929bbb96a84401ab39632baffb10b8f687f8fa4495a4430347ccf03b659"),
    "native": (".maturin/release120-20261023/public-native/quantbt_native-0.4.3-cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64.whl", "475a7679714f6dca84b1fdd58e2fe137e12c8b976ebf382c7ba5b098028e3bee")}


def main():
    installed = Path(sysconfig.get_paths()["purelib"])
    artifacts = {}
    for kind,(name,expected) in ARTIFACTS.items():
        path = ROOT/name
        if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
            raise ValueError("B0 artifact hash changed")
        members = {}
        with zipfile.ZipFile(path) as archive:
            for member in archive.namelist():
                if member.endswith("/") or not member.startswith(("quantbt/","_quantbt_native/")):
                    continue
                digest = hashlib.sha256(archive.read(member)).hexdigest()
                if hashlib.sha256((installed/member).read_bytes()).hexdigest()!=digest:
                    raise ValueError("installed B0 differs from exact wheel: "+member)
                members[member] = digest
        artifacts[kind] = dict(wheel=name,sha256=expected,installed_members=members)
    target = LANE/"scratch/source-b1"
    target.mkdir(parents=True,exist_ok=False)
    data = subprocess.check_output(["git","archive","--format=tar",BASE,"src"],cwd=ROOT)
    sources = {}
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for member in archive:
            path = Path(member.name)
            if path.is_absolute() or ".." in path.parts or not path.parts or path.parts[0]!="src":
                raise ValueError("invalid B1 archive member")
            if member.isdir():
                continue
            if not member.isfile():
                raise ValueError("B1 source must not contain link/device members")
            payload = archive.extractfile(member).read()
            destination = target/path
            destination.parent.mkdir(parents=True,exist_ok=True)
            with destination.open("xb") as stream:
                stream.write(payload)
            sources[member.name] = hashlib.sha256(payload).hexdigest()
    output = dict(schema="quantbt.q12115.baseline.v1",source_baseline=BASE,source_members=sources,
        source_archive_sha256=hashlib.sha256(data).hexdigest(),B0=artifacts,python=platform.python_version(),
        host=platform.platform(),machine=platform.machine(),B1_snapshot=str(target.relative_to(ROOT)),
        B1_native="EXACT_Q12112_SOURCE_MATCHED_PRIVATE_ARTIFACT_NOT_B0_NATIVE",publication="NOT_AUTHORIZED")
    with (LANE/"baseline.json").open("x") as out:
        json.dump(output,out,sort_keys=True,indent=2,allow_nan=False)
        out.write("\n")
    print(json.dumps(dict(status="PASS_BASELINE_CUSTODY",installed_members={k:len(v["installed_members"]) for k,v in artifacts.items()},source_members=len(sources))))


if __name__=="__main__":
    main()
