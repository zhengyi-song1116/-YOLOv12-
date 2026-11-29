# 前端构建证据（F1：风险预警、知识库、工单中心与区域看板）

- 采集时间：2026-11-29 17:13–17:18（Asia/Shanghai）
- 采集人：frontend
- 仓库：`D:\dsstudy\yolopest`，执行目录 `frontend`
- 环境：Node v22.22.1、npm 10.9.4、Vite 6.2.1、TypeScript 5.7.x、terser 5.39.0（均为 `node_modules` 已安装依赖，未新增运行时依赖）

## 1. 命令与结果

| # | 命令 | 退出码 | 耗时 | 原始日志 |
|---|---|---|---|---|
| 1 | `cd frontend; npm run build`（最终验证） | **0** | **22,755 ms** | `evidence/frontend/logs/build-20261129-171737.log` |
| 2 | `cd frontend; npx tsc -b`（单独类型检查） | **0** | **4,750 ms** | `evidence/frontend/logs/tsc-20261129-171802.log` |
| 3 | `cd frontend; npm run lint` | **0** | **2,657 ms** | `evidence/frontend/logs/lint-20261129-171800.log` |

`npm run build` 的脚本为 `tsc -b && vite build`，退出码 0 说明类型检查与打包均通过。

同日多次 `npm run build` 结果（全部退出码 0，证明可重复；总耗时区间 22.8–25.5 s）：

| 次序 | 总耗时 | Vite 自报 | 日志 |
|---|---|---|---|
| 1 | 23,548 ms | 18.04 s | 本目录 logs 内构建日志 |
| 2 | 24,905 ms | 19.68 s | 本目录 logs 内构建日志 |
| 3 | 24,234 ms | 18.13 s | `build-20261129-171651.log` |
| 4 | **22,755 ms** | **17.83 s** | `build-20261129-171737.log`（最终） |

> 总耗时包含 npm 启动、`tsc -b` 全量类型检查与 Vite 打包。

## 2. 产物清单（`frontend/dist`，最终一次构建）

| 文件 | 字节数 | gzip（Vite 报告） |
|---|---|---|
| `dist/index.html` | 499 | 0.34 kB |
| `dist/assets/index-CJGHXQ85.js` | 2,096,285 | 617.04 kB |
| `dist/assets/index-DY4VYkuV.css` | 2,673 | 1.12 kB |
| `dist/favicon.ico` | 45,859 | - |
| `dist/vite.svg` | 1,497 | - |
| **合计** | **2,146,813** | - |

`dist` 已被 `frontend/.gitignore` 第 11 行忽略（`git check-ignore` 验证），不进入版本库。

## 3. 告警摘要

1. **Chunk 体积告警（非致命）**：`(!) Some chunks are larger than 500 kB after minification`，主 JS 2,096.29 kB（gzip 617.04 kB）。原因是本项目沿用 antd + recharts + react-markdown 单入口打包，未做路由级 code-splitting；本次任务不调整打包策略，仅记录事实。
2. **PowerShell 假性报错**：构建日志中 `node.exe : ... NativeCommandError` 是 PowerShell 把 Vite 写入 stderr 的 chunk 体积告警包装成错误记录，命令实际退出码为 0（日志头部记录 `exit code: 0`）。
3. **TypeScript 错误 0 个**：`tsc -b` 输出为空，日志见 `tsc-20261129-171802.log`。

## 4. 关键配置变更（`frontend/vite.config.ts`）

```ts
build: {
    outDir: 'dist',
    sourcemap: false,   // 关闭 sourcemap，减小产物
    target: 'esnext',   // 规避宿主机 esbuild 删除 >1MB 临时文件失败
    minify: 'terser',   // esbuild 压缩路径在该宿主机上会触发 Access is denied
    terserOptions: { format: { comments: false } },
},
```

原因（来自 M1 基线实测，见 `evidence/build/baseline.md`）：宿主机 esbuild 0.25.1 在 `vite build` 压缩阶段无法删除 >1MB 的输入临时文件，报 `Access is denied`；默认 `npm run build` 失败。改用 `target: 'esnext' + minify: 'terser'` 后构建稳定通过；`sourcemap: false` 同时把产物从含 sourcemap 的 21 MB 缩减到 2.05 MB。

## 5. 既有（基线）TypeScript 错误修复清单

基线 `npm run build` 为 exit 2（4.51 s，7 个错误，见 `evidence/build/baseline.md` / `evidence/build/logs/`）。本次按“不改变业务行为”原则修复：

| 基线错误 | 修复方式 |
|---|---|
| `BatchResultDisplay.tsx(4,53) TS2307`：找不到 `../../types` | 导入路径改为 `../../../types` |
| `BatchResultDisplay.tsx(97,63)(97,69) TS7006`：隐式 any | 修正类型后由 `BatchFileResult.predictions: DetectionItem[]` 提供显式类型 |
| `ResultDisplay.tsx(4,28) TS2307`：找不到 `../../types` | 导入路径改为 `../../../types` |
| `ResultDisplay.tsx(54,50)(54,56) TS7006`：隐式 any | 同上，`PestResult.results: DetectionItem[]` 提供显式类型 |
| `useVideoUpload.ts(67,29) TS2353`：`results` 不在历史记录类型中 | `HistoryRecord.result` 增加 `results?: VideoDetectionFrame[]`，`VideoDetectionFrame` 移至 `types/detection.ts` 由 `types/index.ts` 统一导出，避免循环依赖 |

配套类型修正（均为修复基线缺陷所必需）：

- `types/index.ts`：`PestResult` 增加接口实际返回的 `results?: DetectionItem[]`；`BatchFileResult`/`BatchProcessResult` 统一使用 `DetectionItem[]` 并补 `time_cost`；
- `ResultDisplay.tsx` / `BatchResultDisplay.tsx`：`bbox` 改为可选访问，缺坐标时不再渲染“位置”行；
- `hooks/useMultipleImageUpload.ts`：把后端 `bbox:{x1,y1,x2,y2}` 转为历史记录要求的 `[x1,y1,x2,y2]` 元组；
- `pages/admin/AuditLogs.tsx`：用 `AuditLogItem` 接口替换 `any[]`（同时消除 lint 错误）。

未使用 `any`、`@ts-ignore`、`@ts-expect-error` 敷衍修复（全仓 grep 仅命中 `AppLayout.tsx` 中一行既有 `eslint-disable-next-line react-hooks/exhaustive-deps`，非本次新增）。

## 6. 依赖变更（无新增运行时依赖）

- `frontend/package.json`：devDependencies 新增 `"terser": "5.39.0"`（`node_modules/terser` 已存在该版本）。
- `frontend/package-lock.json`：由 `npm install --package-lock-only --no-audit --no-fund` 同步，diff 为 17 行（根依赖新增 terser + 移除 terser 及其传递依赖的 `optional/peer` 标记），未升级任何既有依赖。
- 未新增任何 dependencies（运行时依赖）。

## 7. 复现方式

```powershell
cd D:\dsstudy\yolopest\frontend
npm run build   # 期望 exit 0
npx tsc -b      # 期望 exit 0，无输出
npm run lint    # 期望 exit 0
```

如需复核 lockfile 与 package.json 一致：`npm install --package-lock-only --no-audit --no-fund`（只同步 lockfile，不改 node_modules）。
