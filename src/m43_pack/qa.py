"""Frame-level quality assurance helpers for Teacher Pack cuboids."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List

import numpy as np


BOX_EDGES = (
    (0, 1), (1, 2), (2, 3), (3, 0),
    (4, 5), (5, 6), (6, 7), (7, 4),
    (0, 4), (1, 5), (2, 6), (3, 7),
)


def _read_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_lidar_points(path: Path) -> np.ndarray:
    """Load a nuScenes five-channel float32 LiDAR file."""
    values = np.fromfile(Path(path), dtype=np.float32)
    if values.size % 5:
        raise ValueError(f"LiDAR file does not contain five float32 fields: {path}")
    return values.reshape((-1, 5))


def cuboid_corners(box: Dict[str, Any]) -> np.ndarray:
    """Return the eight yaw-oriented cuboid corners in LIDAR_TOP coordinates."""
    center = np.asarray(box["center_xyz_m"], dtype=float)
    width, length, height = (float(v) for v in box["size_wlh_m"])
    yaw = float(box["yaw_rad"])
    local = np.asarray(
        [
            [-length / 2, -width / 2, -height / 2],
            [length / 2, -width / 2, -height / 2],
            [length / 2, width / 2, -height / 2],
            [-length / 2, width / 2, -height / 2],
            [-length / 2, -width / 2, height / 2],
            [length / 2, -width / 2, height / 2],
            [length / 2, width / 2, height / 2],
            [-length / 2, width / 2, height / 2],
        ]
    )
    rotation = np.asarray(
        [[math.cos(yaw), -math.sin(yaw), 0.0],
         [math.sin(yaw), math.cos(yaw), 0.0],
         [0.0, 0.0, 1.0]]
    )
    return local @ rotation.T + center


def count_points_in_cuboid(points: np.ndarray, box: Dict[str, Any]) -> int:
    """Count XYZ points inside a cuboid using its center, W/L/H and yaw."""
    if points.size == 0:
        return 0
    center = np.asarray(box["center_xyz_m"], dtype=float)
    width, length, height = (float(v) for v in box["size_wlh_m"])
    yaw = float(box["yaw_rad"])
    delta = points[:, :3] - center
    cos_yaw, sin_yaw = math.cos(yaw), math.sin(yaw)
    local_x = cos_yaw * delta[:, 0] + sin_yaw * delta[:, 1]
    local_y = -sin_yaw * delta[:, 0] + cos_yaw * delta[:, 1]
    inside = (
        (np.abs(local_x) <= length / 2)
        & (np.abs(local_y) <= width / 2)
        & (np.abs(delta[:, 2]) <= height / 2)
    )
    return int(np.count_nonzero(inside))


def score_box_difficulty(box_result: Dict[str, Any]) -> Dict[str, Any]:
    """Estimate annotation difficulty and assign a deterministic review priority.

    The score is intentionally explainable: distance, sparse point support, tiny
    geometry, metadata drift and QA failures each contribute a visible amount.
    """
    score = 0
    signals: List[str] = []
    center = box_result.get("center_xyz_m", [])
    size = box_result.get("size_wlh_m", [])
    try:
        distance = math.hypot(float(center[0]), float(center[1])) if len(center) >= 2 else 0.0
    except (TypeError, ValueError):
        distance = 0.0
    try:
        volume = math.prod(float(value) for value in size) if len(size) == 3 else 0.0
    except (TypeError, ValueError):
        volume = 0.0
    computed_points = int(box_result.get("computed_points", 0) or 0)
    source_points = int(box_result.get("source_points", 0) or 0)
    status = box_result.get("status", "Đạt")

    if status == "Lỗi":
        score += 70
        signals.append("hình học không hợp lệ")
    elif status == "Cần xem":
        score += 45
        signals.append("QA tự động yêu cầu kiểm tra")

    if computed_points == 0:
        score += 35
        signals.append("không có điểm LiDAR trong cuboid")
    elif computed_points < 10:
        score += 25
        signals.append("LiDAR point support rất thưa")
    elif computed_points < 30:
        score += 12
        signals.append("LiDAR point support thưa")

    if distance > 30:
        score += 25
        signals.append("vật thể ở xa hơn 30 m")
    elif distance > 15:
        score += 12
        signals.append("vật thể ở xa hơn 15 m")

    if 0 < volume < 0.5:
        score += 15
        signals.append("thể tích cuboid rất nhỏ")
    elif 0 < volume < 1.0:
        score += 8
        signals.append("cuboid kích thước nhỏ")

    if source_points > 0:
        drift_ratio = abs(computed_points - source_points) / source_points
        if drift_ratio > 0.65:
            score += 20
            signals.append("point support lệch metadata trên 65%")
        elif drift_ratio > 0.25:
            score += 8
            signals.append("point support lệch metadata trên 25%")

    score = min(score, 100)
    if score >= 75:
        level = "Rất cao"
    elif score >= 50:
        level = "Cao"
    elif score >= 25:
        level = "Trung bình"
    else:
        level = "Thấp"

    if status == "Lỗi":
        priority = "P0"
        action = "Sửa geometry trước khi phát hành"
    elif status == "Cần xem":
        priority = "P1"
        action = "Reviewer kiểm tra trực quan ngay"
    elif score >= 25:
        priority = "P2"
        action = "Đối chiếu point cloud và camera"
    else:
        priority = "P3"
        action = "Có thể duyệt theo sampling"

    return {
        "difficulty_score": score,
        "difficulty_level": level,
        "review_priority": priority,
        "distance_m": distance,
        "volume_m3": volume,
        "difficulty_reason": "; ".join(signals) if signals else "Tín hiệu ổn định",
        "recommended_action": action,
    }


def inspect_box(points: np.ndarray, box: Dict[str, Any]) -> Dict[str, Any]:
    """Return geometry and point-support QA signals for one box."""
    reasons: List[str] = []
    center = box.get("center_xyz_m", [])
    size = box.get("size_wlh_m", [])
    quat = box.get("rotation_wxyz", [])
    try:
        finite = all(math.isfinite(float(v)) for values in (center, size, quat) for v in values)
        finite = finite and math.isfinite(float(box.get("yaw_rad")))
    except (TypeError, ValueError):
        finite = False
    geometry_ok = len(center) == 3 and len(size) == 3 and len(quat) == 4 and finite
    geometry_ok = geometry_ok and all(float(value) > 0 for value in size)
    quat_norm = math.sqrt(sum(float(value) ** 2 for value in quat)) if len(quat) == 4 else 0.0
    geometry_ok = geometry_ok and abs(quat_norm - 1.0) < 1e-3
    if not geometry_ok:
        reasons.append("Hình học không hợp lệ")
        computed_points = 0
    else:
        computed_points = count_points_in_cuboid(points, box)
    source_points = int(box.get("num_lidar_pts", 0) or 0)
    if geometry_ok and computed_points == 0:
        reasons.append("Cuboid không ôm điểm LiDAR")
    difference = abs(computed_points - source_points)
    if geometry_ok and source_points > 0 and difference > max(5, round(source_points * 0.65)):
        reasons.append("Số điểm lệch metadata")
    status = "Đạt" if not reasons else ("Lỗi" if not geometry_ok else "Cần xem")
    result = {
        "annotation_token": box.get("annotation_token", ""),
        "teaching_class": box.get("teaching_class", box.get("category", "unknown")),
        "center_xyz_m": center,
        "size_wlh_m": size,
        "yaw_rad": box.get("yaw_rad"),
        "source_points": source_points,
        "computed_points": computed_points,
        "geometry_ok": geometry_ok,
        "status": status,
        "reason": "; ".join(reasons) if reasons else "Geometry và point support hợp lệ",
    }
    result.update(score_box_difficulty(result))
    return result


def inspect_teacher_frame(teacher_dir: Path, sample_token: str) -> Dict[str, Any]:
    """Load one Teacher Pack frame and compute its QA summary."""
    teacher_dir = Path(teacher_dir).resolve()
    manifest = _read_json(teacher_dir / "manifest.json")
    sample = next(
        (row for row in manifest.get("samples", []) if row.get("sample_token") == sample_token),
        None,
    )
    if sample is None:
        raise ValueError(f"Sample token is not present in Teacher Pack: {sample_token}")
    label = _read_json(teacher_dir / sample["label_file"])
    lidar_path = teacher_dir.parent / "student" / sample["lidar_file"]
    points = load_lidar_points(lidar_path)
    box_results = [inspect_box(points, box) for box in label.get("boxes", [])]
    passed = sum(row["status"] == "Đạt" for row in box_results)
    review = sum(row["status"] == "Cần xem" for row in box_results)
    failed = sum(row["status"] == "Lỗi" for row in box_results)
    total = len(box_results)
    return {
        "sample": sample,
        "label": label,
        "points": points,
        "boxes": label.get("boxes", []),
        "box_results": box_results,
        "point_count": int(points.shape[0]),
        "box_count": total,
        "passed_count": passed,
        "review_count": review,
        "failed_count": failed,
        "camera_count": len(sample.get("cameras", [])),
        "health_score": passed / total if total else 1.0,
    }


def teacher_samples(teacher_dir: Path) -> List[Dict[str, Any]]:
    """Return the ordered sample rows available in a Teacher Pack."""
    return _read_json(Path(teacher_dir) / "manifest.json").get("samples", [])


def inspect_teacher_pack(teacher_dir: Path) -> Dict[str, Any]:
    """Inspect every frame and return a pack-level QA release summary."""
    teacher_dir = Path(teacher_dir).resolve()
    frames = []
    box_insights = []
    for frame_index, sample in enumerate(teacher_samples(teacher_dir), start=1):
        result = inspect_teacher_frame(teacher_dir, sample["sample_token"])
        frame_scores = [row["difficulty_score"] for row in result["box_results"]]
        frames.append(
            {
                "sample_token": sample["sample_token"],
                "point_count": result["point_count"],
                "box_count": result["box_count"],
                "passed_count": result["passed_count"],
                "review_count": result["review_count"],
                "failed_count": result["failed_count"],
                "health_score": result["health_score"],
                "camera_count": result["camera_count"],
                "average_difficulty": sum(frame_scores) / len(frame_scores) if frame_scores else 0.0,
                "max_difficulty": max(frame_scores, default=0),
            }
        )
        for box_index, row in enumerate(result["box_results"], start=1):
            box_insights.append(
                {
                    "frame": frame_index,
                    "sample_token": sample["sample_token"],
                    "box": box_index,
                    "annotation_token": row["annotation_token"],
                    "teaching_class": row["teaching_class"],
                    "status": row["status"],
                    "priority": row["review_priority"],
                    "difficulty_score": row["difficulty_score"],
                    "difficulty_level": row["difficulty_level"],
                    "distance_m": row["distance_m"],
                    "computed_points": row["computed_points"],
                    "reason": row["difficulty_reason"],
                    "recommended_action": row["recommended_action"],
                }
            )
    box_count = sum(frame["box_count"] for frame in frames)
    passed_count = sum(frame["passed_count"] for frame in frames)
    review_count = sum(frame["review_count"] for frame in frames)
    failed_count = sum(frame["failed_count"] for frame in frames)
    review_queue = sorted(
        (row for row in box_insights if row["priority"] != "P3"),
        key=lambda row: (int(row["priority"][1:]), -row["difficulty_score"], row["frame"]),
    )
    average_difficulty = (
        sum(row["difficulty_score"] for row in box_insights) / len(box_insights)
        if box_insights else 0.0
    )
    return {
        "frame_count": len(frames),
        "point_count": sum(frame["point_count"] for frame in frames),
        "box_count": box_count,
        "passed_count": passed_count,
        "review_count": review_count,
        "failed_count": failed_count,
        "health_score": passed_count / box_count if box_count else 1.0,
        "release_ready": review_count == 0 and failed_count == 0,
        "frames": frames,
        "average_difficulty": average_difficulty,
        "review_queue": review_queue,
        "box_insights": box_insights,
    }
