"""视频重构保留缺陷的最小复现脚本（仅观察，不修复）。

覆盖：
- D1：高帧率视频使用“已处理帧序号”计算 timestamp/进度；
- D2：检测异常时 VideoCapture/VideoWriter 未释放，后台任务无引用/取消处理；
- D3：fps=0、frame_count=0 的除零保护缺失。

用法（cwd=backend）：
    python scripts/video_defect_probe.py
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_REPO_DIR = _BACKEND_DIR.parent
OUTPUT = _REPO_DIR / "evidence" / "refactor" / "logs" / "defect-probe.json"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from app.services import video_pipeline  # noqa: E402
from app.core.config import get_settings  # noqa: E402


def create_sample_video(path: Path, *, fps: float, frames: int) -> None:
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (160, 120))
    for index in range(frames):
        frame = np.full((120, 160, 3), (index * 20 % 255, 120, 200), dtype=np.uint8)
        writer.write(frame)
    writer.release()


def probe_d1() -> dict:
    work_dir = Path(tempfile.mkdtemp(prefix="yolopest_d1_"))
    video_path = work_dir / "high_fps.mp4"
    output_path = work_dir / "out.webm"
    create_sample_video(video_path, fps=60.0, frames=10)
    session = video_pipeline.VideoProcessingSession(
        video_path, lambda _: [], output_path=output_path
    )
    session.open()
    progress = list(session.iter_frames())
    timestamps = [item["timestamp"] for item in session.results]
    frame_indices = [item["frame_index"] for item in session.results]
    expected_timestamps = [int(index / 60.0 * 1000) for index in frame_indices]
    expected_progress = [int(index / 10 * 100) for index in range(10)]
    session.release()
    for path in (video_path, output_path):
        path.unlink(missing_ok=True)
    work_dir.rmdir()
    return {
        "processed_frames": session.processed_frames,
        "frame_indices": frame_indices,
        "timestamps_ms": timestamps,
        "expected_timestamps_ms": expected_timestamps,
        "progress_sequence": progress,
        "expected_progress_sequence": expected_progress,
        "observed": timestamps != expected_timestamps or progress != expected_progress,
    }


def probe_d3() -> dict:
    results: dict[str, str] = {}
    for name, func in (
        ("fps_zero", lambda: video_pipeline.compute_video_length(10, 0.0)),
        ("frame_count_zero", lambda: video_pipeline.compute_progress(0, 0)),
    ):
        try:
            func()
            results[name] = "no_error"
        except Exception as exc:  # noqa: BLE001 - 复现脚本需要记录异常类型
            results[name] = type(exc).__name__
    return results


def probe_d2_local() -> dict:
    work_dir = Path(tempfile.mkdtemp(prefix="yolopest_d2_"))
    video_path = work_dir / "input.mp4"
    output_path = work_dir / "out.webm"
    create_sample_video(video_path, fps=10.0, frames=3)

    def explode(_: bytes) -> list:
        raise RuntimeError("detector exploded")

    session = video_pipeline.VideoProcessingSession(
        video_path, explode, output_path=output_path
    )
    session.open()
    try:
        for _ in session.iter_frames():
            pass
    except RuntimeError:
        pass
    observed = {
        "cap_open_after_error": bool(session.cap and session.cap.isOpened()),
        "writer_open_after_error": bool(session.writer and session.writer.isOpened()),
        "output_file_exists": output_path.exists(),
    }
    session.release()
    for path in (video_path, output_path):
        path.unlink(missing_ok=True)
    work_dir.rmdir()
    return observed


async def probe_d2_redis() -> dict:
    from app.services import video as video_module
    from app.services.video import VideoProcessor, VideoTaskStatus

    processor = VideoProcessor()
    redis = await processor.get_redis()
    await redis.ping()

    work_dir = Path(tempfile.mkdtemp(prefix="yolopest_d2r_"))
    video_path = work_dir / "input.mp4"
    create_sample_video(video_path, fps=10.0, frames=5)
    video_bytes = video_path.read_bytes()

    release_calls: list[int] = []
    original_release = video_pipeline.VideoProcessingSession.release
    original_predict = video_module.detector.predict

    def counting_release(self):
        release_calls.append(1)
        return original_release(self)

    def exploding_predict(_: bytes) -> list:
        raise RuntimeError("detector exploded (redis probe)")

    video_pipeline.VideoProcessingSession.release = counting_release
    video_module.detector.predict = exploding_predict
    task_id = ""
    status: dict = {}
    try:
        task_id = await processor.create_task(video_bytes)
        deadline = time.time() + 30
        while time.time() < deadline:
            status = await processor.get_task_status(task_id)
            if status.get("status") in (VideoTaskStatus.FAILED, VideoTaskStatus.COMPLETED):
                break
            await asyncio.sleep(0.1)
        temp_output = Path(video_pipeline.output_path_for(task_id))
        observed = {
            "task_id": task_id,
            "status": status.get("status"),
            "error": status.get("error"),
            "release_calls": len(release_calls),
            "temp_output_exists_after_error": temp_output.exists(),
            "redis_host": urlsplit(get_settings().redis_url).hostname,
        }
        temp_output.unlink(missing_ok=True)
    finally:
        video_pipeline.VideoProcessingSession.release = original_release
        video_module.detector.predict = original_predict
        if task_id:
            await redis.delete(f"video_task:{task_id}")
            await redis.delete(f"video_result:{task_id}")
            await redis.lrem("video_tasks_queue", 0, task_id)
        await redis.aclose()
        video_path.unlink(missing_ok=True)
        try:
            work_dir.rmdir()
        except OSError:
            pass
    return observed


def main() -> int:
    payload = {
        "d1": probe_d1(),
        "d2_local": probe_d2_local(),
        "d2_redis": asyncio.run(probe_d2_redis()),
        "d3": probe_d3(),
    }
    payload["observed"] = {
        "d1": bool(payload["d1"]["observed"]),
        "d2": bool(
            payload["d2_local"]["cap_open_after_error"]
            and payload["d2_local"]["writer_open_after_error"]
            and payload["d2_redis"]["status"] == "failed"
            and payload["d2_redis"]["release_calls"] == 0
        ),
        "d3": payload["d3"]["fps_zero"] == "ZeroDivisionError"
        and payload["d3"]["frame_count_zero"] == "ZeroDivisionError",
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if all(payload["observed"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
