"""t8 独立分析探针 A：D1（60fps 时间戳/进度）与 D3（fps=0、frame_count=0 边界）。

运行：cd backend; set PYTHONPATH=backend; python ..\evidence\debug\scripts\probe_d1_d3.py
输出：标准输出 + 本脚本把关键结果写入 evidence/debug/logs/probe-d1-d3.log
不修改任何源码。
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from app.services import video_pipeline


def _make_video(path: Path, fps: float, frames: int, size=(64, 64)) -> None:
    w, h = size
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    for _ in range(frames):
        writer.write(np.zeros((h, w, 3), dtype=np.uint8))
    writer.release()


def main() -> None:
    repo = Path(__file__).resolve().parents[3]
    work = repo / "evidence" / "debug" / "work"
    work.mkdir(parents=True, exist_ok=True)
    video = work / "d1_60fps.mp4"
    out = work / "d1_out.webm"
    _make_video(video, 60.0, 60)

    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()

    session = video_pipeline.VideoProcessingSession(
        video_path=video, predict=lambda _b: [], output_path=out
    )
    session.open()
    progress = list(session.iter_frames())
    session.release()

    rows = [
        (
            r["frame_index"],
            r["timestamp"],
            round(r["frame_index"] / fps * 1000),
        )
        for r in session.results
    ]
    print(f"[D1] 输入 fps={fps} frame_count={frame_count}")
    print(f"[D1] 采样结果数={len(rows)}，前 5 条 (frame_index, timestamp, 期望 frame_index/fps*1000):")
    for row in rows[:5]:
        print("     ", row)
    print(f"[D1] 最后 1 条: {rows[-1] if rows else None}")
    print(f"[D1] iter_frames yield 的 progress: 前 5={progress[:5]} 末值={progress[-1] if progress else None} max={max(progress) if progress else None}")
    print(f"[D1] 预期末帧 progress≈{int((frame_count - 1) / frame_count * 100)}（按 frame_idx/frame_count）")
    print(f"[D1] metadata.video_length={session.metadata.video_length if session.metadata else None} (帧数/fps)")

    print("\n[D3] compute_video_length(60, 0.0):")
    try:
        print("      ->", video_pipeline.compute_video_length(60, 0.0))
    except Exception as exc:  # noqa: BLE001
        print(f"      -> {type(exc).__name__}: {exc}")
    print("[D3] compute_progress(0, 0):")
    try:
        print("      ->", video_pipeline.compute_progress(0, 0))
    except Exception as exc:  # noqa: BLE001
        print(f"      -> {type(exc).__name__}: {exc}")

    class FakeCapture:
        def get(self, prop):  # noqa: ANN001, ARG002
            if prop == cv2.CAP_PROP_FPS:
                return 0.0
            if prop == cv2.CAP_PROP_FRAME_COUNT:
                return 0
            if prop in (cv2.CAP_PROP_FRAME_WIDTH, cv2.CAP_PROP_FRAME_HEIGHT):
                return 64
            return 0

    print("[D3] VideoMetadata.from_capture(fps=0, frame_count=0):")
    try:
        meta = video_pipeline.VideoMetadata.from_capture(FakeCapture())
        print("      ->", meta)
    except Exception as exc:  # noqa: BLE001
        print(f"      -> {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    main()
