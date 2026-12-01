"""Read the nuScenes relational JSON tables needed by the teaching pack."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List


REQUIRED_TABLES = (
    "scene",
    "sample",
    "sample_data",
    "sample_annotation",
    "instance",
    "category",
    "ego_pose",
    "calibrated_sensor",
    "sensor",
)

CAMERA_CHANNELS = (
    "CAM_FRONT",
    "CAM_FRONT_RIGHT",
    "CAM_BACK_RIGHT",
    "CAM_BACK",
    "CAM_BACK_LEFT",
    "CAM_FRONT_LEFT",
)


class NuScenesTables:
    def __init__(self, dataroot: Path, version: str = "v1.0-mini") -> None:
        self.dataroot = Path(dataroot).resolve()
        self.version = version
        self.table_dir = self.dataroot / version
        if not self.table_dir.is_dir():
            raise FileNotFoundError(
                f"missing nuScenes metadata directory: {self.table_dir}. "
                "Extract v1.0-mini.tgz under dataroot first."
            )
        self.tables: Dict[str, List[Dict[str, Any]]] = {}
        self.by_token: Dict[str, Dict[str, Dict[str, Any]]] = {}
        for name in REQUIRED_TABLES:
            path = self.table_dir / f"{name}.json"
            if not path.is_file():
                raise FileNotFoundError(f"missing required table: {path}")
            records = json.loads(path.read_text(encoding="utf-8"))
            self.tables[name] = records
            self.by_token[name] = {record["token"]: record for record in records}
        self._add_reverse_indexes()

    def _add_reverse_indexes(self) -> None:
        """Add the convenient ``sample.data`` and ``sample.anns`` devkit fields.

        These fields are created at runtime by the official devkit and are not
        persisted in the raw sample.json table.
        """
        for sample in self.tables["sample"]:
            sample["data"] = {}
            sample["anns"] = []
        for data in self.tables["sample_data"]:
            if not data.get("is_key_frame"):
                continue
            calibrated = self.get("calibrated_sensor", data["calibrated_sensor_token"])
            sensor = self.get("sensor", calibrated["sensor_token"])
            self.get("sample", data["sample_token"])["data"][sensor["channel"]] = data["token"]
        for annotation in self.tables["sample_annotation"]:
            self.get("sample", annotation["sample_token"])["anns"].append(annotation["token"])

    def get(self, table: str, token: str) -> Dict[str, Any]:
        try:
            return self.by_token[table][token]
        except KeyError as error:
            raise KeyError(f"unknown {table} token: {token}") from error

    def records(self, table: str) -> Iterable[Dict[str, Any]]:
        return self.tables[table]

    def category_for_annotation(self, annotation: Dict[str, Any]) -> str:
        instance = self.get("instance", annotation["instance_token"])
        category = self.get("category", instance["category_token"])
        return str(category["name"])

    def lidar_data(self, sample: Dict[str, Any]) -> Dict[str, Any]:
        for token in sample["data"].values():
            data = self.get("sample_data", token)
            calibrated = self.get("calibrated_sensor", data["calibrated_sensor_token"])
            sensor = self.get("sensor", calibrated["sensor_token"])
            if sensor["channel"] == "LIDAR_TOP":
                return data
        raise ValueError(f"sample {sample['token']} has no LIDAR_TOP data")

    def camera_data(self, sample: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
        """Return available keyframe camera records in a stable CVAT display order."""
        cameras: Dict[str, Dict[str, Any]] = {}
        for channel in CAMERA_CHANNELS:
            token = sample["data"].get(channel)
            if token:
                cameras[channel] = self.get("sample_data", token)
        return cameras

