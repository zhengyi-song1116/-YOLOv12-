# 视频处理重构日志（B2）

- 任务：t7 [B2] 重构 `VideoProcessor._process_video` 并保留 3 个可复现回归缺陷
- 时间：2026-11-29 17:1x–17:2x（Asia/Shanghai）
- 仓库：`D:\dsstudy\yolopest`
- 前置依赖：Q1 调用链证据 `evidence/analysis/call-chain.md`（D1 配置、D3 eval、D4 资源、D5 阻塞、D10 抽帧）
- 约束：不修改 `backend/ultralytics/**`；不修复本次保留的 3 个缺陷（由 B3 处理）

> B3 更新（2026-11-29）：本文件是 B2 历史记录，其中 D1/D2/D3 已由 t9/B3 修复；修复后的度量、E2E 与回归见 `evidence/refactor/metrics.md`、`evidence/video/e2e-after-fix.md`、`backend/tests/test_defects.py`（8 passed）。

---

## 1. 前置修复：配置加载链（Q1-D1）

### 1.1 原问题

`backend/app/core/config.py` 只执行 `load_dotenv(_BACKEND_DIR / ".env")`，而 `backend/.env` 不存在：

- CWD=`backend`：仓库根 `.env` 从未加载，`redis_url` 回退 `redis://localhost:6379/0`（契约 §1 实测不可用），`POST /api/video/process-async` 必然因 Redis 连接失败返回 500。
- CWD=仓库根：pydantic `env_file=".env"` 相对 CWD 读取根 `.env`，`case_sensitive=True` + 默认 `extra="forbid"` 把 `VITE_*` 等 11 个键判为 `extra_forbidden`，`Settings()` 直接抛 `ValidationError`。

### 1.2 修复内容

文件：`backend/app/core/config.py`

- `ENV_FILES = (仓库根/.env, backend/.env)`，按低→高优先级用 `dotenv_values` 合并；`backend/.env` 覆盖根 `.env`，进程环境变量优先级最高（`os.environ.setdefault`）。
- 所有路径由 `Path(__file__).resolve()` 锚定，**与 CWD 无关**。
- `Settings.model_config = SettingsConfigDict(env_file=None, extra="ignore", case_sensitive=True)`：未知键忽略；pydantic 不再按 CWD 读取 `.env`，避免 `extra_forbidden`。
- 原有字段、默认值表达式与大小写语义保持不变；`Redis/DATABASE_URL` 从实际 `.env` 取值。

### 1.3 验证（`backend/tests/test_config.py`，8 项）

```powershell
cd D:\dsstudy\yolopest\backend
$env:PYTHONPATH='D:\dsstudy\yolopest\backend'
& "D:\anaconda\envs\yolov12\python.exe" -m pytest tests/test_config.py -o asyncio_default_fixture_loop_scope=function
```

- 退出码：**0**；结果：**8 passed in 1.60s**；日志：`evidence/refactor/logs/pytest-config.log`
- 覆盖：CWD=backend 与 CWD=仓库根均能加载；根 `.env` 额外键不报错；`redis_url`/`DATABASE_URL` 与 `.env` 一致；进程环境变量最高优先级；`backend/.env` 覆盖根 `.env`；`extra=ignore`。
- 双 CWD 实测探针（不输出口令）：`evidence/refactor/logs/config-cwd-backend.log`、`config-cwd-root.log`

| CWD | loaded_files | Redis host:port/db | DB host:port/db | extra | model_path / img_size / conf_thresh |
|---|---|---|---|---|---|
| `backend` | `.env` | `192.168.42.26:6379/0` | `localhost:5432/yolopest` | ignore | `./model_weights/best.pt` / 640 / 0.5 |
| 仓库根 | `.env` | `192.168.42.26:6379/0` | `localhost:5432/yolopest` | ignore | `./model_weights/best.pt` / 640 / 0.5 |

---

## 2. 重构动机与前后度量

### 2.1 动机

重构前 `VideoProcessor._process_video` 约 **154 行、McCabe 近似 15**，一个方法混合了：打开视频/读元数据、创建 VideoWriter、帧循环、抽帧、BGR→RGB、JPEG 编码、模型调用、画框、base64、结果字典组装、逐帧 Redis 写入、结果汇总、文件搬移、异常状态与临时文件清理。方法论上不可测试、不可复用，异常路径资源释放难以验证；同时 Redis 使用 `repr`/`eval`（Q1-D3 安全缺陷）。

### 2.2 度量（脚本 `evidence/refactor/metrics.py`，基线提交 `152762d`）

