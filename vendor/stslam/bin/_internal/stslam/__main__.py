"""Command line entry point: ``python -m stslam`` / ``stslam``.

Examples::

    stslam info
    stslam run test_data/20261028_220852/yctc_view --out /tmp/run1
    stslam run <recording> --limit 200 --policy adaptive --progress
"""

from __future__ import annotations

import argparse
import json
import sys

from . import BehaviorPolicy, MapFusionOptions, build_info, fuse_maps, run_recording, set_num_threads


def _cmd_info(_: argparse.Namespace) -> int:
    import stslam

    info = build_info()
    info["module"] = __import__("stslam._stslam", fromlist=["__file__"]).__file__
    print(json.dumps(info, indent=2, sort_keys=True))
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    policy = BehaviorPolicy.ADAPTIVE if args.policy == "adaptive" else BehaviorPolicy.BASELINE
    if args.threads is not None:
        set_num_threads(args.threads)
    summary = run_recording(
        args.directory,
        config=args.config,
        policy=policy,
        limit=args.limit,
        out_dir=args.out,
        progress=args.progress,
        save_map=args.save_map,
        prefetch=args.prefetch,
        preparation_workers=args.preparation_workers,
    )
    results = summary.pop("results", [])
    summary["last_pose"] = (
        results[-1].pose.tolist() if results and results[-1].pose_valid else None
    )
    summary["status"] = str(results[-1].status) if results else "none"
    print(json.dumps(summary, indent=2, sort_keys=True, default=str))
    return 0


def _cmd_fuse(args: argparse.Namespace) -> int:
    options = MapFusionOptions()
    for name in ("max_error", "min_inliers", "min_inlier_ratio", "descriptor_ratio",
                 "reprojection_error", "max_landmarks", "ransac_iterations", "descriptors_per_landmark",
                 "keyframe_candidates", "min_supporting_keyframes", "validation_min_inliers",
                 "min_observation_fraction", "refinement_iterations"):
        value = getattr(args, name)
        if value is not None:
            setattr(options, name, value)
    fusion = fuse_maps(args.archives, options=options, out_dir=args.out)
    report = fusion.report()
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["complete"] else 2


def main(argv: "list[str] | None" = None) -> int:
    parser = argparse.ArgumentParser(prog="stslam", description="ST-SLAM command line tool")
    sub = parser.add_subparsers(dest="command", required=True)

    info = sub.add_parser("info", help="print build provenance of the installed module")
    info.set_defaults(func=_cmd_info)

    run = sub.add_parser("run", help="track a recording directory and export the map")
    run.add_argument("directory")
    run.add_argument("--config", help="YAML config (default: the recording's stslam.yaml)")
    run.add_argument("--out", help="output directory for trajectory.tum / keyframes.tum")
    run.add_argument("--limit", type=int, help="stop after N frames")
    run.add_argument("--threads", type=int, help="number of OpenCV tracking threads")
    run.add_argument("--prefetch", type=int, choices=range(9), default=0,
                     help="number of frames to prepare ahead (default: synchronous)")
    run.add_argument("--preparation-workers", type=int, default=0,
                     help="private image workers when prefetching (0 uses OpenCV)")
    run.add_argument("--policy", choices=("baseline", "adaptive"), default="baseline")
    run.add_argument("--progress", action="store_true")
    run.add_argument("--save-map", action="store_true", help="also save map.json for offline fusion; requires --out")
    run.set_defaults(func=_cmd_run)

    fuse = sub.add_parser("fuse", help="fuse independent map.json archives and export per-run trajectories")
    fuse.add_argument("archives", nargs="+")
    fuse.add_argument("--out", required=True, help="new or empty output directory")
    for name, kind in (("max-error", float), ("min-inliers", int), ("min-inlier-ratio", float),
                       ("descriptor-ratio", float), ("reprojection-error", float),
                       ("max-landmarks", int), ("ransac-iterations", int),
                       ("descriptors-per-landmark", int), ("keyframe-candidates", int),
                       ("min-supporting-keyframes", int), ("validation-min-inliers", int),
                       ("min-observation-fraction", float), ("refinement-iterations", int)):
        fuse.add_argument("--" + name, type=kind)
    fuse.set_defaults(func=_cmd_fuse)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, RuntimeError, OSError, TypeError, OverflowError) as error:
        print(f"stslam: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
