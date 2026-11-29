# 依赖治理与漏洞报告（M2，2026-11-29 实测）

- 执行成员：build
- 仓库：`D:\dsstudy\yolopest`
- 环境：Python 3.11.17 / Node v22.22.1 / npm 10.9.4 / pip-audit 2.10.1
- 机器可读证据：`evidence/deps/npm-tree.json`、`npm-audit.json`、`pip-audit.json`、
  `dependency-analysis.json`、`report-data.md`、`dependabot/`
- 本报告所有数字均来自上述文件的实测输出，未人工修饰。

## 1. 执行命令与退出码

| 命令（cwd） | 退出码 | 耗时 | 输出 |
|---|---|---|---|
| `npm ls --all --json`（frontend） | 0 | 1.52 s | `npm-tree.json`（209,377 B） |
| `npm audit --registry=https://registry.npmjs.org --json`（frontend） | **1**（有漏洞） | 4.73 s | `npm-audit.json`（73,544 B） |
| `PYTHONUTF8=1 python -m pip_audit -r backend/requirements.txt -f json`（repo） | **1**（有漏洞） | 98.38 s | `pip-audit.json`（620,097 B） |
| `python evidence/deps/analyze_deps.py` | 0 | <1 s | `dependency-analysis.json` |
| `python evidence/deps/make_report_data.py` | 0 | <1 s | `report-data.md` |

> 踩坑记录：`pip-audit` 默认用 GBK 读取含中文注释的 `backend/requirements.txt` 会抛
> `UnicodeDecodeError`；必须设置 `PYTHONUTF8=1`（已写入 `docs/BUILD.md`）。

## 2. 依赖树规模（npm）

| 指标 | 实测值 |
|---|---|
| `npm ls --all` 节点数（含重复版本实例） | **1386** |
| 唯一包名 | **542** |
| 直接依赖（dependencies + devDependencies） | **25** |
| 传递依赖 | **517** |
| 最大依赖深度 | **9** |
| `problems` | 0（无缺失/无效依赖） |

结论：直接依赖仅 25 个，但传递依赖放大到 517 个，供应链风险主要来自传递依赖
（25 个漏洞中 20 个是传递依赖）。

## 3. npm 漏洞（基线 25 个：1 critical / 16 high / 5 moderate / 3 low）

| # | 包 | 级别 | 直接依赖 | 可修复 | 代表性 GHSA/CVE |
|---|---|---|---|---|---|
| 1 | form-data | **critical** | 否（axios 传递） | 是 | GHSA-fjxv-7rqg-78g4（不安全随机边界）、GHSA-hmw2-7cc7-3qxx（CRLF 注入） |
| 2 | axios | high | **是** | 是 | GHSA-4hjh-wcwx-xvwj、GHSA-3p68-rc4w-qgx5、CVE-2025-62718 等 33 条 |
| 3 | brace-expansion | high | 否 | 是 | GHSA-v6h2-p8h4-qcjw、CVE-2026-14257 |
| 4 | browserslist | high | 否 | 是 | GHSA-c83g-rgw3-j3cx、GHSA-73wf-gq98-2v4g |
| 5 | flatted | high | 否 | 是 | GHSA-25h7-pfq9-p65f、GHSA-rf6f-7fwh-wjgh |
| 6 | js-yaml | high | 否 | 是 | GHSA-mh29-5h37-fv8m、CVE-2026-59870 |
| 7 | lodash | high | 否 | 是 | GHSA-r5fr-rjxr-66jc、GHSA-xxjr-mmjv-4gpg |
| 8 | minimatch | high | 否 | 是 | GHSA-3ppc-4f35-3m26、GHSA-7r86-cg39-jmmj |
| 9 | nanoid | high | 否 | 是 | GHSA-28wg-ghj8-5hjv、GHSA-2v37-7h3g-55p8 |
| 10 | picomatch | high | 否 | 是 | GHSA-3v7f-55p6-f55p、GHSA-c2c7-rcm5-vvqj |
| 11 | postcss | high | 否 | 是 | GHSA-qx2v-qp2m-jg93、GHSA-6g55-p6wh-862q |
| 12 | react-router | high | 否 | 是 | GHSA-f46r-rw29-r322、CVE-2025-68470 |
| 13 | react-router-dom | high | **是** | 是 | 经 react-router 传递（同 #12） |
| 14 | rollup | high | 否 | 是 | GHSA-mw96-cpmx-2vgc |
| 15 | source-map-js | high | 否 | 是 | GHSA-68fv-2mgg-jv7q |
| 16 | turbo-stream | high | 否 | 是 | GHSA-rxv8-25v2-qmq8 |
| 17 | vite | high | **是** | 是 | GHSA-x574-m823-4x7w、GHSA-356w-63v5-8wf4 等 17 条 |
| 18 | @humanfs/node | moderate | 否 | 是 | GHSA-p498-v437-472g |
| 19 | ajv | moderate | 否 | 是 | GHSA-2g4f-4pwh-qvx6 |
| 20 | follow-redirects | moderate | 否 | 是 | GHSA-r4q5-vmmm-2653 |
| 21 | mdast-util-to-hast | moderate | 否 | 是 | GHSA-4fh9-h7wg-q85m |
| 22 | uuid | moderate | **是** | 是 | GHSA-w5hq-g745-h8pq |
| 23 | @babel/core | low | 否 | 是 | GHSA-4x5r-pxfx-6jf8 |
| 24 | @eslint/plugin-kit | low | 否 | 是 | GHSA-xffm-g5w8-qvg7 |
| 25 | eslint | low | **是** | 是 | 经 @eslint/plugin-kit 传递 |

