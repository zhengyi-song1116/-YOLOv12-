# 任务一 1.2 代码理解：视频检测调用链核对与 AI 解释偏差

- 任务：t5 [Q1]，执行人 QA（独立验证与代码评审），未参与本模块任何源码编写。
- 分析对象：`backend/app/api/video.py` → `backend/app/services/video.py` → `backend/app/services/detector.py` → vendored `backend/ultralytics/engine/model.py` / `predictor.py` / `results.py`（4 层，满足“≥3 层”要求）。
- 分析基线：仓库副本 `D:\dsstudy\yolopest`，HEAD=`95d9991`（M1 证据提交），源码基线提交 `152762d`。`git log --oneline -- <被测文件>` 仅返回 `152762d`，`git diff --stat -- backend/app/api/video.py backend/app/services/video.py backend/app/services/detector.py backend/app/core/config.py backend/main.py` 为空（见 `logs/git-baseline.log`）——证明被测代码为原项目遗产代码，本次分析期间团队未改动。
- 时间：2026-11-29 17:02–17:10（Asia/Shanghai）。
- 方法（避免“后见之明”）：
  1. 17:03 在**未打开任何源码**的前提下先写“首轮 AI 解释”（仅凭文件名 + 通用 FastAPI/YOLO 经验），存为 `call-chain-firstpass.md`；
  2. 再逐文件阅读源码，逐条核对首轮解释；
  3. 最后用可复现脚本做运行期验证（真实模型、真实 Redis、合成视频），把静态阅读无法确定的事实（初始化时机、耗时、负载、路径泄漏等）固化为日志。
- 证据目录：`evidence/analysis/`（本文件、`call-chain-firstpass.md`、`scripts/`、`logs/`）。

---

## 1. 首轮 AI 解释（读源码前原文，未修订）

> 完整原文见 `call-chain-firstpass.md`；以下为同一文件正文，原样嵌入以便单文件阅读报告。
> 过程披露：任务书在“偏差示例”中点到配置加载、eval、单例初始化时机、Redis 状态写入、异常释放等方向；首轮解释是在未读源码时按通用经验独立写出（因此若干条恰好写错），任务提示只影响关注面，具体判断仍需以下逐项核对。

### 1.1 模块职责（AI 先验解释）

| 层 | 推断职责 |
|---|---|
| `backend/app/api/video.py` | FastAPI 路由层：接收 multipart 视频上传、校验扩展名/大小、落盘到 `app/static/videos/`、生成任务 ID、把任务状态写入 Redis（`status=pending`）、用 `BackgroundTasks` 异步触发处理，立即返回 `{task_id, status}`；另有查询任务进度/结果的 GET 端点。 |
| `backend/app/services/video.py` | 业务编排层：OpenCV 打开视频、按固定抽帧间隔逐帧检测、把每帧检测结果聚合为“全片唯一目标 + 计数/最大置信度”、写回 Redis（`processing/progress`、`completed`、`failed`）、生成标注视频/封面图路径、产出 JSON 结果。 |
| `backend/app/services/detector.py` | 检测适配层：封装 Ultralytics YOLO，负责模型路径解析、单例加载、`predict()` 调用、把 `Results` 解析成业务字典（class_name/confidence/bbox），含类别名到中文的映射与 NMS/置信度阈值过滤。 |
| `backend/ultralytics/engine/model.py` | 框架层：`Model.predict()` 完成预处理（letterbox）、推理、NMS 后处理，返回 `Results` 列表；结果解析主要在 `results[0].boxes`（`xyxy/conf/cls`）与 `results[0].names`。 |

### 1.2 入口与关键数据结构（AI 先验解释）

- 入口：`POST /api/video/upload`（`UploadFile`），认证用 Bearer JWT 依赖；返回 `{"task_id": "<uuid>", "status": "pending"}`；`GET /api/video/status/{task_id}` 返回进度百分比与最终结果。
- Redis：key 形如 `video_task:{task_id}`，value 为 JSON 字符串，字段 `status/progress/result/error/created_at`；`status ∈ {pending, processing, completed, failed}`。
- 中间结构（服务层）：`detections: list[dict]`，每项 `{class_id, class_name, confidence, bbox:[x1,y1,x2,y2], frame_index, timestamp}`；聚合结果 `{pest_name, count, max_confidence, detections, video_url, duration}`。
- 检测器返回：`list[dict]`，字段 `{class_id, class_name, confidence, bbox}`；上层按 `class_name` 去重计数。

### 1.3 调用链（AI 先验解释）

```
POST /api/video/upload
  → api/video.py::upload_video
      → 保存文件 app/static/videos/{uuid}.mp4
      → redis.set(video_task:{id}, pending)
      → BackgroundTasks.add_task(process_video, task_id, path)
          → services/video.py::process_video
              → cv2.VideoCapture(path)
              → loop frames（每 N 帧抽 1 帧）
                  → services/detector.py::detect_image(frame)
                      → detector.get_model()  # 模块级单例，首次调用加载
                      → model.predict(frame, conf=..., imgsz=...)
                      → parse results[0].boxes → list[dict]
              → 聚合去重统计
              → 写标注视频到 app/static/annotated/
              → redis.set(video_task:{id}, completed, result)
  ← HTTP 200 {task_id, status:"pending"}
```

### 1.4 配置影响（AI 先验解释）

- 通过 `app/core/config.py` 的 pydantic-settings `Settings` 从 `.env` 读取：`MODEL_PATH`（默认 `backend/model_weights/best.pt`）、`CONF_THRESHOLD`、`IOU_THRESHOLD`、`VIDEO_SAMPLE_INTERVAL`（抽帧间隔）、`MAX_VIDEO_SIZE_MB`、`REDIS_URL`。
- 模型在模块 import 时（`detector.py` 顶部 `model = YOLO(...)`）加载，因此换模型需重启进程；`MODEL_PATH` 相对路径以进程 CWD 为基准。
- 抽帧间隔越大，处理越快、漏检概率越高；置信度阈值决定计数结果。
- Redis 不可用时降级为同步处理或直接 500（取决于是否有 try/except）。

