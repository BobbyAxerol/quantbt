"""One raw-rejection custody replacement; all prior attempts stay retained."""
import json
from pathlib import Path
import sys
import time

from . import qualify as q
from . import native_work167_public_lane as original
from .controller_native.context import spent as lane_spent

PARENT = original.Context()
PRELAUNCH = PARENT.lane.with_name("native-work-public-02")
ORDER = ("pure", "architecture", "control-RAW_REJECT", "reconcile")
PROPOSAL = "docs/upgrades/q121-16/NATIVE_WORK_RAW_CUSTODY_SUCCESSOR.md"
CHANGED = "tools/q121_runtime/native_work167_public_worker.py"


class Context(original.Context):
    @property
    def lane(self):return PARENT.lane.with_name("native-work-public-03")

    @property
    def order(self):return ORDER

    @property
    def tests(self):return (*original.TESTS, "tests/q12116/test_native_work_raw_custody.py")

    @property
    def roots(self):
        return (self.lane/"scratch/cargo",self.lane/"scratch/ffi-tests",
                PARENT.roots[2],self.lane/"scratch/pytest")

    @property
    def wheels(self):return PARENT.wheels

    def command(self,name):
        if name not in ORDER:raise ValueError("registered raw custody successor command required")
        if name=="architecture":return [self.python,"-B","tools/check_module_architecture.py"]
        return [self.python,"-B","-m","tools.q121_runtime.native_work167_raw_successor","worker",name]


def spent(context, *, permit_failure=False):
    return lane_spent(PARENT,permit_failure=True)+lane_spent(context,permit_failure=permit_failure)-30+1


def resources(context, *, entry=False):
    from .controller_controls_source import allocated
    fs=__import__("os").statvfs(context.root)
    ram=next(int(row.split()[1])*1024 for row in Path("/proc/meminfo").read_text().splitlines()
             if row.startswith("MemAvailable:"))
    lanes=(PARENT.lane,PRELAUNCH,context.lane)
    scratch=sum(allocated(lane/"scratch") for lane in lanes)
    retained=sum(q.retained_bytes(lane) for lane in lanes)
    forecast=max(0,64*1024**2-retained) if entry else 0
    if (fs.f_bavail*fs.f_frsize<5*1024**3+forecast or fs.f_favail<10000 or ram<512*1024**2
            or scratch>4*1024**3 or retained>64*1024**2):
        raise ValueError("raw custody combined resource guard")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize,free_inodes=fs.f_favail,
                ram_available_bytes=ram,scratch_bytes=scratch,retained_bytes=retained)


def verify(context):
    value=original.verify_pins(context)
    for name,sha in value["absolute_pins"].items():
        if q.digest(Path(name))!=sha:raise ValueError("raw custody toolchain drift")
    return value


def seal(context):
    if context.lane.exists() or time.time()+300>=original.DEADLINE:
        raise ValueError("fresh unexpired raw custody successor required")
    old=json.loads((PARENT.lane/"seal.json").read_bytes())
    preimage=json.loads((PARENT.lane/"raw-recovery-preimages.json").read_bytes())[CHANGED]
    if preimage["sha256"]!=old["pins"][CHANGED]:raise ValueError("exact worker preimage required")
    for name,sha in old["pins"].items():
        if name!=CHANGED and q.digest(context.root/name)!=sha:raise ValueError("unrelated old source drift: "+name)
    cases={}
    for name in original.CASES:
        row=json.loads((PARENT.lane/"commands"/("control-"+name)/"receipt.json").read_bytes())
        if row["status"]!=("FAIL_RETAINED" if name=="RAW_REJECT" else "PASS"):
            raise ValueError("exact original seven PASS/one FAIL required")
        cases[name]=q.digest(PARENT.lane/"commands"/("control-"+name)/"receipt.json")
    from .native_work167_public_surface import candidate
    candidate(PARENT)
    pins=dict(old["pins"]);pins[CHANGED]=q.digest(context.root/CHANGED)
    for name in (PROPOSAL,"tools/q121_runtime/native_work167_raw_successor.py",
                 "tests/q12116/test_native_work_raw_custody.py"):
        pins[name]=q.digest(context.root/name)
    for path in PARENT.lane.rglob("*"):
        if path.is_file() and not path.is_relative_to(PARENT.lane/"scratch"):
            pins[str(path.relative_to(context.root))]=q.digest(path)
    for path in PRELAUNCH.rglob("*"):
        if path.is_file():pins[str(path.relative_to(context.root))]=q.digest(path)
    before=resources(context,entry=True)
    context.lane.mkdir()
    q.save(context.lane/"seal.json",dict(schema="quantbt.q121167.raw_custody_successor.v1",pins=pins,
        absolute_pins=old["absolute_pins"],runtime=old["runtime"],deadline=original.DEADLINE,start=time.time(),
        first_main_read=old["first_main_read"],original_case_receipts=cases,
        previous_account_attempts=8,new_account_attempt_slots=1,combined_account_attempts=9,
        commands={name:context.command(name) for name in ORDER},tests=context.tests,resources=before,
        cleanup_inventory=[str(p.relative_to(context.root)) for p in (*PARENT.roots,*context.roots)],
        original_failed_account_not_recoverable=True,unchanged_rust_and_core=True))
    return dict(status="SEALED_ONE_RAW_CUSTODY_SUCCESSOR",resources=before)


def worker(context,name):
    verify(context)
    if name=="pure":return original.pure(context)
    if name=="control-RAW_REJECT":
        from .native_work167_public_worker import execute
        return execute(PARENT,"RAW_REJECT",output=context.lane/"cases/RAW_REJECT")
    if name=="reconcile":
        records={case:json.loads(((context if case=="RAW_REJECT" else PARENT).lane/
            "cases"/case/"result.json").read_bytes()) for case in original.CASES}
        if any(row["status"]!="PASS_EXACT_NATIVE_WORK_AND_INDEPENDENT_FINANCE" for row in records.values()):
            raise ValueError("eight independently qualified cases required")
        common=[records[case]["financial"]["balances"] for case in ("STATIC","CALLBACK","PACKAGE")]
        if not common[0]==common[1]==common[2]:raise ValueError("shared monetary law mismatch")
        q.save(context.lane/"reconciliation.json",dict(status="PASS_EIGHT_CASES_NINE_ATTEMPTS_WITH_FAIL_RETAINED",
            qualified_cases=8,attempted_accounts=9,successful_accounts=6,qualified_expected_failures=2,
            original_raw_uncertified_attempts=1,optimizer_proposals=0,monetary_parity=True,
            case_result_hashes={case:q.digest((context if case=="RAW_REJECT" else PARENT).lane/
                "cases"/case/"result.json") for case in original.CASES}))
        return 0
    raise ValueError("unregistered raw custody worker")


if __name__=="__main__":
    context=Context()
    if sys.argv[1]=="worker":raise SystemExit(worker(context,sys.argv[2]))
    if sys.argv[1]=="seal":value=seal(context)
    else:
        original.ORDER=ORDER
        original.verify,original.resources,original.spent=verify,resources,spent
        from .native_work167_public_run import run
        from .domains166_signal import run_guarded
        value=run_guarded(lambda:run(context,sys.argv[1]))
    print(json.dumps(value,sort_keys=True),flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
