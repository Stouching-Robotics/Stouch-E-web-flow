"""ST-SLAM: closed-source visual / visual-inertial SLAM for Python.

The compiled engine lives in the private extension module ``stslam._stslam``.
Every public name below is re-exported from it; the helpers in this file only
add convenience on top (batch processing, pose conversion, plotting-free
trajectory utilities).

Typical use::

    import stslam

    session = stslam.Session("test_data/<rec>/yctc_view/stslam.yaml")
    reader = stslam.RecordingReader("test_data/<rec>/yctc_view")
    for frame in reader:
        result = session.track(frame)
        if result.pose_valid:
            print(result.timestamp, result.pose[:3, 3])
    session.export_trajectory("trajectory.tum", "tum")
"""

from __future__ import annotations

from typing import Any, Dict, Iterator, List, Optional

import numpy as np

# Keep directory handles alive: Python 3.8+ no longer searches PATH for
# extension dependencies on Windows. Only trust the package's bundled DLLs.
import os as _os
from pathlib import Path as _Path
_dll_directories = []
if _os.name == "nt":
    for _directory in (_Path(__file__).parent, _Path(__file__).parent / "_libs"):
        if _directory.is_dir():
            _dll_directories.append(_os.add_dll_directory(str(_directory)))

from ._stslam import (  # noqa: F401  (re-exported public API)
    NO_ID,
    BehaviorPolicy,
    AttitudeMemory,
    Config,
    FrameInput,
    FramePreparer,
    PreparedFrame,
    FrameResult,
    MapInfo,
    MapFusionOptions,
    OfflineMapFusion,
    RecordingReader,
    SensorMode,
    Session,
    SessionMetrics,
    TrackingStatus,
    TrajectoryFormat,
    build_info,
    get_num_threads,
    set_num_threads,
)

__all__ = [
    "NO_ID",
    "BehaviorPolicy",
    "AttitudeMemory",
    "Config",
    "FrameInput",
    "FramePreparer",
    "PreparedFrame",
    "FrameResult",
    "MapInfo",
    "MapFusionOptions",
    "OfflineMapFusion",
    "RecordingReader",
    "SensorMode",
    "Session",
    "SessionMetrics",
    "TrackingStatus",
    "TrajectoryFormat",
    "build_info",
    "get_num_threads",
    "set_num_threads",
    "__version__",
    "run_recording",
    "fuse_maps",
    "prepare_frames",
    "poses_from_trajectory",
    "relative_poses",
    "trajectory_length",
]

__version__ = build_info()["version"]

# --------------------------------------------------------------------------- #
# Pose helpers
# --------------------------------------------------------------------------- #
def poses_from_trajectory(results: List[FrameResult], *, include_predictions: bool = False) -> np.ndarray:
    """Stack visual/reconstructed history poses; opt in to causal IMU predictions."""
    selected = [r.pose for r in results if (
        getattr(r, "output_valid", r.pose_valid) if include_predictions else (r.pose_valid or getattr(r, "history_reconstructed", False))
    )]
    return np.stack(selected, axis=0) if selected else np.zeros((0, 4, 4), dtype=np.float64)


def relative_poses(poses: np.ndarray) -> np.ndarray:
    """Consecutive relative motions ``inv(T[i]) @ T[i+1]`` for an (N, 4, 4) stack."""
    if len(poses) < 2:
        return np.zeros((0, 4, 4), dtype=np.float64)
    inv = np.linalg.inv(poses[:-1])
    return np.einsum("nij,njk->nik", inv, poses[1:])


def trajectory_length(results: List[FrameResult]) -> float:
    """Path length in metres over the valid poses of ``results``."""
    poses = poses_from_trajectory(results)
    if len(poses) < 2:
        return 0.0
    return float(np.linalg.norm(np.diff(poses[:, :3, 3], axis=0), axis=1).sum())


def prepare_frames(session: Session, frames, *, prefetch: int = 2, workers: int = 0) -> Iterator[PreparedFrame]:
    """Prepare images ahead on one worker, preserving input order and all frames.

    At most ``prefetch`` frames are submitted. Consume with track_prepared().
    Close the generator on early exit; input iteration must be finite or
    interruptible by its owner. Reset/load/start_map invalidate prepared frames.
    ``workers=0`` uses OpenCV; a positive count selects a private image pool.
    This overlaps image-only work, never map updates, and does not promise a
    frame rate. Measure arrival-to-result latency to detect upstream backlog.
    """
    if not isinstance(prefetch, int) or isinstance(prefetch, bool) or not 1 <= prefetch <= 8:
        raise ValueError("prefetch must be an integer between 1 and 8")
    from concurrent.futures import ThreadPoolExecutor
    from collections import deque
    preparer = session.frame_preparer(workers)
    source = iter(frames)
    def one():
        try:
            frame = next(source)
        except StopIteration:
            return None
        return preparer.prepare(frame)
    with ThreadPoolExecutor(max_workers=1, thread_name_prefix="stslam-prepare") as worker:
        pending = deque(worker.submit(one) for _ in range(prefetch))
        try:
            while pending:
                prepared = pending.popleft().result()
                if prepared is None:
                    break
                yield prepared
                pending.append(worker.submit(one))
        finally:
            for future in pending:
                future.cancel()


