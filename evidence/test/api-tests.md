# API 集成测试证据（B1）

- 时间：2026-11-29 17:00–17:30（Asia/Shanghai）
- 代码目录：`D:\dsstudy\yolopest\backend`
- 运行方式：`fastapi.testclient.TestClient` + PostgreSQL 独立 schema（不使用 SQLite）
- 关联契约：§4.2/§4.3/§4.4/§4.6/§5

## 1. 命令与结果

```powershell
cd D:\dsstudy\yolopest\backend
$env:PYTHONPATH='D:\dsstudy\yolopest\backend'
& "D:\anaconda\envs\yolov12\python.exe" -m pytest tests/api -o asyncio_default_fixture_loop_scope=function
```

- 退出码：**0**
- 结果：**34 passed, 3 warnings in 33.10s**
- 原始日志：`evidence/test/logs/pytest-api.log`
- 测试文件与用例数：`test_knowledge_api.py` 5、`test_risk_api.py` 18、`test_work_orders_api.py` 11。

## 2. 测试数据库隔离方案（`tests/api/conftest.py`）

| 环节 | 实现 |
|---|---|
| 建 schema | 会话级 fixture 用 `asyncpg.connect(...)` 执行 `CREATE SCHEMA "test_<随机10位>"`（测试用户 `yolopest` 有建 schema 权限） |
| 测试引擎 | `create_async_engine(..., poolclass=NullPool, connect_args={"server_settings": {"search_path": schema}})`，所有表建在该 schema |
| 建表 | `Base.metadata.create_all`（导入 user/detection/history/audit/model_config/risk_alert/work_order） |
| 依赖覆盖 | `app.dependency_overrides[get_db]` → 测试 session；`[current_active_user]` → 按用例角色构造的当前用户；`[risk.get_advisor]` → 无 Key 的 `LLMAdvisor(api_key=" ")`（测试零联网） |
| 数据隔离 | 每个用例前后 `DELETE FROM work_orders/risk_alerts/detections`；users 固定 4 个角色（user/operator/expert/admin） |
| 清理 | 会话结束 `DROP SCHEMA ... CASCADE`，`engine.dispose()` |
| 公共库保护 | 测试只使用随机 schema；实测 public.users 仍为 2 行（见第 5 节） |

`NullPool` 确保 TestClient（anyio 工作线程）与 fixture 的 `asyncio.run` 不会复用跨事件循环连接。

## 3. 端点覆盖矩阵

| 方法/路径 | 覆盖用例 | 关键断言 |
|---|---|---|
| `GET /api/knowledge/pests` | 列表、crop/q 过滤 | total>=14、字段、过滤正确 |
| `GET /api/knowledge/pests/{id_or_name}` | id/中文名/英文别名 | 200 且含 measures/sources/monitoring |
| `GET /api/knowledge/pests/{未知}` | 未收录 | 404“知识库未收录该害虫” |
| （未登录）`GET /api/knowledge/pests` | 无 Bearer | 401 |
| `POST /api/risk/assess` | user/operator/expert/admin | 200、`alert_id`、advice 六部分、`role_view` 按角色 |
| `POST /api/risk/assess`（非法输入） | 空 items、空 plot/crop/stage、count<0、confidence>1/<-0.1、空害虫名、历史负数 | 400 + 中文 detail |
| `POST /api/risk/assess`（detection_id） | 不存在 / 存在 | 404 / 从 `Detection.results` 聚合计数并与手工 items 合并 |
| `POST /api/risk/assess`（history） | 未来日期 | 响应 `trend_series` 不含未来点 |
| `GET /api/risk/alerts` | 4 角色 + level/plot_id/status/limit | user 仅自己创建；operator/expert/admin 全部；排序 created_at desc |
| `GET /api/risk/alerts/{id}` | 本人/他人/专家/不存在 | 200 / 403 / 200 / 404 |
| `GET /api/risk/region-summary` | admin/operator/expert/user | 200 含等级分布/地块排名/工单统计/重复预警/资源建议；expert、user 403 |
| `POST /api/work-orders` | operator/expert；user 拒绝 | 200 created、priority 由风险等级映射；user 403 |
| `POST /api/work-orders`（非法） | 空/不存在 alert、assignee 不存在/角色非法、priority=9 | 400/404 |
| `GET /api/work-orders` | user/operator/expert、status/plot_id/mine | 可见性与过滤 |
| `GET /api/work-orders/{id}` | 本人/他人/管理员/不存在 | 403/200（含 alert_summary）/404 |
| `PATCH /api/work-orders/{id}/assign` | expert 成功、operator 403、重复指派 400、目标不存在 404 | 状态 assigned、assignee、due_at |
| `POST /api/work-orders/{id}/review` | 被指派成功、非被指派 403、空记录/采样点为 0/观测负数 400、重复复核 400 | in_progress + review_record |
| `POST /api/work-orders/{id}/photos` | 复核前 400、非被指派 403、jpg 成功、txt 400、>5MB 400 | 文件落盘 `app/static/disposal/{order_id}/`、URL 返回 |
| `POST /api/work-orders/{id}/close` | 非法效果值 400、非处置中 400、合法关闭 200 | closed/effectiveness/closed_at，关联预警 status=closed |
| `POST /api/work-orders/{id}/cancel` | operator 403、空原因 400、admin 成功、重复取消 400 | cancelled/cancel_reason，关联预警 status=cancelled |
| `GET /api/work-orders/stats` | operator/expert 200、user 403 | total/closed/completion_rate/效果分布 |
| 权限依赖 | 各受保护端点 | 未登录 401、越权 403 |

## 4. 覆盖的异常分支（对应任务要求）

- 空 `items`：400“至少需要一个害虫检测项”。
- 非法 `crop/growth_stage/plot_id`：400 对应中文提示。
- `count<0`：400“检测数量不能为负数”。
- `confidence` 越界：400“识别置信度必须在 0 到 1 之间”。
- `detection_id` 不存在：404“检测记录不存在”。
- 越权访问：预警详情 403、工单详情 403、复核/照片非被指派人 403、区域汇总/统计角色不足 403。
- 非法状态迁移：重复指派、重复复核、非处置中关闭、重复取消均 400。
- 关闭工单的效果值非法：400。

## 5. 数据库与建表验证

`backend/create_tables.py` 已导入 `RiskAlert`、`WorkOrder`，幂等建表命令（cwd=`backend`）：

```powershell
& "D:\anaconda\envs\yolov12\python.exe" create_tables.py
```

- 退出码：**0**
- 日志：`evidence/test/logs/create-tables.log`
- 输出表清单：`['audit_log','model_config','users','history','detections','risk_alerts','work_orders']`

公共库数据保护验证（`evidence/test/logs/db-verify.log`）：

```
select count(*) from users = 2
select count(*) from risk_alerts = 0
select count(*) from work_orders = 0
```

即：新建 risk_alerts/work_orders 后既有 2 个用户数据未受影响；测试未向 public schema 写入业务数据。

## 6. 结论

- API 契约 §5 的全部新增端点均被实际请求覆盖，权限、非法输入与状态迁移分支均有断言。
- 测试无网络调用（LLM advisor 依赖被覆盖为无 Key），无第三方新依赖。
- 测试可重复：每次运行自动创建/销毁随机 schema，失败不会污染公共库。
