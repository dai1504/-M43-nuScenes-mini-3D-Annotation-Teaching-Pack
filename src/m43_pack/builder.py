"""Build student and teacher artifacts from nuScenes-mini keyframes."""

from __future__ import annotations

import hashlib
import json
import os
import random
import shutil
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

from .curriculum import LEVEL_TARGETS, score_frame_difficulty
from .geometry import global_box_to_sensor, sensor_to_sensor_extrinsic, yaw_from_quaternion
from .nuscenes import CAMERA_CHANNELS, NuScenesTables


FORMAT_VERSION = "m43-teaching-pack/v1"


def teaching_class(category: str) -> str:
    """Map the fine nuScenes taxonomy to a compact classroom label set."""
    exact = {
        "vehicle.car": "car",
        "vehicle.truck": "truck",
        "vehicle.trailer": "trailer",
        "vehicle.construction": "construction_vehicle",
        "vehicle.motorcycle": "motorcycle",
        "vehicle.bicycle": "bicycle",
        "movable_object.trafficcone": "traffic_cone",
        "movable_object.barrier": "barrier",
    }
    if category.startswith("vehicle.bus."):
        return "bus"
    if category.startswith("human.pedestrian."):
        return "pedestrian"
    return exact.get(category, "other")


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _materialize(source: Path, destination: Path, mode: str) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() or destination.is_symlink():
        destination.unlink()
    if mode == "copy":
        shutil.copy2(source, destination)
    elif mode == "symlink":
        destination.symlink_to(os.path.relpath(source, destination.parent))
    else:
        raise ValueError("asset_mode must be 'copy' or 'symlink'")


def _select_samples(
    db: NuScenesTables,
    scene_names: List[str],
    max_samples: int,
    seed: int,
    selection_mode: str = "random",
) -> List[Dict[str, Any]]:
    allowed_scene_tokens = {
        scene["token"]
        for scene in db.records("scene")
        if not scene_names or scene["name"] in scene_names
    }
    if scene_names:
        known = {scene["name"] for scene in db.records("scene")}
        missing = sorted(set(scene_names) - known)
        if missing:
            raise ValueError(f"unknown scene name(s): {', '.join(missing)}")
    samples = [s for s in db.records("sample") if s["scene_token"] in allowed_scene_tokens]
    samples.sort(key=lambda item: (item["scene_token"], item["timestamp"], item["token"]))
    allowed_modes = {"random", "sequential", "smart_easy", "smart_medium", "smart_hard"}
    if selection_mode not in allowed_modes:
        raise ValueError(f"selection_mode must be one of: {', '.join(sorted(allowed_modes))}")
    if max_samples > 0 and len(samples) > max_samples:
        if selection_mode == "sequential":
            samples = samples[:max_samples]
        elif selection_mode.startswith("smart_"):
            level = {
                "smart_easy": "Dễ",
                "smart_medium": "Trung bình",
                "smart_hard": "Khó",
            }[selection_mode]
            target = LEVEL_TARGETS[level]

            def smart_key(sample: Dict[str, Any]):
                boxes = []
                for token in sample.get("anns", []):
                    annotation = db.get("sample_annotation", token)
                    category = db.category_for_annotation(annotation)
                    boxes.append(
                        {
                            "teaching_class": teaching_class(category),
                            "num_lidar_pts": annotation.get("num_lidar_pts", 0),
                            "visibility_token": annotation.get("visibility_token", "4"),
                            "center_xyz_m": [0, 0, 0],
                        }
                    )
                score = score_frame_difficulty(boxes)
                return (
                    abs(float(score["difficulty_score"]) - target),
                    -int(score["class_count"]),
                    -int(score["object_count"]),
                    int(sample["timestamp"]),
                )

            selected = sorted(samples, key=smart_key)[:max_samples]
            samples = sorted(selected, key=lambda row: row["timestamp"])
        else:
            # Deterministic, broadly distributed teaching subset.
            randomizer = random.Random(seed)
            samples = sorted(
                randomizer.sample(samples, max_samples), key=lambda item: item["timestamp"]
            )
    return samples


def _box_record(
    db: NuScenesTables, annotation: Dict[str, Any], lidar: Dict[str, Any]
) -> Dict[str, Any]:
    ego = db.get("ego_pose", lidar["ego_pose_token"])
    calibrated = db.get("calibrated_sensor", lidar["calibrated_sensor_token"])
    center, rotation = global_box_to_sensor(
        annotation["translation"],
        annotation["rotation"],
        ego["translation"],
        ego["rotation"],
        calibrated["translation"],
        calibrated["rotation"],
    )
    category = db.category_for_annotation(annotation)
    return {
        "annotation_token": annotation["token"],
        "instance_token": annotation["instance_token"],
        "category": category,
        "teaching_class": teaching_class(category),
        "center_xyz_m": center,
        "size_wlh_m": [float(value) for value in annotation["size"]],
        "rotation_wxyz": rotation,
        "yaw_rad": yaw_from_quaternion(rotation),
        "num_lidar_pts": int(annotation.get("num_lidar_pts", 0)),
        "visibility_token": annotation.get("visibility_token", ""),
    }