### 1.5 预期异常/资源处理（AI 先验解释）

- `cv2.VideoCapture` 在 `finally: cap.release()` 中释放；上传文件在 `finally` 中删除或保留。
- 处理异常时 `redis.set(status=failed, error=str(e))`，并抛给 background task 记录日志。
- 模型加载失败（权重缺失）时 `detector` 在首次调用抛异常，API 返回 500。

> 首轮解释自身存在矛盾：§1.3 说“首次调用加载”、§1.4 说“import 时加载”。核对以源码为准（结论：import 时加载，§1.3 错误）。

---

## 2. 逐项核对表（首轮解释 vs 源码事实）

| # | 首轮解释要点 | 源码事实 | 证据位置 | 判定 |
|---|---|---|---|---|
| 1 | 上传文件落盘到 `app/static/videos/` | 落盘到系统临时目录 `%TEMP%/yolopest_videos/*.mp4`，处理完成后才把标注视频移到静态目录 | `services/video.py:49-55`、`:156`、`:230-246` | 不符 |
| 2 | 用 FastAPI `BackgroundTasks` 触发处理 | 在服务层直接 `asyncio.create_task(self._process_video(task_id))`（同事件循环、fire-and-forget） | `services/video.py:83` | 不符 |
| 3 | 上传入口 `POST /api/video/upload` | 实际为 `POST /api/video/process-async`（router 在 `main.py` 单独挂载 `/api/video`） | `api/video.py:8-12`、`main.py:50-54`、`logs/routes-probe.log` | 不符 |
| 4 | `GET /status/{task_id}` 查进度/结果 | 实际路由 `GET /api/video/status/{task_id}` 与 `GET /api/video/result/{task_id}` 两个端点 | `api/video.py:36-58`、`logs/routes-probe.log` | 相符 |
| 5 | Bearer JWT + 登录用户依赖 | `Depends(require_user)`，`require_user = require_roles(admin, operator, user)` | `api/video.py:11,39,50`、`core/roles.py:28-42` | 相符 |
| 6 | Redis value 为 JSON 字符串 | key 名相符（`video_task:{id}`），但 value 是 `repr(dict)`，读取用 **`eval()`** 反序列化；结果同法 | `services/video.py:78,101,119,123,135,266` | 不符（且危险） |
| 7 | 任务状态枚举 `pending/processing/completed/failed` | 完全一致；另有 `result.status="success"`（与 task.status 不同层次） | `services/video.py:18-22,71,139,249,259,271` | 相符（`success` 为遗漏细节） |
| 8 | “每 N 帧抽 1 帧” | `frame_interval = max(1, int(fps/30))`：fps≤30 时逐帧推理；fps=60→隔 1 帧；无最大采样帧数 | `services/video.py:167`、`logs/runtime-probe.log` | 部分不符 |
| 9 | 聚合为 `{pest_name,count,max_confidence,...}` 全片统计 | **没有任何聚合**：逐采样帧原样保存 `{timestamp, frame_index, detections, annotated_frame}`，全片结果是该列表 | `services/video.py:161,202-207,248-256` | 不符 |
| 10 | `detector` 单例“首次调用时加载” | `detector = PestDetector()` 在 **import 期**执行，`YOLO(...)` 随之加载；实测 import 服务层耗时 6.17 s | `services/detector.py:146-147`、`logs/import-probe.log` | 不符 |
| 11 | 检测器返回字段 `class_id, class_name` | 实际字段 `{class, confidence, bbox:{x1,y1,x2,y2}}`（无 class_id，bbox 为 dict 且坐标被 `int()` 截断） | `services/detector.py:128-144` | 不符 |
| 12 | 配置项 `IOU_THRESHOLD`、`VIDEO_SAMPLE_INTERVAL`、`MAX_VIDEO_SIZE_MB` | `VIDEO_SAMPLE_INTERVAL`/`MAX_VIDEO_SIZE_MB` 全仓 0 命中；`IOU_THRESHOLD`（大写）仅出现在本证据文件，vendored ultralytics 只有小写 `iou_threshold` 导出参数且 detector 未传 `iou`。Settings 实际字段见 `config.py:14-57` | `core/config.py:14-57`、`logs/config-keys-grep.log` | 不符（幻觉） |
| 13 | Settings 从 `.env` 读取 MODEL_PATH/CONF_THRESH 等 | `load_dotenv` 只指向 `backend/.env`（该文件不存在，源仓库也不存在）；`Settings` 字段默认值在 **类定义时** 用 `os.getenv` 求值；pydantic `env_file=".env"` 相对 CWD 且 `case_sensitive=True`。实测：CWD=backend 时全部走默认值（`model_fields_set=[]`）；CWD=仓库根时 `Settings()` 直接抛 11 条 `extra_forbidden` | `core/config.py:10-19,42-43,59-61,63-65`、`logs/config-probe.log` | 不符 |
| 14 | 换模型需重启进程 | 正确（import 期加载 + `lru_cache` 冻结；即便 `/api/model-config` 写入 DB 也不会热更新） | `services/detector.py:8,13,146-147`、`api/model_config.py:53-56` | 相符 |
| 15 | `finally` 中 `cap.release()` 释放 | `cap.release()/out.release()` 在 **try 成功路径** `:222-223`；`finally` 只删输入临时文件，不释放 cap/out、不删输出文件 | `services/video.py:222-223,275-281` | 不符 |
| 16 | 异常写 `failed` 并抛给 background task 记录 | 写 `failed` 正确；但异常时资源不释放；且 `eval(task_info_str)`（`:135`）在 try 之外，反序列化失败会让协程静默退出、状态永远停在 `processing` | `services/video.py:128-140,268-273` | 部分相符 + 遗漏 |
| 17 | 标注视频写 `app/static/annotated/` | 实际写 `app/static/videos/`（`/api/static` 挂载 `app/static`） | `services/video.py:230-237`、`main.py:39-43` | 不符（`static/annotated` 是图像检测用的） |
| 18 | 结果包含 base64 标注帧 | 仅“该采样帧有检测结果”时才生成 `annotated_frame`，否则为 `null`；e2e 中 60/60 帧为 null（合成视频未被检出） | `services/video.py:188-199,206`、`logs/e2e-video-probe.log` | 部分相符 |
| 19 | （未提）Python `eval` 的使用 | 4 处 `eval()` 反序列化 Redis 数据；同时 **torch eval 模式** 由 `predictor.setup_model` 内部 `self.model.eval()` 设置，应用代码从不调用 | `services/video.py:101,119,123,135`、`ultralytics/engine/predictor.py:308-323` | 遗漏 |
| 20 | （未提）Redis 队列 `video_tasks_queue` | `create_task` 里 `LPUSH` 任务 ID，但全仓无任何消费（无 BRPOP/BLPOP/worker）——死代码，且 key 无 TTL | `services/video.py:80`（全仓 grep 仅此一处） | 遗漏 |
| 21 | 校验扩展名/大小 | 仅 API 层校验 100MB（整段读入内存后判断），无扩展名/MIME 校验；格式校验靠服务层 `cv2.VideoCapture` 实际打开 | `api/video.py:16-20`、`services/video.py:58-66` | 不符 |
| 22 | （未提）模型配置接口对检测的影响 | `/api/model-config` 只把 `model_path/img_size/conf_thresh` 写 DB；`detector` 只读进程启动时的 `settings`，二者无关联 | `api/model_config.py:16,23-25,53-56`、`services/detector.py:15-16` | 遗漏 |

