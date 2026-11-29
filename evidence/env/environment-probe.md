# 环境探针证据（M1）

- 脚本：`evidence/env/probe_env.py`（仅证据用，不进入运行时）
- 运行命令：`D:\anaconda\envs\yolov12\python.exe D:\dsstudy\yolopest\evidence\env\probe_env.py`
- 运行时间：2026-11-29 16:51:01 +08:00
- 退出码：**0**；耗时 **8.5 s**
- 机器可读结果：`evidence/env/env-probe.json`
- 原始控制台输出：`evidence/env/probe-run.log`

## 实测摘要

| 探针 | 结果 |
|---|---|
| Python / FastAPI / SQLAlchemy / asyncpg / openai / redis / torch / OpenCV | 3.11.17 / 0.115.11 / 2.0.38 / 0.30.0 / 1.68.0 / 5.0.1 / 2.6.0+cpu / 4.11.0 |
| PostgreSQL | 17.11，连接 136.5 ms；schema 建/删 16.7 ms；`public.users` 2 行未变 |
| Redis | ping=True，5.0.7，23.8 ms |
| pypi.org | 200，1828.7 ms |
| registry.npmjs.org | 200，1758.4 ms |
| api.deepseek.com（无鉴权） | 401，181.1 ms（可达） |
| DEEPSEEK_API_KEY | 存在（len=35，prefix=sk-***） |

> 脱敏说明：探针输出中所有 URL 口令替换为 `***`，未输出任何完整密钥。
