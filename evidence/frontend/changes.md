# 前端变更清单与契约对照（F1）

- 时间：2026-11-29
- 成员：frontend
- 范围：`frontend/src/**`、`frontend/vite.config.ts`、`frontend/package.json`、`frontend/package-lock.json`、`evidence/frontend/**`
- 无新增运行时依赖；新增 devDependency 仅 `terser@5.39.0`（Vite 压缩器，已在 node_modules）

## 1. 新增文件（17 个）

### 类型（3）
| 文件 | 说明 |
|---|---|
| `src/types/risk.ts` | 四级风险等级、5 类分支、因子明细、6 部分建议卡、角色视图、区域汇总类型与风险等级标签/颜色常量 |
| `src/types/knowledge.ts` | 知识库条目、高发条件、措施、监测参数、来源引用类型 |
| `src/types/workOrder.ts` | 工单状态机、复核记录、统计、状态/优先级/效果中文标签常量 |

### 服务（3）
| 文件 | 接口 |
|---|---|
| `src/services/riskService.ts` | `POST /risk/assess`、`GET /risk/alerts`、`GET /risk/alerts/{id}`、`GET /risk/region-summary`（响应归一化，兼容 `plot_ranking`/`repeated_alerts`/`work_order_stats` 等后端实际字段） |
| `src/services/knowledgeService.ts` | `GET /knowledge/pests?crop=&q=`、`GET /knowledge/pests/{id_or_name}`、阈值摘要格式化 |
| `src/services/workOrderService.ts` | 工单列表/详情/创建/指派/复核/照片上传/关闭/取消/统计（`GET /work-orders/stats`） |

### 组件（7）
| 文件 | 说明 |
|---|---|
| `src/components/risk/RiskBadge.tsx` | 四级风险标签（颜色/中文名统一） |
| `src/components/risk/AdviceCard.tsx` | 6 部分处置建议卡；按 `role_view.visible_sections` 隐藏不可见部分；展示 `sources`、`disclaimer`、分支标签、多害虫优先级、`field_tasks`（操作员）、`admin_notes`（管理员）、`expert_notes` 与 LLM 增强/降级标识 |
| `src/components/risk/RiskFactorChart.tsx` | 因子加权得分柱状图 + 近 7 天趋势折线图（专家/管理员可见） |
| `src/components/knowledge/KnowledgeCard.tsx` | 知识库条目卡片（作物、危害权重、阈值摘要、症状、来源数） |
| `src/components/workorder/WorkOrderDrawer.tsx` | 工单详情抽屉；按角色与状态提供指派/复核/上传处置照片/关闭/取消；展示预警摘要、复核记录、处置前后照片 |
| `src/components/workorder/ReviewForm.tsx` | 现场复核表单（说明必填、采样点数 ≥1、观察数量 ≥0、可选现场照片链接） |
| `src/components/workorder/PhotoUploader.tsx` | 处置照片上传（jpg/png/webp、≤5MB）与只读预览 |

### 页面（4）
| 文件 | 路由 | 说明 |
|---|---|---|
| `src/pages/risk/RiskAssessment.tsx` | `/risk` | 表单（地块/作物/生育期/害虫/数量/置信度/可选温湿度/近 7 天历史）+ `POST /risk/assess` + `AdviceCard`；支持从检测页带入检测结果；加载/空态/中文错误提示；完成后提供“前往工单中心创建处置工单”入口 |
| `src/pages/knowledge/KnowledgeBase.tsx` | `/knowledge` | 关键词/作物检索、卡片列表、详情抽屉（症状、高发条件、阈值、生育期系数、措施、注意事项、引用来源） |
| `src/pages/workorders/WorkOrders.tsx` | `/work-orders` | 统计卡片（完成率/平均关闭时长/逾期/效果分布/重复预警）、筛选（状态/地块/只看我的）、从预警创建工单、详情抽屉完成指派/复核/照片/关闭/取消；按角色显示可用操作 |
| `src/pages/admin/RiskDashboard.tsx` | `/admin/risk` | 区域汇总卡片、风险等级分布饼图、地块预警排行柱状图、重复预警、资源调度建议、最近预警表；天数切换与刷新 |

## 2. 修改文件（17 个）