**统计（22 项）**：相符 4 项（#4/#5/#7/#14）；部分相符 3 项（#8/#16/#18）；不符 12 项（#1/#2/#3/#6/#9/#10/#11/#12/#13/#15/#17/#21）；遗漏 3 项（#19/#20/#22）。

---

## 3. 偏差清单（问题 / 影响 / 建议，按严重度分级）

> 说明：本节是评审意见，不修改源码。所有行号均为 2026-11-29 基线 `152762d` 下的实际行号；各项偏差的成因归类见 §4。

### D1【high】配置加载链在仓库实际形态下不可用/自相矛盾
- 位置：`app/core/config.py:10-19,42-43,59-61`；`backend/.env`（不存在）；`backend/.env.development`（存在但 app 不读，仅 `backend/docker-compose-dev.yml:5` 给 db 容器用）。
- 问题：`load_dotenv(_BACKEND_DIR/".env")` 指向不存在的文件；字段默认值在类定义时用 `os.getenv` 求值（此时 dotenv 已加载，但根 `.env` 从未被加载）；pydantic `env_file=".env"` 相对 **进程 CWD**，且 `case_sensitive=True` 导致根 `.env` 的大写键被当作 `extra` 直接抛错（11 条）。
- 影响：按 README:91 的 `uvicorn main:app --reload`（CWD=backend）启动时，`redis_url` 落到默认 `localhost:6379`，而契约 §1 实测该地址不可用 → `POST /api/video/process-async` 必然 500；e2e 只能通过显式注入根 `.env` 的 `REDIS_URL` 才跑通（脚本中已注明）。若 CWD=仓库根则应用在 `get_settings()` 阶段直接崩溃。
- 建议：单一配置入口——`load_dotenv(backend/.env.development)` 或部署时 `cp .env.development .env`；`Settings` 用 pydantic 原生字段 + `model_config = SettingsConfigDict(env_file=..., extra="ignore")`；把“从哪个文件读配置”写进 README 并与代码一致。
- 证据：`logs/config-probe.log`、`logs/redis-default-probe.log`（默认 `redis://localhost:6379/0`，`create_task` 抛 `无法连接到Redis服务`）。

### D2【high】模型在 import 期加载（启动耦合、不可测试、reload 双载）
- 位置：`services/detector.py:146-147`（模块级 `detector = PestDetector()`）、`:8,13`；`main.py:7`（`from app.api import video` 间接触发）；`main.py:60-61`（`reload=True`）。
- 问题：`detector` 在模块导入时构造并 `YOLO(...)` 加载权重，非首请求懒加载；`get_settings()` 为 `lru_cache`，配置永久冻结。
- 影响：实测 `import app.services.video` 6.17 s；`--reload` 下父/子进程与每次文件变更都会重复加载；任何导入 `app.api.detection`/`app.api.video` 的脚本（含测试收集）都会带走 torch + 权重；权重缺失时应用无法启动而非单请求失败。
- 建议：`lifespan` 中预加载 + 显式 `DetectorProtocol` 注入；测试用 stub；dev 才开 `--reload`；`model_config` 表作为唯一模型配置源并提供 reload 端点。
- 证据：`logs/import-probe.log`（6.17 s、46 类、单例 `is` 一致）。

### D3【blocker（安全）】用 `repr` 持久化、用 `eval` 反序列化 Redis 数据
- 位置：`services/video.py:78`（`redis.set(..., repr(task_info))`）、`:101,119,123,135`（`eval(...)`）、`:266`（`repr(result)`）。
- 问题：任务状态/结果以 Python repr 存储，读取用 `eval()`；`redis.asyncio.Redis` 默认 `decode_responses=False`，返回 `bytes`，而 `eval(bytes)` 同样可执行（实测通过）。任何能写该 Redis 的进程都可注入任意 Python 代码；数据也无法被其他语言/服务消费。
- 影响：RCE 风险；数据无 schema、无版本；`eval` 失败时状态机卡死（见 D4）。
- 建议：改 `json.dumps/json.loads`（或 `pickle` 禁用 + Pydantic 校验）；key 加 TTL；对 `status` 做白名单校验。
- 证据：`logs/repr-eval-probe.log`（`eval(str)`/`eval(bytes)` 均可执行任意表达式）、`logs/e2e-video-probe.log`（真实 Redis 写入/读取全程走 repr/eval）。

