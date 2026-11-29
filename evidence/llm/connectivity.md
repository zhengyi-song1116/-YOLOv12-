# DeepSeek 连通性证据（M1 基线）

- 脚本：`evidence/llm/deepseek_smoke.py`（读取仓库根 `.env`，调用官方 SDK/端点）
- 运行命令：`D:\anaconda\envs\yolov12\python.exe D:\dsstudy\yolopest\evidence\llm\deepseek_smoke.py`
- 运行时间：2026-11-29 16:51:09 +08:00
- 退出码：**0**；进程耗时 **1.6 s**
- 机器可读结果：`evidence/llm/deepseek-live.json`
- 原始控制台输出：`evidence/llm/deepseek-smoke.log`

## 调用参数

| 项 | 值 |
|---|---|
| base_url | `https://api.deepseek.com` |
| model 请求 | `deepseek-chat` |
| temperature | 0.0 |
| max_tokens | 16 |
| timeout | 20 s（`max_retries=1`） |
| SDK | openai 1.68.0 |
| Key | 存在（`len=35,prefix=sk-***`），**未输出完整值** |

## 实测结果

| 项 | 值 |
|---|---|
| 状态 | **ok** |
| HTTP/业务延迟 | **456.3 ms** |
| 返回内容 | `收到` |
| finish_reason | `stop` |
| usage | prompt 10 / completion 1 / total 11 tokens |
| 响应 model 字段 | `deepseek-flash`（服务端对 `deepseek-chat` 的映射，属正常现象） |
| 错误 | 无 |

## 结论

- `DEEPSEEK_API_KEY` 有效，`deepseek-chat` 可真实调用；LLM 适配器可按契约 §4.5 做 live 证据。
- 单元测试必须默认 mock/离线，live 测试通过 `YOLOPEST_LIVE_LLM=1` 显式开启。
- 证据与日志中不出现完整 Key；仅保留长度与前缀指纹。
