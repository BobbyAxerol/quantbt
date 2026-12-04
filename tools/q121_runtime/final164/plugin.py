"""Retain pytest node results and owned-child proof before scratch cleanup."""
import json
import os

from . import control as c


class EvidencePlugin:
    def __init__(self):
        self.results=[]

    def pytest_runtest_logreport(self,report):
        self.results.append(dict(nodeid=report.nodeid,when=report.when,
            outcome=report.outcome,seconds=report.duration))

    def pytest_sessionfinish(self,session,exitstatus):
        name=os.environ["Q121_FINAL164_COMMAND"]
        out=c.LANE/"commands"/name
        c.save(out/"node-results.json",dict(exitstatus=int(exitstatus),results=self.results))
        artifacts={}
        for pattern in ("**/child-pid.json","**/ready.json","**/result.json"):
            for path in c.SCRATCH.glob(pattern):
                if path.is_symlink() or path.stat().st_size>64*1024:
                    raise ValueError("unbounded child evidence")
                artifacts[str(path.relative_to(c.SCRATCH))]=dict(sha256=c.digest(path),data=json.loads(path.read_text()))
        c.save(out/"owned-child-evidence.json",artifacts)


class CollectionPlugin:
    def pytest_collection_finish(self,session):
        nodes=[item.nodeid for item in session.items]
        if not nodes or len(nodes)!=len(set(nodes)):
            raise ValueError("nonempty unique collected roster required")
        c.save(c.COLLECTION,dict(entry_sha256=c.digest(c.ENTRY),nodes=nodes,native_accounts=0))