### D4【high】异常路径泄漏 OpenCV 资源，`eval` 失败使任务永久 `processing`
- 位置：`services/video.py:142-281`。`cap` 在 `:144` 打开、`out` 在 `:158` 创建；释放只在成功路径 `:222-223`；`finally:275-281` 只删输入临时文件。`task_info = eval(...)`（`:135`）在 `try` 之前，异常直接逃逸。
- 问题/影响：损坏帧、写盘失败、`VideoWriter` 异常时 `cap`/`out` 不释放、临时 `.webm` 不清理；`eval` 或 `video_path` 键缺失导致协程未捕获异常退出（asyncio “Task exception was never retrieved”），状态永远停在 `processing`，前端轮询永不结束。
- 建议：`try/finally` 覆盖 `cap/out/output_path`；把反序列化与状态推进放进 `try`；异常兜底写 `failed`；后台 worker 加超时/心跳。
- 证据：静态推演 + `logs/e2e-video-probe.log` 的失败场景（非法视频在 `create_task` 阶段被拦截，未进入 `_process_video`，说明该分支未被测试覆盖）。

### D5【high】“异步处理”实际阻塞事件循环
- 位置：`services/video.py:83`（`asyncio.create_task`）与 `:184`（同步 `detector.predict`）、`:170-219` 循环。
- 问题：CPU 密集的推理/编码直接在事件循环协程里同步执行，未 `run_in_executor`；`asyncio.create_task` 只是并发调度，不是线程池。
- 影响：实测 2 s/60 帧 640×480 视频处理 3.77 s（≈15.9 处理帧/s），期间同一 worker 的其他 HTTP 请求被逐帧阻塞（每帧 ~63 ms 含推理+JPEG+Redis）。多 worker 部署可缓解但会各自加载一份模型。
- 建议：线程池（torch 推理释放 GIL 有限，建议独立进程/worker）+ 并发上限；或明确降级为“同步接口 + 客户端轮询”。
- 证据：`logs/e2e-video-probe.log`（`time_cost=3.77`、`fps=15.93`）、`logs/runtime-probe.log`（稳态 0.039–0.041 s/帧 @640）。

### D6【high】每帧写 Redis + 结果内联 base64，负载随帧数线性膨胀
- 位置：`services/video.py:215-217`（每帧 `redis.set`）、`:198-199,206`（每采样帧内联 `data:image/jpeg;base64,...`）、`:248-266`（整包结果写 Redis，TTL 7 d）。
- 问题：进度更新无节流；标注帧 base64 内联进结果，再整包写入 Redis 并由 `GET /result` 一次性返回。
- 影响：实测单帧 dataURI：640×640=33,839 B、1280×720=44,507 B、1920×1080=68,827 B。若每采样帧都有检出，60 s@30fps 单分钟结果≈61 MB（640×640）/124 MB（1080p）；Redis 常驻 7 天、HTTP 响应同量级。每帧一次 Redis 往返（远端 192.168.42.26）也显著拉长处理时间。
- 建议：只存汇总（每害虫 count/max_conf/首末时间）与采样帧索引；标注帧落独立文件/对象存储，URL 引用；进度节流（如每 5% 或 1 s）；结果分页。
- 证据：`logs/runtime-probe.log`（payload 实测）、`logs/e2e-video-probe.log`（60 条 results、`repr` 5,170 B 且无标注帧）。

### D7【medium（安全）】状态接口泄漏服务器路径且无任务归属校验
- 位置：`services/video.py:101-105`（仅删 `video_path`）、`:262`（写入 `annotated_video_path`）；`api/video.py:36-58`（`current_user` 未使用）。
- 问题：`GET /status` 返回 `annotated_video_path`（实测 `app\static\videos\<uuid>_annotated.webm`）；三个端点只校验“已登录”，不校验任务创建者。
- 影响：内部路径披露；任意登录用户凭 task_id 可读他人视频结果（UUID 难猜，但日志/分享链接会泄漏）。
- 建议：返回字段白名单；任务记录 `user_id` 并在查询时校验归属；下载 URL 走鉴权端点而非静态目录直链。
- 证据：`logs/e2e-video-probe.log` `[5b]`。

### D8【medium（正确性）】视频帧被二次 BGR→RGB，模型输入 R/B 通道互换
- 位置：`services/video.py:181`（先 `cvtColor(BGR2RGB)`）→ `:184`（JPEG 编码）→ `services/detector.py:21-22`（解码按 BGR，再 `cvtColor(BGR2RGB)`）。
- 问题：JPEG 编码前多转了一次 RGB，detector 再按 BGR 解码并转 RGB，等价于把 R/B 互换后送模型。
- 影响：实测现状链路送模型首像素 RGB=[30,20,10]，正确链路=[10,20,30]，差值 20/通道；颜色敏感类别（如 red spider 等颜色显著类别）精度受损，且与图像检测接口（`detection.py` 直接传原始 BGR bytes）不一致——同模型两条输入管线语义不同。
- 建议：删除 `video.py:181`，直接 `cv2.imencode('.jpg', frame)`；或让 detector 接口统一接受 ndarray(BGR)。
- 证据：`logs/import-probe.log` `[14]`、`logs/runtime-probe.log` 同脚本。

### D9【medium】服务层无聚合，无法直接支撑下游“数量+置信度”风险输入
- 位置：`services/video.py:161,202-207,248-256`；`detector.py:128-144`。
- 问题：结果只有逐帧原始检测列表，没有 `{pest_name, count, max_confidence}` 汇总；`parse_results` 也不返回 class_id、坐标被截断。
- 影响：后续风险预警（契约 §4.2 需要 count/confidence/pest_name）必须由前端或新代码二次聚合；同一目标跨帧重复计数无法区分“个体数”与“出现次数”，易高估风险。
- 建议：服务层输出 `summary: [{pest_name, frames, max_confidence, first_seen_ms, last_seen_ms}]`，并在文档中定义计数语义（帧内框数 vs 跨帧去重）。
- 证据：`logs/e2e-video-probe.log` `[6]-[8]`、`logs/import-probe.log` `[12]`。

### D10【low/medium】抽帧策略与注释不符、缺少上限
- 位置：`services/video.py:166-167`（注释“每秒处理30帧”，实现 `max(1,int(fps/30))`）。
- 影响：fps≤30 全帧推理；长视频耗时/负载线性增长，无最大帧数/时长保护（仅上传 100MB 限制）。
- 建议：按“最大采样帧数”或“秒级抽样”配置；注释与实现对齐。
- 证据：`logs/runtime-probe.log` `[sample]`。

