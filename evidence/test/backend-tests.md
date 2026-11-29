# 后端测试与覆盖率证据（B1）

- 时间：2026-11-29 17:00–17:30（Asia/Shanghai）
- 仓库：`D:\dsstudy\yolopest`
- 代码目录：`D:\dsstudy\yolopest\backend`（下列命令 cwd 均为此目录）
- 解释器：`D:\anaconda\envs\yolov12\python.exe`（Python 3.11.17）
- 测试工具：pytest 9.2.0、pytest-cov、pytest-asyncio（已安装，未新增运行时依赖）

## 1. 全量测试与覆盖率

命令（实测）：

```powershell
cd D:\dsstudy\yolopest\backend
$env:PYTHONPATH='D:\dsstudy\yolopest\backend'
& "D:\anaconda\envs\yolov12\python.exe" -m pytest tests --cov=app --cov-report=term-missing --cov-report=json:../evidence/test/coverage.json -o asyncio_default_fixture_loop_scope=function
```

- 退出码：**0**
- 结果：**96 passed, 1 skipped, 0 failed, 3 warnings in 42.07s**
- 共收集 97 项：`tests/domain` 61 项、`tests/api` 34 项、既有 `tests/test_roles.py` 2 项。
- 1 项 skip 为 `tests/domain/test_llm_live.py` 的 `@pytest.mark.live`（默认不联网；见第 4 节）。
- 原始日志：`evidence/test/logs/pytest-full.log`
- 覆盖率 JSON：`evidence/test/coverage.json`（pytest-cov 真实覆盖率）

命令说明：任务给定命令中的覆盖率路径为 `evidence/test/coverage.json`；由于 `app` 包、`pytest.ini` 与测试均在 `backend` 目录，测试必须在 `backend` 作为 cwd 执行，因此等价路径为 `../evidence/test/coverage.json`。`-o asyncio_default_fixture_loop_scope=function` 仅用于消除 pytest-asyncio 的弃用提示，不改变测试结果。

补充：若在仓库根直接执行同一 pytest 命令，pydantic-settings 会读取根目录 `.env`（缺少后端 Settings 必需字段）并在收集阶段报 `extra_forbidden`，退出码 2；该失败与本次代码无关，原始日志见 `evidence/test/logs/pytest-full-root.log`，因此测试固定以 `backend` 为 cwd。

### 覆盖率汇总（来自 coverage.json，汇总脚本 `evidence/test/coverage_summary.py`）

| 范围 | 语句数 | 未覆盖行 | 行覆盖率 |
|---|---:|---:|---:|
| `app/domain/`（知识库+风险+建议+工单） | 801 | 57 | **92.88%** |
| 新增后端逻辑（domain + llm_advisor + 3 个新 model + 3 个新 schema + 3 个新 API + roles） | 1598 | 235 | **85.29%** |
| `app/` 全量 | 2382 | 858 | 63.98% |

`app/` 全量被未改动的历史模块（`services/detector.py`、`services/video.py`、`services/ai_analysis.py`、`api/detection.py` 等）拉低；本任务新增逻辑覆盖率 **85.29%**，`app/domain` **92.88%**，满足契约“app/domain 行覆盖率 >= 70%”。

各领域模块行覆盖率：

| 模块 | 语句 | 未覆盖 | 覆盖率 |
|---|---:|---:|---:|
| `app/domain/knowledge.py` | 142 | 18 | 87% |
| `app/domain/risk.py` | 272 | 18 | 93% |
| `app/domain/advice.py` | 151 | 5 | 97% |
| `app/domain/work_order.py` | 236 | 16 | 93% |
| `app/services/llm_advisor.py` | 125 | 25 | 80% |
| 新增 models/schemas | 281 | 0 | 100% |

## 2. 测试清单（pytest 收集结果）

