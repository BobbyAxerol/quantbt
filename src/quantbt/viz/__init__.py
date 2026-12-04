__all__ = ["quick_plot", "tearsheet", "apply_theme", "PALETTE"]


def __getattr__(name):
    if name in {"quick_plot","tearsheet"}:
        from . import plots
        return getattr(plots,name)
    if name in {"apply_theme","PALETTE"}:
        from . import themes
        return getattr(themes,name)
    raise AttributeError(name)
