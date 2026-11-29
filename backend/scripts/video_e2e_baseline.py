"""视频处理 E2E：真实 Redis + 真实 YOLO，生成 1 秒 10 帧测试视频并轮询任务。

用法（cwd=backend）：
    python scripts/video_e2e_baseline.py
    python scripts/video_e2e_baseline.py --output ..\\evidence\\video\\logs\\e2e-after-fix.json

脚本仅输出脱敏后的 Redis 主机信息，不打印连接串/密码。
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_REPO_DIR = _BACKEND_DIR.parent
EVIDENCE_PATH = _REPO_DIR / "evidence" / "video" / "logs" / "e2e-baseline.json"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.services import video_pipeline  # noqa: E402
from app.services.video import VideoProcessor  # noqa: E402

TIMEOUT_SECONDS = 180


def create_sample_video(path: Path, *, fps: float = 10.0, frames: int = 10) -> dict:
    """生成指定帧率/帧数的测试视频并返回实测元数据。"""
    width, height = 320, 240
    writer = cv2.VideoWriter(
        str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height)
    )
    if not writer.isOpened():
        raise RuntimeError("无法创建测试视频写入器")
    for index in range(frames):
        frame = np.full((height, width, 3), (index * 20 % 255, 120, 200), dtype=np.uint8)
        cv2.putText(
            frame,
            f"frame {index}",
            (20, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (255, 255, 255),
            2,
        )
        writer.write(frame)
    writer.release()

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError("无法读取测试视频")
    metadata = {
        "fps": float(cap.get(cv2.CAP_PROP_FPS)),
        "frame_count": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
        "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
        "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
    }
    cap.release()
    return metadata


def sha256_short(path: Path) -> str:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return digest[:16].upper()


async def run_e2e(evidence_path: Path = EVIDENCE_PATH) -> dict:
    settings = get_settings()
    processor = VideoProcessor()
    redis = await processor.get_redis()
    await redis.ping()

    work_dir = Path(tempfile.mkdtemp(prefix="yolopest_e2e_"))
    video_path = work_dir / "sample_1s_10f.mp4"
    video_meta = create_sample_video(video_path)
    video_bytes = video_path.read_bytes()

    task_id = ""
    poll_history: list[dict] = []
    payload: dict = {
        "generated_at": datetime.now().astimezone().isoformat(),
        "redis_host": urlsplit(settings.redis_url).hostname,
        "redis_port": urlsplit(settings.redis_url).port,
        "redis_db": (urlsplit(settings.redis_url).path or "/0").lstrip("/"),
        "video": {
            "path": str(video_path),
            "size_bytes": len(video_bytes),
            "sha256_16": sha256_short(video_path),
            **video_meta,
        },
    }

    release_calls: list[int] = []
    sessions: list[video_pipeline.VideoProcessingSession] = []
    original_init = video_pipeline.VideoProcessingSession.__init__
    original_release = video_pipeline.VideoProcessingSession.release

    def tracking_init(self, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003
        original_init(self, *args, **kwargs)
        sessions.append(self)

    def counting_release(self):  # noqa: ANN001
        release_calls.append(1)
        return original_release(self)

    video_pipeline.VideoProcessingSession.__init__ = tracking_init
    video_pipeline.VideoProcessingSession.release = counting_release

    started = time.perf_counter()
    task_id = await processor.create_task(video_bytes)
    create_seconds = time.perf_counter() - started

    deadline = time.time() + TIMEOUT_SECONDS
    status: dict = {}
    while time.time() < deadline:
        status = await processor.get_task_status(task_id)
        poll_history.append(
            {
                "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
                "status": status.get("status"),
                "progress": status.get("progress"),
            }
        )
        if status.get("status") in ("completed", "failed"):
            break
        await asyncio.sleep(0.1)

    e2e_seconds = time.perf_counter() - started
    # 状态 completed 写入后，后台协程还需执行 finally 清理；留出短暂窗口再检查资源
    await asyncio.sleep(0.2)
    result = await processor.get_task_result(task_id)

    annotated = status.get("annotated_video_path")
    annotated_info = {"path": annotated, "exists": False}
    if annotated:
        annotated_path = Path(annotated)
        if annotated_path.is_file():
            cap = cv2.VideoCapture(str(annotated_path))
            annotated_info.update(
                {
                    "exists": True,
                    "size_bytes": annotated_path.stat().st_size,
                    "sha256_16": sha256_short(annotated_path),
                    "frame_count": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
                    "fps": float(cap.get(cv2.CAP_PROP_FPS)),
                }
            )
            cap.release()

    payload.update(
        {
            "task_id": task_id,
            "create_task_seconds": round(create_seconds, 3),
            "e2e_seconds": round(e2e_seconds, 3),
            "status": status.get("status"),
            "final_progress": status.get("progress"),
            "status_history": poll_history,
            "result": result,
            "annotated": annotated_info,
            "resource": {
                "session_created": len(sessions),
                "release_calls": len(release_calls),
                "cap_released": bool(sessions and sessions[0].cap is None),
                "writer_released": bool(sessions and sessions[0].writer is None),
                "temp_output_exists": video_pipeline.output_path_for(task_id)
                and Path(video_pipeline.output_path_for(task_id)).exists(),
            },
            "keys": {
                "task": f"video_task:{task_id}",
                "result": f"video_result:{task_id}",
            },
        }
    )
    video_pipeline.VideoProcessingSession.__init__ = original_init
    video_pipeline.VideoProcessingSession.release = original_release

    # 清理测试产生的 Redis key / 队列项 / 静态文件 / 输入临时目录
    evidence_path.parent.mkdir(parents=True, exist_ok=True)
    evidence_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    await redis.delete(f"video_task:{task_id}")
    await redis.delete(f"video_result:{task_id}")
    await redis.lrem("video_tasks_queue", 0, task_id)
    if annotated and Path(annotated).is_file():
        Path(annotated).unlink()
    video_path.unlink(missing_ok=True)
    try:
        work_dir.rmdir()
    except OSError:
        pass
    await redis.aclose()

    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="视频处理 E2E（真实 Redis + YOLO）")
    parser.add_argument(
        "--output",
        default=str(EVIDENCE_PATH),
        help="结果 JSON 输出路径（默认 evidence/video/logs/e2e-baseline.json）",
    )
    args = parser.parse_args()
    payload = asyncio.run(run_e2e(Path(args.output)))
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    result = payload.get("result") or {}
    resource = payload.get("resource") or {}
    ok = (
        payload.get("status") == "completed"
        and result.get("status") == "success"
        and result.get("processed_frames") == 10
        and bool(result.get("annotated_video_url"))
        and resource.get("cap_released") is True
        and resource.get("writer_released") is True
        and resource.get("temp_output_exists") is False
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
