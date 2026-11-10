"""Dependency bindings for the approved two-case source-clock successor."""
from . import clock164_guard as owner
from .shared164_child import main


def preflight(output):
    from .clock164_inputs import preflight as prepare
    return prepare(output)


def run(output):
    from .clock164_recovery import COMMAND,run as recover
    if output.parent.name==COMMAND:return recover(output)
    from .clock164_readback import run as readback
    return readback(output)


if __name__=='__main__':raise SystemExit(main(runtime=owner,preparation=preflight,readback_fn=run))
