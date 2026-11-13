"""Fresh offline installation, per-distribution RECORD and source custody."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import time

from . import night168_package as p
from .night168_installer import inputs, verify_members
from .night_stage import save


def verify_installer(path, expected):
    p.require(p.digest(path) == expected, "OFFLINE_INSTALLER_CUSTODY_CHANGED")


def stage(kind):
    from .runtime_driver import LANE, SCRATCH, EXTERNAL

    seal_path, seal, core, native, combined, native_members = inputs(kind)
    work = EXTERNAL / kind
    p.require(kind in ("wheel", "sdist") and not work.exists(), "FRESH_EXACT_TARGET_NO_RETRY")
    work.mkdir(); target = work / "site"; target.mkdir()
    uv = Path(sys.executable).parent / "uv"
    if not uv.is_file():
        found = shutil.which("uv")
        p.require(found is not None, "OFFLINE_UV_REQUIRED")
        uv = Path(found).resolve(strict=True)
    uv = p.canonical(uv.resolve(strict=True), exists=True)
    uv_sha = p.digest(uv)
    env = p.environment(SCRATCH / ("install-" + kind))
    command = [str(uv), "--no-config", "pip", "install", "--python", sys.executable,
        "--offline", "--no-deps", "--no-index", "--link-mode", "copy", "--target", str(target),
        str(core), str(p.NATIVE)]
    save(LANE / ("install-" + kind + "-intent.json"), dict(command=command,
        uv_sha256=uv_sha, target=str(target), financial_calls=0, timeout=40))
    started = time.monotonic()
    with (LANE / ("install-" + kind + ".log")).open("xb") as stream:
        result = subprocess.run(command, cwd=work, env=env, stdout=stream,
            stderr=subprocess.STDOUT, timeout=40, check=False)
    p.require(result.returncode == 0, "EXACT_OFFLINE_INSTALL_FAILED")
    lock = p.canonical(target / ".lock", exists=True).stat()
    p.require(stat.S_ISREG(lock.st_mode) and lock.st_nlink == 1 and lock.st_size == 0,
              "EXACT_EMPTY_REGULAR_UV_LOCK_ONLY")
    installed = {n: path.read_bytes() for n, path in p.tree_files(target).items()}
    proof = verify_members(installed, combined)
    p.require_source_pins(seal["source_pins"])
    p.require(p.native_provenance() == native, "NATIVE_CUSTODY_CHANGED")
    verify_installer(uv, uv_sha)
    save(LANE / ("installed-" + kind + ".json"), dict(status="PASS_INSTALLED_BYTES",
        schema="quantbt.runtime_successor.install.v1", kind=kind, target=str(target),
        source_seal=str(seal_path), source_seal_sha256=p.digest(seal_path),
        core_sha256=p.digest(core), native_sha256=p.digest(p.NATIVE),
        installed_members={n: hashlib.sha256(v).hexdigest() for n, v in installed.items()},
        native_members={n: hashlib.sha256(v).hexdigest() for n, v in native_members.items()
            if n.startswith("_quantbt_native/")}, financial_calls=0,
        seconds=time.monotonic() - started, **proof))


def verify_receipt(receipt_path):
    receipt = json.loads(Path(receipt_path).read_bytes())
    p.require(receipt["schema"] == "quantbt.runtime_successor.install.v1"
        and receipt["status"] == "PASS_INSTALLED_BYTES", "RUNTIME_INSTALLED_RECEIPT_REQUIRED")
    target = p.canonical(receipt["target"], exists=True)
    actual = {n: p.digest(path) for n, path in p.tree_files(target).items()}
    p.require(actual == receipt["installed_members"], "RUNTIME_INSTALLED_MEMBERS_CHANGED")
    return target
