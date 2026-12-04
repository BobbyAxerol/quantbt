"""Owner-approved study guards; ordinary commands keep their 900s ceiling."""
import hashlib
import json


STUDY_SECONDS = {"carry-mode4": 43200, "carry-mode5": 14400,
                 "ta-mode4": 3600, "ta-mode5": 1800}


def validate_study_command(command, study_class, *, admission_revision=2):
    if type(admission_revision) is not int or admission_revision not in {2, 3}:
        raise ValueError("unregistered study admission revision")
    if len(command) < 9 or command[1:3] != ["-m", "tools.q121_runtime.wfo163_study"]:
        raise ValueError("registered study entrypoint required")
    recipe, mode = study_class.split("-")
    for key, expected in (("--recipe", recipe), ("--mode", mode)):
        if command.count(key) != 1 or command.index(key)+1 >= len(command):
            raise ValueError("unambiguous study recipe/mode required")
        if command[command.index(key)+1] != expected:
            raise ValueError("study command differs from its approved resource class")
    flags = command.count("--preserve-undefined-oos")
    if flags != int(admission_revision == 3 and study_class == "carry-mode4"):
        raise ValueError("undefined OOS policy must match the exact approved successor")


def study_policy(root, phase, study_class, *, admission_revision=2):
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
    if (type(admission_revision) is not int or admission_revision not in {2, 3}
            or admission_revision == 3 and study_class not in {"carry-mode4", "carry-mode5"}):
        raise ValueError("unregistered study admission revision/class")
    path = lane/f"final-study-admission-v{admission_revision}.json"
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
    maximum = STUDY_SECONDS[study_class]
    if admission_revision == 3:
        from .wfo163_oos_admit import prior_carry_run
        prior = prior_carry_run(root)
        if (admission.get("successor_policy") != "fresh_carry_undefined_oos_v1"
                or admission.get("prior_elapsed_seconds") != prior["prior_elapsed_seconds"]
                or admission.get("prior_study_wall_seconds") != prior["prior_study_wall_seconds"]):
            raise ValueError("Carry successor prior-work accounting differs")
        maximum = int(maximum-prior["prior_study_wall_seconds"].get(study_class, 0))
        if maximum <= 0:
            raise ValueError("Carry study-class budget exhausted")
    return dict(maximum_seconds=maximum,
        amendment_sha256=admission["owner_amendment_sha256"],
        source_pins=admission["source_pins"],
        admission_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), study_class=study_class)
