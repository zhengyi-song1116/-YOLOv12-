# 视频处理修复后 E2E 对比（B3）

- 任务：t9 [B3]；时间：2026-11-29 17:50–18:05（Asia/Shanghai）
- 修复对象：`backend/app/services/video.py`、`backend/app/services/video_pipeline.py`
- Redis：契约 §1 远程实例 `192.168.42.26:6379/0`（不输出口令）
- 模型：`backend/model_weights/best.pt`（46 类）
- 测试视频：与 B2 基线使用同一生成器 `scripts/video_e2e_baseline.py`（10fps / 10 帧 / 320×240 / mp4v）

## 1. 命令

```powershell
cd D:\dsstudy\yolopest\backend
$env:PYTHONPATH='D:\dsstudy\yolopest\backend'

# 修复前基线（B2，已存在）
& "D:\anaconda\envs\yolov12\python.exe" scripts/video_e2e_baseline.py

# 修复后（B3）
& "D:\anaconda\envs\yolov12\python.exe" scripts/video_e2e_baseline.py --output ..\evidence\video\logs\e2e-after-fix.json
```

修复后退出码 **0**；日志 `evidence/video/logs/e2e-after-fix.log`；原始 JSON `evidence/video/logs/e2e-after-fix.json`。

## 2. 同一测试视频

| 项 | 基线（B2） | 修复后（B3） |
|---|---|---|
| FPS / 帧数 / 分辨率 | 10.0 / 10 / 320×240 | 10.0 / 10 / 320×240 |
| 文件大小 | 18,458 B | 18,458 B |
| SHA256 前 16 位 | `5B31E95AFB1F4800` | `5B31E95AFB1F4800`（同一视频） |

## 3. 前后结果对比

| 字段/指标 | 基线（B2，`e2e-baseline.json`） | 修复后（B3，`e2e-after-fix.json`） | 结论 |
|---|---|---|---|
| task status | completed | completed | 一致 |
| final progress | 100 | 100 | 一致 |
| create_task_seconds | 0.006 | 0.008 | 启动开销同级 |
| e2e_seconds（提交→completed） | 2.537 | 2.021 | 环境波动，均正常 |
| `result.status` | success | success | 一致 |
| `video_length` | 1.0 | 1.0 | 一致 |
| `processed_frames` | 10 | 10 | 一致 |
| `result.results` 条数 | 10 | 10 | 一致 |
| timestamp 序列（10fps） | 0,100,…,900 | 0,100,…,900 | 一致（间隔 1 时 D1 不可见） |
| `time_cost` / `fps`（结果内） | 2.429 / 4.116 | 1.894 / 5.280 | 环境波动 |
| `annotated_video_url` | `/api/static/videos/<uuid>_annotated.webm` | `/api/static/videos/330e788f-...-_annotated.webm` | 字段一致、可访问 |
| 标注视频可解码帧数/FPS | 10 / 10.0 | 10 / 10.0 | 一致 |
| 标注文件大小 | 12,334 B | 12,334 B | 一致 |

> 10fps 下 `frame_interval=1`，D1/D1-b 的时间戳/进度本就与正确值一致；高帧率回归见第 4 节。

## 4. D1/D1-b：60fps 时间戳与进度（QA 回归）

修复后 `pytest tests/test_defects.py` **8 passed**（`evidence/refactor/logs/test-defects-after.log`）：

| 指标 | 修复前（Q2 证据） | 修复后（B3） |
|---|---|---|
| 60fps 采样 frame_index | 0,2,4,…,58 | 0,2,4,…,58 |
| timestamp（前 5） | 0,16,33,50,66 | **0,33,66,100,133**（= frame_index/fps*1000，误差 ≤1ms） |
| progress 最大值 | 50 | **98**（`iter_frames` 按原始 frame_idx 换算，末帧 59/60） |
| 30fps 对照 | 正常 | 正常（timestamp/进度不变） |

实现：`video_pipeline.py` 的 `iter_frames` 中 `timestamp`/`progress` 均改用原始 `frame_idx`，`len(results)` 不再参与时间换算。

## 5. D2：异常路径资源释放（QA + 本轮验证）

修复后 `test_defects.py::test_d2_exception_path_releases_capture_and_writer` 通过；本次 E2E 正常路径额外记录：

```json
"resource": {
  "session_created": 1,
  "release_calls": 2,
  "cap_released": true,
  "writer_released": true,
  "temp_output_exists": false
}
```

- `_process_video` 的 `finally` 统一调用 `_safe_release(session)` 与 `_safe_unlink(video_path)`，异常路径与成功路径都释放 `VideoCapture`/`VideoWriter`、删除临时输出。
- D2-b：`loads`/`video_path` 已移入 `try`，缺失/非法任务数据写 `failed`，不再卡 `pending`；`tests/test_video_fixes.py` 2 项覆盖。

## 6. D3：边界

| 输入/函数 | 修复前 | 修复后 |
|---|---|---|
| `compute_video_length(60, 0.0)` | ZeroDivisionError | **0.0** |
| `compute_progress(0, 0)` | ZeroDivisionError | **0** |
| `VideoMetadata.from_capture(fps=0, frame_count=0)` | ZeroDivisionError | **fps=0, frame_count=0, video_length=0.0** |
| 0 字节空视频 | 依赖异常路径 | `open()` 明确 `RuntimeError`，不持有 cap |
| VideoWriter 打不开 | 未校验 | `open()` 释放 cap 并抛明确异常 |

## 7. 结论

- 同一视频 SHA256 一致；结果字段、10fps 时间戳/进度、`processed_frames`、标注视频帧数/大小与 B2 基线一致。
- 60fps 下 D1/D1-b 已修复（timestamp 正确、进度 50→98）；异常路径 release 调用 2 次、cap/writer 置 None、临时输出删除；边界函数返回安全值。
- 完整测试：**122 passed / 1 skipped / 0 failed**（`evidence/refactor/logs/pytest-after-b3.log`）。
