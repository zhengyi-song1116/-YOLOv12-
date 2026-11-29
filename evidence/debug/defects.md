# 视频处理重构后缺陷定位 D1–D3（独立分析 + 最小复现）

- 任务：t8 [Q2]；成员：qa（独立验证，不参与 B2 重构实现）。
- 分析对象：`backend/app/services/video.py`、`backend/app/services/video_pipeline.py`（B2 重构提交 `148f0d4`，基线 `e780911`）。
- 时间：2026-11-29 17:31–17:50（Asia/Shanghai）。
- 约束：
  1. 未修改任何业务源码；新增/修改仅限 `backend/tests/test_defects.py`（契约 §2 授权的 QA 文件）与 `evidence/debug/**`。
  2. **独立分析**：未阅读 B2 的缺陷清单（`evidence/refactor/refactor-log.md`）与 B2 的探针脚本（`backend/scripts/video_defect_probe.py`）；只依据重构后的源码、探针实测与契约语义自行定位，因此结论与 B2 清单的措辞可能不同（且 D1 多定位到一个进度缺陷 D1-b）。
- 产出：
  - 复现用例：`backend/tests/test_defects.py`（8 例：D1-a、D1-b、D2、D3×3、空视频边界、正常对照）。
  - 原始输出：`evidence/debug/repro-output.txt`（`python -m pytest tests/test_defects.py`，修复前 6 failed / 2 passed / 14 warnings / 6.62s；exit 1）。
  - 探针日志：`evidence/debug/logs/probe-d1-d3.log`、`evidence/debug/logs/probe-d2.log`。
  - 探针脚本：`evidence/debug/scripts/probe_d1_d3.py`、`evidence/debug/scripts/probe_d2.py`。

## 0. 方法与总览

| 阶段 | 做法 |
|---|---|
| 静态阅读 | 通读 `video.py` / `video_pipeline.py`，标出索引换算、资源生命周期、边界函数（`compute_video_length`/`compute_progress`/`VideoMetadata.from_capture`）。 |
| 首轮假设 | 对每类缺陷先给出 AI 视角假设（H1/H2/H3），明确“若假设成立应观察到什么”。 |
| 探针实测 | D1/D3 纯 OpenCV 合成视频（无模型）；D2 真实 Redis（契约 §1）+ 合成视频 + 故障注入（patch `iter_frames` 抛错）。 |
| 最小复现 | 把探针结论固化为 `backend/tests/test_defects.py`，修复前失败、修复后应通过。 |
| 根因 | 结合行号给出根因与修复方向；对“首轮假设错误”的案例保留推翻证据。 |

**结果总览**（修复前，`pytest tests/test_defects.py`，exit 1）：

```
FAILED test_d1_60fps_timestamp_uses_frame_index
FAILED test_d1_60fps_progress_uses_frame_index
FAILED test_d2_exception_path_releases_capture_and_writer
FAILED test_d3_zero_fps_should_not_divide_by_zero
FAILED test_d3_zero_frame_count_progress_should_be_zero
FAILED test_d3_metadata_from_capture_with_zero_fps_and_frames
2 passed  （正常 30fps 对照、空视频明确拒绝）
```

## 1. D1 逻辑错误：采样计数被当作原始帧号，60fps 下时间戳/进度失真

### 1.1 现象（探针原文，`logs/probe-d1-d3.log`）

```
[D1] 输入 fps=60.0 frame_count=60
[D1] 采样结果数=30，前 5 条 (frame_index, timestamp, 期望 frame_index/fps*1000):
      (0, 0, 0)
      (2, 16, 33)
      (4, 33, 67)
      (6, 50, 100)
      (8, 66, 133)
[D1] 最后 1 条: (58, 483, 967)
[D1] iter_frames yield 的 progress: 前 5=[0, 1, 1, 3, 3] 末值=50 max=50
[D1] 预期末帧 progress≈98（按 frame_idx/frame_count）
```

- 60fps、`frame_interval=max(1,int(60/30))=2`，采样帧为 `frame_index=0,2,4,...,58`。
- 正确时间戳应为 `frame_index/fps*1000`（0,33,67,100,133,…），实际为 0,16,33,50,66…——**约为正确值的 1/2**。
- 进度在最后一帧只到 **50%**（正确应约 98%），只有 `_process_video` 成功结束后才被外部强制写 100。

### 1.2 AI 首轮假设（H1，错误）与推翻证据