### D11【low】死代码：`video_tasks_queue` 只入队不出队
- 位置：`services/video.py:80`；全仓无 `BRPOP/BLPOP/LPOP/RPOP` 消费。
- 影响：Redis key 无 TTL 持续增长；误导维护者以为存在 worker 架构。
- 建议：删除，或实现真正的 worker（并复用 D5 的进程模型）。
- 证据：全仓 grep 仅 `:80` 一处（§6 命令）。

### D12【low】上传整段读入内存、校验不足
- 位置：`api/video.py:16-20`；`services/video.py:49-55`。
- 影响：100MB 文件在内存中驻留 + 再写临时文件（峰值 ~200MB/请求）；无扩展名/MIME 校验；临时目录 `%TEMP%/yolopest_videos` 只在成功/校验失败时清理输入。
- 建议：流式写盘（`shutil.copyfileobj`）+ 大小上限分段检查；校验扩展名与 `cv2` 元数据；定期清理临时目录。
- 证据：`api/video.py:16` 静态阅读（整段 `await file.read()`）；e2e 脚本以 43,816 B 输入直接调用 `create_task` 模拟该路径，未覆盖 API 层读取。

### D13【medium】`/api/model-config` 与推理配置脱节
- 位置：`api/model_config.py:16,23-25,53-56`；`services/detector.py:8,15-16`。
- 问题：管理端写入 DB 的 `model_path/img_size/conf_thresh` 从不被 detector 读取，也没有 reload 逻辑。
- 影响：管理员改配置“看起来成功”，实际推理不变；与报告/文档中的“可配置模型”叙述冲突。
- 建议：detector 启动时读 DB 优先、env 兜底；提供 reload 接口并记录审计；或删除该接口的误导性字段。
- 证据：静态阅读（`detector.py` 无 DB import，`model_config.py` 无 detector import）。

### D14【medium】静态目录、权重路径均相对 CWD，启动目录敏感
- 位置：`main.py:39-43`；`services/video.py:230,237`；`core/config.py:17`（默认 `./model_weights/best.pt`）。
- 问题：静态挂载、标注视频输出、模型默认路径全部相对进程 CWD；`StaticFiles(directory=...)` 在目录不存在时会建/报错，行为随启动方式漂移。
- 影响：换启动目录（如从仓库根 `python backend/main.py`）会写到 `<root>/app/static/videos` 或直接找不到权重；`/api/static/videos/...` 与预期位置不一致。
- 建议：所有路径用 `Path(__file__).resolve().parents[...]` 锚定；配置项写绝对路径或相对项目根的解析函数。
- 证据：`logs/config-probe.log`（CWD 影响 `model_path` 解析）、`logs/routes-probe.log`（挂载点）。

---

## 4. 偏差原因分析（为什么 AI 首轮解释会错）

| 类别 | 表现 | 对应偏差 | 根因 |
|---|---|---|---|
| 模板化先验 | 套用“FastAPI 上传 → BackgroundTasks → JSON 存 Redis”的通用教程范式 | D1（BackgroundTasks）、#1、#3、#6 | AI 用领域常见架构补全细节，未以仓库代码为准；命名（`process-async`、`_process_video`）反而强化了错误先验 |
| 注释/命名误导 | 注释“异步处理”“每秒处理30帧”、`video_tasks_queue` 暗示存在 worker | D5、D10、D11 | 注释与实现不一致；AI 倾向相信注释而非逐行推演 |
| 跨文件隐式耦合未追踪 | 没看出 `detector.py:147` 的模块级实例化会经 `video.py:8` → `main.py:7` 在 import 期加载模型 | D2、#10 | 单文件阅读看不到“import 副作用”，需要画依赖图/运行验证 |
| 配置分层误判 | 把“存在 .env/.env.development”等同于“Settings 会读” | D1、#13 | `load_dotenv` 路径、类定义期 `os.getenv`、pydantic `env_file` 相对 CWD + `case_sensitive` 四层规则叠加，静态阅读易误判 |
| 最佳实践想当然 | 认为 `finally` 一定释放、异常一定落库、eval 只用于模型模式 | D4、#15/#16/#19 | AI 用“应该怎么写”替代“实际怎么写”；`eval` 两义性（Python 内建 vs `model.eval()`）被混淆 |
| 运行期事实缺失 | 无耗时、无负载、无路径泄漏感知 | D6、D7、#17/#18 | 仅读代码无法得到 6.17 s 加载、3.77 s 处理、33.8 KB/帧等数据；需实测 |
| 未追到框架内部 | 不知道 eval 模式由 `predictor.setup_model` 设置、`Results.boxes` 的字段来源 | #11、#19 | 停在业务层，未跟进 vendored ultralytics 的 4 层调用 |

**对报告 1.2 的结论**：AI 对“模块职责/入口/状态枚举/认证”这类**可由命名与通用经验推断**的部分命中率较高（4/22 完全相符），但对**跨文件初始化时机、配置加载、序列化方式、异常释放、运行期负载**这类“必须读码+实测”的事实系统性出错（12/22 不符、3/22 遗漏）。这正是“AI 能加速理解、但不能替代源码核对与运行验证”的直接证据。

---

## 5. 调用链与依赖图（Mermaid，含文件:行号）

### 5.1 端到端调用链（含行号）