| 指标 | 重构前 | 重构后 |
|---|---:|---:|
| `_process_video` 行数 | 154 | **77** |
| `_process_video` McCabe 近似 | 15 | **7** |
| `video.py` 模块行数 | 284 | 218 |
| `video_pipeline.py` 行数 | — | 261 |
| 新增/拆分函数（行数 / CC） | — | `compute_frame_interval` 3/2、`compute_timestamp_ms` 3/2、`compute_progress` 3/1、`build_detection_record` 15/1、`draw_detections` 22/2、`encode_jpeg_base64` 4/1、`build_result` 18/2、`publish_annotated_video` 17/2、`VideoProcessingSession.iter_frames` 32/8 |

原始数据：`evidence/refactor/logs/metrics-before-after.json`。

> 说明：McCabe 为基于 `ast` 的近似统计（`if/for/while/except/ifexp/comprehension/boolop/assert` 决策点 + 1），未使用 radon（环境未装）。

## 3. 重构后结构

新增 `backend/app/services/video_pipeline.py`（不依赖 Redis/FastAPI）：

| 职责 | 函数/类 |
|---|---|
| JSON 序列化（替代 repr/eval） | `dumps` / `loads` |
| 视频元数据 | `VideoMetadata.from_capture`、`compute_video_length` |
| 抽帧与时间换算 | `compute_frame_interval`、`compute_timestamp_ms`、`compute_progress` |
| 单帧检测结果组装 | `build_detection_record` |
| 标注绘制与编码 | `draw_detections`、`encode_jpeg_base64`、`to_jpeg_bytes` |
| 输出发布 | `output_path_for`、`publish_annotated_video` |
| 结果汇总 | `build_result` |
| 资源与帧循环 | `VideoProcessingSession.open/iter_frames/release` |

`backend/app/services/video.py` 的 `_process_video` 只保留编排：

1. 从 Redis 读取任务（JSON）；
2. `VideoProcessingSession` 打开输入并创建输出；
3. 通过 `next(progress_iter)` 驱动流水线，每帧把进度写入 Redis；
4. 成功后 `release`、发布标注视频、`build_result`、写入 `completed` 与 7 天 TTL 结果；
5. 异常写 `failed`，`finally` 只清理输入临时文件（与重构前一致）。

对外行为保持：`VideoTaskStatus` 四状态、`video_task:{id}` / `video_result:{id}` key、结果字段 `status/video_length/processed_frames/time_cost/fps/results/annotated_video_url`、`annotated_video_path`、10fps 视频的时间戳/进度序列均与重构前一致（10fps 时 `frame_interval=1`）。

### 3.1 eval → JSON（安全修复）

`video.py` 原有 4 处 `eval(...)`（`get_task_status`、`get_task_result` 两处、`_process_video`）及 3 处 `repr(...)` 写入，全部替换为 `video_pipeline.dumps/loads`（`json.dumps/json.loads`）。`video.py` 已无 `eval(`/`repr(` 调用（`Select-String` 无命中）。Redis 数据变为标准 JSON，不再可执行任意表达式。

### 3.2 E2E 基线（正常路径）

真实 Redis + 真实 YOLO，1 秒 10 帧测试视频：

- `create_task` 0.006 s；状态 `pending → processing → completed` 共 2.537 s；结果 `processed_frames=10`、`results=10`、`video_length=1.0`、`annotated_video_url=/api/static/videos/<uuid>_annotated.webm`；标注视频可解码 10 帧。
- 详细字段/URL/耗时/文件哈希见 `evidence/video/e2e-before-fix.md`，原始 JSON `evidence/video/logs/e2e-baseline.json`。

---

## 4. 保留的回归缺陷（未修复，供 Q2 定位与 B3 修复）

> 以下为 B2 按任务要求“故意保留”的缺陷，B2 不修复、不在源码注释中标注。Q2 可依据本清单与复现脚本 `backend/scripts/video_defect_probe.py` 独立验证，B3 修复后应转为回归测试。

### D1【逻辑】时间戳/进度使用“已处理帧序号”而非原始帧序号

- 位置：`backend/app/services/video_pipeline.py:232`（`processed_index = len(self.results)`）、`:243`（传入 `build_detection_record`）、`:251`（`compute_progress(processed_index, ...)`）；`:137` 使用该序号计算 `timestamp`。
- 现象：`frame_index` 仍是原始帧号（0,2,4,...），但 `timestamp`/`progress` 按采样序号递增。fps≤30（`frame_interval=1`）时两者恰好相等，E2E 10fps 无法暴露；fps>30 时 timestamp 偏小、进度停滞/跳变。
- 复现（`video_defect_probe.py` D1）：60fps/10 帧、`frame_interval=2` → 采样帧 `[0,2,4,6,8]`；实际 `timestamp=[0,16,33,50,66]`，按原始帧应为 `[0,33,66,100,133]`；实际进度 `[0,10,10,20,20,30,30,40,40,50]`，按原始帧应为 `[0,10,20,...,90]`。
- 期望修复方向：timestamp 使用 `frame_idx`（原始帧号）换算，进度按 `frame_idx/frame_count` 或明确的采样进度语义计算。

