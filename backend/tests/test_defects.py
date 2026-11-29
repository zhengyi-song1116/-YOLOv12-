"""t8 [Q2] 缺陷复现用例：D1 采样索引逻辑错误 / D2 异常路径资源未释放 / D3 边界除零。

约束：本文件由 QA 维护（契约 §2），不修改业务源码；修复前这些用例应当失败，
B3 修复后应全部通过。运行：

    cd backend
    set PYTHONPATH=backend
    python -m pytest tests/test_defects.py -q

D2 需要契约 §1 记录的真实 Redis（192.168.42.26:6379）；不可达时该用例 skip 并给出原因。
"""
from __future__ import annotations

import asyncio
import os
import time
import uuid
from pathlib import Path

import cv2
import numpy as np
import pytest
from redis.asyncio import Redis

from app.core.config import get_settings
from app.services import video_pipeline


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _make_video(path: Path, fps: float, frames: int, size: tuple[int, int] = (64, 64)) -> None:
    """生成确定性的合成视频（mp4v）。"""
    width, height = size
    writer = cv2.VideoWriter(
        str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height)
    )
    assert writer.isOpened(), "无法创建测试视频（mp4v 编码不可用）"
    for index in range(frames):
        frame = np.full((height, width, 3), index % 255, dtype=np.uint8)
        writer.write(frame)
    writer.release()


def _redis_available() -> bool:
    """用独立客户端探测 Redis（避免污染 video_processor 单例的事件循环绑定）。"""

    async def _ping() -> bool:
        client = Redis.from_url(get_settings().redis_url)
        try:
            await client.ping()
            return True
        finally:
            await client.aclose()

    try:
        return asyncio.run(_ping())
    except Exception:  # noqa: BLE001 - 任何连接失败都视为不可用
        return False


# ---------------------------------------------------------------------------
# D1 逻辑错误：60fps 下 timestamp / progress 使用“采样计数”而非“原始帧号”
# ---------------------------------------------------------------------------
def test_d1_60fps_timestamp_uses_frame_index(tmp_path: Path) -> None:
    video = tmp_path / "d1_60fps.mp4"
    _make_video(video, fps=60.0, frames=60)

    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()
    assert frame_count == 60 and abs(fps - 60.0) < 0.5

    session = video_pipeline.VideoProcessingSession(
        video_path=video, predict=lambda _b: [], output_path=tmp_path / "d1_out.webm"
    )
    session.open()
    try:
        progress = list(session.iter_frames())
    finally:
        session.release()

    # 60fps 时 frame_interval=2，应采样 frame_index=0,2,4,...,58
    assert len(session.results) == 30
    wrong = []
    for record in session.results:
        expected_ms = round(record["frame_index"] / fps * 1000)
        if abs(record["timestamp"] - expected_ms) > 1:
            wrong.append((record["frame_index"], record["timestamp"], expected_ms))
    assert not wrong, (
        "D1 timestamp 未按原始 frame_index 换算（frame_index,timestamp,expected_ms）="
        f"{wrong[:5]}"
    )


def test_d1_60fps_progress_uses_frame_index(tmp_path: Path) -> None:
    video = tmp_path / "d1_progress_60fps.mp4"
    _make_video(video, fps=60.0, frames=60)
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()
    assert frame_count == 60 and abs(fps - 60.0) < 0.5

    session = video_pipeline.VideoProcessingSession(
        video_path=video, predict=lambda _b: [], output_path=tmp_path / "d1_progress_out.webm"
    )
    session.open()
    try:
        progress = list(session.iter_frames())
    finally:
        session.release()

    assert max(progress) >= 95, (
        "D1 progress 按采样计数计算，60fps 下最多只到约 50%，实际 max="
        f"{max(progress)}"
    )


# ---------------------------------------------------------------------------
# D2 并发/资源：_process_video 异常路径不释放 VideoCapture/VideoWriter
# ---------------------------------------------------------------------------
skip_without_redis = pytest.mark.skipif(
    not _redis_available(), reason="需要契约 §1 的真实 Redis 才能验证后台任务异常路径"
)