```mermaid
flowchart TD
  A["HTTP POST /api/video/process-async<br/>main.py:50-54 挂载"] --> B["api/video.py:8 process_video_async"]
  B --> C["api/video.py:16 await file.read()<br/>整段读入内存"]
  C --> D{"api/video.py:19 超过 100MB?"}
  D -->|是| E["api/video.py:20 HTTP 400"]
  D -->|否| F["api/video.py:23 video_processor.create_task(bytes)"]
  F --> G["services/video.py:34 VideoProcessor.create_task"]
  G --> H["video.py:41-43 get_redis + redis.ping"]
  H -->|失败| I["video.py:46 raise<br/>api/video.py:30-34 转 HTTP 500"]
  H -->|成功| J["video.py:49-55 写 %TEMP%/yolopest_videos/*.mp4"]
  J --> K["video.py:58-66 cv2.VideoCapture 验证格式"]
  K --> L["video.py:69-78 task_info -> repr -> SET video_task:{id}"]
  L --> M["video.py:80 LPUSH video_tasks_queue<br/>（全仓无消费者）"]
  M --> N["video.py:83 asyncio.create_task(_process_video)"]
  N --> O["video.py:128 _process_video"]
  O --> P["video.py:135 eval(bytes) 反序列化"]
  P --> Q["video.py:139-140 status=processing -> SET"]
  Q --> R["video.py:144-153 VideoCapture + fps/frame_count/宽高"]
  R --> S["video.py:156-158 VideoWriter VP80 -> %TEMP%/*.webm"]
  S --> T["video.py:167 frame_interval=max(1,int(fps/30))"]
  T --> U["video.py:170-219 while cap.isOpened 逐帧"]
  U --> V{"video.py:179 frame_idx % interval == 0?"}
  V -->|否| Y2["video.py:212 out.write(output_frame)"]
  V -->|是| W["video.py:181 cvtColor BGR2RGB"]
  W --> X["video.py:184 detector.predict(JPEG bytes)"]
  X --> Z1["detector.py:25-38 predict"]
  Z1 --> Z2["detector.py:28 preprocess -> :21 imdecode -> :22 BGR2RGB"]
  Z2 --> Z3["detector.py:29 YOLO.__call__<br/>ultralytics/engine/model.py:153-182"]
  Z3 --> Z4["model.py:501-560 predict<br/>:551-553 首次建 predictor"]
  Z4 --> Z5["predictor.py:308-323 setup_model + model.eval()"]
  Z5 --> Z6["predictor.py:169-175 __call__ -> :222 stream_inference"]
  Z6 --> Z7["results.py:260-268 Result(boxes, names)"]
  Z7 --> Z8["detector.py:128-144 parse_results<br/>names[cls]/conf/xyxy -> list[dict]"]
  Z8 --> Z9["video.py:188-199 画框 + JPEG base64"]
  Z9 --> Z10["video.py:202-207 results.append(timestamp,frame_index,detections,annotated_frame)"]
  Z10 --> Y2
  Y2 --> Y3["video.py:215-217 progress -> SET（每帧）"]
  Y3 --> U
  U --> AA["video.py:222-223 cap.release/out.release<br/>（仅成功路径）"]
  AA --> AB["video.py:230-246 移动到 app/static/videos"]
  AB --> AC["video.py:248-266 result -> SET video_result:{id} ex=7d<br/>status=completed"]
  AC --> AD["api/video.py:47-58 GET /api/video/result/{task_id}"]
  U -->|异常| AE["video.py:268-273 status=failed -> SET<br/>finally:275-281 仅删输入临时文件"]
```

### 5.2 请求—处理—查询时序（含真实实测耗时）

```mermaid
sequenceDiagram
  autonumber
  participant U as 客户端
  participant API as api/video.py
  participant VP as VideoProcessor
  participant R as Redis
  participant CV as OpenCV
  participant D as PestDetector+YOLO
  U->>API: POST /api/video/process-async (JWT)
  API->>API: file.read() 全量 + 100MB 检查 (:16-20)
  API->>VP: create_task(bytes) (:23)
  VP->>R: ping (:41-43)
  VP->>CV: 写临时 mp4 + VideoCapture 验证 (:49-66)
  VP->>R: SET video_task repr (:78) + LPUSH (:80)
  VP-->>API: task_id (:85)
  API-->>U: 200 {status, task_id} (实测 create_task 0.01s)
  VP->>VP: asyncio.create_task (:83)
  VP->>R: SET status=processing (:139-140)
  loop 每帧（实测 60 帧 / 3.77s）
    VP->>CV: read + copy (:171-176)
    VP->>D: predict(640x640 JPEG) (:184)
    D-->>VP: list[dict] (:128-144)
    VP->>R: SET progress (:215-217)
  end
  VP->>CV: release (:222-223) + move webm (:240-246)
  VP->>R: SET result ex=7d (:266) + status=completed (:259-264)
  U->>API: GET /api/video/status/{task_id}
  API->>R: GET video_task (+eval :101)
  API-->>U: status/progress（含 annotated_video_path 泄漏）
  U->>API: GET /api/video/result/{task_id}
  API->>R: GET video_result (+eval :123)
  API-->>U: 完整 results（可含 base64 标注帧）
```

### 5.3 模块依赖图（import 副作用与外部依赖）

```mermaid
flowchart LR
  MAIN["backend/main.py"] --> APIROUTER["app/api/router.py<br/>:10 video 注册被注释"]
  MAIN --> VIDEOAPI["app/api/video.py"]
  MAIN --> CONFIG["app/core/config.py"]
  VIDEOAPI --> VIDEOSVC["app/services/video.py"]
  VIDEOAPI --> ROLES["app/core/roles.py"]
  VIDEOSVC --> DET["app/services/detector.py"]
  VIDEOSVC --> CONFIG
  DET --> CONFIG
  DET --> ULTRA["backend/ultralytics（vendored 8.3.78）<br/>CWD=backend 或 PYTHONPATH=backend 才能解析"]
  ULTRA --> MODELPY["ultralytics/engine/model.py"]
  MODELPY --> PRED["ultralytics/engine/predictor.py"]
  MODELPY --> RESULTS["ultralytics/engine/results.py"]
  DET --> WEIGHTS["backend/model_weights/best.pt<br/>（相对 CWD）"]
  VIDEOSVC --> REDIS["Redis<br/>video_task:* / video_result:*<br/>video_tasks_queue（无消费者）"]
  VIDEOSVC --> STATIC["backend/app/static/videos<br/>（相对 CWD）"]
  CONFIG --> DOTENV["backend/.env（不存在）<br/>CWD/.env（仓库根 .env）"]
  MODELCONF["app/api/model_config.py"] --> DB["DB model_config 表"]
  DB -.->|"无读取方"| DET
```

### 5.4 任务状态机（源码路径）