| 测试文件 | 用例数 | 覆盖内容 |
|---|---:|---|
| `tests/domain/test_knowledge.py` | 9 | 知识库条目数、46 个模型标签映射、名称归一化、阈值/生育期、结构最低要求、过滤、摘要 |
| `tests/domain/test_risk.py` | 13 | §4.2 公式精确值（98 分）、四级边界、置信度截断与系数、count<0、空 items/缺失上下文、历史排序与未来日期忽略、知识库未收录默认值、多害虫取最高、温湿度匹配、threshold<=0 |
| `tests/domain/test_advice.py` | 13 | 6 部分结构、固定字段、standard/low_confidence/kb_missing/multi_pest/sudden_rise 五分支及优先级、低置信禁用药、复查时长 72/48/24/12、四角色投影 |
| `tests/domain/test_llm_advisor.py` | 13 | 无 Key 模板降级、Fake client JSON/代码块解析、非法 JSON/空返回/超时异常降级、错误信息脱敏、base_url/model/timeout 参数 |
| `tests/domain/test_work_order.py` | 12 | 指派/复核/照片/关闭/取消状态机、权限与参数校验、due_at+24h、完成率/平均时长/效果分布/逾期/重复预警 |
| `tests/domain/test_llm_live.py` | 1 | `@pytest.mark.live` 真实 DeepSeek 调用（仅 `YOLOPEST_LIVE_LLM=1` 运行） |
| `tests/api/test_knowledge_api.py` | 5 | 知识库列表/过滤/详情/404/未登录 401 |
| `tests/api/test_risk_api.py` | 18 | assess 成功与角色视图、9 类非法输入、detection_id 404、检测记录合并、未来历史忽略、预警可见性、详情越权 403、区域汇总权限 |
| `tests/api/test_work_orders_api.py` | 11 | 创建/指派/复核/照片/关闭/取消/统计全流程、角色权限 403、非法状态迁移 400、文件类型与 5MB 限制 |

## 3. 领域层纯标准库约束

命令：

```powershell
cd D:\dsstudy\yolopest
Select-String -Path backend\app\domain\*.py -Pattern 'fastapi|sqlalchemy|openai|redis'
```

结果：无匹配（退出码 1，表示未命中），`app/domain/**` 只依赖 `dataclasses/json/pathlib/datetime/typing` 等标准库。

## 4. DeepSeek 真实调用（opt-in live）

### 4.1 冒烟脚本

命令（cwd=`backend`）：

```powershell
$env:PYTHONPATH='D:\dsstudy\yolopest\backend'
& "D:\anaconda\envs\yolov12\python.exe" scripts/llm_live_smoke.py
```

- 退出码：**0**
- 输出：`{"status": "llm", "provider": "deepseek", "latency_ms": 3498.22, "expert_notes_length": 408, "key_fingerprint": "len=35,prefix=sk-***"}`
- 证据：`evidence/llm/deepseek-live.json`（含脱敏 Key 指纹、模型、base_url、耗时、真实 `expert_notes`、token usage；不含完整 Key）
- 真实返回摘要：`status=llm`、`provider=deepseek`、`model=deepseek-chat`、`latency_ms=3498.22`、`usage.total_tokens=1016`、`expert_notes` 408 字，引用了知识库中的稻飞虱阈值、立即处置与注意事项。

### 4.2 live 测试

命令（cwd=`backend`）：

```powershell
$env:YOLOPEST_LIVE_LLM='1'
& "D:\anaconda\envs\yolov12\python.exe" -m pytest tests/domain/test_llm_live.py -o asyncio_default_fixture_loop_scope=function
```

- 退出码：**0**
- 结果：**1 passed in 3.09s**
- 日志：`evidence/test/logs/pytest-live.log`

### 4.3 实测发现的配置问题（已处理）

首次运行冒烟脚本时，`backend/.env.development` 中的历史 Key 已失效，DeepSeek 返回 401；适配器按设计返回 `fallback_error` + 模板 `expert_notes`（未抛异常）。随后将环境加载顺序调整为 `backend/.env` → 仓库根 `.env` → `backend/.env.development`（`override=False`），使用根 `.env` 的有效 Key 后 live 调用成功。证据文件中的 `previous_connectivity_probe` 保留 M1 阶段成功探测（456.3ms / 11 tokens），本次 advisor live 结果为主字段。

## 5. 结论与遗留

- 契约 §4.2/§4.3/§4.4/§4.6 的领域逻辑均有对应测试，`app/domain` 覆盖率 92.88%。
- API 集成测试 34 项全部通过，独立 schema 创建/销毁与依赖覆盖见 `evidence/test/api-tests.md`。
- 说明：`TestClient` 的异步端点运行在 anyio 工作线程，本环境 pytest-cov 未追踪该线程内的部分端点函数体（同一接口行为已由 200/400/403/404 断言验证），因此 `app/api/work_orders.py` 显示 50%；领域层、schema、model、LLM 适配器均在主线程覆盖，新增逻辑整体仍为 85.29%。
- 未新增运行时第三方依赖；未输出、未落盘任何完整 API Key。
