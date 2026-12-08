from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from m43_pack.cvat_sync import cvat_annotations_to_submission
from m43_pack.tracking import analyze_tracking


def cuboid(instance: str, x: float, track_id: str | None = None):
    row = {
        "annotation_token": f"annotation-{instance}-{x}",
        "instance_token": instance,
        "teaching_class": "car",
        "center_xyz_m": [x, 0, 0],
        "size_wlh_m": [2, 4, 1.5],
        "yaw_rad": 0,
    }
    if track_id:
        row["track_id"] = track_id
        row["instance_token"] = track_id
    return row


class TrackingTest(unittest.TestCase):
    def test_detects_id_switch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            teacher = root / "teacher"
            submission = root / "submission"
            (teacher / "labels").mkdir(parents=True)
            submission.mkdir()
            samples = []
            for index in range(3):
                token = f"sample-{index}"
                label_file = f"labels/{token}.json"
                truth = cuboid("truth-track", float(index))
                (teacher / label_file).write_text(
                    json.dumps({"boxes": [truth]}), encoding="utf-8"
                )
                samples.append(
                    {
                        "sample_token": token,
                        "label_file": label_file,
                        "timestamp_us": index * 1_000_000,
                    }
                )
                prediction = cuboid("unused", float(index), "A" if index < 2 else "B")
                (submission / f"{token}.json").write_text(
                    json.dumps({"boxes": [prediction]}), encoding="utf-8"
                )
            (teacher / "manifest.json").write_text(
                json.dumps({"samples": samples}), encoding="utf-8"
            )
            result = analyze_tracking(teacher, submission)
            self.assertEqual(result["multi_frame_track_count"], 1)
            self.assertEqual(result["id_switch_count"], 1)
            self.assertAlmostEqual(result["tracks"][0]["distance_m"], 2.0)

    def test_converts_cvat_3d_cuboid_points(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            annotations = {
                "shapes": [
                    {
                        "id": 9,
                        "frame": 0,
                        "label_id": 2,
                        "type": "cuboid",
                        "points": [1, 2, 3, 0, 0, 0.4, 4, 2, 1.5],
                    }
                ],
                "tracks": [],
            }
            cvat_annotations_to_submission(
                annotations, {2: "car"}, {0: "sample"}, output
            )
            payload = json.loads((output / "sample.json").read_text(encoding="utf-8"))
            box = payload["boxes"][0]
            self.assertEqual(box["center_xyz_m"], [1.0, 2.0, 3.0])
            self.assertEqual(box["size_wlh_m"], [2.0, 4.0, 1.5])
            self.assertEqual(box["teaching_class"], "car")


if __name__ == "__main__":
    unittest.main()
