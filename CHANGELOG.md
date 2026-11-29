# 变更记录（Changelog）

本文件遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 格式，版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [1.0.0] - 2026-11-29

知识增强虫情监测预警及处置闭环平台首个交付版本。在原有 YOLOv12 图像/视频检测基础上，新增风险预警、知识库与处置建议、检测—处置—反馈闭环，并完成构建、依赖治理、文档工程与测试证据。

### Added

- **风险预警**：`POST /api/risk/assess` 综合危害权重、数量、置信度、近 7 天趋势、作物/生育期与可选温湿度，输出 `low/medium/high/severe` 四级风险、可核对原因与建议；预警持久化到 `risk_alerts`（JSONB）。
- **风险查询**：`GET /api/risk/alerts`、`GET /api/risk/alerts/{id}`、`GET /api/risk/region-summary`；农户仅可见自己创建的预警，区域内提供等级分布、地块排行、重复预警与资源调度建议。
- **知识库**：`backend/data/pest_knowledge.json` 共 27 条，覆盖模型 46 个英文标签与手工录入的稻飞虱；提供 `GET /api/knowledge/pests`、`GET /api/knowledge/pests/{id_or_name}`，支持作物过滤、关键字搜索、中文名/英文别名/id 命中（忽略大小写、空格、下划线）。
- **处置建议卡**：固定字段 + 6 部分分区（风险研判、立即处置、短期措施、复查监测计划、升级条件、证据与记录）；5 类分支（`standard/low_confidence/kb_missing/multi_pest/sudden_rise`）；多害虫 `priority_list`；因子拆解 `factor_breakdown`；趋势 `trend_series`；来源 `sources` 与免责声明。
- **角色投影**：`user/operator/expert/admin` 四类视图（`farmer/operator/expert/admin`），严格按 `role_view.visible_sections` 控制可见深度；专家可见全部 6 部分与因子，管理员另有区域汇总提示。
- **DeepSeek 增强**：`LLMAdvisor` 仅基于知识库条目摘要、风险原因与趋势补充 `expert_notes`（≤500 字），要求返回 JSON；无 Key/超时/401/解析失败自动降级为模板内容，并返回 `llm_status/llm_provider/llm.error`。
- **工单闭环**：`POST /work-orders` 创建、`PATCH .../assign` 指派（24 小时截止）、`POST .../review` 现场复核、`POST .../photos` 处置后照片（jpg/png/webp ≤5MB，单次 ≤5 张，校验文件头）、`POST .../close` 关闭（improved/unchanged/worse；需被指派或 admin + 复核记录 + 处置后照片）、`POST .../cancel` 取消、`GET /work-orders/stats` 统计（完成率、平均关闭时长、效果分布、逾期、重复预警）。
- **前端页面**：`/risk`、`/knowledge`、`/work-orders`、`/admin/risk`；`ImageDetection` 支持检测结果跳转预填；首页新增四类入口；菜单按角色显示。
- **角色与数据**：新增 `expert`（农技专家）角色；`RiskAlert`、`WorkOrder` 两张表（UUID 主键、JSONB、外键与索引）；`create_tables.py` 幂等建表。
- **测试**：B1 基线 96 passed / 1 skipped；B4 冻结时工单相关 31 passed；B3 修复 D1–D3 后 t13 复跑 120 passed / 1 skipped（56.41s，`evidence/docs/logs/pytest-full.log`），t14/t15 最终 **122 passed / 1 skipped**（71.76s，+2 为 t9 新增 D2-b 用例，`evidence/acceptance/backend-tests.log`）。`app/domain` 行覆盖率 92.88%，新增逻辑 85.29%（`evidence/test/`、`evidence/review/fix-log.md`）。
- **文档工程**：重写 `README.md`；新增 `docs/READERS.md`、`docs/ARCHITECTURE.md`、`docs/API.md`、`docs/DEPLOYMENT.md`、`docs/IMPORTANCE.md`、`docs/ADR-001-知识库存储选型.md`、`docs/ADR-002-风险评分模型.md`；`scripts/check_docs.py` + `.github/workflows/docs.yml` 实现文档即代码检查；AI 文档一致性抽查见 `evidence/docs/ai-consistency.md`。
- **构建与依赖治理**：`scripts/build.ps1`（clean→compile→test→package）、`scripts/verify.ps1`（只读校验）、`VERSION=1.0.0`、CI 与 Dependabot 配置；依赖漏洞基线与升级演练证据见 `evidence/deps/`。