### D2【并发/资源】异常路径不释放 VideoCapture/VideoWriter；后台任务无引用/取消处理

- 位置：`backend/app/services/video.py:173` 仅在成功路径 `session.release()`；`:201-209` 异常分支只写 `failed`、`finally` 只删除输入临时文件；`backend/app/services/video_pipeline.py:254` 的 `release` 未被异常路径调用；`video.py:89` 的 `asyncio.create_task(...)` 未保存任务引用，也没有取消/超时处理。
- 现象：检测/编码/写盘任一异常时 `cap`、`writer` 仍处于打开状态，临时 `.webm` 残留；协程异常退出时可能只留下 `failed` 状态，任务引用丢失，无法取消/回收。
- 复现（`video_defect_probe.py`）：
  - 本地：predict 抛异常后 `cap_open_after_error=true`、`writer_open_after_error=true`、`output_file_exists=true`；
  - 真实 Redis：patch `detector.predict` 抛错后任务状态 `failed`，`release_calls=0`，`temp_output_exists_after_error=true`（Redis host `192.168.42.26`）。
- 期望修复方向：`try/finally` 中 `release()`；删除/清理输出临时文件；保存后台任务引用并处理取消/超时；异常兜底状态写入。

### D3【边界】fps=0 / frame_count=0 的除零保护缺失

- 位置：`backend/app/services/video_pipeline.py:43`（`fps >= 0`，fps=0 时仍执行除法）、`:58`（`compute_progress` 无 `frame_count=0` 保护）、`:211`（`open()` 用 `compute_progress(0, frame_count)` 做初值）。
- 现象：fps=0 的视频在 `VideoMetadata.from_capture` 即抛 `ZeroDivisionError`；frame_count=0（空视频）在 `open()` 抛 `ZeroDivisionError`，任务进入 `failed` 且不释放资源（叠加 D2）。空文件/损坏文件在 `create_task` 的 `VideoCapture.isOpened()` 阶段被拦截，属于原有行为。
- 复现（`video_defect_probe.py` D3）：`compute_video_length(10, 0)` → `ZeroDivisionError`；`compute_progress(0, 0)` → `ZeroDivisionError`。
- 期望修复方向：fps<=0 时时长/时间戳回退 0；frame_count<=0 时进度回退 0；空视频给出明确错误并释放资源。

---

## 5. 验证命令与结果

| # | 命令（cwd=`backend`） | 退出码 | 结果 |
|---|---|---|---|
| 1 | `python -m compileall -q app/core/config.py app/services/video.py app/services/video_pipeline.py scripts tests/test_config.py` | 0 | 编译通过；`evidence/refactor/logs/compile.log` |
| 2 | `python -m pytest tests/test_config.py -o asyncio_default_fixture_loop_scope=function` | 0 | 8 passed in 1.60s |
| 3 | `python -m pytest tests -o asyncio_default_fixture_loop_scope=function` | 0 | **104 passed, 1 skipped**（skip 为 opt-in live LLM）in 34.42s；`evidence/refactor/logs/pytest-after-refactor.log` |
| 4 | `python scripts/video_e2e_baseline.py` | 0 | 真实 Redis+模型 completed；`evidence/video/e2e-before-fix.md` |
| 5 | `python scripts/video_defect_probe.py` | 0 | D1/D2/D3 全部复现（`observed` 全 true）；`evidence/refactor/logs/defect-probe.json` |

## 6. 变更文件清单

- `backend/app/core/config.py`（前置修复 D1）
- `backend/app/services/video.py`（编排层重构 + eval→JSON）
- `backend/app/services/video_pipeline.py`（新增，纯流水线）
- `backend/tests/test_config.py`（新增，8 项）
- `backend/scripts/video_e2e_baseline.py`（新增，E2E）
- `backend/scripts/video_defect_probe.py`（新增，缺陷复现）
- `evidence/video/e2e-before-fix.md`、`evidence/video/logs/e2e-baseline.{json,log}`
- `evidence/refactor/refactor-log.md`、`evidence/refactor/metrics.py`、`evidence/refactor/config_probe.py`、`evidence/refactor/logs/*`

未修改 `backend/ultralytics/**`；未修复 D1/D2/D3；未改动前端/其他成员文件。

## 7. 局限

- 合成测试视频未被模型检出，E2E 未覆盖“画框/base64/annotated_frame”路径；该路径的行为保持由代码对照与后续真实素材验证。
- VP80 编码在 OpenCV 4.11 有 FFmpeg 警告但可解码（重构前即存在）。
- E2E 与缺陷探针均清理了 Redis key、队列项和临时/静态文件；原始 JSON 保留所有字段。
- 配置加载依赖仓库根 `.env`（含口令，未入库）；CI/部署需按 `docs/ENVIRONMENT.md` 提供同名变量，本次测试不输出其值。
