"""Application services used by the Streamlit teaching-pack interface."""

from __future__ import annotations

import io
import json
import shutil
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

from .builder import build_pack
from .cvat import export_cvat
from .validator import validate_pack


TRAINVAL_ASSET_TYPES = (
    ("blobs", "File blobs đầy đủ", "Toàn bộ sensor blobs của part"),
    ("keyframes", "Keyframe blobs", "Chỉ các keyframe của part"),
    ("lidar", "LiDAR blobs", "Chỉ point cloud LiDAR của part"),
    ("radar", "Radar blobs", "Chỉ dữ liệu radar của part"),
    ("camera", "Camera blobs", "Chỉ ảnh camera của part"),
)


def discover_trainval_parts(dataroot: Path) -> List[Dict[str, Any]]:
    """Build the 10-part Trainval asset catalogue and detect local downloads."""
    dataroot = Path(dataroot).expanduser().resolve()
    search_roots = (dataroot, dataroot.parent)
    parts: List[Dict[str, Any]] = []
    for part_number in range(1, 11):
        assets = []
        for asset_type, label, description in TRAINVAL_ASSET_TYPES:
            filename = f"v1.0-trainval{part_number:02d}_{asset_type}.tgz"
            archive_path = next(
                (root / filename for root in search_roots if (root / filename).is_file()),
                None,
            )
            marker_name = f".{filename[:-4]}.txt"
            marker_path = next(
                (root / marker_name for root in search_roots if (root / marker_name).is_file()),
                None,
            )
            assets.append(
                {
                    "type": asset_type,
                    "label": label,
                    "description": description,
                    "filename": filename,
                    "downloaded": archive_path is not None or marker_path is not None,
                    "extracted": marker_path is not None,
                    "archive_path": str(archive_path) if archive_path else None,
                    "archive_size_bytes": archive_path.stat().st_size if archive_path else 0,
                }
            )
        parts.append(
            {
                "number": part_number,
                "scene_count": 85,
                "assets": assets,
                "downloaded_count": sum(asset["downloaded"] for asset in assets),
            }
        )
    return parts


def discover_nuscenes_datasets(dataroot: Path) -> Dict[str, Dict[str, Any]]:
    """Inspect available nuScenes metadata versions without loading point clouds."""
    dataroot = Path(dataroot).expanduser().resolve()
    if not dataroot.is_dir():
        raise FileNotFoundError(f"Không tìm thấy thư mục dữ liệu: {dataroot}")
    versions: Dict[str, Dict[str, Any]] = {}
    for table_dir in sorted(path for path in dataroot.glob("v1.0-*") if path.is_dir()):
        scene_path = table_dir / "scene.json"
        sample_path = table_dir / "sample.json"
        annotation_path = table_dir / "sample_annotation.json"
        if not scene_path.is_file() or not sample_path.is_file():
            continue
        scenes = json.loads(scene_path.read_text(encoding="utf-8"))
        samples = json.loads(sample_path.read_text(encoding="utf-8"))
        annotations = (
            json.loads(annotation_path.read_text(encoding="utf-8"))
            if annotation_path.is_file()
            else []
        )
        samples_per_scene: Dict[str, int] = {}
        sample_to_scene: Dict[str, str] = {}
        for sample in samples:
            token = str(sample["scene_token"])
            samples_per_scene[token] = samples_per_scene.get(token, 0) + 1
            sample_to_scene[str(sample["token"])] = token

        available_per_scene: Dict[str, int] = {}
        sample_data_path = table_dir / "sample_data.json"
        calibrated_path = table_dir / "calibrated_sensor.json"
        sensor_path = table_dir / "sensor.json"
        if sample_data_path.is_file() and calibrated_path.is_file() and sensor_path.is_file():
            sample_data = json.loads(sample_data_path.read_text(encoding="utf-8"))
            calibrated = json.loads(calibrated_path.read_text(encoding="utf-8"))
            sensors = json.loads(sensor_path.read_text(encoding="utf-8"))
            calibrated_to_sensor = {
                str(row["token"]): str(row["sensor_token"]) for row in calibrated
            }
            sensor_channels = {
                str(row["token"]): str(row["channel"]) for row in sensors
            }
            for row in sample_data:
                if not row.get("is_key_frame"):
                    continue
                sensor_token = calibrated_to_sensor.get(str(row["calibrated_sensor_token"]))
                if sensor_channels.get(sensor_token) != "LIDAR_TOP":
                    continue
                if not (dataroot / str(row["filename"])).is_file():
                    continue
                scene_token = sample_to_scene.get(str(row["sample_token"]))
                if scene_token:
                    available_per_scene[scene_token] = available_per_scene.get(scene_token, 0) + 1
        scene_options = [
            {
                "name": str(scene["name"]),
                "token": str(scene["token"]),
                "sample_count": samples_per_scene.get(str(scene["token"]), 0),
                "available_lidar_count": available_per_scene.get(str(scene["token"]), 0),
                "is_ready": (
                    samples_per_scene.get(str(scene["token"]), 0) > 0
                    and available_per_scene.get(str(scene["token"]), 0)
                    == samples_per_scene.get(str(scene["token"]), 0)
                ),
            }
            for scene in scenes
        ]
        available_lidar_count = sum(available_per_scene.values())
        versions[table_dir.name] = {
            "version": table_dir.name,
            "scene_count": len(scenes),
            "sample_count": len(samples),
            "annotation_count": len(annotations),
            "has_ground_truth": bool(annotations),
            "available_lidar_count": available_lidar_count,
            "ready_scene_count": sum(scene["is_ready"] for scene in scene_options),
            "scenes": scene_options,
        }
    if not versions:
        raise FileNotFoundError("Không tìm thấy metadata v1.0-* hợp lệ trong thư mục đã chọn")
    return versions