```mermaid
stateDiagram-v2
  [*] --> pending
  pending --> processing: _process_video 开始（video.py:139-140，仅当 :135 eval 成功）
  processing --> completed: 成功（:259-264）
  processing --> failed: 异常（:268-273）
  note right of pending
    :128-136 在 try 之外：
    eval/键缺失异常会使协程静默退出，
    状态永久停留在 processing
  end note
  completed --> [*]: result 7d TTL（:266）；task 无 TTL
  failed --> [*]: task 无 TTL；cap/out 未释放（:222-223 只在成功路径）
```

### 5.5 配置优先级（源码实际行为）

```mermaid
flowchart TD
  A["进程环境变量<br/>（systemd/docker/手动 export）"] --> B["config.py:14-19 类定义时 os.getenv 求值<br/>（模块 import 时快照）"]
  C["backend/.env<br/>（load_dotenv :12；文件不存在）"] -.->|仅当文件存在| B
  D["CWD/.env<br/>（pydantic env_file :60，case_sensitive=True :61）"] -->|CWD=backend 无文件 / CWD=root 11 条 extra_forbidden| E["Settings()"]
  B --> E
  E --> F["get_settings() lru_cache :63-65"]
  F --> G["video.py:15 / detector.py:8 模块级 settings 快照"]
  G --> H["detector.py:13 YOLO(settings.model_path)<br/>import 期加载"]
  I["DB model_config 表"] -.->|detector 从不读取| H
```

---

## 6. 实测记录（命令、退出码、耗时、日志路径）

环境：Windows，`D:\anaconda\envs\yolov12\python.exe`（Python 3.11.17），torch 2.6.0+cpu，opencv 4.11.0，pydantic 2.10.6，pydantic-settings 2.8.1，模型 46 类；Redis 使用契约 §1 的远端实例（`REDIS_URL` 从根 `.env` 运行时读取，日志脱敏）。所有脚本位于 `evidence/analysis/scripts/`，日志 UTF-8，SHA256 见下表。

| # | 命令（在 `D:\dsstudy\yolopest` 下） | 退出码 | 关键结果 | 日志 |
|---|---|---|---|---|
| 1 | `python evidence\analysis\scripts\import_probe.py` | 0 | import 服务层 6.17 s；`detector.model` 46 类；import api 层 1.21 s；单例 `is` 一致；空白图首帧 6.80 s；双转色 R/B 互换 | `logs/import-probe.log` |
| 2 | `python evidence\analysis\scripts\runtime_probe.py` | 0 | 稳态推理 0.039–0.041 s/帧（640）；首帧 1.467 s；抽帧 fps→interval 表；单帧 dataURI 33,839/44,507/68,827 B；VP80 writer 可写（e2e 输出 60 帧可解码） | `logs/runtime-probe.log` |
| 3 | `python evidence\analysis\scripts\e2e_video_probe.py` | 0 | 真实 Redis+模型：`create_task` 0.01 s，2 s/60 帧处理 3.77 s（15.93 fps）；状态 pending→processing→completed；status 暴露 `annotated_video_path`；annotated webm 60 帧可解码；非法字节被 `create_task` 拦截 | `logs/e2e-video-probe.log` |
| 4 | `python evidence\analysis\scripts\config_probe.py backend` | 0 | CWD=backend：`model_fields_set=[]`，`model_path='./model_weights/best.pt'`，`redis_url`=默认 localhost | `logs/config-probe.log` |
| 5 | `python evidence\analysis\scripts\config_probe.py root` | 0 | CWD=仓库根：`Settings()` 抛 `ValidationError`，11 条 `extra_forbidden`（字段名已记录，值不落盘） | `logs/config-probe.log` |
| 6 | `python evidence\analysis\scripts\redis_default_probe.py` | 0 | 默认配置 `redis://localhost:6379/0`，`create_task` 抛 `无法连接到Redis服务`（4.12 s） | `logs/redis-default-probe.log` |
| 7 | `python evidence\analysis\scripts\routes_probe.py` | 0 | `POST /api/video/process-async`、`GET /api/video/status/{task_id}`、`GET /api/video/result/{task_id}`、`MOUNT /api/static`；三条路由依赖均为 `require_user` 的 `checker` | `logs/routes-probe.log` |
| 8 | `git log --oneline -- <被测文件>` / `git diff --stat -- ...` | 0 | 仅 `152762d` 基线提交；diff 为空；`git status` 中被测文件无 M | `logs/git-baseline.log` |
| 9 | `python -c "import ultralytics; print(ultralytics.__file__, ultralytics.__version__)"`（CWD=backend） | 0 | 解析到 `backend/ultralytics/__init__.py`，版本 8.3.78；无 backend 路径时 `ModuleNotFoundError`（环境无 pip 版） | `logs/ultralytics-path.log` |
| 10 | 全仓 grep `VIDEO_SAMPLE_INTERVAL|MAX_VIDEO_SIZE_MB|IOU_THRESHOLD`（排除 node_modules/.git） | 0 | 前两者 0 命中；`IOU_THRESHOLD` 仅命中证据文件，ultralytics 只有小写 `iou_threshold` | `logs/config-keys-grep.log` |
| 11 | `python evidence\analysis\scripts\repr_eval_probe.py` | 0 | `eval(str)`/`eval(bytes)` 往返相等；`eval("__import__('sys')...")` 可执行任意表达式（演示无副作用）；JSON 对照往返相等 | `logs/repr-eval-probe.log` |

日志文件 SHA256（前 16 位，完整 64 位可用 `Get-FileHash` 复算）：`config-keys-grep.log E1EAF79BB9AE5AFD`、`config-probe.log 02831B22A7CD0FE1`、`e2e-video-probe.log EE308CF3D3AF9851`、`git-baseline.log F380B371E8560457`、`import-probe.log 8E94DF7FFB71D834`、`redis-default-probe.log 117D68D5207D61E2`、`repr-eval-probe.log B595DB986BA8156E`、`routes-probe.log 98BFB11F24B6CD6C`、`runtime-probe.log 72CF4B81430B0138`、`ultralytics-path.log 7B67AEDF4AD01AAC`。

