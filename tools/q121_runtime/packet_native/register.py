"""Source/evidence/input seal for one owner-approved Packet A qualification."""
from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
import subprocess
import time

from .. import qualify as q
from .context import Context, LIBPYTHON, ORDER, TESTS, TOOLCHAIN, resources, current


def verify(context):
    seal = json.loads((context.lane/"seal.json").read_bytes())
    for name, expected in seal["pins"].items():
        path = context.root/name
        if not path.is_file() or path.is_symlink() or q.digest(path) != expected:
            raise ValueError("PACKET_A_SEALED_INPUT_CHANGED: " + name)
    if q.digest(context.grant_path) != seal["grant_sha256"]:
        raise ValueError("PACKET_A_GRANT_CHANGED")
    return seal


def seal(context=None):
    context = Context() if context is None else context
    grant = context.grant()
    if (context.lane/"seal.json").exists() or time.time()+60 >= grant["deadline"]:
        raise ValueError("seal already exists or grant expired")
    for path in (*context.roots, context.wheels, context.candidate):
        if path.exists() or path.is_symlink() or path.resolve() != path:
            raise ValueError("fresh canonical qualification outputs required")
        subprocess.run(["git","check-ignore","-q",str(path.relative_to(context.root))],
                       cwd=context.root,check=True)
    prior = context.phase/"packet-a-source-02/entry.json"
    pins = dict(json.loads(prior.read_bytes())["pins"])
    for name, expected in pins.items():
        if q.digest(context.root/name) != expected:
            raise ValueError("prior source/evidence changed: " + name)
    inventory = json.loads((context.root/"docs/upgrades/q121-16-5/packet_a_native_admission.json").read_bytes())
    rust = q.pins(rust_only=True)
    canonical = json.dumps(rust,sort_keys=True,separators=(",",":")).encode()
    if (len(rust) != 312 or hashlib.sha256(canonical).hexdigest() != inventory["source"]["rust_input_map_sha256"]):
        raise ValueError("approved Rust inputs changed")
    extras = subprocess.check_output(["git","ls-files","--cached","--others","--exclude-standard","-z","--",
        "tools/q121_runtime/packet_native", *TESTS, "tools/q121_runtime/dust164_candidate.py",
        "tools/q121_runtime/dust164_qualify.py", "pyproject.toml", "rust-toolchain.toml",
        "docs/upgrades/q121-16-5/PACKET_A_NATIVE_EXECUTION_REGISTRATION.md",
        "docs/upgrades/q121-16-5/PACKET_A_NATIVE_QUALIFICATION_ADMISSION.md",
        "docs/upgrades/q121-16-5/packet_a_native_admission.json"],cwd=context.root).decode().split("\0")
    test_functions = {}
    for name in TESTS:
        tree = ast.parse((context.root/name).read_text())
        functions = [n.name for n in tree.body if isinstance(n,ast.FunctionDef) and n.name.startswith("test_")]
        if not functions:
            raise ValueError("concrete pure test roster missing: " + name)
        test_functions[name] = functions
    for name in filter(None,extras):
        pins[name] = q.digest(context.root/name)
    pins[str(prior.relative_to(context.root))] = q.digest(prior)
    absolute = {str(path):q.digest(path) for path in
                (TOOLCHAIN/"cargo",TOOLCHAIN/"rustc",TOOLCHAIN/"rustdoc",LIBPYTHON)}
    value = dict(schema="quantbt.packet_a.native_seal.v1",pins=pins,absolute_pins=absolute,
        grant_sha256=q.digest(context.lane/"grant.json"),prior_source_pins=1083,
        commands={name:context.command(name) for name in ORDER},tests=list(TESTS),
        test_functions=test_functions,rust_functions=inventory["source_test_inventory"],
        resources=resources(context,entry=True,full=True),python_financial_calls_authorized=0)
    q.save(context.lane/"seal.json",value)
    verify(context)
    return dict(status="SEALED_NOT_EXECUTED",pins=len(pins),python_financial_calls=0)


def verify_absolute(context):
    seal = verify(context)
    for name, expected in seal["absolute_pins"].items():
        if q.digest(Path(name)) != expected:
            raise ValueError("toolchain/libpython changed: " + name)
    return seal


if __name__ == "__main__":
    context = current()
    if context.generation == "fixture-successor":
        from .successor import seal as successor_seal
        result = successor_seal(context)
    else:
        result = seal(context)
    print(json.dumps(result,sort_keys=True))