def _zip_teacher_pack(pack_dir: Path, destination: Path) -> None:
    """Create a portable teacher archive without exposing it to the student ZIP."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        archive.write(pack_dir / "metadata.json", "metadata.json")
        for path in sorted((pack_dir / "teacher").rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(pack_dir).as_posix())


def create_teaching_run(
    dataroot: Path,
    runs_dir: Path,
    *,
    version: str = "v1.0-mini",
    max_samples: int = 80,
    seed: int = 43,
    job_count: int = 5,
    scene_names: Optional[List[str]] = None,
    selection_mode: str = "random",
) -> Dict[str, Any]:
    """Build, validate and package one isolated web-app conversion run."""
    dataroot = Path(dataroot).expanduser().resolve()
    runs_dir = Path(runs_dir).expanduser().resolve()
    if not (dataroot / version).is_dir():
        raise FileNotFoundError(f"Không tìm thấy {dataroot / version}")
    if max_samples < 1:
        raise ValueError("Số frame phải lớn hơn 0")
    if job_count < 1 or job_count > max_samples:
        raise ValueError("Số job phải nằm trong khoảng 1 đến số frame")
    if selection_mode not in {
        "random",
        "sequential",
        "smart_easy",
        "smart_medium",
        "smart_hard",
    }:
        raise ValueError("Kiểu lấy frame không hợp lệ")

    run_id = f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid4().hex[:6]}"
    run_dir = runs_dir / run_id
    pack_dir = run_dir / "pack"
    artifacts_dir = run_dir / "downloads"
    artifacts_dir.mkdir(parents=True, exist_ok=False)

    config = {
        "dataroot": str(dataroot),
        "version": version,
        "output": str(pack_dir),
        "scene_names": list(scene_names or []),
        "max_samples": max_samples,
        "seed": seed,
        "selection_mode": selection_mode,
        # A web-generated run must remain valid after the source dataset is moved.
        "asset_mode": "copy",
    }
    metadata = build_pack(config)
    validation = validate_pack(pack_dir)
    if not validation["ok"]:
        raise RuntimeError("Teaching pack không hợp lệ: " + "; ".join(validation["errors"]))

    student_zip = artifacts_dir / "m43-student-cvat.zip"
    cvat = export_cvat(pack_dir, student_zip, job_count=job_count)
    teacher_zip = artifacts_dir / "m43-teacher-pack.zip"
    _zip_teacher_pack(pack_dir, teacher_zip)

    report = {
        "run_id": run_id,
        "run_dir": str(run_dir),
        "pack_dir": str(pack_dir),
        "student_zip": str(student_zip),
        "teacher_zip": str(teacher_zip),
        "labels_json": cvat["labels"],
        "assignments_csv": cvat["assignments"],
        "metadata": metadata,
        "validation": validation,
        "cvat": cvat,
    }
    (artifacts_dir / "conversion-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    report["report_json"] = str(artifacts_dir / "conversion-report.json")
    return report


def extract_submission_zip(payload: bytes, destination: Path) -> Path:
    """Safely extract the JSON files accepted by the baseline scorer."""
    destination = Path(destination).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    seen = set()
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        members = [entry for entry in archive.infolist() if not entry.is_dir()]
        if not members:
            raise ValueError("ZIP bài nộp không chứa file")
        for entry in members:
            source_name = Path(entry.filename)
            if source_name.suffix.lower() != ".json":
                continue
            filename = source_name.name
            if filename in seen:
                raise ValueError(f"Trùng tên file trong ZIP: {filename}")
            seen.add(filename)
            target = destination / filename
            with archive.open(entry) as source, target.open("wb") as output:
                shutil.copyfileobj(source, output)
    if not seen:
        raise ValueError("ZIP bài nộp không có file JSON")
    return destination