- 直接依赖中的漏洞：`axios`(high)、`react-router-dom`(high)、`vite`(high)、`uuid`(moderate)、`eslint`(low)。
- 25 个漏洞的 `fixAvailable` **全部为 true**；且修复版本均在现有 semver 范围内
  （如 axios ≥1.19.1、react-router-dom ≥7.5.2、vite ≥6.4.4、uuid ≥11.1.1），
  原则上 `npm audit fix`（不带 `--force`）可全部消除。
- 完整编号清单见 `evidence/deps/report-data.md`。

## 4. pip 漏洞（pip-audit：87 个包中 8 个有漏洞，共 156 条）

| 包 | 版本 | 漏洞数 | 代表性编号 | 修复版本 | 风险/建议 |
|---|---|---|---|---|---|
| pillow | 11.1.0 | 72 | GHSA-cfh3-3jmp-rvhc、CVE-2026-40192、CVE-2026-42308 | 12.1.1 | 图像解析面广，建议升级（需回归图像/检测接口） |
| torch | 2.6.0 | 25 | GHSA-3749-ghw9-m3mg、CVE-2025-3730、CVE-2025-55553 | 2.7.1rc1（预发布） | 稳定版暂无修复；**暂缓**，等 2.7.x 正式版，且需重跑模型加载/推理 |
| pyjwt | 2.10.1 | 22 | GHSA-752w-5fwx-jx9f、CVE-2026-32597、CVE-2025-45768 | 2.12.0 | fastapi-users 依赖，升级需联调认证 |
| starlette | 0.46.2 | 14 | CVE-2025-54121、GHSA-2c2j-9gv5-cj73、CVE-2025-62727 | 0.47.2 | FastAPI 0.115 兼容范围内，建议随 FastAPI 小版本升级 |
| python-multipart | 0.0.20 | 12 | GHSA-wp53-j4wj-2cfg、CVE-2026-24486 | 0.0.22 | 文件上传路径，建议尽快升级 |
| setuptools | 75.8.2 | 5 | GHSA-5rjg-fvgr-3xxf、CVE-2025-47273 | 78.1.1 | 构建期工具，升级风险低 |
| requests | 2.32.3 | 4 | CVE-2024-47081、GHSA-9hjg-9r4m-mvj7 | 2.32.4 | 补丁级，建议升级 |
| fastapi-users | 14.0.1 | 2 | CVE-2025-68481、GHSA-5j53-63w8-8625 | 15.0.2（major） | **暂缓**，留待认证模块专项迁移 |

说明：`backend/requirements.txt` 中 `greenlet/python-multipart/email-validator/python-dotenv`
未锁版本，pip-audit 会解析 PyPI 最新版参与审计；上表版本为 requirements 中显式锁定版本。
`torch` 唯一修复版本为 `2.7.1rc1`（预发布），不建议生产采用。

