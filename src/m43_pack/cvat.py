"""Prepare a CVAT 3D Velodyne task archive from a student pack."""

from __future__ import annotations

import csv
import json
import struct
import zipfile
from pathlib import Path
from typing import Any, BinaryIO, Dict, List, Tuple

from .nuscenes import CAMERA_CHANNELS


CVAT_LABELS = (
    "car",
    "truck",
    "bus",
    "trailer",
    "construction_vehicle",
    "pedestrian",
    "motorcycle",
    "bicycle",
    "traffic_cone",
    "barrier",
    "other",
)


def _convert_nuscenes_lidar_to_pcd(
    source: BinaryIO, destination: BinaryIO, source_size: int
) -> int:
    """Convert nuScenes XYZI+ring records to a binary PCD XYZI stream."""
    if source_size % 20:
        raise ValueError("LiDAR file length is not divisible by five float32 values")
    count = source_size // 20
    header = (
        "# .PCD v0.7\n"
        "VERSION 0.7\n"
        "FIELDS x y z intensity\n"
        "SIZE 4 4 4 4\n"
        "TYPE F F F F\n"
        "COUNT 1 1 1 1\n"
        f"WIDTH {count}\n"
        "HEIGHT 1\n"
        "VIEWPOINT 0 0 0 1 0 0 0\n"
        f"POINTS {count}\n"
        "DATA binary\n"
    )
    destination.write(header.encode("ascii"))
    written = 0
    while True:
        record = source.read(20)
        if not record:
            break
        if len(record) != 20:
            raise ValueError("LiDAR file length is not divisible by five float32 values")
        x, y, z, intensity, _ring = struct.unpack("<5f", record)
        destination.write(struct.pack("<4f", x, y, z, intensity))
        written += 1
    if written != count:
        raise ValueError("LiDAR point count changed while converting")
    return written


def _balanced_jobs(
    pack_dir: Path, rows: List[Dict[str, Any]], job_count: int
) -> Tuple[List[Dict[str, Any]], List[int]]:
    if job_count < 1 or job_count > len(rows):
        raise ValueError("job_count must be between 1 and the number of frames")
    teacher_path = pack_dir / "teacher" / "manifest.json"
    if not teacher_path.is_file():
        if job_count != 1:
            raise FileNotFoundError("teacher manifest is required to balance multiple jobs")
        return rows, [0]
    teacher_rows = json.loads(teacher_path.read_text(encoding="utf-8"))["samples"]
    box_counts = {row["sample_token"]: int(row["box_count"]) for row in teacher_rows}
    base, remainder = divmod(len(rows), job_count)
    capacities = [base + (1 if index < remainder else 0) for index in range(job_count)]
    jobs: List[List[Dict[str, Any]]] = [[] for _ in range(job_count)]
    totals = [0] * job_count
    ranked = sorted(rows, key=lambda row: (-box_counts[row["sample_token"]], row["sample_token"]))
    for row in ranked:
        available = [index for index in range(job_count) if len(jobs[index]) < capacities[index]]
        target = min(available, key=lambda index: (totals[index], len(jobs[index]), index))
        jobs[target].append(row)
        totals[target] += box_counts[row["sample_token"]]
    original_order = {row["sample_token"]: index for index, row in enumerate(rows)}
    for job in jobs:
        job.sort(key=lambda row: original_order[row["sample_token"]])
    return [row for job in jobs for row in job], totals


def export_cvat(pack_dir: Path, output: Path, job_count: int = 5) -> Dict[str, Any]:
    pack_dir = Path(pack_dir).resolve()
    output = Path(output).resolve()
    manifest_path = pack_dir / "student" / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"missing student manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    rows = manifest.get("samples", [])
    if not rows:
        raise ValueError("student manifest has no samples")

    rows, job_box_counts = _balanced_jobs(pack_dir, rows, job_count)
    output.parent.mkdir(parents=True, exist_ok=True)
    total_points = 0
    camera_count = 0
    camera_channels = set()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for index, row in enumerate(rows):
            source_path = pack_dir / "student" / row["lidar_file"]
            if not source_path.is_file():
                raise FileNotFoundError(f"missing LiDAR file: {source_path}")
            frame_stem = f"{index:04d}_{row['sample_token']}"
            archive_name = f"pointcloud/{frame_stem}.pcd"
            with source_path.open("rb") as source, archive.open(archive_name, "w") as destination:
                total_points += _convert_nuscenes_lidar_to_pcd(
                    source, destination, source_path.stat().st_size
                )
            cameras_by_channel = {
                camera["channel"]: camera for camera in row.get("cameras", [])
            }
            for camera_index, channel in enumerate(CAMERA_CHANNELS):
                camera = cameras_by_channel.get(channel)
                if camera is None:
                    continue
                camera_source = pack_dir / "student" / camera["file"]
                if not camera_source.is_file():
                    raise FileNotFoundError(f"missing camera image: {camera_source}")
                extension = camera_source.suffix.lower() or ".jpg"
                related_root = f"related_images/{frame_stem}_pcd"
                image_name = f"{camera_index:02d}_{channel.lower()}{extension}"
                archive.write(camera_source, f"{related_root}/{image_name}")
                calibration = {
                    "format": "cvat-image-meta",
                    "version": 1,
                    "camera": {"intrinsic_matrix": camera["intrinsic_matrix"]},
                    "extrinsic_matrix": camera["extrinsic_matrix"],
                }
                archive.writestr(
                    f"{related_root}/{image_name}.json",
                    json.dumps(calibration, separators=(",", ":")),
                )
                camera_count += 1
                camera_channels.add(channel)

    labels_path = output.with_name(f"{output.stem}-labels.json")
    labels = [
        {"name": name, "type": "cuboid", "attributes": []}
        for name in CVAT_LABELS
    ]
    labels_path.write_text(json.dumps(labels, indent=2) + "\n", encoding="utf-8")
    assignments_path = output.with_name(f"{output.stem}-assignments.csv")
    base, remainder = divmod(len(rows), job_count)
    capacities = [base + (1 if index < remainder else 0) for index in range(job_count)]
    with assignments_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=("member", "job", "frame_in_job", "cvat_frame", "sample_token"),
        )
        writer.writeheader()
        cursor = 0
        for job_index, capacity in enumerate(capacities):
            for frame_in_job, row in enumerate(rows[cursor : cursor + capacity]):
                writer.writerow(
                    {
                        "member": f"TV{job_index + 1}",
                        "job": job_index + 1,
                        "frame_in_job": frame_in_job,
                        "cvat_frame": cursor + frame_in_job,
                        "sample_token": row["sample_token"],
                    }
                )
            cursor += capacity
    return {
        "archive": str(output),
        "labels": str(labels_path),
        "assignments": str(assignments_path),
        "frame_count": len(rows),
        "point_count": total_points,
        "camera_count": camera_count,
        "camera_channels": [
            channel for channel in CAMERA_CHANNELS if channel in camera_channels
        ],
        "labels_count": len(labels),
        "job_count": job_count,
        "job_box_counts": job_box_counts,
    }