@skip_without_redis
def test_d2_exception_path_releases_capture_and_writer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.services import video as video_service

    task_id = str(uuid.uuid4())
    video = tmp_path / "d2.mp4"
    _make_video(video, fps=30.0, frames=10)

    created: list[video_pipeline.VideoProcessingSession] = []
    calls = {"release": 0}
    orig_init = video_pipeline.VideoProcessingSession.__init__
    orig_release = video_pipeline.VideoProcessingSession.release

    def patched_init(self, *args, **kwargs):  # noqa: ANN001
        orig_init(self, *args, **kwargs)
        created.append(self)

    def patched_release(self):  # noqa: ANN001
        calls["release"] += 1
        return orig_release(self)

    def boom(self):  # noqa: ANN001, ARG001
        yield 1
        raise RuntimeError("simulated failure inside frame loop")

    monkeypatch.setattr(video_pipeline.VideoProcessingSession, "__init__", patched_init)
    monkeypatch.setattr(video_pipeline.VideoProcessingSession, "release", patched_release)
    monkeypatch.setattr(video_pipeline.VideoProcessingSession, "iter_frames", boom)

    async def scenario() -> dict:
        redis = Redis.from_url(get_settings().redis_url)
        await redis.ping()
        await redis.set(
            f"video_task:{task_id}",
            video_pipeline.dumps(
                {
                    "id": task_id,
                    "status": "pending",
                    "video_path": str(video),
                    "created_at": time.time(),
                    "progress": 0,
                }
            ),
        )
        try:
            await video_service.video_processor._process_video(task_id)
            info = video_pipeline.loads(await redis.get(f"video_task:{task_id}"))
        finally:
            await redis.delete(f"video_task:{task_id}", f"video_result:{task_id}")
            singleton = video_service.video_processor.redis
            if singleton is not None:
                await singleton.aclose()
                video_service.video_processor.redis = None
            if created and created[0].output_path.exists():
                try:
                    os.remove(created[0].output_path)
                except OSError:
                    pass
            await redis.aclose()
        return info

    info = asyncio.run(scenario())

    assert info["status"] == "failed"
    assert calls["release"] >= 1, (
        "D2 异常路径未调用 session.release()，VideoCapture/VideoWriter 泄漏"
    )
    assert created, "未捕获到 VideoProcessingSession 实例"
    assert created[0].cap is None, "D2 异常后 VideoCapture 仍未被释放"
    assert created[0].writer is None, "D2 异常后 VideoWriter 仍未被释放"


# ---------------------------------------------------------------------------
# D3 边界/异常：fps=0、frame_count=0 时除零
# ---------------------------------------------------------------------------
def test_d3_zero_fps_should_not_divide_by_zero() -> None:
    assert video_pipeline.compute_video_length(60, 0.0) == 0.0


def test_d3_zero_frame_count_progress_should_be_zero() -> None:
    assert video_pipeline.compute_progress(0, 0) == 0


def test_d3_metadata_from_capture_with_zero_fps_and_frames() -> None:
    class FakeCapture:
        def get(self, prop):  # noqa: ANN001, ARG002
            if prop == cv2.CAP_PROP_FPS:
                return 0.0
            if prop == cv2.CAP_PROP_FRAME_COUNT:
                return 0
            if prop in (cv2.CAP_PROP_FRAME_WIDTH, cv2.CAP_PROP_FRAME_HEIGHT):
                return 64
            return 0

    metadata = video_pipeline.VideoMetadata.from_capture(FakeCapture())
    assert metadata.fps == 0.0
    assert metadata.frame_count == 0
    assert metadata.video_length == 0.0


def test_d3_empty_video_file_is_rejected_cleanly(tmp_path: Path) -> None:
    """空视频（0 字节）应在 open() 被明确拒绝，而不是进入除法/静默成功。"""
    empty = tmp_path / "empty.mp4"
    empty.write_bytes(b"")
    session = video_pipeline.VideoProcessingSession(
        video_path=empty, predict=lambda _b: [], output_path=tmp_path / "empty_out.webm"
    )
    with pytest.raises(RuntimeError):
        session.open()
    # open() 失败前不应持有打开的句柄
    assert session.cap is None or not session.cap.isOpened()


# ---------------------------------------------------------------------------
# 对照：正常 30fps 视频的 timestamp/progress 当前即为正确（防止修复过度）
# ---------------------------------------------------------------------------
def test_normal_30fps_timestamp_and_progress_unchanged(tmp_path: Path) -> None:
    video = tmp_path / "normal_30fps.mp4"
    _make_video(video, fps=30.0, frames=30)
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()
    assert frame_count == 30 and abs(fps - 30.0) < 0.5

    session = video_pipeline.VideoProcessingSession(
        video_path=video, predict=lambda _b: [], output_path=tmp_path / "normal_out.webm"
    )
    session.open()
    try:
        progress = list(session.iter_frames())
    finally:
        session.release()

    assert len(session.results) == 30
    for record in session.results:
        expected_ms = round(record["frame_index"] / fps * 1000)
        # 实现使用 int() 向下取整，允许 1ms 误差
        assert abs(record["timestamp"] - expected_ms) <= 1
    assert max(progress) >= 95

