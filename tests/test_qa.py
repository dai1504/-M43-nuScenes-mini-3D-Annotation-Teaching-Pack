import json
import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np

from m43_pack.qa import (
    count_points_in_cuboid,
    cuboid_corners,
    inspect_teacher_frame,
    inspect_teacher_pack,
    score_box_difficulty,
)
from m43_pack.scorer import compare_frame_boxes


class QualityAssuranceTest(unittest.TestCase):
    def setUp(self):
        self.box = {
            "annotation_token": "box",
            "teaching_class": "car",
            "center_xyz_m": [0.0, 0.0, 0.0],
            "size_wlh_m": [2.0, 4.0, 2.0],
            "rotation_wxyz": [1.0, 0.0, 0.0, 0.0],
            "yaw_rad": 0.0,
            "num_lidar_pts": 2,
        }

    def test_corners_and_occupancy(self):
        points = np.asarray([[0, 0, 0, 1, 0], [1.9, 0.9, 0.9, 1, 0], [2.1, 0, 0, 1, 0]])
        self.assertEqual(cuboid_corners(self.box).shape, (8, 3))
        self.assertEqual(count_points_in_cuboid(points, self.box), 2)

    def test_teacher_frame_inspection(self):
        with tempfile.TemporaryDirectory() as directory:
            pack = Path(directory)
            teacher = pack / "teacher"
            student = pack / "student"
            (teacher / "labels").mkdir(parents=True)
            (student / "lidar").mkdir(parents=True)
            manifest = {"samples": [{
                "sample_token": "sample",
                "lidar_file": "lidar/sample.bin",
                "label_file": "labels/sample.json",
                "cameras": [{"channel": "CAM_FRONT"}],
            }]}
            (teacher / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            (teacher / "labels" / "sample.json").write_text(
                json.dumps({"sample_token": "sample", "boxes": [self.box]}), encoding="utf-8"
            )
            with (student / "lidar" / "sample.bin").open("wb") as stream:
                for point in ((0, 0, 0, 1, 0), (1, 0, 0, 1, 0)):
                    stream.write(struct.pack("<5f", *point))
            result = inspect_teacher_frame(teacher, "sample")
            self.assertEqual(result["point_count"], 2)
            self.assertEqual(result["camera_count"], 1)
            self.assertEqual(result["passed_count"], 1)
            self.assertEqual(result["health_score"], 1.0)
            pack_result = inspect_teacher_pack(teacher)
            self.assertEqual(pack_result["frame_count"], 1)
            self.assertEqual(pack_result["box_count"], 1)
            self.assertTrue(pack_result["release_ready"])
            self.assertEqual(len(pack_result["box_insights"]), 1)
            self.assertIn("average_difficulty", pack_result)

    def test_difficulty_score_is_explainable_and_prioritized(self):
        difficult = {
            "center_xyz_m": [40.0, 0.0, 0.0],
            "size_wlh_m": [0.5, 0.5, 0.9],
            "computed_points": 4,
            "source_points": 20,
            "status": "Đạt",
        }
        result = score_box_difficulty(difficult)
        self.assertGreaterEqual(result["difficulty_score"], 50)
        self.assertEqual(result["review_priority"], "P2")
        self.assertIn("LiDAR", result["difficulty_reason"])

        failed = dict(difficult, status="Lỗi")
        self.assertEqual(score_box_difficulty(failed)["review_priority"], "P0")

    def test_frame_comparison_groups_matched_missing_and_extra(self):
        matched_prediction = json.loads(json.dumps(self.box))
        matched_prediction["center_xyz_m"][0] = 0.5
        extra_prediction = json.loads(json.dumps(self.box))
        extra_prediction["annotation_token"] = "extra"
        extra_prediction["center_xyz_m"] = [20.0, 20.0, 0.0]
        result = compare_frame_boxes(
            [self.box], [matched_prediction, extra_prediction], threshold=2.0
        )
        self.assertEqual(result["matched_count"], 1)
        self.assertEqual(result["missing_count"], 0)
        self.assertEqual(result["extra_count"], 1)
        self.assertEqual(result["truth_results"][0]["status"], "Ghép đúng")
        self.assertEqual(result["prediction_results"][1]["status"], "Dư / sai")

        missing = compare_frame_boxes([self.box], [], threshold=2.0)
        self.assertEqual(missing["missing_count"], 1)
        self.assertEqual(missing["truth_results"][0]["status"], "Thiếu")


if __name__ == "__main__":
    unittest.main()
