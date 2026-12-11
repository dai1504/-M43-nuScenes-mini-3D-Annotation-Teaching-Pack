"""Structural and fidelity validation for a generated teaching pack."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any, Dict, List


REQUIRED_BOX_FIELDS = {
    "annotation_token",
    "instance_token",
    "category",
    "teaching_class",
    "center_xyz_m",
    "size_wlh_m",
    "rotation_wxyz",
    "yaw_rad",
}


def _load(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _asset_path(root: Path, value: str) -> Path:
    """Keep manifest paths inside the pack while allowing generated file symlinks."""
    relative = Path(value)
    if relative.is_absolute() or ".." in relative.parts or not relative.parts:
        raise ValueError("invalid relative asset path")
    candidate = root / relative
    if not candidate.parent.resolve().is_relative_to(root.resolve()):
        raise ValueError("asset directory escapes the pack")
    return candidate


def validate_pack(pack_dir: Path) -> Dict[str, Any]:
    pack_dir = Path(pack_dir).resolve()
    errors: List[str] = []
    student_manifest_path = pack_dir / "student" / "manifest.json"
    teacher_manifest_path = pack_dir / "teacher" / "manifest.json"
    for path in (student_manifest_path, teacher_manifest_path, pack_dir / "metadata.json"):
        if not path.is_file():
            errors.append(f"missing {path.relative_to(pack_dir)}")
    if errors:
        return {"ok": False, "import_success": 0.0, "gt_fidelity": 0.0, "errors": errors}

    student = _load(student_manifest_path)["samples"]
    teacher = _load(teacher_manifest_path)["samples"]
    teacher_by_token = {row["sample_token"]: row for row in teacher}
    valid_assets = 0
    valid_camera_assets = 0
    total_camera_assets = 0
    valid_boxes = 0
    total_boxes = 0
    for row in student:
        token = row["sample_token"]
        teacher_row = teacher_by_token.get(token)
        if not teacher_row:
            errors.append(f"sample {token}: missing teacher row")
            continue
        try:
            asset = _asset_path(pack_dir / "student", row["lidar_file"])
        except (TypeError, ValueError):
            errors.append(f"sample {token}: invalid lidar asset path")
            asset = None
        if asset is not None:
            if not asset.is_file():
                errors.append(f"sample {token}: missing lidar asset")
            elif _sha256(asset) != row["lidar_sha256"]:
                errors.append(f"sample {token}: lidar checksum mismatch")
            else:
                valid_assets += 1
        for camera in row.get("cameras", []):
            total_camera_assets += 1
            try:
                camera_asset = _asset_path(pack_dir / "student", camera["file"])
            except (TypeError, ValueError):
                errors.append(f"sample {token}: invalid camera asset path")
                continue
            if not camera_asset.is_file():
                errors.append(
                    f"sample {token}: missing camera asset {camera.get('channel', '?')}"
                )
            elif _sha256(camera_asset) != camera["sha256"]:
                errors.append(
                    f"sample {token}: camera checksum mismatch {camera.get('channel', '?')}"
                )
            else:
                valid_camera_assets += 1
        try:
            label_path = _asset_path(pack_dir / "teacher", teacher_row["label_file"])
        except (TypeError, ValueError):
            errors.append(f"sample {token}: invalid teacher label path")
            continue
        if not label_path.is_file():
            errors.append(f"sample {token}: missing teacher label")
            continue
        label = _load(label_path)
        if label.get("sample_token") != token or label.get("coordinate_frame") != "LIDAR_TOP":
            errors.append(f"sample {token}: invalid label header")
        for box in label.get("boxes", []):
            total_boxes += 1
            fields_ok = REQUIRED_BOX_FIELDS.issubset(box)
            vectors_ok = all(
                len(box.get(field, [])) == length
                for field, length in (("center_xyz_m", 3), ("size_wlh_m", 3), ("rotation_wxyz", 4))
            )
            finite = all(
                math.isfinite(float(value))
                for field in ("center_xyz_m", "size_wlh_m", "rotation_wxyz")
                for value in box.get(field, [])
            )
            positive_size = all(float(value) > 0 for value in box.get("size_wlh_m", []))
            quat = box.get("rotation_wxyz", [])
            norm_ok = len(quat) == 4 and abs(
                math.sqrt(sum(float(v) ** 2 for v in quat)) - 1.0
            ) < 1e-6
            if fields_ok and vectors_ok and finite and positive_size and norm_ok:
                valid_boxes += 1
            else:
                errors.append(f"sample {token}: malformed box {box.get('annotation_token', '?')}")

    import_success = valid_assets / len(student) if student else 0.0
    if total_boxes == 0:
        errors.append("pack contains no ground-truth cuboids")
    gt_fidelity = valid_boxes / total_boxes if total_boxes else 0.0
    return {
        "ok": not errors and import_success == 1.0 and gt_fidelity == 1.0,
        "sample_count": len(student),
        "box_count": total_boxes,
        "camera_asset_count": total_camera_assets,
        "valid_camera_asset_count": valid_camera_assets,
        "import_success": import_success,
        "gt_fidelity": gt_fidelity,
        "errors": errors,
    }

