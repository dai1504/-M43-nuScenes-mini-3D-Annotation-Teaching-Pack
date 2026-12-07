"""CVAT project/task synchronization and 3D annotation conversion."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

from .cvat import CVAT_LABELS
from .scorer import score_submission


class CvatSyncError(RuntimeError):
    """Raised when the optional CVAT integration cannot complete."""


def _plain(value: Any) -> Any:
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if isinstance(value, Mapping):
        return dict(value)
    return value


def _load_sdk():
    try:
        from cvat_sdk import make_client, models
        from cvat_sdk.core.proxies.tasks import ResourceType
    except ImportError as error:
        raise CvatSyncError(
            "Thiếu cvat-sdk. Cài lại dependencies bằng: pip install -r requirements.txt"
        ) from error
    return make_client, models, ResourceType


def create_cvat_workspace(
    host: str,
    access_token: str,
    student_zip: Path,
    *,
    frame_count: int,
    project_name: str,
    task_name: str,
    job_count: int = 5,
    organization: Optional[str] = None,
) -> Dict[str, Any]:
    """Create a labeled project, upload a 3D task and split it into jobs."""
    if not host.strip().startswith(("http://", "https://")):
        raise ValueError("CVAT URL phải bắt đầu bằng http:// hoặc https://")
    if not access_token.strip():
        raise ValueError("Access token không được để trống")
    student_zip = Path(student_zip).resolve()
    if not student_zip.is_file():
        raise FileNotFoundError(f"Không tìm thấy Student ZIP: {student_zip}")
    if frame_count < 1 or job_count < 1:
        raise ValueError("Số frame và số job phải lớn hơn 0")

    make_client, models, resource_type = _load_sdk()
    segment_size = max(1, math.ceil(frame_count / min(job_count, frame_count)))
    with make_client(host.rstrip("/"), access_token=access_token.strip()) as client:
        if organization is not None:
            client.organization_slug = organization.strip()
        project = client.projects.create(
            models.ProjectWriteRequest(
                name=project_name,
                labels=[
                    models.PatchedLabelRequest(name=name, type="cuboid")
                    for name in CVAT_LABELS
                ],
            )
        )
        task = client.tasks.create_from_data(
            spec=models.TaskWriteRequest(
                name=task_name,
                project_id=project.id,
                segment_size=segment_size,
            ),
            resource_type=resource_type.LOCAL,
            resources=[student_zip],
            data_params={"sorting_method": "natural", "image_quality": 95},
        )
        jobs = list(task.get_jobs())
        return {
            "host": host.rstrip("/"),
            "project_id": int(project.id),
            "project_name": project_name,
            "task_id": int(task.id),
            "task_name": task_name,
            "task_url": f"{host.rstrip('/')}/tasks/{task.id}",
            "frame_count": int(getattr(task, "size", frame_count) or frame_count),
            "segment_size": segment_size,
            "requested_job_count": job_count,
            "job_count": len(jobs),
            "job_ids": [int(job.id) for job in jobs],
            "label_count": len(CVAT_LABELS),
        }


def cvat_annotations_to_submission(
    annotations: Any,
    label_names: Mapping[int, str],
    frame_tokens: Mapping[int, str],
    output_dir: Path,
) -> Path:
    """Convert CVAT 3D cuboid shapes/tracks into scorer-compatible JSON files."""
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    plain = _plain(annotations)
    shapes = list(plain.get("shapes", []) if isinstance(plain, Mapping) else [])
    tracks = list(plain.get("tracks", []) if isinstance(plain, Mapping) else [])
    by_frame: Dict[int, List[Dict[str, Any]]] = {int(frame): [] for frame in frame_tokens}

    def append_shape(shape_value: Any, track_id: Optional[Any] = None) -> None:
        shape = _plain(shape_value)
        if not isinstance(shape, Mapping) or shape.get("type") != "cuboid":
            return
        if shape.get("outside"):
            return
        points = [float(value) for value in shape.get("points", [])]
        if len(points) != 9:
            return
        frame = int(shape.get("frame", 0))
        if frame not in by_frame:
            return
        label_id = int(shape.get("label_id", -1))
        rotation_x, rotation_y, rotation_z = points[3:6]
        length, width, height = points[6:9]
        shape_id = shape.get("id", f"frame-{frame}-{len(by_frame[frame])}")
        by_frame[frame].append(
            {
                "annotation_token": f"cvat-shape-{shape_id}",
                "instance_token": f"cvat-track-{track_id}" if track_id is not None else f"cvat-shape-{shape_id}",
                "track_id": str(track_id) if track_id is not None else str(shape_id),
                "teaching_class": label_names.get(label_id, "other"),
                "center_xyz_m": points[0:3],
                "size_wlh_m": [width, length, height],
                "rotation_xyz_rad": [rotation_x, rotation_y, rotation_z],
                "yaw_rad": rotation_z,
            }
        )

    for shape in shapes:
        append_shape(shape)
    for track_value in tracks:
        track = _plain(track_value)
        if not isinstance(track, Mapping):
            continue
        track_id = track.get("id")
        track_label_id = track.get("label_id")
        for shape_value in track.get("shapes", []):
            shape = _plain(shape_value)
            if isinstance(shape, Mapping) and "label_id" not in shape:
                shape = {**shape, "label_id": track_label_id}
            append_shape(shape, track_id=track_id)

    for frame, token in frame_tokens.items():
        payload = {
            "sample_token": token,
            "coordinate_frame": "LIDAR_TOP",
            "boxes": by_frame.get(int(frame), []),
        }
        (output_dir / f"{token}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    return output_dir


def download_cvat_annotations_and_score(
    host: str,
    access_token: str,
    task_id: int,
    teacher_dir: Path,
    frame_tokens: Mapping[int, str],
    output_dir: Path,
    *,
    center_threshold_m: float = 2.0,
    organization: Optional[str] = None,
) -> Dict[str, Any]:
    """Download task annotations, convert them and run the baseline scorer."""
    make_client, _models, _resource_type = _load_sdk()
    with make_client(host.rstrip("/"), access_token=access_token.strip()) as client:
        if organization is not None:
            client.organization_slug = organization.strip()
        task = client.tasks.retrieve(int(task_id))
        labels = {int(label.id): str(label.name) for label in task.get_labels()}
        annotations = task.get_annotations()
    submission_dir = cvat_annotations_to_submission(
        annotations, labels, frame_tokens, output_dir
    )
    score = score_submission(
        Path(teacher_dir), submission_dir, center_threshold_m=center_threshold_m
    )
    return {
        "task_id": int(task_id),
        "submission_dir": str(submission_dir),
        "label_count": len(labels),
        "score": score,
    }


def frame_tokens_from_assignments(assignments_csv: Path) -> Dict[int, str]:
    """Read the exported CVAT frame-to-sample mapping."""
    import csv

    with Path(assignments_csv).open(newline="", encoding="utf-8") as stream:
        return {
            int(row["cvat_frame"]): row["sample_token"]
            for row in csv.DictReader(stream)
        }