| 文件 | 修改点 |
|---|---|
| `src/App.tsx` | 新增 `/risk`、`/knowledge`、`/work-orders`（operator/expert/admin 角色路由）与 `/admin/risk` 路由 |
| `src/components/layout/AppLayout/AppLayout.tsx` | 菜单按角色显示：所有登录用户可见风险/知识库；operator/expert/admin 可见工单中心；admin 可见区域看板（`is_superuser` 视为 admin） |
| `src/components/admin/AdminLayout.tsx` | 管理后台侧栏新增“区域看板” |
| `src/pages/Home.tsx` | 首页新增风险预警、知识库、工单中心（角色可见）、区域风险看板（admin）入口卡片 |
| `src/pages/ImageDetection.tsx` | 单张/批量识别完成后可聚合检测结果并跳转 `/risk`（携带 `items` 预填评估表单） |
| `src/pages/admin/UserManagement.tsx` | 角色选项新增“农技专家”（expert） |
| `src/services/admin.ts`、`src/types/user.ts` | 角色联合类型加入 `expert` |
| `src/pages/admin/AuditLogs.tsx` | 消除基线 `no-explicit-any`（新增 `AuditLogItem`） |
| `src/types/index.ts`、`src/types/history.ts`、`src/components/display/ResultDisplay/ResultDisplay.tsx`、`src/components/display/BatchResultDisplay/BatchResultDisplay.tsx`、`src/hooks/useMultipleImageUpload.ts` | 修复基线 7 个 TypeScript 错误（导入路径、检测结果类型、bbox 可选访问、历史记录 results 类型） |
| `frontend/vite.config.ts` | `build.target='esnext'`、`build.minify='terser'`、`build.sourcemap=false`（规避宿主机 esbuild 缺陷并减小产物） |
| `frontend/package.json` / `package-lock.json` | 新增 devDependency `terser@5.39.0` 并同步 lockfile |

## 3. 契约 §6 对照

| 契约要求 | 实现 |
|---|---|
| `/risk`、`/knowledge`、`/work-orders`、`/admin/risk` 四个路由 | 已实现，且与 `AdminRoute`/`RoleRoute` 权限一致 |
| 菜单按角色显示 | `AppLayout` 按 `user.role`/`is_superuser` 过滤；`Home` 入口同步过滤 |
| 3 个服务 + 3 个类型文件 | 已实现（见上表） |
| 7 个指定组件 | 已实现（见上表） |
| 页面 loading / 空态 / 中文错误提示 | 所有请求均有 loading 状态、空态（`Empty`/提示卡片）与 `getFriendlyErrorMessage` 中文错误（含重试入口） |
| assess 表单校验：地块、作物、生育期、害虫、数量、置信度 0-1 | `Form` 规则 + `InputNumber(min=0,max=1,step=0.01)` + 至少一个害虫项校验 |
| `AdviceCard` 按 6 部分展示、按 `visible_sections` 隐藏、显示 sources 与 disclaimer | 已实现；无 `role_view` 时回退按 `advice.sections` 展示，缺分区时按平铺字段兜底 |
| 工单页：筛选、创建（从预警）、指派、复核、照片、关闭（效果选择）、统计 | 已实现；操作入口在详情抽屉，按角色/状态启用 |
| 不得新增 npm 依赖；build/lint 通过 | 无运行时依赖新增；`npm run build` exit 0、`npm run lint` exit 0（证据见 `build.md`/`lint.md`） |
| 全中文文案、antd 风格一致 | 全部中文；沿用 antd + 现有 `PageLayout`/`MediaCard` 风格 |

## 4. 与后端实际实现的字段对齐（联调依据）

F1 编码期间读取了 backend 成员同日落地的真实 schema，并按其字段名做归一化，避免联调时字段不一致：

- `app/schemas/risk.py`：`RegionSummaryResponse` 使用 `plot_ranking`、`repeated_alerts`、`work_order_stats`；`RiskAlertRead` 使用 `reasons`/`risk_level_label`；`AssessResponse` 含 `alert_id`/`advice`/`role_view`/`assessment`。
- `app/domain/risk.py`：`FactorBreakdown` 使用 `confidence_factor` 与 `contributions`（无 `conf_factor`），`RiskFactorChart` 已按该字段读取并保留旧字段兼容。
- `app/schemas/work_order.py`：`WorkOrderRead` 使用 `alert_summary`、`status_label`；统计使用 `overdue_count`、`repeated_alerts`；`app/api/work_orders.py` 照片上传返回 `{order_id, urls, photos_after, items}`。
- `app/api/knowledge.py`：列表返回 `{version, updated_at, total, items}`，条目摘要用 `thresholds`，详情含 `monitoring` 与 `measures`。

前端服务层对上述字段做了显式归一化（`riskService.ts`、`workOrderService.ts`、`knowledgeService.ts`），服务层只向页面输出稳定结构。

## 5. 遗留问题与风险

1. **主 JS 2.05 MB（gzip 616.92 kB）**：未做路由级 code-splitting，Vite 报 chunk >500 kB 告警（非失败）。如需优化应单独评审 `manualChunks`，不在 F1 范围。
2. **无前端自动化测试框架**：按契约 §7“不引入测试框架”，本次以 `tsc` + `eslint` + 真实构建为验证手段；页面级联调由后续 QA 验收任务覆盖。
3. **照片上传仅处置后照片走 multipart**：`POST /work-orders/{id}/photos` 按契约只保存处置后照片；复核表单中的处置前照片以 URL 形式提交（后端 `photos_before: list[str]`），UI 中已给出说明。
4. **区域看板依赖 admin/operator 权限**：`GET /risk/region-summary` 对 expert 返回 403，前端仅在 admin 路由与菜单暴露该页面；expert 若直接访问 URL 会看到后端 403 的中文提示。