def build_pack(config: Dict[str, Any], config_base: Path = Path.cwd()) -> Dict[str, Any]:
    def resolve(value: str) -> Path:
        path = Path(value)
        return (config_base / path).resolve() if not path.is_absolute() else path.resolve()

    dataroot = resolve(str(config["dataroot"]))
    output = resolve(str(config.get("output", "pack")))
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise FileExistsError(f"output must be an empty directory: {output}")
    version = str(config.get("version", "v1.0-mini"))
    scene_names = [str(name) for name in config.get("scene_names", [])]
    max_samples = int(config.get("max_samples", 80))
    seed = int(config.get("seed", 43))
    selection_mode = str(config.get("selection_mode", "random"))
    asset_mode = str(config.get("asset_mode", "symlink"))
    db = NuScenesTables(dataroot, version)
    samples = _select_samples(db, scene_names, max_samples, seed, selection_mode)
    if not samples:
        raise ValueError("selection produced no samples")

    class_counts: Counter[str] = Counter()
    teaching_class_counts: Counter[str] = Counter()
    student_rows = []
    teacher_rows = []
    camera_asset_count = 0
    camera_channel_counts: Counter[str] = Counter()
    for index, sample in enumerate(samples):
        lidar = db.lidar_data(sample)
        source = dataroot / lidar["filename"]
        if not source.is_file():
            raise FileNotFoundError(f"missing sensor asset: {source}")
        asset_name = f"{index:04d}_{sample['token']}.bin"
        relative_asset = Path("lidar") / asset_name
        _materialize(source, output / "student" / relative_asset, asset_mode)
        checksum = _sha256(source)
        lidar_calibrated = db.get("calibrated_sensor", lidar["calibrated_sensor_token"])
        camera_rows = []
        available_cameras = db.camera_data(sample)
        for channel in CAMERA_CHANNELS:
            camera = available_cameras.get(channel)
            if camera is None:
                continue
            camera_source = dataroot / str(camera["filename"])
            # Camera images are contextual aids. Keep LiDAR-only shards usable.
            if not camera_source.is_file():
                continue
            suffix = camera_source.suffix.lower() or ".jpg"
            camera_name = f"{index:04d}_{sample['token']}{suffix}"
            relative_camera = Path("cameras") / channel / camera_name
            _materialize(camera_source, output / "student" / relative_camera, asset_mode)
            camera_calibrated = db.get(
                "calibrated_sensor", camera["calibrated_sensor_token"]
            )
            camera_rows.append(
                {
                    "channel": channel,
                    "file": relative_camera.as_posix(),
                    "sha256": _sha256(camera_source),
                    "intrinsic_matrix": camera_calibrated.get("camera_intrinsic"),
                    "extrinsic_matrix": sensor_to_sensor_extrinsic(
                        lidar_calibrated["translation"],
                        lidar_calibrated["rotation"],
                        camera_calibrated["translation"],
                        camera_calibrated["rotation"],
                    ),
                }
            )
            camera_asset_count += 1
            camera_channel_counts[channel] += 1
        base = {
            "sample_token": sample["token"],
            "timestamp_us": int(sample["timestamp"]),
            "lidar_file": relative_asset.as_posix(),
            "lidar_sha256": checksum,
            "cameras": camera_rows,
        }
        boxes = [
            _box_record(db, db.get("sample_annotation", token), lidar)
            for token in sample["anns"]
        ]
        class_counts.update(box["category"] for box in boxes)
        teaching_class_counts.update(box["teaching_class"] for box in boxes)
        label_file = Path("labels") / f"{sample['token']}.json"
        _write_json(
            output / "teacher" / label_file,
            {
                "format": FORMAT_VERSION,
                "coordinate_frame": "LIDAR_TOP",
                "sample_token": sample["token"],
                "boxes": boxes,
            },
        )
        student_rows.append({**base, "label_template": label_file.as_posix()})
        teacher_rows.append({**base, "label_file": label_file.as_posix(), "box_count": len(boxes)})

    _write_json(
        output / "student" / "manifest.json",
        {"format": FORMAT_VERSION, "samples": student_rows},
    )
    _write_json(
        output / "teacher" / "manifest.json",
        {"format": FORMAT_VERSION, "samples": teacher_rows},
    )
    metadata = {
        "format": FORMAT_VERSION,
        "source_version": version,
        "sample_count": len(samples),
        "box_count": sum(class_counts.values()),
        "class_counts": dict(sorted(class_counts.items())),
        "teaching_class_counts": dict(sorted(teaching_class_counts.items())),
        "seed": seed,
        "selection_mode": selection_mode,
        "scene_names": scene_names,
        "asset_mode": asset_mode,
        "camera_asset_count": camera_asset_count,
        "camera_channel_counts": dict(sorted(camera_channel_counts.items())),
    }
    _write_json(output / "metadata.json", metadata)
    return metadata

