import json
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path

from m43_pack.builder import build_pack
from m43_pack.cvat import export_cvat
from m43_pack.nuscenes import CAMERA_CHANNELS
from m43_pack.scorer import score_submission
from m43_pack.validator import validate_pack
from m43_pack.web import (
    create_teaching_run,
    discover_nuscenes_datasets,
    discover_trainval_parts,
    extract_submission_zip,
)


def write_table(root: Path, name: str, rows):
    (root / f"{name}.json").write_text(json.dumps(rows), encoding="utf-8")


def make_fixture(tmp_path: Path) -> Path:
    dataroot = tmp_path / "nuscenes"
    tables = dataroot / "v1.0-mini"
    tables.mkdir(parents=True)
    asset = dataroot / "samples" / "LIDAR_TOP" / "one.bin"
    asset.parent.mkdir(parents=True)
    asset.write_bytes(struct.pack("<5f", 1.0, 2.0, 3.0, 0.5, 7.0))
    camera_rows = []
    calibration_rows = [
        {
            "token": "calib",
            "sensor_token": "sensor",
            "translation": [0, 0, 0],
            "rotation": [1, 0, 0, 0],
        }
    ]
    sensor_rows = [{"token": "sensor", "channel": "LIDAR_TOP"}]
    for index, channel in enumerate(CAMERA_CHANNELS):
        camera_asset = dataroot / "samples" / channel / f"camera-{index}.jpg"
        camera_asset.parent.mkdir(parents=True)
        camera_asset.write_bytes(b"fixture-jpeg")
        camera_rows.append(
            {
                "token": f"camera-data-{index}",
                "sample_token": "sample",
                "ego_pose_token": "pose",
                "calibrated_sensor_token": f"camera-calib-{index}",
                "filename": f"samples/{channel}/camera-{index}.jpg",
                "is_key_frame": True,
            }
        )
        calibration_rows.append(
            {
                "token": f"camera-calib-{index}",
                "sensor_token": f"camera-sensor-{index}",
                "translation": [0, 0, 0],
                "rotation": [1, 0, 0, 0],
                "camera_intrinsic": [[100, 0, 50], [0, 100, 40], [0, 0, 1]],
            }
        )
        sensor_rows.append(
            {"token": f"camera-sensor-{index}", "channel": channel}
        )
    write_table(tables, "scene", [{"token": "scene", "name": "scene-0001"}])
    write_table(
        tables,
        "sample",
        [{"token": "sample", "scene_token": "scene", "timestamp": 123, "prev": "", "next": ""}],
    )
    write_table(
        tables,
        "sample_data",
        [
            {
                "token": "lidar-data",
                "sample_token": "sample",
                "ego_pose_token": "pose",
                "calibrated_sensor_token": "calib",
                "filename": "samples/LIDAR_TOP/one.bin",
                "is_key_frame": True,
            }
        ]
        + camera_rows,
    )
    write_table(
        tables,
        "sample_annotation",
        [
            {
                "token": "ann",
                "sample_token": "sample",
                "instance_token": "instance",
                "translation": [4, 2, 1],
                "size": [2, 4, 1.5],
                "rotation": [1, 0, 0, 0],
                "num_lidar_pts": 8,
                "visibility_token": "4",
            }
        ],
    )
    write_table(tables, "instance", [{"token": "instance", "category_token": "category"}])
    write_table(tables, "category", [{"token": "category", "name": "vehicle.car"}])
    write_table(
        tables,
        "ego_pose",
        [{"token": "pose", "translation": [0, 0, 0], "rotation": [1, 0, 0, 0]}],
    )
    write_table(
        tables,
        "calibrated_sensor",
        calibration_rows,
    )
    write_table(tables, "sensor", sensor_rows)
    return dataroot


