"""Check AG drafts before dispatch, without importing the tests or executing Python inputs."""

import ast
import hashlib
import json
from pathlib import Path


def parse(path):
    data = path.read_bytes()
    compile(data, str(path), "exec")
    return hashlib.sha256(data).hexdigest(), ast.parse(data)


def names(tree):
    return {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}


def signature_issues(fn, call):
    a = fn.args
    if any(isinstance(x, ast.Starred) for x in call.args) or any(
        k.arg is None for k in call.keywords
    ):
        return []
    issues = []
    positional = a.posonlyargs + a.args
    if len(call.args) > len(positional) and not a.vararg:
        issues.append("too many positional arguments")
    known = {p.arg for p in a.args + a.kwonlyargs}
    provided = {p.arg for p in positional[: len(call.args)]}
    for k in call.keywords:
        if k.arg not in known and not a.kwarg:
            issues.append("unknown argument " + k.arg)
        if k.arg in provided and k.arg in known:
            issues.append("repeated argument " + k.arg)
        provided.add(k.arg)
    required = positional[: len(positional) - len(a.defaults)] + [
        arg for arg, d in zip(a.kwonlyargs, a.kw_defaults, strict=True) if d is None
    ]
    issues.extend(
        "missing argument " + arg.arg for arg in required if arg.arg not in provided
    )
    return issues


def review(file, root):
    digest, tree = parse(file)
    helpers, bindings, hashes, flags = {}, set(), {}, []

    def flag(node, detail):
        flags.append([node.lineno, detail])

    # The AG gate separately requires one workload record per JUnit ID.
    # A runner can supply the second writer, so this only flags a review.
    accesses = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and node.args:
            fn = node.func
            if ast.unparse(fn) not in {"os.environ.get", "os.getenv"}:
                continue
            key = node.args[0]
        elif isinstance(node, ast.Subscript):
            if ast.unparse(node.value) != "os.environ":
                continue
            key = node.slice
        else:
            continue
        if isinstance(key, ast.Constant) and isinstance(key.value, str):
            accesses.setdefault(key.value, node)
    if "AG_TRACE_PATH" in accesses and "AG_WORKLOAD_RECEIPT_PATH" not in accesses:
        flag(accesses["AG_TRACE_PATH"], "verify workload writer for trace-only draft")

    for item in tree.body:
        if not isinstance(item, ast.ImportFrom) or not item.module:
            continue
        if item.level == 1:
            path = root / "tests/q12116" / (item.module + ".py")
        elif not item.level and item.module.startswith("tests."):
            path = root.joinpath(*item.module.split(".")).with_suffix(".py")
        else:
            continue
        if not path.is_file():
            flag(item, "missing fixture " + item.module)
            continue
        key = str(path.relative_to(root))
        hashes[key], helper = parse(path)
        definitions = {n.name: n for n in helper.body if isinstance(n, ast.FunctionDef)}
        exports = set(definitions)
        for node in helper.body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                exports.update(t.asname or t.name for t in node.names)
            elif isinstance(node, (ast.ClassDef, ast.AsyncFunctionDef)):
                exports.add(node.name)
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = (
                    node.targets if isinstance(node, ast.Assign) else [node.target]
                )
                for target in targets:
                    exports.update(names(target))
        for alias in item.names:
            local = alias.asname or alias.name
            bindings.add(local)
            if alias.name not in exports:
                flag(item, "check export " + item.module + "." + alias.name)
            if alias.name in definitions and not definitions[alias.name].decorator_list:
                helpers[local] = definitions[alias.name]
    tests = [
        n
        for n in tree.body
        if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")
    ]
    for fn in tests:
        args = {a.arg for a in fn.args.args + fn.args.kwonlyargs}
        for node in ast.walk(fn):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
                continue
            callee = node.func.id
            if callee in bindings and callee in args:
                flag(node, "argument shadows helper " + callee)
            elif callee in helpers:
                for msg in signature_issues(helpers[callee], node):
                    flag(node, callee + " " + msg)
            if (
                callee != "_emit"
                or not node.args
                or not isinstance(node.args[0], ast.Dict)
            ):
                continue
            packet = node.args[0]
            fields = {
                k.value: v
                for k, v in zip(packet.keys, packet.values, strict=True)
                if isinstance(k, ast.Constant)
            }
            if (
                "got" in fields
                and "exp" in fields
                and ast.dump(fields["got"]) == ast.dump(fields["exp"])
            ):
                flag(node, "identical got and exp expressions")
            for k in ("fills", "raw_row_count", "raw_total_lots"):
                if k in fields and names(fields[k]) & {"expected", "exp"}:
                    flag(fields[k], k + " from expectation")
    return dict(
        file=file.name,
        sha256=digest,
        test_functions=len(tests),
        helpers=hashes,
        review=sorted(flags),
    )


if __name__ == "__main__":
    import argparse

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("files", type=Path, nargs="+")
    options = cli.parse_args()
    print(json.dumps([review(f, options.root) for f in options.files], indent=2))
