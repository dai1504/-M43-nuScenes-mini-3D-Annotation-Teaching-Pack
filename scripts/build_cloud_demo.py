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


def camera_svg(channel: str, frame_index: int, camera_index: int) -> str:
    accent = ["#22d3ee", "#8b5cf6", "#34d399", "#fbbf24", "#fb7185", "#60a5fa"][camera_index]
    horizon = 116 + (camera_index % 3) * 8
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360" viewBox="0 0 640 360">
  <defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#14273a"/><stop offset="1" stop-color="#071018"/></linearGradient>
  <linearGradient id="road" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#263746"/><stop offset="1" stop-color="#0b121a"/></linearGradient></defs>
  <rect width="640" height="360" fill="url(#sky)"/><circle cx="520" cy="62" r="34" fill="{accent}" opacity=".18"/>
  <path d="M0 {horizon} L640 {horizon + 4} L640 360 L0 360 Z" fill="url(#road)"/>
  <path d="M310 {horizon + 4} L245 360 M335 {horizon + 4} L405 360" stroke="#d7e3ea" stroke-width="4" stroke-dasharray="22 18" opacity=".52"/>
  <path d="M0 {horizon + 48} Q130 {horizon + 8} 250 {horizon + 42}" fill="none" stroke="#466173" stroke-width="5"/>
  <path d="M640 {horizon + 58} Q510 {horizon + 15} 392 {horizon + 45}" fill="none" stroke="#466173" stroke-width="5"/>
  <rect x="235" y="151" width="128" height="74" rx="4" fill="none" stroke="{accent}" stroke-width="3"/>
  <rect x="424" y="181" width="65" height="48" rx="3" fill="none" stroke="#34d399" stroke-width="2"/>
  <rect x="32" y="26" width="260" height="48" rx="12" fill="#071018" opacity=".82"/><text x="52" y="57" fill="#f8fafc" font-family="Arial, sans-serif" font-size="20" font-weight="700">{channel}</text>
  <text x="32" y="334" fill="#8ca2b5" font-family="Arial, sans-serif" font-size="14">SYNTHETIC SYNC FRAME · 0{frame_index + 1}</text>
  <text x="248" y="145" fill="{accent}" font-family="Arial, sans-serif" font-size="12">3D cuboid projection</text>
</svg>"""


def box(
    label: str,
    center: list[float],
    size: list[float],
    yaw: float,
    points: int,
    *,
    instance_key: str | None = None,
    visibility: str = "4",
) -> dict:
    token = hashlib.sha1(f"{label}-{center}-{yaw}".encode()).hexdigest()[:32]
    return {
        "annotation_token": token,
        "instance_token": hashlib.sha1(
            f"instance-{instance_key or token}".encode()
        ).hexdigest()[:32],
        "category": label,
        "teaching_class": label,
        "center_xyz_m": center,
        "size_wlh_m": size,
        "rotation_wxyz": [math.cos(yaw / 2), 0.0, 0.0, math.sin(yaw / 2)],
        "yaw_rad": yaw,
        "num_lidar_pts": points,
        "visibility_token": visibility,
    }


SCENES = [
    [
        box("car", [7.0, -6.0, -0.7], [1.9, 4.5, 1.6], 0.18, 220, instance_key="car-track"),
        box("truck", [-5.0, 13.0, 0.0], [2.7, 8.2, 3.1], -0.35, 280),
        box("pedestrian", [3.0, 5.0, -0.8], [0.7, 0.8, 1.8], 0.0, 90, instance_key="pedestrian-track"),
        box("traffic_cone", [-2.5, -4.0, -1.1], [0.5, 0.5, 0.9], 0.0, 45),
        box("car", [31.0, 25.0, -0.7], [1.9, 4.3, 1.6], 0.7, 24),
    ],
    [
        box("bus", [-10.0, 18.0, 0.2], [3.0, 11.5, 3.4], 0.4, 320),
        box("car", [7.8, -5.4, -0.7], [2.0, 4.7, 1.7], 0.2, 210, instance_key="car-track"),
        box("construction_vehicle", [14.0, -9.0, 0.0], [2.8, 6.5, 3.0], 0.9, 250),
        box("pedestrian", [3.3, 5.3, -0.8], [0.7, 0.7, 1.8], 0.0, 85, instance_key="pedestrian-track", visibility="2"),
        box("barrier", [1.0, -11.0, -0.8], [0.6, 2.2, 1.0], 1.5, 110),
    ],
    [
        box("truck", [9.0, 16.0, 0.0], [2.6, 7.8, 3.0], -0.6, 270),
        box("car", [8.7, -4.8, -0.7], [1.9, 4.4, 1.6], 0.24, 205, instance_key="car-track", visibility="2"),
        box("motorcycle", [2.0, 6.0, -0.9], [0.8, 2.1, 1.4], 0.1, 75),
        box("traffic_cone", [-1.0, -3.0, -1.1], [0.5, 0.5, 0.9], 0.0, 40),
        box("pedestrian", [3.7, 5.7, -0.8], [0.7, 0.7, 1.8], 0.0, 12, instance_key="pedestrian-track", visibility="1"),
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
        cameras = []
        for camera_index, channel in enumerate(CHANNELS):
            camera_dir = PACK / "student" / "cameras" / channel
            camera_dir.mkdir(parents=True, exist_ok=True)
            camera_name = f"{index:04d}_{token}.svg"
            (camera_dir / camera_name).write_text(
                camera_svg(channel, index, camera_index), encoding="utf-8"
            )
            cameras.append(
                {"channel": channel, "file": f"cameras/{channel}/{camera_name}"}
            )
        samples.append(
            {
                "sample_token": token,
                "timestamp_us": 1_700_000_000_000_000 + index * 500_000,
                "lidar_file": f"lidar/{filename}",
                "label_file": f"labels/{token}.json",
                "cameras": cameras,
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
