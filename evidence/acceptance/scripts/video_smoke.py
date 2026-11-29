"""t15 验收：Redis ping + 一次真实视频任务冒烟（真实模型 + 真实 Redis + 合成视频）。

运行（cwd=backend，PYTHONPATH=backend）：
  python ..\evidence\acceptance\scripts\video_smoke.py
输出由调用方 Tee 到 evidence/acceptance/video-smoke.log。
不修改业务源码；结束后清理 Redis key 与生成的视频文件。
"""
from __future__ import annotations

import asyncio
import json
import os
import tempfile
import time
import uuid
from pathlib import Path

import cv2
import numpy as np
from redis.asyncio import Redis

REPO = Path(__file__).resolve().parents[3]
BACKEND = REPO / "backend"
import sys  # noqa: E402

sys.path.insert(0, str(BACKEND))

from app.core.config import get_settings  # noqa: E402
from app.services import video_pipeline  # noqa: E402


def _make_video(path: Path, fps: float = 30.0, frames: int = 30, size=(320, 240)) -> None:
    width, height = size
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))
    assert writer.isOpened()
    for i in range(frames):
        frame = np.full((height, width, 3), 40, dtype=np.uint8)
        x = 10 + (i * 4) % (width - 80)
        cv2.rectangle(frame, (x, 30), (x + 60, 90), (0, 200, 0), -1)
        writer.write(frame)
    writer.release()


def _mask(url: str) -> str:
    if "@" in url:
        return url.split("//")[0] + "//:***@" + url.split("@")[-1]
    return url


async def main() -> int:
    settings = get_settings()
    print(f"REDIS_URL(掩码)={_mask(settings.redis_url)}")
    client = Redis.from_url(settings.redis_url)
    ping_start = time.time()
    pong = await client.ping()
    print(f"Redis ping={pong} 耗时={(time.time() - ping_start) * 1000:.1f}ms")
    await client.aclose()

    work = REPO / "evidence" / "acceptance" / "work"
    work.mkdir(parents=True, exist_ok=True)
    video = work / "smoke_30fps.mp4"
    _make_video(video)
    raw = video.read_bytes()
    print(f"输入视频 {len(raw)} B fps=30 frames=30")

    from app.services import video as video_service

    task_id = await video_service.video_processor.create_task(raw)
    started = time.time()
    status = None
    samples = []
    while time.time() - started < 120:
        status = await video_service.video_processor.get_task_status(task_id)
        samples.append((round(time.time() - started, 2), status.get("status"), status.get("progress")))
        if status.get("status") in ("completed", "failed"):
            break
        await asyncio.sleep(0.2)
    result = await video_service.video_processor.get_task_result(task_id)
    elapsed = time.time() - started
    print(f"task_id={task_id} 最终状态={status.get('status')} 耗时={elapsed:.2f}s")
    print("状态采样（前 6 条）=", samples[:6])
    print("task_info 字段=", sorted(status.keys()))
    print("result.status=", result.get("status"))
    if result.get("status") == "success":
        keys = ["video_length", "processed_frames", "time_cost", "fps", "annotated_video_url"]
        print(json.dumps({k: result.get(k) for k in keys}, ensure_ascii=False))
        print("results_len=", len(result.get("results", [])))
        ts = [r["timestamp"] for r in result.get("results", [])[:5]]
        fi = [r["frame_index"] for r in result.get("results", [])[:5]]
        print(f"前 5 帧 timestamp={ts}（frame_index={fi}，30fps 应约 0/33/67/100/133）")
        url = result.get("annotated_video_url") or ""
        path = BACKEND / url.replace("/api/static/", "app/static/") if url else None
        print(f"annotated 文件存在={bool(path and path.exists())} 大小={path.stat().st_size if path and path.exists() else 0}B")
        if path and path.exists():
            cap = cv2.VideoCapture(str(path))
            print(f"annotated 可解码={cap.isOpened()} frame_count={int(cap.get(cv2.CAP_PROP_FRAME_COUNT))}")
            cap.release()
            os.remove(path)
    redis = await video_service.video_processor.get_redis()
    await redis.delete(f"video_task:{task_id}", f"video_result:{task_id}")
    await redis.aclose()
    video_service.video_processor.redis = None
    if video.exists():
        os.remove(video)
    try:
        work.rmdir()
    except OSError:
        pass

    ok = status.get("status") == "completed" and result.get("status") == "success"
    print("VIDEO_SMOKE", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