- **H1（首轮）**：读码时首先怀疑“`compute_timestamp_ms` 用 `int()` 截断 + 浮点精度导致毫秒级偏差”，因为 60fps 每帧 16.67ms，`int()` 后为 16ms，看起来“差 1ms 很正常”；同时怀疑 `compute_frame_interval` 的取整把 60fps 变成 2 导致漏帧。
- **验证方法**：直接计算 `compute_timestamp_ms(processed_index, 60)` 与 `round(...)` 的差值；并打印每条记录的 `frame_index` 与 `timestamp` 对照。
- **实测**：`int()` 截断的误差 ≤1ms，无法解释 0/33→16/67→33 的 **系统性 2 倍偏差**；`frame_index` 本身是正确的 0,2,4…，偏差只出现在 `timestamp` 字段。
- **修正假设（H1'）**：偏差不是舍入，而是**索引来源错误**——`timestamp` 计算用了“采样帧计数”而不是“原始帧号”。
- **定位**：`video_pipeline.py:232` `processed_index = len(self.results)`（采样计数）；`:243` 把 `processed_index` 传给 `build_detection_record`；`build_detection_record` 再调用 `compute_timestamp_ms(processed_index, fps)`（`:137`）；同一 `processed_index` 又用于 `:251` 的 `compute_progress`。采样间隔为 2 时，第 k 个采样帧的 `processed_index=k`，而真实 `frame_index=2k`，于是时间戳/进度都变成真实值的一半。

### 1.3 根因与影响

- 根因：**索引语义混用**——`processed_index` 是“已产生的采样结果序号”，只应作为结果数组下标；`timestamp`/`progress` 必须用 `frame_idx`（原始帧号）换算。
- 影响：
  - 任何 `fps>30`（interval>1）的视频，时间戳整体压缩为 1/interval，前端按时间定位/回放会对不上；
  - 进度条最多到 `100/interval`%（60fps→50%），长视频看起来“卡住”，且失败/超时判断可能误判；
  - 30fps 及以下（interval=1）正常，所以 B2 的 E2E（30fps）未能暴露。
- 修复方向（B3）：`iter_frames` 中 `timestamp` 用 `frame_idx`，`progress` 用 `frame_idx/frame_count`（或 yield `(frame_idx, progress)`）；`processed_index` 仅用于 `results.append` 的序号/调试。
- 复现用例：`test_d1_60fps_timestamp_uses_frame_index`、`test_d1_60fps_progress_uses_frame_index`（修复前失败）；`test_normal_30fps_timestamp_and_progress_unchanged` 为对照（修复前后都应通过）。

## 2. D2 并发/资源问题：异常路径不释放 VideoCapture/VideoWriter

### 2.1 现象（真实 Redis + 故障注入，`logs/probe-d2.log`）

```
[D2] REDIS_URL(掩码)=redis://:***@192.168.42.26:6379/0
[D2] Redis ping OK
[D2] 任务状态=failed error='simulated failure inside frame loop'
[D2] release() 调用次数=0
[D2] session.cap is None=False; cap.isOpened=True
[D2] session.writer is None=False; writer.isOpened=True
[D2] 临时输出文件存在=True path=...\970c0aa2..._annotated.webm
[D2] 临时输出文件大小=0 B
[D2] video_result 是否写入=False
[D2b] 缺少 video_path 时异常逃逸: KeyError: 'video_path'；状态仍为 pending
```

故障注入方式：真实 Redis 写入任务，patch `VideoProcessingSession.iter_frames` 在 yield 一次进度后抛 `RuntimeError`，模拟帧循环中检测/编码/Redis 写入异常。

### 2.2 AI 首轮假设（H2，错误）与推翻证据

- **H2（首轮）**：异常路径最可能的问题是“状态没有落库/前端一直看到 processing”，因为 `_process_video` 的 `except` 只写状态、没有重试；读码时注意力在 `task_info["status"]=FAILED` 是否执行。
- **验证方法**：注入异常后读取 Redis `video_task:{id}`，并 patch `release()` 计数 + 捕获 session 实例检查 `cap/writer` 句柄。
- **实测**：状态**正确**写成 `failed`、`error` 字段也写入；真正的缺陷是 `release()` 调用 0 次、`cap.isOpened=True`、`writer.isOpened=True`、临时 `.webm` 残留（0 B）。→ H2 被推翻。
- **修正假设（H2'）**：异常路径缺失**资源释放**（OpenCV 句柄 + 临时输出文件），状态更新反而是正常的。
- **定位**：`video.py:152-159` 创建 `session` 并 `open()`；成功路径在 `:173` 显式 `session.release()`；`except` 分支 `:201-206` 只写 Redis 状态，**没有** `session.release()`；`finally` 分支 `:208-214` 只删除输入 `video_path`，不删除 `session.output_path`，也不释放句柄。异常发生时（`iter_frames`/`redis.set`/`build_result` 等）即泄漏。

