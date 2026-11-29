"""B3 回归补充：D2-b（任务数据缺 video_path / 非法 JSON 时状态落 failed）。"""
from __future__ import annotations

import pytest

from app.services import video as video_service
from app.services import video_pipeline


class FakeRedis:
    """只实现 _process_video 所需的异步 get/set。"""

    def __init__(self, payload):
        self.payload = payload
        self.values: list[tuple[str, str, int | None]] = []

    async def get(self, key: str):
        return self.payload

    async def set(self, key: str, value: str, ex: int | None = None):
        self.values.append((key, value, ex))
        self.payload = value
        return True


def _make_processor(payload):
    processor = video_service.VideoProcessor()
    processor.redis = FakeRedis(payload)
    return processor


@pytest.mark.asyncio
async def test_missing_video_path_sets_failed_not_pending():
    processor = _make_processor(
        video_pipeline.dumps({"id": "task-1", "status": "pending", "progress": 0})
    )
    await processor._process_video("task-1")

    key, value, _ = processor.redis.values[-1]
    assert key == "video_task:task-1"
    info = video_pipeline.loads(value)
    assert info["status"] == video_service.VideoTaskStatus.FAILED
    assert "video_path" in info["error"]


@pytest.mark.asyncio
async def test_invalid_task_json_sets_failed_not_pending():
    processor = _make_processor("not-json")
    await processor._process_video("task-2")

    key, value, _ = processor.redis.values[-1]
    assert key == "video_task:task-2"
    info = video_pipeline.loads(value)
    assert info["status"] == video_service.VideoTaskStatus.FAILED
    assert info["id"] == "task-2"
