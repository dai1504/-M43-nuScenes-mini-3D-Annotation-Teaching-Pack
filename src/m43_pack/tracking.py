"""Temporal 3D tracking analysis based on nuScenes instance tokens."""

from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

from .scorer import match_frame_boxes


def _read_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def analyze_tracking(
    teacher_dir: Path,
    submission_dir: Optional[Path] = None,
    center_threshold_m: float = 2.0,
) -> Dict[str, Any]:
    """Build trajectories and detect prediction-ID changes for matched objects."""
    teacher_dir = Path(teacher_dir).resolve()
    submission_path = Path(submission_dir).resolve() if submission_dir else None
    samples = _read_json(teacher_dir / "manifest.json").get("samples", [])
    tracks: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    predicted_ids: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    matched_observations = 0

    for frame_index, sample in enumerate(samples):
        truth = _read_json(teacher_dir / sample["label_file"]).get("boxes", [])
        timestamp_us = int(sample.get("timestamp_us", frame_index))
        for box in truth:
            instance = str(box.get("instance_token") or box.get("annotation_token"))
            tracks[instance].append(
                {
                    "frame_index": frame_index,
                    "sample_token": sample["sample_token"],
                    "timestamp_us": timestamp_us,
                    "instance_token": instance,
                    "teaching_class": box.get("teaching_class", "other"),
                    "x": float(box["center_xyz_m"][0]),
                    "y": float(box["center_xyz_m"][1]),
                    "z": float(box["center_xyz_m"][2]),
                    "num_lidar_pts": int(box.get("num_lidar_pts", 0) or 0),
                    "visibility_token": str(box.get("visibility_token", "")),
                }
            )

        if submission_path:
            prediction_file = submission_path / f"{sample['sample_token']}.json"
            predictions = _read_json(prediction_file).get("boxes", []) if prediction_file.is_file() else []
            matches, _fp, _fn = match_frame_boxes(truth, predictions, center_threshold_m)
            matched_observations += len(matches)
            for truth_index, prediction_index, distance in matches:
                truth_box = truth[truth_index]
                prediction = predictions[prediction_index]
                instance = str(
                    truth_box.get("instance_token") or truth_box.get("annotation_token")
                )
                predicted_id = str(
                    prediction.get("instance_token")
                    or prediction.get("track_id")
                    or prediction.get("annotation_token")
                    or f"frame-{frame_index}-shape-{prediction_index}"
                )
                predicted_ids[instance].append(
                    {
                        "frame_index": frame_index,
                        "sample_token": sample["sample_token"],
                        "predicted_id": predicted_id,
                        "center_error_m": float(distance),
                    }
                )

    trajectory_rows = []
    track_rows = []
    for instance, observations in tracks.items():
        observations.sort(key=lambda row: (row["timestamp_us"], row["frame_index"]))
        distance = sum(
            math.dist(
                (previous["x"], previous["y"], previous["z"]),
                (current["x"], current["y"], current["z"]),
            )
            for previous, current in zip(observations, observations[1:])
        )
        duration_s = (
            (observations[-1]["timestamp_us"] - observations[0]["timestamp_us"]) / 1_000_000
            if len(observations) > 1
            else 0.0
        )
        trajectory_rows.extend(observations)
        track_rows.append(
            {
                "instance_token": instance,
                "teaching_class": observations[0]["teaching_class"],
                "frame_count": len(observations),
                "first_frame": observations[0]["frame_index"],
                "last_frame": observations[-1]["frame_index"],
                "distance_m": round(distance, 3),
                "duration_s": round(duration_s, 3),
                "average_speed_mps": round(distance / duration_s, 3) if duration_s > 0 else 0.0,
            }
        )

    switch_events = []
    missing_matches = 0
    for instance, observations in tracks.items():
        matches = sorted(predicted_ids.get(instance, []), key=lambda row: row["frame_index"])
        missing_matches += max(0, len(observations) - len(matches))
        previous = None
        for current in matches:
            if previous and current["predicted_id"] != previous["predicted_id"]:
                switch_events.append(
                    {
                        "instance_token": instance,
                        "frame_index": current["frame_index"],
                        "sample_token": current["sample_token"],
                        "from_id": previous["predicted_id"],
                        "to_id": current["predicted_id"],
                    }
                )
            previous = current

    track_rows.sort(key=lambda row: (-row["frame_count"], row["teaching_class"], row["instance_token"]))
    return {
        "frame_count": len(samples),
        "track_count": len(track_rows),
        "multi_frame_track_count": sum(row["frame_count"] > 1 for row in track_rows),
        "observation_count": len(trajectory_rows),
        "matched_observation_count": matched_observations,
        "missing_match_count": missing_matches if submission_path else 0,
        "id_switch_count": len(switch_events),
        "tracks": track_rows,
        "trajectories": trajectory_rows,
        "id_switches": switch_events,
        "submission_analyzed": submission_path is not None,
    }
