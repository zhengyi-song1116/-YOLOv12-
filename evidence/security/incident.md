# 安全事件报告：DeepSeek API Key 进入 git 历史（t18 处置）

- 事件编号：SEC-2026-11-29-01
- 处置成员：build
- 处置时间：2026-11-29 18:28–18:35（Asia/Shanghai）
- 授权：队长在 M3 完成后授权执行 git 历史重写（本任务 t18）
- 敏感值：**本文件不记录、不复述任何 Key 片段**；仅以“真实 DeepSeek API Key”指代

## 1. 事件

- 发现途径：M3 最终只读校验 `scripts/verify.ps1` 的密钥扫描项失败（41/42）。
- 泄漏文件：`evidence/test/logs/pytest-full-root.log`（pytest 报错回显了输入值）。
- 泄漏位置：该文件第 79、128 行；文件在泄漏提交（subject：`feat(backend): 知识库、风险评分与处置建议领域模型及 API`；旧哈希见 `commits-before.txt`）中被提交。
- 性质：真实、当时有效的 `DEEPSEEK_API_KEY`（与仓库根 `.env` 一致），不是测试占位符。
- 影响范围：
  - 本地 git 历史（所有 clone 该仓库的人可见）；
  - 仓库无 remote，未推送至公开托管；
  - M3 构建产物 `dist/yolopest-1.0.0.zip` 排除 `evidence/`，**构建包不含该文件**；
  - `backend/.env.development` 与根 `.env` 仍在本地磁盘（gitignored，未入库），需轮换后更新。

## 2. 处置步骤与结果

| 步骤 | 动作 | 结果 |
|---|---|---|
| 1 | 工作区脱敏（M3，已获授权） | `evidence/test/logs/pytest-full-root.log` 2 处、`evidence/build/logs/m3-verify.log` 4 处替换为 `sk-***REDACTED***`；全仓扫描 0 命中 |
| 2 | 提交 M3 遗留（队长执行） | M3 的 deps/build 两个提交（旧哈希见 `commits-before.txt`）；重写后对应 `e450890`、`28b6fff` |
| 3 | 工具 | 安装 `git-filter-repo 2.47.0`（pip，`D:\anaconda\envs\yolov12`） |
| 4 | 替换规则 | `regex:sk-[A-Za-z0-9]{20,}==>sk-***REDACTED***`（`replacements.txt`，仅正则，无真实值） |
| 5 | 历史重写 | `git filter-repo --force --replace-text replacements.txt`：解析 **21** 个提交，**13** 个提交被重写（8 个早期提交哈希不变）；旧 HEAD 见 `commits-before.txt` → 新 HEAD **`28b6fff…`** |
| 6 | 清理旧对象 | 删除 `.git/filter-repo/`、`git reflog expire --expire=now --all`、`git gc --prune=now`；`git fsck --unreachable` = **0** |
| 7 | 全历史扫描 | 810 个可达 blob（22,041,161 B）+ 所有 commit message + 工作区：密钥模式 **0 命中**（`verify-redaction.log`） |
| 8 | 提交号同步 | 13 个变更提交的 7/8/9/10/12/40 位哈希在 evidence/docs/report/README/CHANGELOG 中替换：**14 个文件、46 处**（`hash-sync.log`） |
| 9 | 只读校验 | `scripts/verify.ps1` **42/42 通过，exit 0** |

## 3. 映射与证据

| 文件 | 内容 |
|---|---|
| `evidence/security/commits-before.txt` | 重写前 21 个提交（`git log --all`，旧哈希与 subject） |
| `evidence/security/commits-after.txt` | 重写后 21 个提交（新哈希与 subject） |
| `evidence/security/commit-map.txt` | git-filter-repo 原始 `commit-map` |
| `evidence/security/commit-map.json` | 按 subject 的 old→new 映射（含 7 位短哈希、changed 标记） |
| `evidence/security/replacements.txt` | 脱敏正则（不含真实值） |
| `evidence/security/filter-repo.log` | filter-repo 运行输出 |
| `evidence/security/verify-redaction.log` | 全 refs blob/commit/工作区扫描结果（0 命中） |
| `evidence/security/hash-sync.log` | 提交号同步明细（文件/次数） |
| `evidence/security/scan_history.py` | 历史扫描脚本（可复跑） |
| `evidence/security/sync_hashes.py` | 提交号同步脚本（可复跑） |

- 13 个变更提交的旧 → 新短哈希与 subject 对照见 `evidence/security/commit-map.json`（审计用，保留旧哈希）；
  证据/文档中的旧哈希已全部替换为新哈希（`hash-sync.log`）。
- 未变化提交：`03d3344`、`152762d` 等 8 个（早于泄漏 blob 的提交，哈希保持）。

## 4. 验证

1. `git fsck --unreachable --no-reflogs` → 0（旧对象已清理）。
2. `evidence/security/scan_history.py` → blob 0 命中、commit message 0 命中、工作区 0 命中（排除本地 gitignored `.env*`）。
3. `scripts/verify.ps1` → 42/42。
4. 工作区 `git status` clean（安全提交后）。

## 5. 轮换与后续建议

1. **立即轮换该 DeepSeek API Key**（即使历史已清理，旧值仍应视为已泄露）；
2. 轮换后更新本地 `.env` / `backend/.env.development`（gitignored，不提交），并验证 LLM 链路；
3. 检查 DeepSeek 控制台用量/账单是否异常；
4. 任何曾 clone 旧历史的副本（如本地备份、其他机器）需删除或重新 clone；
5. 团队约定：evidence/test 日志生成后先脱敏再提交；`verify.ps1` 已内置输出掩码；
6. 如需公开发布仓库，确认发布包不含 `evidence/` 与历史备份（当前 `dist` 包已排除）。

## 6. 遗留风险

- 本地未跟踪的 `backend/.env.development`、根 `.env` 仍含真实 Key（按设计保留，轮换后更新）；
- 独立演练克隆 `D:\dsstudy\_dependabot_pr` 为其独立 git 仓库（快照，不含本泄漏文件，且未纳入本次重写范围）；
- 旧提交哈希仍会出现在 `commits-before.txt`、`commit-map.*`（用于审计映射），这是预期且必要的；
- 本事件报告与日志均不含真实 Key。