### Changed

- 前端 `App.tsx` 新增 3 条业务路由与 `/admin/risk`，`RoleRoute` 限制 `operator/expert/admin`；`AppLayout`/`AdminLayout` 按角色渲染菜单。
- `ImageDetection` 在检测结果聚合后携带参数跳转 `/risk`，减少重复录入。
- `UserManagement` 与用户类型、`services/admin.ts` 增加 `expert` 角色。
- `vite.config.ts` 使用 `target:'esnext'`、`minify:'terser'`、`sourcemap:false`，规避本机 esbuild 大输入临时文件问题；新增 devDependency `terser@5.39.0`（无新增运行时依赖）。
- `create_tables.py` 导入并创建 `RiskAlert`、`WorkOrder`；`app/api/router.py` 注册知识库、风险、工单三组路由。
- 配置说明补齐 `DEEPSEEK_*` 等键位；`.env.example` 中的真实 Key 已替换为占位符（安全处置）。

### Fixed

- 根据 Q3 代码评审 R1–R5 修复工单闭环：关闭工单仅允许被指派或管理员，且必须已有复核记录与处置后照片；指派校验目标用户真实角色并忽略客户端传入姓名；照片上传先整体校验再落盘（单次 ≤5 张、文件头校验），失败回滚清理；预警状态按该预警下全部工单集合推导（不再由单条工单直接覆盖）；错误码改为异常类型映射（权限 403 / 状态与校验 400）。证据：`evidence/review/fix-log.md`、`evidence/review/logs/b4-*.log`、`evidence/review/coverage-b4.json`。
- 修复视频处理重构引入的 D1–D3（采样计数误作帧号导致 60fps 时间戳/进度失真、异常路径未释放采集/写入资源、0fps/0 帧元数据除零），`backend/tests/test_defects.py` 8 例通过；证据 `evidence/refactor/`、`evidence/video/logs/e2e-after-fix.log`。
- 修复前端既有 7 个 TypeScript 错误（`ResultDisplay`/`BatchResultDisplay` 导入路径、隐式 `any`、`useVideoUpload` 历史结果类型），`npm run build` 由基线失败转为 exit 0。
- 修复既有 lint 错误（`AuditLogs.tsx` 的 `no-explicit-any`），`npm run lint` exit 0（0 error 0 warning）。
- 后端测试从基线 2 项扩展为 96 passed / 1 skipped，并建立独立 schema 的 API 集成测试基线。

### Security

- 移除 `backend/.env.example` 中的真实 DeepSeek Key，改为占位符；重建 git 历史确保密钥未进入任何提交；日志与证据仅保留脱敏指纹（`len=35,prefix=sk-***`）。
- 上传接口增加后缀与 Content-Type 双校验、单张 ≤5MB、单次 ≤5 张、文件头（magic bytes）校验与失败清理；LLM 错误信息输出前脱敏 Key。
- 权限：农户只能访问自己的预警/工单；指派、关闭、取消、区域汇总按角色与“被指派人”限制（关闭允许 admin）。

### Known Issues

- 前端主 chunk 约 2.1 MB（antd + recharts 单入口，未做代码分割），构建有体积告警但不失败。
- `backend/Dockerfile` 使用 `gunicorn` 但 `backend/requirements.txt` 未声明，Docker 路线未在目标环境验证。
- 知识库为进程内缓存，修改 JSON 后需重启后端；无在线编辑与热更新。
- 历史 `backend/.env.development` 中的 DeepSeek Key 已失效（401），LLM 自动降级；建议轮换后更新本地配置。

[1.0.0]: https://example.invalid/yolopest/releases/tag/v1.0.0
