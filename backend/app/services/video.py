import asyncio
import os
import tempfile
import time
import uuid
from typing import Any, Dict, Optional

import cv2
from redis.asyncio import Redis

from app.core.config import get_settings
from app.services import video_pipeline
from app.services.detector import detector

settings = get_settings()


def _safe_release(session: "video_pipeline.VideoProcessingSession | None") -> None:
    """释放会话资源并删除临时输出文件，忽略清理异常。"""
    if session is None:
        return
    try:
        session.release()
    except Exception:
        pass
    try:
        if os.path.exists(session.output_path):
            os.unlink(session.output_path)
    except Exception:
        pass


def _safe_unlink(path: str | None) -> None:
    """删除临时输入文件，忽略清理异常。"""
    try:
        if path and os.path.exists(path):
            os.unlink(path)
    except Exception:
        pass


async def _finalize_success(
    redis: Redis,
    task_id: str,
    task_info: dict[str, Any],
    session: "video_pipeline.VideoProcessingSession",
    start_time: float,
) -> None:
    """发布标注视频、组装结果并写入 completed 状态与 7 天 TTL 结果。"""
    processing_time = time.time() - start_time
    static_dir = os.path.join("app", "static", "videos")
    final_path, annotated_video_url = video_pipeline.publish_annotated_video(
        session.output_path, static_dir, task_id
    )
    result = video_pipeline.build_result(
        metadata=session.metadata,
        processed_frames=session.processed_frames,
        processing_time=processing_time,
        results=session.results,
        annotated_video_url=annotated_video_url,
    )
    task_info["status"] = VideoTaskStatus.COMPLETED
    task_info["progress"] = 100
    task_info["completed_at"] = time.time()
    task_info["annotated_video_path"] = final_path
    await redis.set(f"video_task:{task_id}", video_pipeline.dumps(task_info))
    await redis.set(
        f"video_result:{task_id}", video_pipeline.dumps(result), ex=60 * 60 * 24 * 7
    )


# 视频处理任务状态
class VideoTaskStatus:
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class VideoProcessor:
    def __init__(self):
        self.redis: Optional[Redis] = None

    async def get_redis(self) -> Redis:
        """获取Redis连接"""
        if self.redis is None:
            self.redis = Redis.from_url(settings.redis_url)
        return self.redis

    async def create_task(self, video_bytes: bytes) -> str:
        """创建视频处理任务，返回任务ID"""
        try:
            task_id = str(uuid.uuid4())

            # 确保可以连接Redis
            try:
                redis = await self.get_redis()
                # 测试连接是否有效
                await redis.ping()
            except Exception as redis_error:
                print(f"Redis连接错误: {str(redis_error)}")
                raise Exception(f"无法连接到Redis服务: {str(redis_error)}")

            # 确保临时目录存在且可写
            temp_dir = tempfile.gettempdir()
            os.makedirs(os.path.join(temp_dir, "yolopest_videos"), exist_ok=True)

            # 保存视频到临时文件
            with tempfile.NamedTemporaryFile(
                delete=False,
                suffix=".mp4",
                dir=os.path.join(temp_dir, "yolopest_videos"),
            ) as tmp:
                tmp.write(video_bytes)
                video_path = tmp.name

            # 验证视频文件
            try:
                cap = cv2.VideoCapture(video_path)
                if not cap.isOpened():
                    raise Exception(f"无法打开视频文件: {video_path}")
                cap.release()
            except Exception as video_error:
                os.unlink(video_path)
                print(f"视频验证失败: {str(video_error)}")
                raise Exception(f"视频格式无效或不受支持: {str(video_error)}")

            # 创建任务信息
            task_info = {
                "id": task_id,
                "status": VideoTaskStatus.PENDING,
                "video_path": video_path,
                "created_at": time.time(),
                "progress": 0,
            }

            # 保存到Redis
            await redis.set(f"video_task:{task_id}", video_pipeline.dumps(task_info))
            # 将任务添加到队列
            await redis.lpush("video_tasks_queue", task_id)

            # 启动后台任务处理
            asyncio.create_task(self._process_video(task_id))

            return task_id
        except Exception as e:
            import traceback

            stack_trace = traceback.format_exc()
            print(f"创建视频处理任务失败: {str(e)}\n{stack_trace}")
            raise

    async def get_task_status(self, task_id: str) -> Dict[str, Any]:
        """获取任务状态"""
        redis = await self.get_redis()
        task_info_str = await redis.get(f"video_task:{task_id}")

        if not task_info_str:
            return {"status": "not_found"}

        try:
            task_info = video_pipeline.loads(task_info_str)
            # 移除不需要返回的字段
            if "video_path" in task_info:
                del task_info["video_path"]
            return task_info
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def get_task_result(self, task_id: str) -> Dict[str, Any]:
        """获取任务结果"""
        redis = await self.get_redis()
        task_info_str = await redis.get(f"video_task:{task_id}")
        result_str = await redis.get(f"video_result:{task_id}")

        if not task_info_str:
            return {"status": "not_found"}

        if not result_str:
            task_info = video_pipeline.loads(task_info_str)
            return {
                "status": task_info.get("status", "unknown"),
                "progress": task_info.get("progress", 0),
            }

        try:
            result = video_pipeline.loads(result_str)
            return result
        except Exception as e:
            return {"status": "error", "message": str(e)}

    async def _process_video(self, task_id: str):
        """处理视频的后台任务"""
        redis = await self.get_redis()
        task_info_str = await redis.get(f"video_task:{task_id}")
        if not task_info_str:
            return

        task_info: dict[str, Any] = {}
        video_path: str | None = None
        session: video_pipeline.VideoProcessingSession | None = None
        try:
            task_info = video_pipeline.loads(task_info_str)
            video_path = task_info.get("video_path")
            if not video_path:
                raise ValueError("任务缺少 video_path")

            # 更新状态为处理中
            task_info["status"] = VideoTaskStatus.PROCESSING
            await redis.set(f"video_task:{task_id}", video_pipeline.dumps(task_info))

            session = video_pipeline.VideoProcessingSession(
                video_path=video_path,
                predict=detector.predict,
                output_path=video_pipeline.output_path_for(task_id),
            )
            session.open()
            start_time = time.time()

            progress_iter = session.iter_frames()
            while True:
                try:
                    progress = next(progress_iter)
                except StopIteration:
                    break
                task_info["progress"] = progress
                await redis.set(
                    f"video_task:{task_id}", video_pipeline.dumps(task_info)
                )

            session.release()
            await _finalize_success(redis, task_id, task_info, session, start_time)

        except Exception as e:
            # 处理失败：状态与错误落库，避免协程异常退出后任务卡在非终态
            print(f"视频处理失败: {str(e)}")
            task_info.setdefault("id", task_id)
            task_info["status"] = VideoTaskStatus.FAILED
            task_info["error"] = str(e)
            await redis.set(f"video_task:{task_id}", video_pipeline.dumps(task_info))

        finally:
            # 异常/成功路径都释放 OpenCV 资源并清理临时输出与输入
            _safe_release(session)
            _safe_unlink(video_path)


# 全局单例实例
video_processor = VideoProcessor()
