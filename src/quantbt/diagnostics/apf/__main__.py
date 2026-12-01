"""Thin CLI: python -m quantbt.diagnostics.apf --help."""
import argparse
import json
from pathlib import Path

from .contracts import APFPlan, RunKey
from .service import QuantBTDiagnostics
from .sources import DirectoryEvidenceSource


def _config(path):
    from .safe_io import strict_json
    with Path(path).open("rb") as stream:
        payload = stream.read(1024**2+1)
    if len(payload)>1024**2:
        raise ValueError("APF config exceeds 1MiB")
    return strict_json(payload)


def _plan(config):
    for name in ("allowed_roles","allowed_stages"):
        if name in config:
            config[name] = tuple(config[name])
    return APFPlan(**config)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only APF evidence and exact canonical returns")
    parser.add_argument("--root", action="append")
    parser.add_argument("--plan", help="explicit APFPlan JSON")
    parser.add_argument("--run", action="append", help="RunKey JSON, repeat per run")
    parser.add_argument("--output", help="new report directory outside source roots")
    parser.add_argument("--quick-request", help="explicit RI Quick context and access JSON for one run")
    parser.add_argument("--regime-request", help="explicit APF regime comparison and allocation JSON")
    parser.add_argument("--research-dossier-request", help="sealed RI Research request directory")
    parser.add_argument("--research-dossier-request-id", help="reviewed Research request SHA-256")
    parser.add_argument("--published-dossier", help="authorized Quick or Research publication root")
    parser.add_argument("--publication-access", help="exact diagnostic audience AccessPolicy JSON")
    parser.add_argument("--publication-stream", help="reviewed publication stream identity")
    parser.add_argument("--publication-min-watermark", type=int, help="minimum accepted source watermark in ns")
    parser.add_argument("--analysis-recipe",help="explicit APFRecipe JSON; no implicit research activation")
    parser.add_argument("--candidate",help="exact candidate RunKey JSON")
    parser.add_argument("--baseline",help="PortfolioBaseline JSON")
    parser.add_argument("--mandate",help="APFMandate JSON")
    parser.add_argument("--training",help="available prefix roots/runs/plan JSON")
    parser.add_argument("--research-registration", help="versioned APFResearchRegistration JSON; caller-declared chronology")
    parser.add_argument("--endpoint-weights", help="versioned endpoint-priority audit JSON; not a weighted estimator")
    parser.add_argument("--constituent-action",choices=("new_candidate","replace_current_version","incremental_weight_change"))
    args = parser.parse_args(argv)
    research_options = (args.analysis_recipe, args.candidate, args.baseline, args.mandate, args.training,
                        args.constituent_action, args.research_registration, args.endpoint_weights)
    if args.published_dossier is not None:
        if (args.publication_access is None or args.publication_stream is None
                or any((args.root, args.plan, args.run, args.output, args.quick_request, args.regime_request,
                        args.research_dossier_request, args.research_dossier_request_id, *research_options))):
            parser.error("published dossier requires its stream and access policy with a read-only request")
        from ..quick_cli import decode_access
        from .dossier_publication import open_published_dossier

        dossier = open_published_dossier(args.published_dossier,
            access=decode_access(_config(args.publication_access)), expected_stream=args.publication_stream,
            min_watermark_ns=args.publication_min_watermark)
        print(dossier.to_json())
        return 0
    if any(value is not None for value in (args.publication_access, args.publication_stream,
                                           args.publication_min_watermark)):
        parser.error("publication options require a published dossier root")
    if args.research_dossier_request is not None:
        if args.research_dossier_request_id is None or any((args.root, args.plan, args.run, args.quick_request,
                                                             args.regime_request, *research_options)):
            parser.error("Research dossier requires its exact request ID and its own transport")
        from .research_dossier import read_research_request

        root = args.research_dossier_request
        service = QuantBTDiagnostics(DirectoryEvidenceSource(root))
        records = read_research_request(root, args.research_dossier_request_id, service.budget)
        dossier = service.research_dossier(**records)
        if args.output:
            dossier.export(args.output)
        print(dossier.to_json())
        return 0
    if args.research_dossier_request_id is not None:
        parser.error("Research request ID requires a Research request directory")
    if not (args.root and args.plan and args.run):
        parser.error("the following arguments are required: --root, --plan and --run")
    if args.regime_request is not None:
        if args.quick_request is not None or any(research_options):
            parser.error("regime dossier requires its own request and no Quick or APF research options")
        from .regime_cli import dossier_from_config
        from .safe_io import strict_json

        service = QuantBTDiagnostics(DirectoryEvidenceSource(args.root))
        dossier = dossier_from_config(service, config=_config(args.regime_request), plan=_plan(_config(args.plan)),
            runs=tuple(RunKey(**strict_json(raw.encode())) for raw in args.run))
        if args.output:
            dossier.export(args.output)
        print(dossier.to_json())
        return 0
    if args.quick_request is not None:
        if len(args.run) != 1 or any(research_options):
            parser.error("Quick requires exactly one --run and no APF research options")
        from .safe_io import strict_json
        from ..quick_cli import quick_options

        service = QuantBTDiagnostics(DirectoryEvidenceSource(args.root))
        dossier = service.quick_dossier(run=RunKey(**strict_json(args.run[0].encode("utf-8"))),
                                       plan=_plan(_config(args.plan)),
                                       **quick_options(_config(args.quick_request)))
        if args.output:
            dossier.export(args.output)
        print(dossier.to_json())
        return 0

    plan = _plan(_config(args.plan))
    runs = tuple(RunKey(**json.loads(raw)) for raw in args.run)
    service = QuantBTDiagnostics(DirectoryEvidenceSource(args.root))
    options = {}
    if args.analysis_recipe:
        from .recipes import APFMandate, APFRecipe
        from .baseline import PortfolioBaseline
        config = _config(args.analysis_recipe)
        for name in ("lags","mi_bins"):
            if name in config:
                config[name] = tuple(config[name])
        if "factor_runs" in config:
            config["factor_runs"] = tuple(RunKey(**k) for k in config["factor_runs"])
        options["analysis_recipe"] = APFRecipe(**config)
        if args.research_registration:
            from .registration import APFResearchRegistration
            options["research_registration"] = APFResearchRegistration.from_dict(_config(args.research_registration))
        if args.endpoint_weights:
            if not args.research_registration:
                parser.error("endpoint weights require --research-registration")
            from .endpoint_weights import APFEndpointWeights
            options["endpoint_weights"] = APFEndpointWeights.from_dict(_config(args.endpoint_weights))
        if not args.candidate:
            parser.error("research needs an explicit --candidate")
        options["candidate"] = RunKey(**json.loads(args.candidate))
        if args.baseline:
            options["baseline"] = PortfolioBaseline.from_dict(_config(args.baseline))
        if args.mandate:
            config = _config(args.mandate)
            config["sizes"] = tuple(config["sizes"])
            if config.get("replacement") is not None:
                config["replacement"] = RunKey(**config["replacement"])
            options["mandate"] = APFMandate(**config)
        if args.training:
            config = _config(args.training)
            train = QuantBTDiagnostics(DirectoryEvidenceSource(config["roots"]))
            options["training"] = train.prepare_returns(runs=tuple(RunKey(**k) for k in config["runs"]),plan=_plan(config["plan"]))
        if args.constituent_action:
            options["constituent_action"] = args.constituent_action
    elif any(research_options):
        parser.error("research options require --analysis-recipe; return-only calls are unchanged")
    result = service.apf(runs=runs, plan=plan,**options)
    if args.output:
        result.export(args.output)
    print(result.to_json())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
