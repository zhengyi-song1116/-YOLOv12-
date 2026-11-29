# 构建系统比较：npm vs pnpm（M2）

- 执行成员：build
- 实测时间：2026-11-29
- 项目：`D:\dsstudy\yolopest\frontend`（React 18 + Vite 6 + TypeScript 5.7 + antd 5）
- 结论先行：**本项目继续使用 npm 10.9.4**；pnpm 在本机（DSH runtime）可用，但迁移收益不足以抵消 lockfile/CI 改造成本。

## 1. 版本与环境

| 工具 | 版本 | 路径/说明 |
|---|---|---|
| Node.js | v22.22.1 | `D:\nodejs\node.exe` |
| npm | **10.9.4** | `D:\nodejs\npm.cmd` |
| pnpm | **11.28.5** | `C:\Users\songyinghao\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\pnpm\bin\pnpm.cjs`（用 node 运行） |
| pnpm registry | `https://registry.npmjs.org/` | `pnpm config get registry` 实测 |
| 项目 registry | `https://registry.npmmirror.com/` | `frontend/.npmrc`，lockfile 的 `resolved` 均为该源 |

## 2. 本项目实测数据（npm）

| 指标 | 实测值 | 说明 |
|---|---|---|
| `node_modules` 体积 / 文件数 | **198.9 MB / 31,322 个文件** | M2 时点；基线 M1 为 198.9 MB / 31,755 文件（含缓存差异） |
| 依赖树规模 | 1386 节点 / 542 唯一包 / 25 直接 / 517 传递 / 深度 9 | `npm ls --all --json`，1.52 s |
| `npm ls --all --json` | 1.52 s | 生成 209 KB JSON |
| `npm ci --dry-run` | **1.27 s** | lockfile 一致性校验，退出码 0 |
| 单包增量安装（axios 1.21.1） | **3.05 s** | 已存在 node_modules，`added 2 / changed 5` |
| `npm run build`（tsc + vite） | **25.06 s**（主仓库 compile 阶段） | vite 内部 19.50 s，3963 模块 |
| `npm run build`（独立克隆、冷缓存） | **31.40 s** | vite 内部 24.32 s，3972 模块 |
| `npm run lint` | **5.16 s** | 独立克隆，退出码 0 |
| 基线（修复前）`npm run build` | 4.51 s（失败） | tsc 7 个既有错误，用于对照 |

> npm 的耗时瓶颈主要在 Rollup/Vite 打包（19–24 s）与 TypeScript 项目引用编译，安装本身不是瓶颈
> （全量 `npm ci` 未重跑，以免破坏既有 `node_modules`；`--dry-run` 已校验 lockfile 一致性）。

## 3. 维度对比

| 维度 | npm | pnpm | 本项目影响 |
|---|---|---|---|
| 依赖存储 | 每个项目实体 `node_modules`（默认 hoist） | 全局内容寻址 store + 硬链接，项目内 symlink | pnpm 可显著省磁盘（同类项目通常 −30%~−50%） |
| 安装并行度 | 较保守（npm 7+ 有改进） | 高并发、增量强 | 大依赖树时 pnpm 更快；本项目 200 MB 规模差异有限 |
| 锁文件 | `package-lock.json`（v3） | `pnpm-lock.yaml` | 迁移需重建锁文件并重跑 CI |
| 幽灵依赖 | hoist 允许访问未声明依赖 | 严格隔离，禁止幽灵依赖 | pnpm 更安全，但可能暴露本项目隐式依赖 |
| monorepo/workspace | workspaces（基础） | workspace 协议更强（`workspace:*`、filter） | 本项目单包，无收益 |
| 配置复杂度 | 低（`.npmrc` 即可） | 中（store 位置、hoist 规则、peer 处理） | 需新增 `.npmrc`/CI 缓存配置 |
| 生态兼容 | 最广 | 广，但个别 postinstall/原生包需 `onlyBuiltDependencies` 白名单 | 本项目含 esbuild/rollup 原生包，pnpm 需额外白名单 |
| 学习成本 | 低（团队已熟练） | 中（symlink/store/严格模式概念） | 课程项目周期短，迁移成本不划算 |
| CI 支持 | `setup-node cache: npm` 开箱即用 | 需 `pnpm/action-setup` + store 缓存 | 现有 `ci.yml` 零改动 |
| 本机可用性 | 已装 | DSH runtime 自带 11.28.5，但未加入 PATH | pnpm 需用 `node pnpm.cjs` 调用 |

## 4. 结论与建议

1. **继续使用 npm**：项目已有 `package-lock.json`（1,000+ 解析项）、CI 与文档均围绕 npm；
   M2 明确“不得新增/升级运行时依赖”，迁移 pnpm 会同时改变锁文件与安装语义，收益不足以覆盖风险。
2. 若未来迁移 pnpm（例如依赖继续膨胀、CI 安装时间成为瓶颈），建议步骤：
   - 在独立克隆执行 `pnpm import` 生成 `pnpm-lock.yaml`，对比依赖树差异；
   - 在 CI 增加 `pnpm/action-setup` 与 store 缓存，先以非阻塞 job 观察 2 周；
   - 处理原生包白名单（esbuild、@rollup/*、@esbuild/*）与 hoist 兼容问题；
   - 保留 `package-lock.json` 一个发布周期以便回滚。
3. 报告可直接引用：npm 实测构建 25.06 s（主仓库）/ 31.40 s（独立克隆）、node_modules 198.9 MB、
   依赖树 1386 节点；pnpm 版本 11.28.5（未在本项目落地）。

## 5. 证据

- `evidence/build/logs/pnpm-version.log`：pnpm 版本与 registry。
- `evidence/build/logs/build-20261129-170938.log`：compile 阶段（npm run build 25.06 s）。
- `evidence/deps/dependabot/npm-build.log`：独立克隆构建 31.40 s。
- `evidence/build/baseline.md`：M1 npm 基线（失败 4.51 s）。
- `evidence/deps/npm-tree.json`：依赖树规模。
