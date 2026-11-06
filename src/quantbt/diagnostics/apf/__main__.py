"""Thin CLI: python -m quantbt.diagnostics.apf --help."""
import argparse
import json
from pathlib import Path

from .contracts import APFPlan, RunKey
from .service import QuantBTDiagnostics
from .sources import DirectoryEvidenceSource


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only APF evidence and exact canonical returns")
    parser.add_argument("--root", action="append", required=True)
    parser.add_argument("--plan", required=True, help="explicit APFPlan JSON")
    parser.add_argument("--run", action="append", required=True, help="RunKey JSON, repeat per run")
    parser.add_argument("--output", help="new report directory outside source roots")
    args = parser.parse_args(argv)
    from .safe_io import strict_json
    with Path(args.plan).open("rb") as stream:
        payload = stream.read(1024**2+1)
    if len(payload) > 1024**2:
        parser.error("plan exceeds 1 MiB budget")
    config = strict_json(payload)
    for name in ("allowed_roles", "allowed_stages"):
        if name in config:
            config[name] = tuple(config[name])
    plan = APFPlan(**config)
    runs = tuple(RunKey(**json.loads(raw)) for raw in args.run)
    service = QuantBTDiagnostics(DirectoryEvidenceSource(args.root))
    result = service.apf(runs=runs, plan=plan)
    if args.output:
        result.export(args.output)
    print(result.to_json())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