class PackTest(unittest.TestCase):
    def test_build_refuses_nonempty_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dataroot = make_fixture(root)
            output = root / "pack"
            output.mkdir()
            marker = output / "keep.txt"
            marker.write_text("existing work", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                build_pack({"dataroot": str(dataroot), "output": str(output)})
            self.assertEqual(marker.read_text(encoding="utf-8"), "existing work")

    def test_validator_rejects_empty_ground_truth_and_escaping_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dataroot = make_fixture(root)
            output = root / "pack"
            build_pack({"dataroot": str(dataroot), "output": str(output), "asset_mode": "copy"})

            label_path = output / "teacher" / "labels" / "sample.json"
            label = json.loads(label_path.read_text(encoding="utf-8"))
            label["boxes"] = []
            label_path.write_text(json.dumps(label), encoding="utf-8")
            result = validate_pack(output)
            self.assertFalse(result["ok"])
            self.assertEqual(result["gt_fidelity"], 0.0)
            self.assertIn("pack contains no ground-truth cuboids", result["errors"])

            manifest_path = output / "student" / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["samples"][0]["lidar_file"] = "../../outside.bin"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            result = validate_pack(output)
            self.assertIn("sample sample: invalid lidar asset path", result["errors"])

    def test_build_and_validate_pack(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dataroot = make_fixture(root)
            output = root / "pack"
            metadata = build_pack(
                {
                    "dataroot": str(dataroot),
                    "output": str(output),
                    "asset_mode": "copy",
                    "max_samples": 10,
                }
            )
            self.assertEqual(metadata["sample_count"], 1)
            self.assertEqual(metadata["box_count"], 1)
            self.assertEqual(metadata["camera_asset_count"], 6)
            result = validate_pack(output)
            self.assertTrue(result["ok"])
            self.assertEqual(result["import_success"], 1.0)
            self.assertEqual(result["gt_fidelity"], 1.0)
            cvat_result = export_cvat(output, root / "m43-cvat.zip", job_count=1)
            self.assertEqual(cvat_result["frame_count"], 1)
            self.assertEqual(cvat_result["point_count"], 1)
            self.assertEqual(cvat_result["camera_count"], 6)
            with zipfile.ZipFile(root / "m43-cvat.zip") as archive:
                names = archive.namelist()
                self.assertIn("related_images/0000_sample_pcd/00_cam_front.jpg", names)
                self.assertIn("related_images/0000_sample_pcd/00_cam_front.jpg.json", names)
                self.assertIn(
                    "related_images/0000_sample_pcd/05_cam_front_left.jpg", names
                )
                self.assertIn("pointcloud/0000_sample.pcd", names)
                calibration = json.loads(
                    archive.read(
                        "related_images/0000_sample_pcd/00_cam_front.jpg.json"
                    )
                )
                self.assertEqual(calibration["format"], "cvat-image-meta")
                self.assertEqual(len(calibration["extrinsic_matrix"]), 3)
                self.assertEqual(len(calibration["extrinsic_matrix"][0]), 4)
                pcd = archive.read("pointcloud/0000_sample.pcd")
                self.assertIn(b"FIELDS x y z intensity", pcd[:256])
                self.assertIn(b"POINTS 1", pcd[:256])
            submission = root / "submission"
            submission.mkdir()
            teacher_label = output / "teacher" / "labels" / "sample.json"
            (submission / "sample.json").write_text(
                teacher_label.read_text(encoding="utf-8"), encoding="utf-8"
            )
            score = score_submission(output / "teacher", submission)
            self.assertEqual(score["precision"], 1.0)
            self.assertEqual(score["recall"], 1.0)
            self.assertEqual(score["center_mae_m"], 0.0)
            self.assertEqual(score["ground_truth_cuboid_count"], 1)
            self.assertEqual(score["submitted_cuboid_count"], 1)
            self.assertEqual(score["matched_cuboid_count"], 1)
            self.assertEqual(score["missing_cuboid_count"], 0)
            self.assertEqual(score["extra_cuboid_count"], 0)
            self.assertEqual(score["missing_frame_count"], 0)
            self.assertEqual(score["per_frame"][0]["ground_truth_cuboids"], 1)

    def test_web_run_and_safe_submission_extract(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dataroot = make_fixture(root)
            catalog = discover_nuscenes_datasets(dataroot)
            self.assertEqual(catalog["v1.0-mini"]["scene_count"], 1)
            self.assertEqual(catalog["v1.0-mini"]["sample_count"], 1)
            self.assertTrue(catalog["v1.0-mini"]["has_ground_truth"])
            self.assertEqual(catalog["v1.0-mini"]["available_lidar_count"], 1)
            self.assertEqual(catalog["v1.0-mini"]["ready_scene_count"], 1)
            result = create_teaching_run(
                dataroot,
                root / "runs",
                max_samples=1,
                seed=43,
                job_count=1,
                scene_names=["scene-0001"],
                selection_mode="sequential",
            )
            self.assertEqual(result["validation"]["import_success"], 1.0)
            self.assertTrue(Path(result["student_zip"]).is_file())
            self.assertTrue(Path(result["teacher_zip"]).is_file())
            self.assertEqual(result["metadata"]["selection_mode"], "sequential")
            with zipfile.ZipFile(result["teacher_zip"]) as archive:
                self.assertIn("teacher/labels/sample.json", archive.namelist())

            submission_zip = root / "submission.zip"
            with zipfile.ZipFile(submission_zip, "w") as archive:
                archive.writestr("nested/sample.json", '{"boxes": []}')
                archive.writestr("notes.txt", "ignored")
            extracted = extract_submission_zip(
                submission_zip.read_bytes(), root / "extracted"
            )
            self.assertEqual((extracted / "sample.json").read_text(), '{"boxes": []}')

    def test_trainval_part_catalog_detects_archive_and_marker(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dataroot = root / "nuscenes"
            dataroot.mkdir()
            archive = root / "v1.0-trainval02_lidar.tgz"
            archive.write_bytes(b"lidar")
            (dataroot / ".v1.0-trainval06_keyframes.txt").write_text("extracted")

            parts = discover_trainval_parts(dataroot)

            self.assertEqual(len(parts), 10)
            self.assertEqual(parts[1]["scene_count"], 85)
            lidar = next(asset for asset in parts[1]["assets"] if asset["type"] == "lidar")
            self.assertTrue(lidar["downloaded"])
            self.assertFalse(lidar["extracted"])
            keyframes = next(
                asset for asset in parts[5]["assets"] if asset["type"] == "keyframes"
            )
            self.assertTrue(keyframes["downloaded"])
            self.assertTrue(keyframes["extracted"])


if __name__ == "__main__":
    unittest.main()

