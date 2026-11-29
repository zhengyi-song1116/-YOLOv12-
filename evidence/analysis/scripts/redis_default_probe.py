"""t5 证据脚本：按代码默认配置（不注入任何环境变量）启动时，视频任务创建是否可用。

运行：D:\\anaconda\\envs\\yolov12\\python.exe evidence/analysis/scripts/redis_default_probe.py
输出：evidence/analysis/logs/redis-default-probe.log（UTF-8）

目的：验证 config.py 的默认 redis_url 指向 localhost:6379，而契约 §1 记录该地址不可用
（真实 Redis 在 192.168.42.26）。日志不输出连接串密码（默认值本身无密码，仍按最小披露处理）。
"""
import asyncio
import os
import sys

REPO = r"D:\dsstudy\yolopest"
BACKEND = os.path.join(REPO, "backend")
OUT = os.path.join(REPO, "evidence", "analysis", "logs", "redis-default-probe.log")
os.makedirs(os.path.dirname(OUT), exist_ok=True)
lines = []


def log(msg=""):
    print(msg)
    lines.append(str(msg))


os.chdir(BACKEND)
sys.path.insert(0, BACKEND)
# 确保不继承外部注入（本进程只跑默认配置场景）
for key in ("REDIS_URL", "MODEL_PATH", "IMG_SIZE", "CONF_THRESH"):
    os.environ.pop(key, None)

log("=== default-config redis probe ===")
log("REDIS_URL in os.environ=%s" % ("REDIS_URL" in os.environ))
from app.services.video import video_processor  # noqa: E402


async def main():
    settings_url = video_processor  # noqa: F841
    from app.core.config import get_settings
    url = get_settings().redis_url
    masked = url
    if "@" in masked:
        masked = masked.split("@")[0].split("//")[0] + "//:***@" + masked.split("@")[-1]
    log("[1] settings.redis_url(脱敏)=%s" % masked)
    log("[2] 是否默认 localhost 地址=%s" % ("localhost" in url))
    try:
        import time
        t0 = time.time()
        task_id = await video_processor.create_task(b"fake")
        log("[3] 意外成功 task_id=%s 耗时=%.2f s" % (task_id, time.time() - t0))
    except Exception as exc:  # noqa: BLE001
        log("[3] create_task 失败 %s: %s（耗时 %.2f s）" % (
            type(exc).__name__, str(exc).split("\n")[0], time.time() - t0))


asyncio.run(main())
with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
print("done")
