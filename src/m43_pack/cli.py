"""Command-line entry point."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Optional, Sequence

from .builder import build_pack
from .cvat import export_cvat
from .scorer import score_submission
from .simulator import simulate_jobs
from .validator import validate_pack


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="m43-pack")
    subparsers = parser.add_subparsers(dest="command", required=True)
    build = subparsers.add_parser("build", help="build a student/teacher pack")
    build.add_argument("--config", type=Path, required=True)
    validate = subparsers.add_parser("validate", help="validate a generated pack")
    validate.add_argument("--pack-dir", type=Path, required=True)
    cvat = subparsers.add_parser("export-cvat", help="create a CVAT 3D Velodyne archive")
    cvat.add_argument("--pack-dir", type=Path, required=True)
    cvat.add_argument("--output", type=Path, required=True)
    cvat.add_argument("--job-count", type=int, default=5)
    score = subparsers.add_parser("score", help="score student cuboids against teacher GT")
    score.add_argument("--teacher-dir", type=Path, required=True)
    score.add_argument("--submission-dir", type=Path, required=True)
    score.add_argument("--center-threshold-m", type=float, default=2.0)
    simulate = subparsers.add_parser("simulate", help="simulate five annotation jobs")
    simulate.add_argument("--teacher-dir", type=Path, required=True)
    simulate.add_argument("--assignments", type=Path, required=True)
    simulate.add_argument("--output-dir", type=Path, required=True)
    simulate.add_argument("--seed", type=int, default=43)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "build":
        config_path = args.config.resolve()
        config = json.loads(config_path.read_text(encoding="utf-8"))
        result = build_pack(config, config_path.parent.parent)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.command == "export-cvat":
        result = export_cvat(args.pack_dir, args.output, args.job_count)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.command == "score":
        result = score_submission(
            args.teacher_dir, args.submission_dir, args.center_threshold_m
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.command == "simulate":
        result = simulate_jobs(
            args.teacher_dir, args.assignments, args.output_dir, args.seed
        )
        summary = {
            member: {
                "precision": report["precision"],
                "recall": report["recall"],
                "center_mae_m": report["center_mae_m"],
                "yaw_mae_rad": report["yaw_mae_rad"],
            }
            for member, report in result["members"].items()
        }
        print(json.dumps({"members": summary, "overall": result["overall"]}, indent=2))
        return 0
    result = validate_pack(args.pack_dir)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

