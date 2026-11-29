"""视频处理流水线。

把帧抽样、进度/时间戳换算、检测结果组装、标注绘制、序列化与输出发布
从 ``VideoProcessor._process_video`` 中拆出。本模块只依赖 OpenCV/NumPy 与
标准库，不依赖 Redis、FastAPI 或任务状态存储，便于独立测试与复用。
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterator

import cv2
import numpy as np

Predictor = Callable[[bytes], list[dict[str, Any]]]
ANNOTATED_URL_PREFIX = "/api/static/videos"


def dumps(payload: dict[str, Any]) -> str:
    """把任务/结果字典序列化为 JSON 字符串。"""
    return json.dumps(payload, ensure_ascii=False)


def loads(raw: str | bytes | None) -> dict[str, Any]:
    """反序列化 JSON 数据，非法内容抛出 ValueError。"""
    if raw is None:
        raise ValueError("任务数据为空")
    text = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("任务数据格式不正确")
    return data


def compute_video_length(frame_count: int, fps: float) -> float:
    """根据总帧数与帧率计算视频时长（秒），元数据不可信时返回 0。"""
    return frame_count / fps if fps > 0 else 0.0


def compute_frame_interval(fps: float) -> int:
    """按每秒约 30 帧的采样目标计算抽帧间隔。"""
    return max(1, int(fps / 30)) if fps > 0 else 1


def compute_timestamp_ms(processed_index: int, fps: float) -> int:
    """把采样帧序号换算为毫秒时间戳。"""
    return int(processed_index / fps * 1000) if fps > 0 else 0


def compute_progress(processed_count: int, frame_count: int) -> int:
    """把已处理帧数换算为百分比进度；帧数元数据不可信时返回 0。"""
    if frame_count <= 0:
        return 0
    return int(processed_count / frame_count * 100)


@dataclass(frozen=True)
class VideoMetadata:
    """视频基础元数据。"""

    fps: float
    frame_count: int
    width: int
    height: int
    video_length: float

    @classmethod
    def from_capture(cls, cap: cv2.VideoCapture) -> "VideoMetadata":
        """从已打开的视频捕获对象读取元数据。"""
        fps = max(0.0, float(cap.get(cv2.CAP_PROP_FPS) or 0.0))
        frame_count = max(0, int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0))
        width = max(0, int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0))
        height = max(0, int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0))
        return cls(
            fps=fps,
            frame_count=frame_count,
            width=width,
            height=height,
            video_length=compute_video_length(frame_count, fps),
        )


def output_path_for(task_id: str) -> str:
    """返回任务标注视频的临时输出路径。"""
    return os.path.join(tempfile.gettempdir(), f"{task_id}_annotated.webm")


def to_jpeg_bytes(frame_rgb: np.ndarray) -> bytes:
    """把帧编码为 JPEG 字节流，供检测器使用。"""
    return cv2.imencode(".jpg", frame_rgb)[1].tobytes()


def draw_detections(frame: np.ndarray, predictions: list[dict[str, Any]]) -> np.ndarray:
    """在帧上绘制检测框与标签，返回同一帧对象。"""
    for pred in predictions:
        bbox = pred["bbox"]
        x1, y1, x2, y2 = (
            int(bbox["x1"]),
            int(bbox["y1"]),
            int(bbox["x2"]),
            int(bbox["y2"]),
        )
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
        label = f"{pred['class']} {pred['confidence']:.2f}"
        cv2.putText(
            frame,
            label,
            (x1, y1 - 10),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (0, 255, 0),
            2,
        )
    return frame


def encode_jpeg_base64(frame: np.ndarray) -> str:
    """把帧编码为 data URI 形式的 base64 JPEG。"""
    _, buffer = cv2.imencode(".jpg", frame)
    return "data:image/jpeg;base64," + base64.b64encode(buffer).decode("utf-8")


def build_detection_record(
    *,
    frame_index: int,
    processed_index: int,
    fps: float,
    detections: list[dict[str, Any]],
    annotated_frame: str | None,
) -> dict[str, Any]:
    """组装单条采样帧检测记录；``processed_index`` 为用于时间戳的原始帧号。"""
    return {
        "timestamp": compute_timestamp_ms(processed_index, fps),
        "frame_index": frame_index,
        "detections": detections,
        "annotated_frame": annotated_frame,
    }


def build_result(
    *,
    metadata: VideoMetadata,
    processed_frames: int,
    processing_time: float,
    results: list[dict[str, Any]],
    annotated_video_url: str,
) -> dict[str, Any]:
    """组装对外返回的视频处理结果。"""
    return {
        "status": "success",
        "video_length": metadata.video_length,
        "processed_frames": processed_frames,
        "time_cost": processing_time,
        "fps": processed_frames / processing_time if processing_time > 0 else 0,
        "results": results,
        "annotated_video_url": annotated_video_url,
    }


def publish_annotated_video(
    output_path: str | Path,
    static_dir: str | Path,
    task_id: str,
) -> tuple[str, str]:
    """把标注视频移动到静态目录并返回（最终路径, 访问 URL）。"""
    target_dir = Path(static_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    final_path = target_dir / f"{task_id}_annotated.webm"
    source = Path(output_path)
    try:
        shutil.move(str(source), str(final_path))
    except Exception as exc:
        print(f"移动文件失败，尝试复制: {str(exc)}")
        shutil.copy(str(source), str(final_path))
        os.remove(str(source))
    return str(final_path), f"{ANNOTATED_URL_PREFIX}/{task_id}_annotated.webm"


class VideoProcessingSession:
    """一次视频处理的帧迭代会话，负责 VideoCapture/VideoWriter 生命周期。"""

    def __init__(
        self,
        video_path: str | Path,
        predict: Predictor,
        output_path: str | Path | None = None,
    ) -> None:
        self.video_path = Path(video_path)
        self.output_path = Path(output_path) if output_path is not None else Path(
            tempfile.mktemp(suffix="_annotated.webm")
        )
        self._predict = predict
        self.cap: cv2.VideoCapture | None = None
        self.writer: cv2.VideoWriter | None = None
        self.metadata: VideoMetadata | None = None
        self.results: list[dict[str, Any]] = []
        self.processed_frames = 0
        self._progress = 0

    def open(self) -> "VideoProcessingSession":
        """打开输入视频并创建输出写入器。"""
        cap = cv2.VideoCapture(str(self.video_path))
        if not cap.isOpened():
            raise RuntimeError("无法打开视频文件")
        self.cap = cap
        self.metadata = VideoMetadata.from_capture(cap)
        self._progress = compute_progress(0, self.metadata.frame_count)
        fourcc = cv2.VideoWriter_fourcc(*"VP80")
        self.writer = cv2.VideoWriter(
            str(self.output_path),
            fourcc,
            self.metadata.fps,
            (self.metadata.width, self.metadata.height),
        )
        if not self.writer.isOpened():
            cap.release()
            self.cap = None
            self.writer = None
            raise RuntimeError("无法创建视频写入器，视频元数据无效")
        return self

    def iter_frames(self) -> Iterator[int]:
        """逐帧处理并 yield 进度百分比。"""
        if self.cap is None or self.metadata is None or self.writer is None:
            raise RuntimeError("视频尚未打开")
        interval = compute_frame_interval(self.metadata.fps)
        frame_idx = 0
        while self.cap.isOpened():
            ret, frame = self.cap.read()
            if not ret:
                break
            output_frame = frame.copy()
            if frame_idx % interval == 0:
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                predictions = self._predict(to_jpeg_bytes(frame_rgb))
                annotated_frame = None
                if predictions:
                    draw_detections(output_frame, predictions)
                    annotated_frame = encode_jpeg_base64(output_frame)
                self.results.append(
                    build_detection_record(
                        frame_index=frame_idx,
                        processed_index=frame_idx,
                        fps=self.metadata.fps,
                        detections=predictions,
                        annotated_frame=annotated_frame,
                    )
                )
                self.processed_frames += 1
            self.writer.write(output_frame)
            yield compute_progress(frame_idx, self.metadata.frame_count)
            frame_idx += 1

    def release(self) -> None:
        """释放视频读写资源。"""
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        if self.writer is not None:
            self.writer.release()
            self.writer = None
