"""Explicit cold-path domain plotting, shared by existing public entrypoints."""


def domain_requested(*, view=None, preset=None, export=None):
    return view is not None or preset is not None or export is not None


def plot_domain_result(result, *, view=None, preset=None, export=None, reporting=None,
                       scope="auto", theme="dark", figsize=(14,9), title=None):
    if reporting is not None:
        raise ValueError("choose canonical domain view or explicit reporting=; do not mix reporting contracts")
    if view not in (None,"canonical","domain"):
        raise ValueError("domain view must be 'canonical' or 'domain'; select its panel family with preset=")
    from .domain_views import build_domain_view
    from .domain_renderer import render_domain_view
    data = build_domain_view(result,preset=preset or "account",scope=scope)
    return render_domain_view(data,theme=theme,figsize=figsize,title=title,export=export)
