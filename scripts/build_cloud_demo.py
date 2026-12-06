"""Generate a small, redistributable 3D QA demo pack for cloud hosting."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "demo_data" / "pack"
CHANNELS = [
    "CAM_FRONT",
    "CAM_FRONT_RIGHT",
    "CAM_BACK_RIGHT",
    "CAM_BACK",
    "CAM_BACK_LEFT",
    "CAM_FRONT_LEFT",
]


def box(label: str, center: list[float], size: list[float], yaw: float, points: int) -> dict:
    token = hashlib.sha1(f"{label}-{center}-{yaw}".encode()).hexdigest()[:32]
    return {
        "annotation_token": token,
        "instance_token": hashlib.sha1(f"instance-{token}".encode()).hexdigest()[:32],
        "category": label,
        "teaching_class": label,
        "center_xyz_m": center,
        "size_wlh_m": size,
        "rotation_wxyz": [math.cos(yaw / 2), 0.0, 0.0, math.sin(yaw / 2)],
        "yaw_rad": yaw,
        "num_lidar_pts": points,
        "visibility_token": "4",
    }


SCENES = [
    [
        box("car", [7.0, -6.0, -0.7], [1.9, 4.5, 1.6], 0.18, 220),
        box("truck", [-5.0, 13.0, 0.0], [2.7, 8.2, 3.1], -0.35, 280),
        box("pedestrian", [3.0, 5.0, -0.8], [0.7, 0.8, 1.8], 0.0, 90),
        box("traffic_cone", [-2.5, -4.0, -1.1], [0.5, 0.5, 0.9], 0.0, 45),
        box("car", [31.0, 25.0, -0.7], [1.9, 4.3, 1.6], 0.7, 24),
    ],
    [
        box("bus", [-10.0, 18.0, 0.2], [3.0, 11.5, 3.4], 0.4, 320),
        box("car", [5.0, 8.0, -0.7], [2.0, 4.7, 1.7], -0.2, 210),
        box("construction_vehicle", [14.0, -9.0, 0.0], [2.8, 6.5, 3.0], 0.9, 250),
        box("pedestrian", [-3.0, 2.0, -0.8], [0.7, 0.7, 1.8], 0.0, 85),
        box("barrier", [1.0, -11.0, -0.8], [0.6, 2.2, 1.0], 1.5, 110),
    ],
    [
        box("truck", [9.0, 16.0, 0.0], [2.6, 7.8, 3.0], -0.6, 270),
        box("car", [-8.0, -5.0, -0.7], [1.9, 4.4, 1.6], 0.25, 205),
        box("motorcycle", [2.0, 6.0, -0.9], [0.8, 2.1, 1.4], 0.1, 75),
        box("traffic_cone", [-1.0, -3.0, -1.1], [0.5, 0.5, 0.9], 0.0, 40),
        box("pedestrian", [6.0, -1.0, -0.8], [0.7, 0.7, 1.8], 0.0, 95),
    ],
]


def points_for_box(rng: np.random.Generator, item: dict, count: int) -> np.ndarray:
    width, length, height = item["size_wlh_m"]
    local = rng.uniform(
        [-length * 0.46, -width * 0.46, -height * 0.46],
        [length * 0.46, width * 0.46, height * 0.46],
        size=(count, 3),
    )
    yaw = item["yaw_rad"]
    rotation = np.array(
        [
            [math.cos(yaw), -math.sin(yaw), 0.0],
            [math.sin(yaw), math.cos(yaw), 0.0],
            [0.0, 0.0, 1.0],
        ]
    )
    xyz = local @ rotation.T + np.asarray(item["center_xyz_m"])
    intensity = rng.uniform(10, 220, size=(count, 1))
    ring = rng.integers(0, 32, size=(count, 1))
    return np.hstack([xyz, intensity, ring]).astype(np.float32)


def main() -> None:
    lidar_dir = PACK / "student" / "lidar"
    label_dir = PACK / "teacher" / "labels"
    lidar_dir.mkdir(parents=True, exist_ok=True)
    label_dir.mkdir(parents=True, exist_ok=True)
    samples = []
    for index, boxes in enumerate(SCENES):
        rng = np.random.default_rng(4300 + index)
        token = hashlib.sha1(f"m43-cloud-frame-{index}".encode()).hexdigest()[:32]
        background_xyz = np.column_stack(
            [
                rng.uniform(-40, 40, 11_000),
                rng.uniform(-40, 40, 11_000),
                rng.normal(-1.8, 0.08, 11_000),
            ]
        )
        background = np.column_stack(
            [background_xyz, rng.uniform(0, 80, 11_000), rng.integers(0, 32, 11_000)]
        ).astype(np.float32)
        clusters = [points_for_box(rng, item, item["num_lidar_pts"]) for item in boxes]
        cloud = np.vstack([background, *clusters]).astype(np.float32)
        filename = f"{index:04d}_{token}.bin"
        cloud.tofile(lidar_dir / filename)
        label = {
            "format": "m43-teaching-pack/v1",
            "coordinate_frame": "LIDAR_TOP",
            "sample_token": token,
            "boxes": boxes,
        }
        (label_dir / f"{token}.json").write_text(
            json.dumps(label, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        samples.append(
            {
                "sample_token": token,
                "timestamp_us": 1_700_000_000_000_000 + index * 500_000,
                "lidar_file": f"lidar/{filename}",
                "label_file": f"labels/{token}.json",
                "cameras": [{"channel": channel} for channel in CHANNELS],
            }
        )
    manifest = {"format": "m43-teaching-pack/v1", "samples": samples}
    for destination in (PACK / "student" / "manifest.json", PACK / "teacher" / "manifest.json"):
        destination.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (PACK / "metadata.json").write_text(
        json.dumps(
            {
                "format": "m43-cloud-demo/v1",
                "description": "Synthetic schema-compatible point clouds for the public QA demo.",
                "sample_count": len(samples),
                "box_count": sum(len(scene) for scene in SCENES),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
