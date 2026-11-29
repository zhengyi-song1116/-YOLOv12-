"""t5 证据脚本：验证 detector 单例在 import 时即加载模型（而非首请求惰性加载），并记录预测入口契约。

运行：D:\\anaconda\\envs\\yolov12\\python.exe evidence/analysis/scripts/import_probe.py
输出：evidence/analysis/logs/import-probe.log（UTF-8）
只读源码，不修改仓库；不写业务目录（除本证据目录）。
"""
import os
import sys
import time
import traceback

REPO = r"D:\dsstudy\yolopest"
BACKEND = os.path.join(REPO, "backend")
OUT = os.path.join(REPO, "evidence", "analysis", "logs", "import-probe.log")
os.makedirs(os.path.dirname(OUT), exist_ok=True)

lines = []


def log(msg=""):
    print(msg)
    lines.append(str(msg))


log("=== importer probe: video detection chain ===")
log("cwd=%s" % os.getcwd())
os.chdir(BACKEND)
sys.path.insert(0, BACKEND)
log("set cwd=backend: %s" % os.getcwd())
log("python=%s" % sys.version.replace("\n", " "))
log("")

# 1) 仅 import 服务层模块，观察模型是否在 import 期加载
t0 = time.time()
import app.services.video as video_mod  # noqa: E402
t1 = time.time()
log("[1] import app.services.video 耗时: %.2f s" % (t1 - t0))

from app.services.detector import detector  # noqa: E402
from app.services import detector as detector_mod  # noqa: E402

log("[2] detector 类型: %s" % type(detector).__name__)
log("[3] detector.model 类型: %s" % type(detector.model).__name__)
log("[4] 模型类别数: %d" % len(detector.model.names))
log("[5] 前 5 个类别: %s" % list(detector.model.names.values())[:5])
log("[6] settings.model_path=%r  exists=%s" % (
    video_mod.settings.model_path,
    os.path.exists(os.path.join(BACKEND, video_mod.settings.model_path)),
))
log("[7] settings.conf_thresh=%r settings.img_size=%r" % (
    video_mod.settings.conf_thresh, video_mod.settings.img_size))

# 2) 再 import api 层，确认仍是同一单例（模块级单例只初始化一次）
t2 = time.time()
import app.api.video as api_video_mod  # noqa: E402
t3 = time.time()
log("[8] import app.api.video 耗时（模型已加载，故应显著变小）: %.2f s" % (t3 - t2))
log("[9] 单例一致: %s" % (detector_mod.detector is detector))
log("[10] api 路由前缀: %s" % [r.path for r in api_video_mod.router.routes])

# 3) 一次最小预测，记录 detector.predict 返回结构
import cv2  # noqa: E402
import numpy as np  # noqa: E402

img = np.zeros((320, 320, 3), dtype=np.uint8)
ok, enc = cv2.imencode(".jpg", img)
t4 = time.time()
preds = detector.predict(enc.tobytes())
t5 = time.time()
log("[11] detector.predict(空白图) 耗时: %.2f s" % (t5 - t4))
log("[12] 返回类型=%s len=%d" % (type(preds).__name__, len(preds)))
log("[13] torch 版本: %s" % __import__("torch").__version__)

# 4) 验证 preprocess 的双重 RGB 转换（与 detector.preprocess:21-22 相同的调用序列）
frame = np.full((64, 64, 3), (30, 20, 10), dtype=np.uint8)  # BGR
frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)  # video.py:181
_, enc2 = cv2.imencode(".jpg", frame_rgb)  # video.py:184
dec = cv2.imdecode(enc2, cv2.IMREAD_COLOR)  # detector.preprocess:21
final = cv2.cvtColor(dec, cv2.COLOR_BGR2RGB)  # detector.preprocess:22
_, ref_enc = cv2.imencode(".jpg", frame)
ref = cv2.cvtColor(cv2.imdecode(ref_enc, cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
log("[14] 现状链路送模型首像素(RGB)=%s 参考正确链路=%s" % (
    final[0, 0].tolist(), ref[0, 0].tolist()))
print("done")
with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