### 2.3 根因、影响与同族观察

- 根因：资源生命周期没有放进 `try/finally`；`release()` 只在成功路径调用。
- 影响：
  - 每个失败任务泄漏一个 `VideoCapture` + 一个 `VideoWriter`（Windows 下文件句柄会阻止删除/覆盖，长期运行会耗尽句柄/磁盘）；
  - 临时目录残留 `*_annotated.webm`（0 B 或半成品），无 TTL/清理；
  - 高并发失败场景（如批量上传损坏视频）会加速资源耗尽。
- 同族观察 D2b：`task_info = loads(...)` / `video_path = task_info["video_path"]`（`video.py:145-146`）在 `try` **之前**；若 Redis 数据缺键/损坏，`KeyError`/`ValueError` 直接逃逸，asyncio 任务异常无人接收，状态永远停在 `processing`（探针 D2b 实测 `pending` 未变）。建议把这段也纳入异常兜底。
- 修复方向（B3）：
  1. `try: ... finally: session.release(); 删除 output_path`（成功路径的 release 可保留或去掉重复调用保护）；
  2. 把 `loads` + `video_path` 校验纳入 `try`，异常时写 `failed`；
  3. 可选：`asyncio.create_task` 保存引用并加 done callback 记录异常（`video.py:89`）。
- 复现用例：`test_d2_exception_path_releases_capture_and_writer`（真实 Redis；Redis 不可达时 skip 并说明）。

## 3. D3 边界/异常缺失：fps=0、frame_count=0 时除零

### 3.1 现象（`logs/probe-d1-d3.log`）

```
[D3] compute_video_length(60, 0.0):
      -> ZeroDivisionError: float division by zero
[D3] compute_progress(0, 0):
      -> ZeroDivisionError: division by zero
[D3] VideoMetadata.from_capture(fps=0, frame_count=0):
      -> ZeroDivisionError: float division by zero
```

### 3.2 AI 首轮假设（H3，错误）与推翻证据

- **H3（首轮）**：读 `compute_video_length` 的 `return frame_count / fps if fps >= 0 else 0.0` 时，误以为 `fps >= 0` 已经覆盖了 fps=0 的“异常视频”，认为最多返回 0 秒，不会崩；坏帧/空视频会在 `cap.read()` 循环里自然结束。
- **验证方法**：直接调用三个函数并构造 `FakeCapture`（FPS=0、FRAME_COUNT=0）。
- **实测**：三处均抛 `ZeroDivisionError`；`VideoMetadata.from_capture` 在 `session.open()` 内调用，意味着空/异常元数据视频会在“打开阶段”失败。
- **修正假设（H3'）**：边界守卫写反（`>=` 应为 `>`），且 `compute_progress` 完全没有 `frame_count>0` 守卫；需要同时处理“元数据不可信”的视频。

### 3.3 根因、影响与修复方向

- 根因：
  1. `compute_video_length`（`video_pipeline.py:41-43`）：`fps >= 0` 允许 0 → 除零；正确应为 `fps > 0`。
  2. `compute_progress`（`:56-58`）：无 `frame_count <= 0` 守卫 → 除零。
  3. `VideoMetadata.from_capture`（`:72-84`）直接传播上述异常；`session.open()`（`:204-219`）在 `cap` 已赋值后才调用 `from_capture`，异常时 cap 不会释放（与 D2 叠加）。
  4. 附带风险：`fps=0` 或宽高为 0 时 `VideoWriter` 打不开（`writer.isOpened()==False`），`open()` 未校验，后续 `writer.write` 静默无效，产出 0 字节视频却可能标记成功（若异常被吞）。
- 影响：损坏/特殊容器视频（fps 元数据为 0、空文件、部分下载）会让任务在打开阶段抛 ZeroDivisionError：当前会写 `failed`，但资源泄漏（D2）；若未来加宽异常处理，还可能“假成功”产出空视频。
- 修复方向（B3）：`compute_video_length` 改 `fps > 0`；`compute_progress` 加 `frame_count <= 0 → 0`；`from_capture` 对 0/负值归一化为 0；`open()` 校验 `writer.isOpened()`，失败时 `cap.release()` 并抛明确异常。
- 复现用例：`test_d3_zero_fps_should_not_divide_by_zero`、`test_d3_zero_frame_count_progress_should_be_zero`、`test_d3_metadata_from_capture_with_zero_fps_and_frames`。

## 4. AI 首轮假设 vs 人工修正记录（完整）

