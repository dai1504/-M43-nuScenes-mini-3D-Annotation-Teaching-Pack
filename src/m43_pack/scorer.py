"""Dependency-free baseline scorer for student 3D cuboid submissions."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def _load(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _distance(a: List[float], b: List[float]) -> float:
    return math.sqrt(sum((float(x) - float(y)) ** 2 for x, y in zip(a, b)))


def _yaw_error(a: float, b: float) -> float:
    difference = (float(a) - float(b) + math.pi) % (2 * math.pi) - math.pi
    return abs(difference)


def match_frame_boxes(
    truth: List[Dict[str, Any]], predictions: List[Dict[str, Any]], threshold: float
) -> Tuple[List[Tuple[int, int, float]], int, int]:
    """Greedily match same-class cuboids by shortest center distance."""
    candidates = []
    for truth_index, truth_box in enumerate(truth):
        for prediction_index, prediction_box in enumerate(predictions):
            if truth_box.get("teaching_class") != prediction_box.get("teaching_class"):
                continue
            distance = _distance(truth_box["center_xyz_m"], prediction_box["center_xyz_m"])
            if distance <= threshold:
                candidates.append((distance, truth_index, prediction_index))
    candidates.sort()
    used_truth = set()
    used_predictions = set()
    matches = []
    for distance, truth_index, prediction_index in candidates:
        if truth_index in used_truth or prediction_index in used_predictions:
            continue
        used_truth.add(truth_index)
        used_predictions.add(prediction_index)
        matches.append((truth_index, prediction_index, distance))
    false_negatives = len(truth) - len(matches)
    false_positives = len(predictions) - len(matches)
    return matches, false_positives, false_negatives


def compare_frame_boxes(
    truth: List[Dict[str, Any]], predictions: List[Dict[str, Any]], threshold: float = 2.0
) -> Dict[str, Any]:
    """Return visualization-ready matched, missing and extra cuboid groups."""
    if threshold <= 0:
        raise ValueError("threshold must be positive")
    matches, false_positives, false_negatives = match_frame_boxes(
        truth, predictions, threshold
    )
    truth_matches = {truth_index: (prediction_index, distance) for truth_index, prediction_index, distance in matches}
    prediction_matches = {prediction_index: (truth_index, distance) for truth_index, prediction_index, distance in matches}
    truth_results = []
    for index, box in enumerate(truth):
        match = truth_matches.get(index)
        truth_results.append(
            {
                "index": index,
                "box": box,
                "status": "Ghép đúng" if match else "Thiếu",
                "matched_prediction_index": match[0] if match else None,
                "center_error_m": match[1] if match else None,
            }
        )
    prediction_results = []
    for index, box in enumerate(predictions):
        match = prediction_matches.get(index)
        prediction_results.append(
            {
                "index": index,
                "box": box,
                "status": "Ghép đúng" if match else "Dư / sai",
                "matched_truth_index": match[0] if match else None,
                "center_error_m": match[1] if match else None,
            }
        )
    matched = len(matches)
    precision_denominator = matched + false_positives
    recall_denominator = matched + false_negatives
    return {
        "matched_count": matched,
        "missing_count": false_negatives,
        "extra_count": false_positives,
        "precision": matched / precision_denominator if precision_denominator else 0.0,
        "recall": matched / recall_denominator if recall_denominator else 0.0,
        "matches": matches,
        "truth_results": truth_results,
        "prediction_results": prediction_results,
    }


def score_submission(
    teacher_dir: Path,
    submission_dir: Path,
    center_threshold_m: float = 2.0,
    sample_tokens: Optional[set[str]] = None,
) -> Dict[str, Any]:
    if center_threshold_m <= 0:
        raise ValueError("center_threshold_m must be positive")
    teacher_dir = Path(teacher_dir).resolve()
    submission_dir = Path(submission_dir).resolve()
    manifest_path = teacher_dir / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"missing teacher manifest: {manifest_path}")
    rows = _load(manifest_path).get("samples", [])
    if sample_tokens is not None:
        rows = [row for row in rows if row["sample_token"] in sample_tokens]

    true_positives = 0
    false_positives = 0
    false_negatives = 0
    center_errors: List[float] = []
    size_errors: List[float] = []
    yaw_errors: List[float] = []
    missing_files = []
    per_frame = []
    for row in rows:
        token = row["sample_token"]
        truth = _load(teacher_dir / row["label_file"]).get("boxes", [])
        prediction_path = submission_dir / f"{token}.json"
        if prediction_path.is_file():
            predictions = _load(prediction_path).get("boxes", [])
        else:
            predictions = []
            missing_files.append(token)
        matches, frame_fp, frame_fn = match_frame_boxes(
            truth, predictions, center_threshold_m
        )
        true_positives += len(matches)
        false_positives += frame_fp
        false_negatives += frame_fn
        for truth_index, prediction_index, center_error in matches:
            truth_box = truth[truth_index]
            prediction_box = predictions[prediction_index]
            center_errors.append(center_error)
            size_errors.append(
                sum(
                    abs(float(a) - float(b))
                    for a, b in zip(
                        truth_box["size_wlh_m"], prediction_box["size_wlh_m"]
                    )
                )
                / 3.0
            )
            yaw_errors.append(_yaw_error(truth_box["yaw_rad"], prediction_box["yaw_rad"]))
        per_frame.append(
            {
                "sample_token": token,
                "ground_truth_cuboids": len(truth),
                "submitted_cuboids": len(predictions),
                "matched_cuboids": len(matches),
                "missing_cuboids": frame_fn,
                "extra_cuboids": frame_fp,
                "tp": len(matches),
                "fp": frame_fp,
                "fn": frame_fn,
            }
        )

    precision_denominator = true_positives + false_positives
    recall_denominator = true_positives + false_negatives
    precision = true_positives / precision_denominator if precision_denominator else 0.0
    recall = true_positives / recall_denominator if recall_denominator else 0.0

    def mean(values: List[float]) -> Optional[float]:
        return sum(values) / len(values) if values else None

    return {
        "teacher_frame_count": len(rows),
        "submitted_frame_count": len(rows) - len(missing_files),
        "missing_frame_count": len(missing_files),
        "center_threshold_m": center_threshold_m,
        "ground_truth_cuboid_count": true_positives + false_negatives,
        "submitted_cuboid_count": true_positives + false_positives,
        "matched_cuboid_count": true_positives,
        "missing_cuboid_count": false_negatives,
        "extra_cuboid_count": false_positives,
        "true_positives": true_positives,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "precision": precision,
        "recall": recall,
        "center_mae_m": mean(center_errors),
        "size_mae_m": mean(size_errors),
        "yaw_mae_rad": mean(yaw_errors),
        "missing_sample_tokens": missing_files,
        "per_frame": per_frame,
    }

