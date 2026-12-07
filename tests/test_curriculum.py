import json
import tempfile
import unittest
from pathlib import Path

from m43_pack.curriculum import score_frame_difficulty, select_curriculum_frames


class CurriculumTest(unittest.TestCase):
    def test_score_and_smart_selection_are_explainable(self):
        easy = [
            {
                "teaching_class": "car",
                "num_lidar_pts": 120,
                "visibility_token": "4",
                "center_xyz_m": [5, 2, 0],
            }
        ]
        hard = [
            {
                "teaching_class": f"class-{index}",
                "num_lidar_pts": 4,
                "visibility_token": "1",
                "center_xyz_m": [35, index, 0],
            }
            for index in range(10)
        ]
        self.assertEqual(score_frame_difficulty(easy)["difficulty_level"], "Dễ")
        self.assertEqual(score_frame_difficulty(hard)["difficulty_level"], "Khó")

        with tempfile.TemporaryDirectory() as tmp:
            teacher = Path(tmp)
            (teacher / "labels").mkdir()
            samples = []
            for index, boxes in enumerate((easy, hard)):
                token = f"sample-{index}"
                label_file = f"labels/{token}.json"
                (teacher / label_file).write_text(
                    json.dumps({"sample_token": token, "boxes": boxes}), encoding="utf-8"
                )
                samples.append(
                    {
                        "sample_token": token,
                        "label_file": label_file,
                        "timestamp_us": index,
                    }
                )
            (teacher / "manifest.json").write_text(
                json.dumps({"samples": samples}), encoding="utf-8"
            )
            self.assertEqual(
                select_curriculum_frames(teacher, "Khó", 1)[0]["sample_token"],
                "sample-1",
            )


if __name__ == "__main__":
    unittest.main()
