"""Explainable smart-frame selection for 3D annotation lessons."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, Iterable, List


LEVEL_TARGETS = {"Dễ": 20.0, "Trung bình": 50.0, "Khó": 82.0}


def score_frame_difficulty(boxes: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    """Score a frame from diversity, density, visibility and distance signals."""
    rows = list(boxes)
    object_count = len(rows)
    classes = {str(row.get("teaching_class", "other")) for row in rows}
    low_visibility = sum(str(row.get("visibility_token", "4")) in {"1", "2"} for row in rows)
    sparse = sum(int(row.get("num_lidar_pts", 0) or 0) < 20 for row in rows)
    far = 0
    for row in rows:
        center = row.get("center_xyz_m", [0, 0, 0])
        if len(center) >= 2 and math.hypot(float(center[0]), float(center[1])) > 25:
            far += 1

    denominator = max(1, object_count)
    object_score = min(30.0, object_count * 3.0)
    diversity_score = min(25.0, len(classes) * 5.0)
    occlusion_score = low_visibility / denominator * 25.0
    sparse_score = sparse / denominator * 12.0
    distance_score = far / denominator * 8.0
    score = round(
        min(100.0, object_score + diversity_score + occlusion_score + sparse_score + distance_score),
        1,
    )
    level = "Dễ" if score < 35 else ("Trung bình" if score < 65 else "Khó")
    signals = []
    if object_count >= 8:
        signals.append("nhiều vật thể")
    if len(classes) >= 5:
        signals.append("đa dạng lớp")
    if low_visibility:
        signals.append(f"{low_visibility} vật thể bị che khuất")
    if sparse:
        signals.append(f"{sparse} cuboid ít điểm LiDAR")
    if far:
        signals.append(f"{far} vật thể ở xa")
    if not signals:
        signals.append("cảnh rõ, mật độ ổn định")
    return {
        "difficulty_score": score,
        "difficulty_level": level,
        "object_count": object_count,
        "class_count": len(classes),
        "occluded_count": low_visibility,
        "sparse_count": sparse,
        "far_count": far,
        "reason": "; ".join(signals),
    }


def rank_teacher_frames(teacher_dir: Path) -> List[Dict[str, Any]]:
    """Return ordered, explainable difficulty rows for a Teacher Pack."""
    teacher_dir = Path(teacher_dir).resolve()
    manifest = json.loads((teacher_dir / "manifest.json").read_text(encoding="utf-8"))
    ranked = []
    for frame_index, sample in enumerate(manifest.get("samples", [])):
        label = json.loads((teacher_dir / sample["label_file"]).read_text(encoding="utf-8"))
        row = score_frame_difficulty(label.get("boxes", []))
        ranked.append(
            {
                "frame_index": frame_index,
                "sample_token": sample["sample_token"],
                "timestamp_us": int(sample.get("timestamp_us", 0)),
                **row,
            }
        )
    return ranked


def select_curriculum_frames(
    teacher_dir: Path, level: str, count: int
) -> List[Dict[str, Any]]:
    """Select frames nearest an Easy/Medium/Hard target with deterministic ties."""
    if level not in LEVEL_TARGETS:
        raise ValueError(f"Mức độ không hợp lệ: {level}")
    if count < 1:
        raise ValueError("Số frame phải lớn hơn 0")
    target = LEVEL_TARGETS[level]
    rows = rank_teacher_frames(teacher_dir)
    rows.sort(
        key=lambda row: (
            abs(float(row["difficulty_score"]) - target),
            -int(row["class_count"]),
            -int(row["object_count"]),
            int(row["frame_index"]),
        )
    )
    selected = rows[: min(count, len(rows))]
    selected.sort(key=lambda row: int(row["frame_index"]))
    return selected
