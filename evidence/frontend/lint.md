# 前端 Lint 证据（F1）

- 采集时间：2026-11-29 17:18（Asia/Shanghai）
- 采集人：frontend
- 执行目录：`D:\dsstudy\yolopest\frontend`
- 环境：Node v22.22.1、npm 10.9.4、ESLint 9.x（`eslint.config.js`，typescript-eslint recommended）

## 1. 命令与结果

| 命令 | 退出码 | 耗时 | 原始日志 |
|---|---|---|---|
| `cd frontend; npm run lint` | **0** | **2,657 ms** | `evidence/frontend/logs/lint-20261129-171800.log` |

`npm run lint` 即 `eslint .`。最终输出为空（0 error / 0 warning），日志内容：

```
> frontend-vite@0.0.0 lint
> eslint .

（无诊断输出）
```

## 2. 基线缺陷修复

基线 `npm run lint` 为 exit 1（4.42 s，1 个错误，见 `evidence/build/baseline.md`）：

```
D:\dsstudy\yolopest\frontend\src\pages\admin\AuditLogs.tsx
  6:38  error  Unexpected any. Specify a different type  @typescript-eslint/no-explicit-any
```

修复方式（不改变业务行为）：在 `AuditLogs.tsx` 中新增 `AuditLogItem` 接口，把 `useState<any[]>` 改为 `useState<AuditLogItem[]>`，并把 `listAuditLogs` 返回值按 `{ items?: AuditLogItem[] }` 做类型收窄。未使用 `any`、`@ts-ignore`、`@ts-expect-error` 或新增 `eslint-disable`。

## 3. 新增代码的质量约束核查

- 新增文件（risk/knowledge/workorder 页面、组件、服务、类型）无 `any`、无 `@ts-ignore`、无 `eslint-disable`；
- 全仓 grep `(:\s*any\b|as any|@ts-ignore|@ts-expect-error|eslint-disable)` 仅命中 `components/layout/AppLayout/AppLayout.tsx:22` 一行**既有**注释（`react-hooks/exhaustive-deps`，非本次新增）；
- 为消除 `react-refresh/only-export-components` 告警，风险等级标签/颜色等共享常量收敛到 `types/risk.ts`，组件文件只导出组件（或类型）。

## 4. 复现方式

```powershell
cd D:\dsstudy\yolopest\frontend
npm run lint   # 期望 exit 0，无输出
```
