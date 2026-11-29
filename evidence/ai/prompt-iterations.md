# AI 辅助编程提示词迭代记录

> 说明：`evidence/ai/prompt-iterations.md` 在 B3 开始时不存在（`evidence/ai/` 仅有 `.gitkeep`），本文件由 B3 建立并记录第 3 轮；第 1–2 轮如后续由其他任务补齐，请按时间顺序合并，勿覆盖本轮原始记录。
>
> 记录口径：本轮是 AgentTeams 编码代理执行的真实任务提示 + 测试反馈迭代（未额外发起独立 LLM 会话）；“采纳情况”按最终代码/证据是否采用该建议判定，“人工修改分类”按逻辑/边界/风格/安全归类。

## 第 3 轮（B3：修复 D1–D3 与回归）

- 时间：2026-11-29 17:50–18:10（Asia/Shanghai）
- 输入证据：`evidence/debug/defects.md`（Q2 独立定位）、`backend/tests/test_defects.py`（8 例回归）、`evidence/refactor/refactor-log.md`（B2 结构）
- 任务提示（V3.0，原文要点）：
  > 根据 Q2 的 evidence/debug/defects.md 修复 D1–D3（保持重构后结构与行为）：1) D1 timestamp/progress 均改用原始 frame_idx，D1-b 一并修复；2) D2 异常路径 finally 释放 VideoCapture/VideoWriter 并清理临时输出，修复 D2-b（loads/video_path 在 try 外）；3) D3 守卫 fps>0、frame_count>0、from_capture 不传播 ZeroDivisionError、空视频明确拒绝。验收 test_defects.py 8 passed、全量不低于 104 passed/1 skipped，真实 Redis E2E 前后对比。

### 3.1 提示词迭代与采纳

| 轮次 | 提示/反馈 | AI/代理候选动作 | 人工修改与采纳 | 分类 |
|---|---|---|---|---|
| V3.0 | 上述任务提示（先修逻辑/边界/资源） | 计划同时改 `iter_frames`、`compute_*`、`_process_video` | 采纳为总体顺序：D1→D3→D2→D2-b；先跑 `test_defects.py` 建立红灯基线 | 逻辑/流程 |
| V3.1 | 测试反馈 D1：60fps timestamp 0/16/33（应 0/33/67），progress max 50 | 候选初稿仍保留 `processed_index` 作为时间戳输入（只调整计算精度） | **人工否决**：按 Q2 证据把 timestamp 与 progress 全部改用 `frame_idx`；`len(results)` 只作结果序号 | 逻辑（索引语义） |
| V3.2 | 测试反馈 D1-b：仅修 timestamp 后 progress 仍 50% | 候选初稿只改 `build_detection_record` | **人工补充**：`yield compute_progress(frame_idx, frame_count)`，D1-b 同步修复 | 逻辑/边界 |
| V3.3 | 测试反馈 D3：`fps>=0` 仍除零 | 候选初稿添加 `try/except ZeroDivisionError` 吞掉异常 | **人工否决**：改守卫 `fps > 0`、`frame_count <= 0 → 0`；`from_capture` 归一化 0/负值；`open()` 校验 writer.isOpened 并释放 cap | 边界（防御式编程） |
| V3.4 | D2 故障注入：release=0、cap/writer 仍 open、临时 webm 残留 | 候选初稿只在 `except` 分支加 `session.release()` | **人工修正**：统一放 `finally`（成功/异常都释放），新增 `_safe_release` 清理 output；保留成功路径提前 release 以保证文件搬移前写完 | 资源/安全 |
| V3.5 | D2-b：缺 `video_path` 时 KeyError 逃逸、状态 pending | 候选初稿只给 `video_path` 加默认空字符串 | **人工修正**：把 `loads`/`video_path` 校验移入 `try`；异常统一写 `failed`；新增 `tests/test_video_fixes.py` 覆盖缺键与非法 JSON | 逻辑/边界 |
| V3.6 | 静态度量：B3 初版 `_process_video` CC 13（接近原 15） | 候选初稿保持大 try 块 | **人工重构**：抽 `_safe_release`/`_safe_unlink`/`_finalize_success`，`_process_video` 降至 54 行/CC 6；不改变行为 | 风格/可维护性 |

### 3.2 采纳统计

- 采纳并保留：V3.0 总体顺序、V3.3 守卫方案、V3.4 finally 资源方案、V3.6 辅助函数拆分。
- 部分采纳后人工修正：V3.1（精度补丁→索引语义）、V3.2（仅 timestamp→同步 progress）、V3.5（默认值→try 内校验）。
- 否决：用 `try/except ZeroDivisionError` 吞异常（会掩盖元数据错误且无法保证 VideoWriter 可用）。
- 新增测试（人工补充）：`backend/tests/test_video_fixes.py` 2 项（D2-b 缺键/非法 JSON）；未修改 QA 的 `tests/test_defects.py` 断言。

### 3.3 结果

- `pytest tests/test_defects.py -q`：**8 passed**（修复前 6 failed / 2 passed）。
- 全量 `pytest tests`：**122 passed / 1 skipped / 0 failed**（B2 基线 104 passed/1 skipped）。
- 真实 Redis E2E：同一视频 SHA256 `5B31E95AFB1F4800`，结果字段/10fps timestamp 与基线一致；60fps D1 修复；异常路径 release=2、cap/writer=None；见 `evidence/video/e2e-after-fix.md`。
- 度量：`_process_video` 154 行/CC 15（原始）→ 77/7（B2）→ **54/6（B3）**；详见 `evidence/refactor/metrics.md`。