复跑说明：脚本 1/2/7 会加载模型（约 6 s）；脚本 3 需要可用 Redis 与权重，运行后会自动删除 `backend/app/static/videos/` 下自建文件并清理测试 Redis key；脚本 4/5 只导入配置模块，不加载模型。

---

## 7. 行号证据索引（快速核查用）

| 事实 | 位置 |
|---|---|
| 视频路由三条端点定义 | `backend/app/api/video.py:8,36,47` |
| 整段读取 + 100MB 限制 + 返回体 | `backend/app/api/video.py:16,19-20,25-29` |
| 500 兜底与堆栈打印 | `backend/app/api/video.py:30-34` |
| `require_user` 依赖（三个端点） | `backend/app/api/video.py:11,39,50`；`backend/app/core/roles.py:28-42` |
| 视频路由挂载 `/api/video` | `backend/main.py:50-54` |
| 静态挂载 `/api/static`（CWD 相对） | `backend/main.py:39-43` |
| 路由聚合器中 video 被注释 | `backend/app/api/router.py:10` |
| `settings = get_settings()` 模块级快照 | `backend/app/services/video.py:15`；`services/detector.py:8` |
| Redis 懒连接 | `backend/app/services/video.py:28-32` |
| 临时文件 + 格式验证 | `backend/app/services/video.py:49-66` |
| `repr` 写任务 / `eval` 读任务 | `backend/app/services/video.py:78,101,119,123,135` |
| 结果写 Redis + 7d TTL | `backend/app/services/video.py:266` |
| `asyncio.create_task` 伪异步 | `backend/app/services/video.py:83` |
| 无消费者队列 | `backend/app/services/video.py:80` |
| 输出 webm / 抽帧间隔 | `backend/app/services/video.py:156-158,167` |
| 二次 RGB 转换（视频侧） | `backend/app/services/video.py:181,184` |
| 绘制框 + base64 | `backend/app/services/video.py:188-199` |
| 逐帧进度写 Redis | `backend/app/services/video.py:215-217` |
| 仅成功路径 release | `backend/app/services/video.py:222-223` |
| finally 仅删输入 | `backend/app/services/video.py:275-281` |
| 检测器 import 期实例化 | `backend/app/services/detector.py:146-147` |
| YOLO 构造与阈值 | `backend/app/services/detector.py:11-16,29-34` |
| 预处理的 BGR2RGB | `backend/app/services/detector.py:18-23` |
| 结果解析字段 | `backend/app/services/detector.py:128-144` |
| `YOLO.__call__`/`predict` | `backend/ultralytics/engine/model.py:153-182,501-560` |
| 权重加载 | `backend/ultralytics/engine/model.py:266-302` |
| predictor 初始化 + `model.eval()` | `backend/ultralytics/engine/predictor.py:222-229,308-323` |
| `Results.boxes/names` | `backend/ultralytics/engine/results.py:260-268` |
| `Boxes.xyxy/conf/cls` | `backend/ultralytics/engine/results.py:1004,1077-1091,1094-1108,1111-1123` |
| 配置加载/默认值/缓存 | `backend/app/core/config.py:10-19,42-43,59-65` |
| 模型配置写 DB（不被 detector 读取） | `backend/app/api/model_config.py:16,23-25,53-56` |

---

## 8. 结论与后续使用建议

1. **调用链真实形态**：`main.py`（注册 `/api/video`）→ `api/video.py`（同步校验 + 内存读入）→ `VideoProcessor.create_task`（临时文件 + Redis repr + 死队列 + `asyncio.create_task`）→ `_process_video`（OpenCV 逐帧、`detector.predict` 同步推理、每帧 Redis 写）→ `detector`（import 期加载的全局 YOLO 单例）→ vendored `ultralytics`（`predictor.setup_model` 首次建 predictor 并置 eval 模式）→ `Results.boxes` → `parse_results` 字典列表 → 逐帧结果 + 标注 webm。
2. **AI 解释的价值与边界**：入口/认证/状态枚举等“命名可推断”部分命中；初始化时机、配置加载、序列化、异常释放、运行期负载全部需要读码+实测才能纠正。报告 1.2 可直接引用 §2 核对表（22 项）、§3 偏差清单（14 项，含 1 个 blocker 与 5 个 high）与 §5 Mermaid 图。
3. **对下游任务的输入**：
   - 任务一 1.4（可维护性重构 `_process_video`）：D4/D5/D6/D8 是重构必须覆盖的行为边界；建议重构前先补 D3/D4 的回归测试（非法 Redis 载荷、异常中断释放、抽帧与进度）。
   - 任务一 1.3（缺陷定位）：D8（R/B 互换）、D4（任务卡死）、D7（路径泄漏）均可作为最小复现素材；复现脚本已在 `evidence/analysis/scripts/`。
   - 知识增强闭环（风险输入）：D9 说明视频结果无法直接提供 `pest_name/count/confidence` 三元组，若前端要复用视频结果触发 `/risk/assess`，需要新增聚合层（属 backend 范围，需队长排期）。
4. **安全底线**：D3（`eval`）与 D7（越权读任务/路径泄漏）应在交付前修复或至少在报告中作为已知风险披露；本次证据中不含任何密钥/口令（脚本运行时从 `.env` 读取并脱敏，日志仅记录掩码后的主机部分）。

### 局限与未验证项
- 未启动 `uvicorn` + 真实 JWT 做 HTTP 层端到端（避免与成员并发占用端口/DB 数据）；HTTP 行为以路由探测 + 代码阅读为准。
- e2e 合成视频未被模型检出（0/60 帧有标注帧），因此“含 base64 的结果体积”用同尺寸合成帧实测单帧大小后线性估算，未测真实虫情视频。
- 未验证多 worker（uvicorn `--workers>1`）下模型内存与 Redis 状态竞争；未测 Windows 以外平台。
- `VP80` 编码在当前 OpenCV 构建下可用（实测 60 帧可解码），但 FFmpeg 打印 “tag VP80 is not supported” 警告，跨环境兼容性需在构建/部署任务中复核（属 build 成员范围）。
- 首轮解释文件 `call-chain-firstpass.md` 与本文同目录，供核对“先解释后验证”的过程真实性；未被事后修订。
