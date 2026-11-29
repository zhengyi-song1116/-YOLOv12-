"""t5 证据脚本：配置加载路径实测（backend CWD vs 仓库根 CWD），日志脱敏。

运行（两个 CWD 各一次）：
  D:\\anaconda\\envs\\yolov12\\python.exe evidence/analysis/scripts/config_probe.py backend
  D:\\anaconda\\envs\\yolov12\\python.exe evidence/analysis/scripts/config_probe.py root
输出：evidence/analysis/logs/config-probe.log（UTF-8，追加）

安全：不打印任何环境变量值；根 CWD 场景只打印异常类型、错误条数与字段名（错误详情含密钥，按契约 §9.2 不落盘）。
"""
import os
import sys
import traceback

REPO = r"D:\dsstudy\yolopest"
BACKEND = os.path.join(REPO, "backend")
OUT = os.path.join(REPO, "evidence", "analysis", "logs", "config-probe.log")
os.makedirs(os.path.dirname(OUT), exist_ok=True)
case = sys.argv[1] if len(sys.argv) > 1 else "backend"
lines = []


def log(msg=""):
    print(msg)
    lines.append(str(msg))


if case == "backend":
    os.chdir(BACKEND)
elif case == "root":
    os.chdir(REPO)
sys.path.insert(0, BACKEND)

log("=== config probe [case=%s] ===" % case)
log("cwd=%s" % os.getcwd())
log("backend/.env exists=%s" % os.path.exists(os.path.join(BACKEND, ".env")))
log("backend/.env.development exists=%s" % os.path.exists(os.path.join(BACKEND, ".env.development")))
log("root .env exists=%s" % os.path.exists(os.path.join(REPO, ".env")))
log("MODEL_PATH in os.environ(before import)=%s" % ("MODEL_PATH" in os.environ))
try:
    import pydantic_settings
    import pydantic
    log("pydantic=%s pydantic_settings=%s" % (pydantic.VERSION, pydantic_settings.VERSION))
except Exception:
    log(traceback.format_exc())

try:
    from app.core.config import get_settings
    s = get_settings()
    log("[OK] settings 构建成功")
    log("  model_path=%r" % s.model_path)
    log("  img_size=%r conf_thresh=%r" % (s.img_size, s.conf_thresh))
    log("  debug=%r" % s.debug)
    log("  redis_url 是否等于默认 localhost=%s" % ("localhost" in s.redis_url))
    log("  model_fields_set=%s（空=全部字段走默认值，未从 env 读取）" % sorted(s.model_fields_set))
    log("  MODEL_PATH in os.environ(after import)=%s" % ("MODEL_PATH" in os.environ))
    log("  model_path 是否存在(相对 CWD)=%s" % os.path.exists(s.model_path))
except Exception as exc:  # noqa: BLE001
    log("[FAIL] Settings() 抛 %s" % type(exc).__name__)
    log("  错误条数=%d" % getattr(exc, "error_count", lambda: -1)())
    try:
        fields = sorted({str(err.get("loc", ["?"])[0]) for err in exc.errors()})
        log("  涉及字段名（仅字段名，不含值）=%s" % fields)
    except Exception:
        log("  无法列出字段名")
    log("  （异常详情包含环境变量真实值，含密钥，按契约 §9.2 不输出不落盘）")

with open(OUT, "a", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n\n")
print("done")
