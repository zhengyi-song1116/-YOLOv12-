# B3 可维护性度量（重构前后）

- 任务：t9 [B3]；时间：2026-11-29 17:50–18:00（Asia/Shanghai）
- 对象：`backend/app/services/video.py`、`backend/app/services/video_pipeline.py`
- 阶段：
  - `original_152762d`：重构前原项目 `_process_video`
  - `b2_148f0d4`：B2 抽取 pipeline 后（保留 D1–D3）
  - `b3_working_tree`：B3 修复 D1–D3 并补充 D2-b 测试后的当前工作树

## 1. 工具口径与命令

环境未安装 radon/pylint（`python -m pylint` 报 No module named pylint），因此采用 **AST 脚本**统一口径：

```powershell
cd D:\dsstudy\yolopest
& "D:\anaconda\envs\yolov12\python.exe" evidence\refactor\metrics_b3.py
```

脚本：`evidence/refactor/metrics_b3.py`；原始结果：`evidence/refactor/logs/metrics-b3.json`。

| 指标 | 定义 |
|---|---|
| 物理行 `physical_lines` | 函数 `end_lineno - lineno + 1` |
| 有效行 `effective_lines` | 函数范围内非空、非纯注释行 |
| 圈复杂度 `cyclomatic` | `1 + if/for/while/except/ifexp/comprehension/assert` 决策点 + `BoolOp` 额外分支数（McCabe 近似） |
| 重复片段 `duplicate_block_count` | 合并两文件后，连续 ≥5 行非空、非纯注释代码块出现 ≥2 次的数量 |
| 测试通过率 | `pytest tests` 输出 |
| 覆盖率 | `pytest --cov=app --cov-report=json` |

## 2. 关键函数前后对比

| 阶段 | 文件 | 函数 | 物理行 | 有效行 | 圈复杂度 |
|---|---|---|---:|---:|---:|
| original_152762d | video.py | `_process_video` | 154 | 97 | 15 |
| b2_148f0d4 | video.py | `_process_video` | 77 | 61 | 7 |
| b3_working_tree | video.py | `_process_video` | **54** | **44** | **6** |
| b2_148f0d4 | video_pipeline.py | `iter_frames` | 32 | 32 | 8 |
| b3_working_tree | video_pipeline.py | `iter_frames` | 31 | 31 | 8 |
| b3_working_tree | video_pipeline.py | `compute_progress` | 5 | 5 | 2 |
| b3_working_tree | video_pipeline.py | `compute_video_length` | 3 | 3 | 2 |
| b3_working_tree | video_pipeline.py | `VideoMetadata.from_capture` | 13 | 13 | 5 |
| b3_working_tree | video_pipeline.py | `VideoProcessingSession.open` | 21 | 21 | 3 |
| b3_working_tree | video_pipeline.py | `VideoProcessingSession.release` | 8 | 8 | 3 |
| b3_working_tree | video.py | `_safe_release`（新增） | 13 | 13 | 5 |
| b3_working_tree | video.py | `_safe_unlink`（新增） | 7 | 7 | 4 |
| b3_working_tree | video.py | `_finalize_success`（新增） | 28 | 28 | 1 |

模块行数：

| 阶段 | video.py | video_pipeline.py |
|---|---:|---:|
| original_152762d | 284 | — |
| b2_148f0d4 | 218 | 261 |
| b3_working_tree | 249 | 267 |

说明：B3 的 `_process_video` 比 B2 更短（77→54 行、CC 7→6），因为把成功收尾（发布/结果/TTL）抽到 `_finalize_success`，把异常清理抽到 `_safe_release`/`_safe_unlink`；模块总行数增加是新增 D2-b/资源清理与边界校验的显式代码，而非逻辑重复。

## 3. 重复片段

`metrics_b3.py` 以“≥5 行连续有效代码块在两模块中出现 ≥2 次”统计：

| 阶段 | duplicate_block_count |
|---|---:|
| original_152762d | 0 |
| b2_148f0d4 | 0 |
| b3_working_tree | 0 |

B3 抽出的 `_finalize_success` 与 `_safe_*` 均为单一职责小函数，未引入复制粘贴块。

## 4. 测试通过率与覆盖率

| 指标 | B2 基线 | B3 修复后 |
|---|---:|---:|
| 全量测试 | 104 passed / 1 skipped（`evidence/test/backend-tests.md`） | **122 passed / 1 skipped / 0 failed**（54.11s，`evidence/refactor/logs/pytest-after-b3.log`） |
| 通过率（passed / collected） | 104 / 105 = 99.05% | 122 / 123 = **99.19%** |
| `tests/test_defects.py` | 6 failed / 2 passed（Q2 证据） | **8 passed**（`pytest tests/test_defects.py`，`logs/test-defects-after-summary.log`；`-q` 版本 `logs/test-defects-after.log` 同退出码 0） |
| 覆盖率（`--cov=app`） | app 全量 63.98%；新增逻辑 85.29%（B1 口径） | app 全量 **69%**；`services/video.py` **49%**；`services/video_pipeline.py` **77%**（`evidence/refactor/coverage-b3.json`） |

覆盖率补充：`video.py` 的后台任务路径主要由真实 Redis E2E（`scripts/video_e2e_baseline.py`）与 `tests/test_defects.py` 覆盖，但 E2E 不在 pytest 进程内，故 `--cov=app` 只统计到 pytest 内路径；`video_pipeline.py` 的边界/正常帧循环已有 8 个缺陷回归 + 30fps 对照覆盖。

## 5. 可读性评分（1–5，整数）

| 阶段 | 分数 | 依据 |
|---|---:|---|
| original_152762d | 2 | 单方法 154 行/CC 15；IO、推理、绘制、base64、Redis 状态、文件搬移、异常清理混在一起；使用 `eval`/`repr`；无法单独测试。 |
| b2_148f0d4 | 3 | 已拆出 15 个 pipeline 函数/小类，`_process_video` 降至 77 行/CC 7；但保留 D1–D3（索引语义、异常资源、边界守卫），且缺少针对缺陷的回归用例，行为可信度不足。 |
| b3_working_tree | 4 | D1–D3 修复并有 QA 8 例回归；`_process_video` 54 行/CC 6，成功/失败/清理路径分离；边界函数小而可单测；仍受同步推理阻塞事件循环、逐帧 Redis 写入等既有架构限制（不在 B3 范围），故不评 5。 |

## 6. 结论

- 相对于原项目：`_process_video` 物理行 154→54（−65%），有效行 97→44（−55%），CC 15→6（−60%）。
- 相对于 B2：CC 7→6、物理行 77→54，并修复 D1/D1-b/D2/D2-b/D3；新增 D2-b 回归测试 2 项。
- 无重复代码块；全量测试 122 passed/1 skipped；缺陷验收 8 passed；覆盖率见第 4 节。
