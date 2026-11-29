"""t5 证据脚本：确认 main.py 中视频路由的完整挂载路径与静态文件挂载点。

运行：D:\\anaconda\\envs\\yolov12\\python.exe evidence/analysis/scripts/routes_probe.py
输出：evidence/analysis/logs/routes-probe.log（UTF-8）
"""
import os
import sys

REPO = r"D:\dsstudy\yolopest"
BACKEND = os.path.join(REPO, "backend")
OUT = os.path.join(REPO, "evidence", "analysis", "logs", "routes-probe.log")
os.makedirs(os.path.dirname(OUT), exist_ok=True)
lines = []


def log(msg=""):
    print(msg)
    lines.append(str(msg))


os.chdir(BACKEND)  # main.py 的静态目录/模型相对路径都依赖此 CWD
sys.path.insert(0, BACKEND)
import main  # noqa: E402

log("=== routes probe（import backend/main.py） ===")
for r in main.app.routes:
    path = getattr(r, "path", "")
    methods = ",".join(sorted(getattr(r, "methods", []) or []))
    name = getattr(r, "name", "")
    if "video" in path or "static" in path or path == "/":
        log("%-6s %-40s name=%s" % (methods or "MOUNT", path, name))

video_routes = [r for r in main.app.routes if getattr(r, "path", "").startswith("/api/video")]
log("视频路由数量=%d" % len(video_routes))
for r in video_routes:
    dep_names = []
    try:
        for d in r.dependant.dependencies:
            dep_names.append(getattr(d.call, "__name__", repr(d.call)))
    except Exception:
        dep_names = ["<不可读>"]
    log("  %s %s 依赖=%s" % (",".join(sorted(r.methods)), r.path, dep_names))

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
print("done")
