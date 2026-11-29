"""t5 证据脚本：确认 `repr` 持久化 + `eval` 反序列化的行为与风险（与 video.py:78/101/119/123/135 同构）。

运行：D:\\anaconda\\envs\\yolov12\\python.exe evidence/analysis/scripts/repr_eval_probe.py
输出：evidence/analysis/logs/repr-eval-probe.log（UTF-8）
安全：只执行无副作用的表达式演示 eval 可执行任意代码；不触碰真实 Redis。
"""
import os

REPO = r"D:\dsstudy\yolopest"
OUT = os.path.join(REPO, "evidence", "analysis", "logs", "repr-eval-probe.log")
os.makedirs(os.path.dirname(OUT), exist_ok=True)
lines = []


def log(msg=""):
    print(msg)
    lines.append(str(msg))


task_info = {
    "id": "8a1330ce-ae2e-4cea-b35f-407cf61e8bfa",
    "status": "pending",
    "video_path": r"C:\Users\x\AppData\Local\Temp\yolopest_videos\tmp.mp4",
    "created_at": 1764400000.123,
    "progress": 0,
}
raw = repr(task_info)
log("=== repr/eval probe ===")
log("[1] repr(task_info)=%s" % raw)
log("[2] eval(str) 往返相等=%s" % (eval(raw) == task_info))
log("[3] eval(bytes) 往返相等=%s（redis.asyncio 默认 decode_responses=False，返回 bytes）" % (
    eval(raw.encode("utf-8")) == task_info))
log("[4] eval 可执行任意表达式（演示，无副作用）: 2+3=%r, sys.version_info.major=%r" % (
    eval("2+3"), eval("__import__('sys').version_info.major")))
log("[5] 结论：若 Redis 中 video_task:* / video_result:* 可被第三方写入，eval 即等价于远程代码执行入口；"
    "同时该格式不能被 JSON 客户端消费。")
log("[6] JSON 对照: json.loads(json.dumps(task_info)) 往返相等=%s" % (
    __import__("json").loads(__import__("json").dumps(task_info)) == task_info))

with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
print("done")
