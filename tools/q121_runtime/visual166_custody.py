"""Qualification-only export custody and actual Figure-constructor allowance."""
from contextlib import contextmanager
import os
from pathlib import Path
import shutil

from . import qualify as q


class FigureBudget:
    def __init__(self, maximum, *, target=None, on_attempt=None):
        self.maximum, self.target, self.on_attempt = maximum, target, on_attempt
        self.attempted = self.started = self.completed = 0

    def __enter__(self):
        if type(self.maximum) is not int or self.maximum < 0:
            raise ValueError("finite nonnegative Figure allowance required")
        if self.target is None:
            from matplotlib.figure import Figure
            self.target = Figure
        self.original = self.target.__init__
        budget = self
        def initialize(figure, *args, **kwargs):
            budget.attempted += 1
            allowed = budget.started < budget.maximum
            if budget.on_attempt is not None:
                budget.on_attempt(budget.attempted, allowed)
            if not allowed:
                raise ValueError("actual Figure allowance exhausted before initialization")
            budget.started += 1
            result = budget.original(figure, *args, **kwargs)
            budget.completed += 1
            return result
        self.target.__init__ = initialize
        return self

    def __exit__(self, *args):
        self.target.__init__ = self.original


@contextmanager
def export_custody(root):
    """Keep writer stages before the normal atomic publisher can roll them back."""
    from quantbt.viz import domain_renderer as renderer
    root = root.resolve(); out = root/"custody"; out.mkdir()
    original, publications, records = renderer._publish, 0, []
    def publish(paths, writers):
        nonlocal publications
        publications += 1
        paths, writers = tuple(paths), tuple(writers)
        wrapped = []
        for index, (destination, writer) in enumerate(zip(paths, writers, strict=True), 1):
            destination = Path(destination).absolute()
            if destination.parent != root:
                raise ValueError("export custody requires the exact owned request directory")
            def guarded(stream, writer=writer, destination=destination, index=index):
                def capture(complete):
                    stream.flush(); os.fsync(stream.fileno())
                    path = Path(os.readlink(f"/proc/self/fd/{stream.fileno()}"))
                    if (path.parent != root or path.is_symlink() or not path.is_file()
                            or not path.name.startswith("."+destination.name+".") or path.suffix != ".tmp"):
                        raise ValueError("unexpected renderer writer staging owner")
                    name = f"publication-{publications:02}-stage-{index:03}"+destination.suffix
                    saved = out/name
                    if complete:
                        os.link(path, saved)
                    else:
                        with path.open("rb") as source, saved.open("xb") as target:
                            shutil.copyfileobj(source, target); target.flush(); os.fsync(target.fileno())
                    row = dict(path=str(saved), sha256=q.digest(saved), bytes=saved.stat().st_size,
                        destination=str(destination),
                        status="COMPLETE_WRITER_STAGE" if complete else "PARTIAL_WRITER_FAILURE",
                        publication=publications, stage=index, evidence="RENDER_OUTPUT_NOT_FINANCIAL_EXECUTION")
                    records.append(row)
                    q.save(out/(name+".json"), row)
                try:
                    writer(stream)
                except BaseException:
                    try:
                        capture(False)
                    except BaseException as error:
                        q.save(out/f"capture-error-{publications:02}-{index:03}.json",
                               dict(status="UNCERTIFIED_CAPTURE_ERROR", error=str(error)))
                    raise
                capture(True)
            wrapped.append(guarded)
        return original(paths, tuple(wrapped))
    renderer._publish = publish
    try:
        yield records
    finally:
        renderer._publish = original