# --------------------------------------------------------------------------- #
# Batch helper
# --------------------------------------------------------------------------- #
def fuse_maps(archives, *, options: Optional[MapFusionOptions] = None,
              out_dir=None) -> OfflineMapFusion:
    """Fuse independent .json or .json.gz archives using the native STSLAM engine.

    ``archives`` is a nonempty iterable of paths, in reference selection order.
    Return an OfflineMapFusion, including on partial alignment: inspect report()
    before using the trajectories. trajectory(i) excludes disconnected maps by
    default and includes invalid records, just like Session.trajectory().
    ``out_dir`` optionally exports all results to a new or empty directory.
    No subprocess, map parsing in Python, or disk output is required for fusion.
    """
    if isinstance(archives, (str, bytes, _os.PathLike)):
        raise TypeError("archives must be an iterable of map paths, not one path")
    paths = list(archives)
    if not paths:
        raise ValueError("archives must contain at least one map path")
    fusion = OfflineMapFusion(options if options is not None else MapFusionOptions())
    for path in paths:
        fusion.add_archive(path)
    fusion.fuse()
    if out_dir is not None:
        fusion.write(out_dir)
    return fusion


def run_recording(
    directory: str,
    *,
    config: Optional[Any] = None,
    policy: BehaviorPolicy = BehaviorPolicy.BASELINE,
    limit: Optional[int] = None,
    out_dir: Optional[str] = None,
    save_map: bool = False,
    progress: bool = False,
    prefetch: int = 0,
    preparation_workers: int = 0,
) -> Dict[str, Any]:
    """Track a whole ``rv_collect_recording`` directory.

    Parameters
    ----------
    directory:
        Recording directory (the one containing ``yctc_view/`` or holding the
        ``stereo.mp4`` + ``imu.csv`` pair directly).
    config:
        ``Config``, YAML path or ``None`` to use the recording's own
        ``stslam.yaml``.
    policy:
        ``BehaviorPolicy.BASELINE`` or ``ADAPTIVE``.
    limit:
        Stop after this many frames (useful for smoke tests).
    out_dir:
        When given, ``trajectory.tum`` and ``keyframes.tum`` are written there.
    save_map:
        Also save map.json.gz for later fusion; requires out_dir. Default False.
    progress:
        Print a one-line progress summary after every processed frame.
    prefetch:
        0 keeps serial processing; 1..8 enables deterministic image preparation
        on one producer, with that many frames in flight. Map updates stay serial.
    preparation_workers:
        0 uses OpenCV for image work; 1..64 creates a private image worker pool.
        Size this together with set_num_threads(), within the machine CPU budget.

    Returns
    -------
    dict with ``frames``, ``tracked``, ``lost``, ``fps``, ``trajectory_length``,
    ``maps``, ``metrics``, ``outputs`` and the frame results (``results``).
    """
    import os
    import time

    if save_map and not out_dir:
        raise ValueError("save_map=True requires out_dir")
    reader = RecordingReader(directory)
    session = Session(config if config is not None else reader.config, policy)

    if not isinstance(prefetch, int) or isinstance(prefetch, bool) or not 0 <= prefetch <= 8:
        raise ValueError("prefetch must be an integer between 0 and 8")
    from itertools import islice
    frames = reader if limit is None else islice(reader, max(0, limit))
    prepared = prepare_frames(session, frames, prefetch=prefetch, workers=preparation_workers) if prefetch else None
    results: List[FrameResult] = []
    tracked = lost = 0
    started = time.perf_counter()
    try:
        for index, frame in enumerate(prepared if prepared is not None else frames):
            result = session.track_prepared(frame) if prepared is not None else session.track(frame)
            results.append(result)
            if result.pose_valid:
                tracked += 1
            elif result.status == TrackingStatus.LOST:
                lost += 1
            if progress:
                print(f"[stslam] {index + 1:6d} frames, {tracked:6d} tracked", flush=True)
        elapsed = time.perf_counter() - started
        session.stop()

        outputs: Dict[str, str] = {}
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
            outputs["trajectory"] = os.path.join(out_dir, "trajectory.tum")
            outputs["keyframes"] = os.path.join(out_dir, "keyframes.tum")
            session.export_trajectory(outputs["trajectory"], "tum")
            session.export_keyframes(outputs["keyframes"], "tum")
            if save_map:
                outputs["map"] = os.path.join(out_dir, "map.json.gz")
                session.save(outputs["map"])

        metrics = session.metrics().to_dict()
        return {
            "directory": directory,
            "frames": len(results),
            "tracked": tracked,
            "lost": lost,
            "elapsed": elapsed,
            "fps": len(results) / elapsed if elapsed > 0 else 0.0,
            "trajectory_length": trajectory_length(results),
            "maps": [
                {"id": m.id, "keyframes": m.keyframes, "landmarks": m.landmarks, "metric": m.metric}
                for m in session.maps()
            ],
            "metrics": metrics,
            "recording_stereo_calibration": reader.stereo_calibration,
            "outputs": outputs,
            "results": results,
        }
    finally:
        if prepared is not None:
            prepared.close()
        session.stop()
