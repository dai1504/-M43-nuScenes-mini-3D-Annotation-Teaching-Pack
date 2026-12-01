"""Create deterministic, imperfect five-member annotation submissions."""

from __future__ import annotations

import csv
import json
import random
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict, List

from .cvat import CVAT_LABELS
from .scorer import score_submission


PROFILES = {
    "TV1": {"miss": 0.04, "class": 0.02, "center": 0.18, "size": 0.10, "yaw": 0.06},
    "TV2": {"miss": 0.07, "class": 0.03, "center": 0.25, "size": 0.14, "yaw": 0.09},
    "TV3": {"miss": 0.10, "class": 0.04, "center": 0.32, "size": 0.18, "yaw": 0.12},
    "TV4": {"miss": 0.13, "class": 0.06, "center": 0.40, "size": 0.22, "yaw": 0.16},
    "TV5": {"miss": 0.16, "class": 0.08, "center": 0.50, "size": 0.28, "yaw": 0.20},
}


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _perturb_box(
    source: Dict[str, Any], profile: Dict[str, float], randomizer: random.Random
) -> Dict[str, Any]:
    box = deepcopy(source)
    box["center_xyz_m"] = [
        float(value) + randomizer.gauss(0.0, profile["center"])
        for value in source["center_xyz_m"]
    ]
    box["size_wlh_m"] = [
        max(0.05, float(value) + randomizer.gauss(0.0, profile["size"]))
        for value in source["size_wlh_m"]
    ]
    box["yaw_rad"] = float(source["yaw_rad"]) + randomizer.gauss(0.0, profile["yaw"])
    if randomizer.random() < profile["class"]:
        alternatives = [name for name in CVAT_LABELS if name != box["teaching_class"]]
        box["teaching_class"] = randomizer.choice(alternatives)
    box.pop("annotation_token", None)
    box.pop("instance_token", None)
    return box


def simulate_jobs(
    teacher_dir: Path, assignments_path: Path, output_dir: Path, seed: int = 43
) -> Dict[str, Any]:
    teacher_dir = Path(teacher_dir).resolve()
    assignments_path = Path(assignments_path).resolve()
    output_dir = Path(output_dir).resolve()
    submission_dir = output_dir / "submission"
    assignments: List[Dict[str, str]] = list(
        csv.DictReader(assignments_path.open(encoding="utf-8"))
    )
    teacher_manifest = json.loads((teacher_dir / "manifest.json").read_text(encoding="utf-8"))
    teacher_rows = {row["sample_token"]: row for row in teacher_manifest["samples"]}
    member_tokens: Dict[str, set[str]] = {member: set() for member in PROFILES}
    randomizer = random.Random(seed)

    for assignment in assignments:
        member = assignment["member"]
        token = assignment["sample_token"]
        profile = PROFILES[member]
        member_tokens[member].add(token)
        teacher_row = teacher_rows[token]
        truth = json.loads((teacher_dir / teacher_row["label_file"]).read_text(encoding="utf-8"))
        predictions = []
        for truth_box in truth.get("boxes", []):
            if randomizer.random() < profile["miss"]:
                continue
            predictions.append(_perturb_box(truth_box, profile, randomizer))
        _write_json(
            submission_dir / f"{token}.json",
            {"sample_token": token, "coordinate_frame": "LIDAR_TOP", "boxes": predictions},
        )

    member_reports = {}
    for member, tokens in member_tokens.items():
        member_reports[member] = score_submission(
            teacher_dir, submission_dir, center_threshold_m=2.0, sample_tokens=tokens
        )
    overall = score_submission(teacher_dir, submission_dir, center_threshold_m=2.0)
    report = {
        "simulation": "deterministic imperfect annotation",
        "seed": seed,
        "profiles": PROFILES,
        "members": member_reports,
        "overall": overall,
    }
    _write_json(output_dir / "simulation-report.json", report)
    with (output_dir / "member-summary.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=(
                "member",
                "precision",
                "recall",
                "center_mae_m",
                "size_mae_m",
                "yaw_mae_rad",
                "tp",
                "fp",
                "fn",
            ),
        )
        writer.writeheader()
        for member, member_report in member_reports.items():
            writer.writerow(
                {
                    "member": member,
                    "precision": member_report["precision"],
                    "recall": member_report["recall"],
                    "center_mae_m": member_report["center_mae_m"],
                    "size_mae_m": member_report["size_mae_m"],
                    "yaw_mae_rad": member_report["yaw_mae_rad"],
                    "tp": member_report["true_positives"],
                    "fp": member_report["false_positives"],
                    "fn": member_report["false_negatives"],
                }
            )
    return report

