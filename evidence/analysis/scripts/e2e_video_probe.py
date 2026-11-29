"""t5 证据脚本：视频检测链路端到端实测（真实 Redis + 真实模型 + 合成视频）。

运行：D:\\anaconda\\envs\\yolov12\\python.exe evidence/analysis/scripts/e2e_video_probe.py
输出：evidence/analysis/logs/e2e-video-probe.log（UTF-8）
说明：
- Redis 连接串从仓库根 .env 读取，脚本不打印密码；日志中脱敏。
- 仅在 backend/app/static/videos/ 下产生一个被测输出文件，脚本结束前删除；
  输入临时文件由 _process_video 的 finally 自行删除。
- 不修改任何源码。
"""
import asyncio
import os
import sys
import tempfile
import time
import traceback

REPO = r"D:\dsstudy\yolopest"
BACKEND = os.path.join(REPO, "backend")
OUT = os.path.join(REPO, "evidence", "analysis", "logs", "e2e-video-probe.log")
os.makedirs(os.path.dirname(OUT), exist_ok=True)
lines = []


def log(msg=""):
    print(msg)
    lines.append(str(msg))


def load_env_file(path):
    values = {}
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        for raw in f:
            raw = raw.strip()
            if not raw or raw.startswith("#") or "=" not in raw:
                continue
            k, v = raw.split("=", 1)
            values[k.strip()] = v.strip().strip('"').strip("'")
    return values


# 显式把根 .env 中与视频链路有关的配置注入进程环境
root_env = load_env_file(os.path.join(REPO, ".env"))
for key in ("REDIS_URL", "MODEL_PATH", "IMG_SIZE", "CONF_THRESH"):
    if key in root_env:
        os.environ[key] = root_env[key]
redis_mask = "redis://:***@" + os.environ["REDIS_URL"].split("@")[-1] if "@" in os.environ.get("REDIS_URL", "") else "未提供"
log("=== e2e video chain probe ===")
log("REDIS_URL(脱敏)=%s" % redis_mask)

os.chdir(BACKEND)
sys.path.insert(0, BACKEND)
import cv2  # noqa: E402
import numpy as np  # noqa: E402


def make_video(path, seconds=2, fps=30, size=(640, 480)):
    w, h = size
    writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    if not writer.isOpened():
        raise RuntimeError("无法创建合成 mp4（mp4v 不可用）")
    for i in range(seconds * fps):
        frame = np.full((h, w, 3), (60, 90, 60), dtype=np.uint8)
        x = 20 + (i * 3) % (w - 160)
        y = 20 + (i * 2) % (h - 120)
        cv2.rectangle(frame, (x, y), (x + 120, y + 90), (0, 200, 0), -1)
        writer.write(frame)
    writer.release()
    cap = cv2.VideoCapture(path)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    f = cap.get(cv2.CAP_PROP_FPS)
    cap.release()
    return n, f


async def scenario_ok():
    from app.services.video import video_processor

    tmp = os.path.join(tempfile.mkdtemp(prefix="t5_e2e_"), "sample.mp4")
    n, f = make_video(tmp)
    raw = open(tmp, "rb").read()
    log("[1] 合成输入视频: %s B, frames=%d fps=%.1f" % (len(raw), n, f))

    t0 = time.time()
    task_id = await video_processor.create_task(raw)
    log("[2] create_task 返回 task_id=%s, 调用耗时 %.2f s" % (task_id, time.time() - t0))

    statuses = []
    status = None
    for _ in range(240):
        status = await video_processor.get_task_status(task_id)
        statuses.append((round(time.time() - t0, 2), status.get("status"), status.get("progress")))
        if status.get("status") in ("completed", "failed"):
            break
        await asyncio.sleep(0.25)
    log("[3] 状态采样（时间,status,progress）前 6 条: %s" % statuses[:6])
    log("[4] 最终状态: %s, 采样次数=%d, 总耗时=%.2f s" % (
        status.get("status") if status else None, len(statuses), time.time() - t0))
    log("[5] 最终 task_info 字段: %s" % sorted(status.keys()) if status else "[5] 无")
    if status and "annotated_video_path" in status:
        log("[5b] status 接口暴露 annotated_video_path=%r （仅 video_path 被剔除）" % status["annotated_video_path"])

    result = await video_processor.get_task_result(task_id)
    log("[6] result.status=%r 字段=%s" % (result.get("status"), sorted(result.keys())))
    if result.get("status") == "success":
        log("[7] video_length=%.3f processed_frames=%s time_cost=%.2f fps=%.2f results_len=%d" % (
            result["video_length"], result["processed_frames"], result["time_cost"],
            result["fps"], len(result["results"])))
        non_empty = sum(1 for r in result["results"] if r.get("annotated_frame"))
        log("[8] 含 annotated_frame 的采样帧数=%d / %d" % (non_empty, len(result["results"])))
        log("[9] result repr 长度=%d B（若含 base64 标注帧则随帧数线性增长）" % len(repr(result)))
        url = result.get("annotated_video_url")
        path = os.path.join(BACKEND, url.replace("/api/static/", "app/static/")) if url else None
        log("[10] annotated_video_url=%r 存在=%s" % (url, bool(path and os.path.exists(path))))
        if path and os.path.exists(path):
            cap = cv2.VideoCapture(path)
            log("[11] 输出视频可解码: isOpened=%s frame_count=%d fps=%.1f size=%dB" % (
                cap.isOpened(), int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
                cap.get(cv2.CAP_PROP_FPS), os.path.getsize(path)))
            ok, frame = cap.read()
            log("[12] 读取首帧成功=%s shape=%s" % (ok, None if frame is None else frame.shape))
            cap.release()
            log("[13] 清理输出文件: %s" % (os.remove(path) is None))
        # 清理 Redis 中的测试 key
        redis = await video_processor.get_redis()
        await redis.delete("video_task:%s" % task_id, "video_result:%s" % task_id)
        await redis.aclose()
    return task_id


async def scenario_bad_video():
    from app.services.video import video_processor
    bad = b"not-a-real-video" * 100
    try:
        await video_processor.create_task(bad)
    except Exception as exc:  # noqa: BLE001
        log("[14] 非法视频字节 -> create_task 抛 %s: %s" % (type(exc).__name__, exc))


async def main():
    await scenario_ok()
    await scenario_bad_video()


try:
    asyncio.run(main())
except Exception:
    log("[FATAL] %s" % traceback.format_exc())
with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
print("done")
