"""Owner-approved study guards; ordinary commands keep their 900s ceiling."""
import hashlib
import json


STUDY_SECONDS = {"carry-mode4": 43200, "carry-mode5": 14400,
                 "ta-mode4": 3600, "ta-mode5": 1800}


def validate_study_command(command, study_class):
    if len(command) < 9 or command[1:3] != ["-m", "tools.q121_runtime.wfo163_study"]:
        raise ValueError("registered study entrypoint required")
    recipe, mode = study_class.split("-")
    for key, expected in (("--recipe", recipe), ("--mode", mode)):
        if command.count(key) != 1 or command.index(key)+1 >= len(command):
            raise ValueError("unambiguous study recipe/mode required")
        if command[command.index(key)+1] != expected:
            raise ValueError("study command differs from its approved resource class")


def study_policy(root, phase, study_class):
    if phase != "q121-16-3" or study_class not in STUDY_SECONDS:
        raise ValueError("unregistered long-study class")
    lane = root/".maturin/q121-16-3/attempt-001"
    amendment = root/"docs/upgrades/q121-16-3/study_resource_amendment.json"
    policy = json.loads(amendment.read_text())
    if (policy["status"] != "OWNER_APPROVED_CONDITIONAL_ON_ADMISSION"
            or policy["study_wall_seconds"] != STUDY_SECONDS
            or policy["queue_wall_seconds"] != 64800 or policy["retained_bytes"] != 128*1024**2
            or policy["financial_workers"] != 1 or policy["numeric_threads"] != 1):
        raise ValueError("approved study budget changed")
    path = lane/"final-study-admission-v1.json"
    admission = json.loads(path.read_text())
    if (admission["status"] != "ADMITTED_LOCAL_Q121163_ONLY"
            or admission["owner_amendment_sha256"] != hashlib.sha256(amendment.read_bytes()).hexdigest()):
        raise ValueError("long study has no bound owner/admission receipt")
    for name, expected in admission["input_sha256"].items():
        source = root/name
        if source.is_symlink() or not source.resolve().is_relative_to(root) or not source.is_file():
            raise ValueError("unsafe admission dependency")
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError("study admission dependency changed")
    return dict(maximum_seconds=STUDY_SECONDS[study_class],
        amendment_sha256=admission["owner_amendment_sha256"],
        source_pins=admission["source_pins"],
        admission_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), study_class=study_class)
