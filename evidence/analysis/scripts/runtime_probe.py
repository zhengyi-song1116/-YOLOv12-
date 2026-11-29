"""t5 证据脚本：视频链路的运行期量化（首帧/稳态推理耗时、抽帧策略、结果负载、VP80 编码器可用性）。

运行：D:\\anaconda\\envs\\yolov12\\python.exe evidence/analysis/scripts/runtime_probe.py
输出：evidence/analysis/logs/runtime-probe.log（UTF-8）
不写业务目录；临时 webm 写到系统 TEMP 并在测试后删除。
"""
import base64
import os
import sys
import tempfile
import time

REPO = r"D:\dsstudy\yolopest"
BACKEND = os.path.join(REPO, "backend")
OUT = os.path.join(REPO, "evidence", "analysis", "logs", "runtime-probe.log")
os.makedirs(os.path.dirname(OUT), exist_ok=True)
lines = []


def log(msg=""):
    print(msg)
    lines.append(str(msg))


os.chdir(BACKEND)
sys.path.insert(0, BACKEND)
import cv2  # noqa: E402
import numpy as np  # noqa: E402

log("=== runtime probe ===")
log("opencv=%s" % cv2.__version__)

from app.services.detector import detector  # noqa: E402

# 1) 推理耗时：首帧含 predictor/AutoBackend 初始化，之后为稳态
frame = np.zeros((640, 640, 3), dtype=np.uint8)
_, enc = cv2.imencode(".jpg", frame)
times = []
for i in range(3):
    t0 = time.time()
    detector.predict(enc.tobytes())
    dt = time.time() - t0
    times.append(dt)
    log("[infer] 第 %d 次 detector.predict(640x640, imgsz=640) 耗时 %.3f s" % (i + 1, dt))

# 2) 抽帧策略（video.py:167）：frame_interval = max(1, int(fps / 30))
for fps in (24, 25, 30, 60, 120):
    interval = max(1, int(fps / 30))
    log("[sample] fps=%d -> frame_interval=%d -> 实处理帧率≈%.1f fps" % (fps, interval, fps / interval))

# 3) 结果负载：每帧 annotated_frame 以 data URI 内联进结果（video.py:198-206）
for (w, h) in ((640, 640), (1280, 720), (1920, 1080)):
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[:] = (40, 80, 40)
    for k in range(3):
        x1, y1 = 50 + k * 100, 60 + k * 60
        cv2.rectangle(img, (x1, y1), (x1 + 200, y1 + 150), (0, 255, 0), 2)
        cv2.putText(img, "rice leaf roller 0.87", (x1, max(10, y1 - 10)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
    ok, buf = cv2.imencode(".jpg", img)
    b64 = "data:image/jpeg;base64," + base64.b64encode(buf).decode("utf-8")
    log("[payload] %dx%d 单帧标注 JPEG=%d B, base64 dataURI=%d B" % (w, h, len(buf), len(b64)))

# 4) VP80/WebM 编码器是否可用（video.py:157-158）
tmpdir = tempfile.mkdtemp(prefix="t5_probe_")
path = os.path.join(tmpdir, "probe.webm")
fourcc = cv2.VideoWriter_fourcc(*"VP80")
out = cv2.VideoWriter(path, fourcc, 30.0, (640, 640))
log("[writer] VP80 writer.isOpened()=%s" % out.isOpened())
if out.isOpened():
    for _ in range(30):
        out.write(np.zeros((640, 640, 3), dtype=np.uint8))
    out.release()
    log("[writer] 写入 30 帧后文件大小=%d B (路径=%s)" % (os.path.getsize(path), path))
else:
    out.release()
    log("[writer] VP80 不可用，VideoWriter 未打开（annotated 视频将无法生成）")
try:
    for f in os.listdir(tmpdir):
        os.remove(os.path.join(tmpdir, f))
    os.rmdir(tmpdir)
except OSError as exc:
    log("[writer] 清理临时目录失败: %s" % exc)

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
print("done")
