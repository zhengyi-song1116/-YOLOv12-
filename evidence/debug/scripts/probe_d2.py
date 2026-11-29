"""t8 独立分析探针 B：D2（异常路径资源释放 / 后台任务状态）——真实 Redis + 合成视频。

运行：cd backend; set PYTHONPATH=backend; python ..\evidence\debug\scripts\probe_d2.py
输出：标准输出（由调用方 Tee 到 evidence/debug/logs/probe-d2.log）
不修改任何源码；Redis 连接串从 .env 读取，日志只打印掩码后的主机。
"""
from __future__ import annotations

import asyncio
import os
import tempfile
import time
import uuid
from pathlib import Path

import cv2
import numpy as np
from redis.asyncio import Redis

from app.core.config import get_settings
from app.services import video_pipeline


def _make_video(path: Path, fps: float = 30.0, frames: int = 10, size=(64, 64)) -> None:
    w, h = size
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    for _ in range(frames):
        writer.write(np.zeros((h, w, 3), dtype=np.uint8))
    writer.release()


def _mask(url: str) -> str:
    if "@" in url:
        return url.split("//")[0] + "//:***@" + url.split("@")[-1]
    return url


async def main() -> None:
    settings = get_settings()
    print(f"[D2] REDIS_URL(掩码)={_mask(settings.redis_url)}")
    redis = Redis.from_url(settings.redis_url)
    await redis.ping()
    print("[D2] Redis ping OK")

    work = Path(__file__).resolve().parents[3] / "evidence" / "debug" / "work"
    work.mkdir(parents=True, exist_ok=True)
    task_id = str(uuid.uuid4())
    video_path = work / f"{task_id}.mp4"
    _make_video(video_path)

    await redis.set(
        f"video_task:{task_id}",
        video_pipeline.dumps(
            {
                "id": task_id,
                "status": "pending",
                "video_path": str(video_path),
                "created_at": time.time(),
                "progress": 0,
            }
        ),
    )

    # 延迟导入：会加载 YOLO 模型（约数秒）
    from app.services import video as video_service

    created: list[video_pipeline.VideoProcessingSession] = []
    calls = {"release": 0}
    orig_init = video_pipeline.VideoProcessingSession.__init__
    orig_release = video_pipeline.VideoProcessingSession.release
    orig_iter_frames = video_pipeline.VideoProcessingSession.iter_frames

    def patched_init(self, *args, **kwargs):  # noqa: ANN001
        orig_init(self, *args, **kwargs)
        created.append(self)

    def patched_release(self):  # noqa: ANN001
        calls["release"] += 1
        return orig_release(self)

    def boom(self):  # noqa: ANN001, ARG001
        yield 1
        raise RuntimeError("simulated failure inside frame loop")

    video_pipeline.VideoProcessingSession.__init__ = patched_init
    video_pipeline.VideoProcessingSession.release = patched_release
    video_pipeline.VideoProcessingSession.iter_frames = boom

    try:
        await video_service.video_processor._process_video(task_id)
        info = video_pipeline.loads(await redis.get(f"video_task:{task_id}"))
        print(f"[D2] 任务状态={info.get('status')} error={info.get('error')!r}")
        print(f"[D2] release() 调用次数={calls['release']}")
        if created:
            s = created[0]
            print(f"[D2] session.cap is None={s.cap is None}; cap.isOpened={None if s.cap is None else s.cap.isOpened()}")
            print(
                f"[D2] session.writer is None={s.writer is None}; "
                f"writer.isOpened={None if s.writer is None else s.writer.isOpened()}"
            )
            print(f"[D2] 临时输出文件存在={s.output_path.exists()} path={s.output_path}")
            if s.output_path.exists():
                print(f"[D2] 临时输出文件大小={s.output_path.stat().st_size} B")
        result_raw = await redis.get(f"video_result:{task_id}")
        print(f"[D2] video_result 是否写入={result_raw is not None}")

        # 同族风险观察：task_info 缺少 video_path 时，异常发生在 try 之前
        task2 = str(uuid.uuid4())
        await redis.set(
            f"video_task:{task2}",
            video_pipeline.dumps({"id": task2, "status": "pending", "progress": 0}),
        )
        try:
            await video_service.video_processor._process_video(task2)
            print("[D2b] 缺少 video_path：未抛异常")
        except Exception as exc:  # noqa: BLE001
            info2 = video_pipeline.loads(await redis.get(f"video_task:{task2}"))
            print(f"[D2b] 缺少 video_path 时异常逃逸: {type(exc).__name__}: {exc}；状态仍为 {info2.get('status')}")
        await redis.delete(f"video_task:{task2}")
    finally:
        video_pipeline.VideoProcessingSession.__init__ = orig_init
        video_pipeline.VideoProcessingSession.release = orig_release
        video_pipeline.VideoProcessingSession.iter_frames = orig_iter_frames
        await redis.delete(f"video_task:{task_id}", f"video_result:{task_id}")
        singleton = video_service.video_processor.redis
        if singleton is not None:
            await singleton.aclose()
            video_service.video_processor.redis = None
        for candidate in (video_path,):
            try:
                os.remove(candidate)
            except OSError:
                pass
        if created and created[0].output_path.exists():
            try:
                os.remove(created[0].output_path)
            except OSError:
                pass
        await redis.aclose()


if __name__ == "__main__":
    asyncio.run(main())