| 缺陷 | AI 首轮假设 | 验证命令/证据 | 结论 | 修正后的根因 |
|---|---|---|---|---|
| D1 | H1：`int()` 截断/浮点精度 + `frame_interval` 取整造成毫秒级误差 | `probe_d1_d3.py`：打印每条 `frame_index/timestamp/expected`；`compute_timestamp_ms` 直接求值 | **推翻**：误差 ≤1ms，实际为 2×系统偏差 | 采样计数 `processed_index` 被当作帧号用于 timestamp/progress（`video_pipeline.py:232,243,251`） |
| D2 | H2：异常时状态未写 `failed`，前端卡 processing | `probe_d2.py`（真实 Redis + 故障注入）：读 `video_task`，patch `release` 计数，检查 cap/writer | **推翻**：状态=failed 正常；release=0、句柄未关、临时文件残留 | `except` 未调用 `session.release()`，`finally` 只删输入文件（`video.py:201-214`） |
| D3 | H3：`fps >= 0` 已处理 fps=0，最多时长 0 秒；空视频由 `read()` 自然结束 | `probe_d1_d3.py`：直接调用三函数 + FakeCapture | **推翻**：三处 ZeroDivisionError，`open()` 阶段即失败 | 守卫写反（`>=`→`>`）且 `compute_progress` 无 frame_count 守卫（`video_pipeline.py:41-58,72-84`） |

> 说明：上表是本次独立分析的真实假设演化。H1/H2/H3 均为“基于静态阅读的合理但错误的第一直觉”，通过最小探针被推翻后得到正确根因；其中 H1、H2 的推翻证据分别见 `logs/probe-d1-d3.log`、`logs/probe-d2.log`。

## 5. 复现与验证命令（可复跑）

```powershell
# 1) 纯 OpenCV 探针（D1/D3），不加载模型
cd backend
$env:PYTHONPATH='D:\dsstudy\yolopest\backend'
D:\anaconda\envs\yolov12\python.exe ..\evidence\debug\scripts\probe_d1_d3.py

# 2) 真实 Redis + 故障注入（D2；会加载 YOLO 模型）
D:\anaconda\envs\yolov12\python.exe ..\evidence\debug\scripts\probe_d2.py

# 3) 最小复现用例（修复前 6 failed / 2 passed；修复后应 8 passed）
D:\anaconda\envs\yolov12\python.exe -m pytest tests/test_defects.py
```

| 命令 | 退出码 | 结果 | 日志 |
|---|---|---|---|
| `probe_d1_d3.py` | 0 | fps=60 时间戳 0/16/33…（应 0/33/67…）；progress max=50（应≈98）；三处 ZeroDivisionError | `logs/probe-d1-d3.log` |
| `probe_d2.py` | 0 | 真实 Redis：状态 failed；release=0；cap/writer 仍打开；临时 webm 0B 残留；D2b 缺 video_path 状态卡 pending | `logs/probe-d2.log` |
| `pytest tests/test_defects.py` | **1** | 6 failed + 2 passed + 14 warnings, 6.62s（D1-a/D1-b/D2/D3×3 失败；正常 30fps 对照、空视频边界通过） | `repro-output.txt` |

## 6. 修复验收建议（给 B3/t9）

1. 修复后运行 `pytest tests/test_defects.py` 必须 **8 passed**；`pytest tests -q` 全量不得回归（B2 基线 104 passed/1 skipped）。
2. D1 修复后需确认 30fps 视频的 timestamp/progress 不变（对照用例已覆盖），60fps 的 timestamp 与 `frame_index/fps*1000` 误差 ≤1ms、progress 末值 ≥95。
3. D2 修复后确认：异常路径 `release()` 被调用、cap/writer 置 None、临时输出删除、Redis 状态 failed；建议顺带覆盖 D2b（缺 video_path 写 failed 而非卡 pending）。
4. D3 修复后确认：fps=0 / frame_count=0 返回安全值；`VideoWriter` 打开失败时抛明确异常且释放 cap。
5. 本次测试文件为 `backend/tests/test_defects.py`（QA 维护）；B3 修改业务源码后不得修改该文件的断言（可按需补充新用例）。

## 7. 范围外观察（不作为 D1–D3 验收项）

- `VideoProcessor._process_video` 仍在 asyncio 事件循环中同步执行 OpenCV/YOLO（`video.py:162-173`），长视频会阻塞其他请求；属于既有架构问题（B2 未改变），建议单独任务处理。
- `asyncio.create_task(self._process_video(task_id))`（`video.py:89`）未保存任务引用/未加 done callback，任务异常可能无人观测；与 D2b 相关，建议一并加固。
- `video_tasks_queue` 仍只 `LPUSH` 无消费者（`video.py:86`），属历史遗留。


