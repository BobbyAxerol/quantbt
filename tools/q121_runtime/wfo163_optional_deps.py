"""Stage the already-installed declared CMA-ES dependency, offline and verified."""
import argparse
import base64
import csv
import hashlib
import importlib.metadata
import json
from pathlib import Path

from tools.q121_runtime.wfo163_pilot import LANE
from tools.q121_runtime.wfo163_queue_probe import save


def run(*, restore=False):
    root = LANE.parents[2]
    source = root/".venv/lib/python3.12/site-packages"
    metadata = source/"cmaes-0.12.0.dist-info"
    distribution = importlib.metadata.Distribution.at(metadata)
    if distribution.metadata["Name"] != "cmaes" or distribution.version != "0.12.0":
        raise ValueError("declared offline CMA-ES version mismatch")
    target = LANE/"scratch/pytest/optional-deps"
    target.mkdir(parents=True, exist_ok=False)
    members = {}
    with (metadata/"RECORD").open(newline="") as stream:
        for name, fingerprint, size in csv.reader(stream):
            path = Path(name)
            if path.parts[0] not in {"cmaes", metadata.name} or ".." in path.parts:
                raise ValueError("unexpected optional dependency member")
            if not fingerprint:
                continue  # Never stage unchecked bytecode/RECORD entries.
            original = source/path
            raw = original.read_bytes()
            if original.is_symlink() or int(size) != len(raw) or not fingerprint.startswith("sha256="):
                raise ValueError("invalid optional dependency RECORD")
            encoded = base64.urlsafe_b64encode(hashlib.sha256(raw).digest()).rstrip(b"=").decode()
            if fingerprint != "sha256="+encoded:
                raise ValueError("offline CMA-ES RECORD hash differs")
            destination = target/path
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as out:
                out.write(raw)
            members[str(destination.relative_to(root))] = hashlib.sha256(raw).hexdigest()
    if not (target/"cmaes/__init__.py").is_file() or not members:
        raise ValueError("optional dependency package incomplete")
    result = dict(schema="quantbt.q121163.optional_deps.v1", name="cmaes", version="0.12.0",
        source=str(metadata.relative_to(root)), source_record_sha256=hashlib.sha256((metadata/"RECORD").read_bytes()).hexdigest(),
        target=str(target.relative_to(root)), members=members,
        network=False, primary_environment_mutated=False)
    manifest = LANE/"optional-deps-v1.json"
    if restore:
        if manifest.is_symlink() or json.loads(manifest.read_text()) != result:
            raise ValueError("restored optional dependency differs from sealed RECORD witness")
    else:
        save(manifest, result)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restore", action="store_true", help="Restore exact cleaned staging without rewriting historical evidence")
    run(restore=parser.parse_args().restore)
