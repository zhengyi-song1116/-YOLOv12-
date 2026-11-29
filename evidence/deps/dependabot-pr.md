# Dependabot 自动升级演练（M2）

- 执行成员：build
- 演练位置：`D:\dsstudy\_dependabot_pr`（**独立克隆，不在主干 `D:\dsstudy\yolopest` 切分支**）
- 演练时间：2026-11-29 17:11–17:13（Asia/Shanghai）
- 目标：真实升级一个可修复高危漏洞的直接依赖，更新 lockfile，运行 `npm run build` / `npm run lint`，
  给出合并/暂缓结论。

## 1. 演练基线

| 项 | 值 |
|---|---|
| 克隆方式 | `robocopy` 当前工作区快照（排除 `.git/evidence/dist/__pycache__`，保留 `node_modules`；删除 `.env` 副本） |
| 基线提交 | `a151d29` `chore: 演练基线快照（M2 工作区）` |
| 分支 | `dependabot/npm_and_yarn/axios-1.21.1`（仅在克隆内创建） |
| PR 提交 | `aaa0b4f` `deps(npm): bump axios from 1.8.2 to 1.21.1 (fix GHSA high/critical chain)` |
| 说明 | 快照包含 frontend 尚未提交的 F1 修复（TS 错误与 vite 配置），否则无法验证 build/lint；正式合并需在 F1 合入后 rebase 复验 |

## 2. 升级内容

| 包 | 升级前 | 升级后 | 依据 |
|---|---|---|---|
| axios（直接依赖，high） | 1.8.2 | **1.21.1** | `npm audit` 漏洞范围 `1.0.0 - 1.19.0`；1.21.1 为当前最新 |
| form-data（axios 传递，critical） | 4.0.2 | **4.0.6** | 漏洞范围 `4.0.0 - 4.0.5`（GHSA-fjxv-7rqg-78g4、GHSA-hmw2-7cc7-3qxx） |
| follow-redirects（传递，moderate） | 1.15.x | 随 axios 重解析后消除 | GHSA-r4q5-vmmm-2653 |

- 安装命令：`npm install axios@1.21.1 --save`（cwd=`frontend`）
- 退出码 **0**，耗时 **3.05 s**；输出 `added 2 packages, and changed 5 packages in 2s`。
- diff stat：`frontend/package-lock.json` +52/−22（72 行变更），`frontend/package.json` 1 行。
- 关键 diff：
  ```diff
  -        "axios": "^1.8.2",
  +        "axios": "^1.21.1",
  -        "form-data": "^4.0.0",
  +        "form-data": "^4.0.6",
  ```
- 升级后 `npm ls`：`axios@1.21.1 └── form-data@4.0.6`。

## 3. 漏洞对比（同一 registry 官方源）

| 指标 | 升级前 | 升级后 | 变化 |
|---|---|---|---|
| total | 25 | **22** | −3 |
| critical | 1 | **0** | −1 |
| high | 16 | **15** | −1 |
| moderate | 5 | 4 | −1 |
| low | 3 | 3 | 0 |
| 已消除 | — | form-data、axios、follow-redirects | — |
| 剩余直接依赖漏洞 | axios、react-router-dom、vite、uuid、eslint | react-router-dom、vite、uuid、eslint | axios 消除 |

- 升级后 audit 退出码仍为 1（仍有 22 个漏洞），属预期；`npm-audit-after.json` 已保存。

## 4. CI 等价验证

| 步骤 | 命令 | 退出码 | 耗时 | 结果 |
|---|---|---|---|---|
| lockfile 一致性 | `npm ci --dry-run --ignore-scripts` | **0** | 1.27 s | 可解析，无 peer/锁冲突（仅列出跨平台 optional 包） |
| 构建 | `npm run build`（`tsc -b && vite build`） | **0** | 31.40 s | 3972 模块；`index-*.js` 2,118.59 kB（gzip 624.34 kB）、CSS 2.67 kB；vite 内部 24.32 s |
| 静态检查 | `npm run lint`（`eslint .`） | **0** | 5.16 s | 无 error/warning |

- 与 `.github/workflows/ci.yml` 前端 job 的 `npm ci → npm run build → npm run lint` 完全对应；
  本机未真实执行 `npm ci`（避免重装 200MB `node_modules`），用 `--dry-run` 验证锁文件，
  构建/lint 使用与 CI 相同的命令。
- 构建提示 “chunks larger than 500 kB” 为既有警告（主 chunk 2.1 MB），本次升级未显著改变（+25 kB），
  非本次引入。

## 5. 结论

**建议合并（建议）**，条件：

1. 在 frontend F1 修复正式合入后 rebase 到最新主干并重跑 CI（当前演练基线是工作区快照）；
2. 合并前再次执行 `npm audit --registry=https://registry.npmjs.org`，确认 critical 保持为 0；
3. axios 1.8.2 → 1.21.1 属 semver-minor，API 兼容；项目仅使用 `axios.create/request/interceptors` 等稳定 API；
4. 合并后由 Dependabot 继续跟进 react-router-dom、vite、uuid、eslint 的 patch/minor 升级。

**不暂缓**的理由：该升级同时消除唯一 critical（form-data）与一个直接 high（axios），
lockfile 变更可控（72 行），构建/lint 均通过，未引入新告警。

## 6. 风险与限制

- `package-lock.json` 的 `resolved` 使用 npmmirror 地址，与主干一致；GitHub Runner 可访问但可能较慢。
- 演练在 Windows 本机执行，CI 在 Ubuntu 上运行；`fsevents` 等平台包差异由 `npm ci` 自动处理（dry-run 已列出）。
- 未在主干创建分支、未修改主干依赖版本，符合契约“依赖升级演练只在独立克隆”的约束。

## 7. 证据文件（`evidence/deps/dependabot/`）

| 文件 | 内容 |
|---|---|
| `npm-audit-after.json` | 升级后官方 registry audit（22 条） |
| `npm-ls-after.log` | 升级后 axios/form-data 版本树 |
| `npm-ci-dryrun.log` | lockfile 一致性验证 |
| `npm-build.log` / `npm-lint.log` | 构建与 lint 原始输出（含耗时/退出码） |
| `package-json.diff` / `lockfile-relevant.diff` / `diff-stat.txt` / `git-log.txt` | PR diff 证据 |
| `../dependabot-install.log` | `npm install axios@1.21.1` 原始输出 |