## 5. 许可证扫描（frontend/node_modules）

| 许可证 | 包数 |
|---|---|
| MIT | 433 |
| ISC | 24 |
| Apache-2.0 | 13 |
| BSD-2-Clause | 7 |
| BSD-3-Clause | 4 |
| Python-2.0 | 1 |
| CC-BY-4.0 | 1（caniuse-lite 数据，需保留署名） |
| MIT AND ISC | 1 |

- 扫描包数：**484**；GPL/AGPL/SSPL/UNKNOWN 等需关注项：**0**。
- 结论：许可证以 MIT 为主，无 copyleft 传染风险；`CC-BY-4.0` 仅数据文件，保留版权声明即可。

## 6. 重复版本 / 冲突分析

| 包 | 并存版本 | 原因与影响 |
|---|---|---|
| globals | 11.12.0 / 14.0.0 / 15.15.0 | 不同 eslint 插件各自声明；仅构建期使用 |
| react-is | 16.13.1 / 18.3.1 | recharts 依赖 v16，React 18 生态依赖 v18；运行时并存，包体增大 |
| semver | 6.3.1 / 7.7.1 | 工具链传递依赖，无 API 冲突 |
| minimatch | 3.1.2 / 9.0.5 | eslint 旧链路与新链路并存 |
| brace-expansion | 1.1.11 / 2.0.1 | 同上，**两者都在漏洞列表中**，需一并升级 |
| eslint-visitor-keys | 3.4.3 / 4.2.0 | ESLint 生态版本分裂 |
| @humanwhocodes/retry | 0.3.1 / 0.4.2 | eslint 依赖链 |
| glob-parent | 5.1.2 / 6.0.2 | 构建期 |
| @types/unist | 2.0.11 / 3.0.3 | 类型包，编译期 |

- 重复包名 9 个，占唯一包 542 的 1.7%；均为构建/类型期为主，未造成安装失败（`problems=0`）。
- 建议：随 `npm audit fix` 与依赖升级自然收敛（brace-expansion/minimatch 等会被提升到修复版），
  不做手动 override，避免破坏 lockfile。

## 7. 处置建议（按优先级）

| 优先级 | 动作 | 理由 |
|---|---|---|
| P0 | 合并 `axios` 1.21.1 升级（见 `dependabot-pr.md`） | 同时消除 **critical** form-data 与 axios high，构建/lint 验证通过 |
| P1 | 执行 `npm audit fix`（不带 `--force`）并跑 build/lint | 25 个漏洞均可 semver 内修复；`vite/react-router-dom/uuid` 为直接依赖 high/moderate |
| P1 | 升级 `python-multipart` → 0.0.22、`requests` → 2.32.4、`setuptools` → 78.1.1 | 补丁级、风险低，文件上传与网络路径 |
| P2 | 评估 `pillow` → 12.x、`starlette` → 0.47.x、`pyjwt` → 2.12.0 | 需回归图像/认证/接口测试，随 FastAPI 升级批次进行 |
| P3 | `torch` 2.7.x 正式版、`fastapi-users` 15.x | 预发布/ major 升级，M3 后专项迁移 |
| 持续 | Dependabot（weekly，patch 分组，忽略 major）+ CI audit 门禁 | 防止漏洞回潮 |

> 红线：M2 不修改主干运行时依赖版本；升级演练只在 `D:\dsstudy\_dependabot_pr` 进行，
> 结论与 diff 见 `dependabot-pr.md`。

## 8. 证据文件

| 文件 | 内容 |
|---|---|
| `npm-tree.json` | `npm ls --all --json` 原始树 |
| `npm-audit.json` | 官方 registry 漏洞原始数据（25 条） |
| `pip-audit.json` | pip-audit 原始数据（87 包 / 156 条） |
| `dependency-analysis.json` | 脚本汇总（树规模、重复版本、许可证、审计摘要） |
| `report-data.md` | 完整 Markdown 表格（含全部 GHSA/CVE） |
| `dependabot/` | 升级演练日志、diff、升级后审计 |
