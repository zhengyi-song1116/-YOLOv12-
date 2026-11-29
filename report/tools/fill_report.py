"""填写《第五章 综合实验报告》并在末尾追加 AI 对话记录截图附录。

- 输入：report/template/第五章 综合实验报告.docx、report/template.json、report/out/build-canonical.json（可选）
- 输出：report/out/第五章 综合实验报告（完成版）.docx
- 原则：只填 template.json 列出的待填单元格/答题空行；数字全部来自 evidence；不改模板题注与表格结构。
"""

from __future__ import annotations

import json
import re
from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from docx.text.paragraph import Paragraph

ROOT = Path(r"D:\dsstudy\yolopest")
TEMPLATE = ROOT / "report" / "template" / "第五章 综合实验报告.docx"
TJSON = ROOT / "report" / "template.json"
OUT_DIR = ROOT / "report" / "out"
OUT_DOCX = OUT_DIR / "第五章 综合实验报告（完成版）.docx"
SHOTS = ROOT / "evidence" / "screenshots"

# 构建数据：优先使用 report/out/build-canonical.json（生成前按最终证据写入），否则用 Q4 验收时点干净重建
DEFAULT_BUILD = {
    "point": "Q4 验收时点干净重建（2026-11-29 18:38）",
    "first": {"clean": "0.15 s", "compile": "27.72 s", "test": "57.39 s", "package": "2.42 s", "total": "87.72 s"},
    "incremental": {"clean": "—", "compile": "—", "test": "—", "package": "—", "total": "—"},
    "entries": 521,
    "bytes": "2,256,994 B",
    "zip": "2,256,994 B / 521 条目 / SHA256 2BE62535629511723AB057AC1B330596439B0FC3762BCE4A7DF0530BAAFC2106",
    "note": "最终态未单独做第二次计时，增量列标“—”；两次构建一致性见 final-build §0/§3 与 artifact-compare",
}

CELLS: dict[str, str] = {}

# ---------- 封面 ----------
CELLS.update({
    "T1.R0C1": "宋英豪",  # 姓名（template.json 把封面首行误判为表头，脚本单独处理）
    "T1.R1C1": "",        # 学号：按任务要求留空
    "T1.R3C1": "",        # 班级：留空
    "T1.R4C1": "",        # 指导教师：留空
    "T1.R5C1": "",        # 实验学期：留空
    "T1.R6C1": "",        # 实验日期：留空
    "T1.R7C1": "",        # 成绩：教师填写
})

# ---------- 表2 实验环境与工具 ----------
CELLS.update({
    "T3.R1C2": "CPU  AMD Ryzen 7 7735H（8 核 16 线程）　内存  15.2 GB",
    "T3.R2C1": "Windows 11 家庭版",
    "T3.R2C2": "10.0.26200（Windows 11 23H2 以上）",
    "T3.R2C3": "开发、构建与测试运行环境",
    "T3.R3C1": "Python / TypeScript",
    "T3.R3C2": "Python 3.11.17（conda 环境 yolov12）；TypeScript 5.7.3",
    "T3.R4C1": "Vite / npm / PowerShell",
    "T3.R4C2": "Vite 6.2.1；npm 10.9.4；PowerShell 5.1（scripts/build.ps1）",
    "T3.R5C2": "2.56.0.windows.4",
    "T3.R6C1": "pytest / pytest-cov",
    "T3.R6C2": "pytest 9.2.0；pytest-cov 7.1.0",
    "T3.R7C1": "pylint / flake8 / ESLint / tsc",
    "T3.R7C2": "pylint 3.3.4；flake8 7.0.0；ESLint 9.22.0；tsc 5.7.3",
    "T3.R8C2": "Dependabot（.github/dependabot.yml）；npm audit 10.9.4；pip-audit",
    "T3.R9C1": "GitHub Actions（ci.yml、docs.yml）",
    "T3.R9C2": "未在远端 Runner 触发（仓库无远端）；本地等价验证 exit 0",
    "T3.R10C1": "DeepSeek Harness（AgentTeams）",
    "T3.R10C2": "DSH 桌面端；DeepSeek deepseek-chat API 实测可用（2929.5 ms / 1008 tokens）",
    "T3.R11C1": "DSH 单会话盲审",
    "T3.R11C2": "仅输入 diff.patch（8 文件 / +1539 / −1）；无独立 PR 机器人",
    "T3.R12C1": "check_docs.py / Markdown / Mermaid",
    "T3.R12C2": "自研 check_docs.py（Python 3.11 标准库）；python-docx 1.2.0；Mermaid 文本图",
})

# ---------- 表4 AI 代码生成与人工修正 ----------
CELLS.update({
    "T5.R1C1": "按契约§4/§5实现知识库、风险预警、处置建议、工单闭环与API",
    "T5.R1C2": "27 条知识库 + 4 个领域模块 + 3 组 API + LLM 降级；96 passed/1 skipped，domain 92.88%",
    "T5.R1C3": "部分采纳",
    "T5.R1C4": "8 项修正：逻辑 3/边界 3/风格 1/安全 1（权限、角色投影、解析降级、输入校验等）",
    "T5.R2C1": "按Q3评审R1-R5修复关闭/指派/照片/错误码/预警状态并补测试",
    "T5.R2C2": "close 双层校验、assign 真实角色、照片原子+magic、异常类型映射、行锁+状态推导；Q3 复现 4 passed",
    "T5.R2C3": "部分采纳",
    "T5.R2C4": "9 项修正：逻辑 2/边界 3/风格 1/安全 3（含角色伪造、孤儿照片）",
    "T5.R3C1": "修复D1-D3：时间戳/进度索引、异常释放、fps守卫",
    "T5.R3C2": "8 passed 缺陷回归、122 passed/1 skipped、_process_video 54 行/CC6、真实 Redis E2E 通过",
    "T5.R3C3": "全采纳",
    "T5.R3C4": "6 项修正：逻辑 2/边界 2/风格 1/安全 1；否决“try/except 吞除零”",
    "T5.R4C3": "入库提交：af0e352",
    "T5.R4C4": "修改行数：8,198 行（删除 200 行；40 文件，净 +7,998）；三轮人工修正合计 23 项（逻辑7/边界8/风格3/安全5）",
})

# ---------- 表5 AI 代码解释核对 ----------
CELLS.update({
    "T6.R1C0": "Settings 从 .env 读取 MODEL_PATH/CONF_THRESH，load_dotenv 指向 backend/.env",
    "T6.R1C1": "backend/.env 不存在；根 .env 从未被 load_dotenv 加载；CWD=backend 时全走默认值，CWD=仓库根时 Settings() 抛 11 条 extra_forbidden",
    "T6.R1C2": "不准确",
    "T6.R1C3": "按框架惯例推断，未核对 dotenv 路径与 pydantic env_file 相对 CWD 的求值时机",
    "T6.R2C0": "detector 单例在首次调用时加载模型",
    "T6.R2C1": "detector = PestDetector() 在 import 期执行并加载 YOLO；实测 import 服务层 6.17 s，权重缺失则启动失败",
    "T6.R2C2": "不准确",
    "T6.R2C3": "未跟进模块级实例化副作用，按“懒加载更优”的常见做法假设",
    "T6.R3C0": "Redis value 为 JSON 字符串",
    "T6.R3C1": "实际为 repr(dict)，读取用 eval() 反序列化（4 处）；eval(bytes) 亦可执行任意表达式",
    "T6.R3C2": "不准确",
    "T6.R3C3": "忽略序列化实现与安全风险，按通用最佳实践臆测",
    "T6.R4C0": "上传入口为 POST /api/video/upload",
    "T6.R4C1": "实际为 POST /api/video/process-async；另有 status/result 两个 GET 端点",
    "T6.R4C2": "不准确",
    "T6.R4C3": "按 REST 命名习惯推断，未读 APIRouter 注册",
})

# ---------- 表6 缺陷定位与修复 ----------
CELLS.update({
    "T7.R1C2": "60fps 视频 timestamp 0/16/33（应 0/33/67），progress 末值 50%（应≈98）；test_defects D1-a/D1-b 修复前 failed",
    "T7.R1C3": "H1：int() 截断/浮点精度 + frame_interval 取整导致毫秒误差",
    "T7.R1C4": "probe_d1_d3.py 实测误差≤1 ms，偏差为系统性 2 倍 → H1 推翻；改设 H1' 索引语义混用",
    "T7.R1C5": "processed_index 被当作帧号；改用 frame_idx 计算 timestamp/progress；修复后 8 passed",
    "T7.R2C2": "真实 Redis+故障注入：release=0、cap/writer 仍 open、临时 0 B webm 残留；D2-b 缺 video_path 时状态卡 pending",
    "T7.R2C3": "H2：异常时状态未写 failed，前端卡 processing",
    "T7.R2C4": "读 Redis 状态=failed 正常；patch release 计数=0、句柄未关 → H2 推翻",
    "T7.R2C5": "release/清理移入 finally；loads/video_path 移入 try；release_calls=2、temp output false",
    "T7.R3C2": "fps=0/frame_count=0 时 compute_video_length、compute_progress、from_capture 均抛 ZeroDivisionError",
    "T7.R3C3": "H3：fps>=0 已覆盖 fps=0，最多 0 秒；空视频由 read 自然结束",
    "T7.R3C4": "FakeCapture 直接调用三函数均除零 → H3 推翻；守卫写反且缺 frame_count 守卫",
    "T7.R3C5": "fps>0、frame_count<=0→0、from_capture 归一化、writer.isOpened 校验",
})

# ---------- 表7 重构前后可维护性 ----------
CELLS.update({
    "T8.R1C1": "15",
    "T8.R1C2": "6",
    "T8.R1C3": "−60%；AST 近似（if/for/while/except/ifexp/comprehension/assert + BoolOp）",
    "T8.R2C1": "97",
    "T8.R2C2": "44",
    "T8.R2C3": "−55%；物理行 154→54",
    "T8.R3C1": "0",
    "T8.R3C2": "0",
    "T8.R3C3": "≥5 行连续块在两模块出现≥2 次；重构未引入复制",
    "T8.R4C1": "99.05%（104/105）；app 63.98%",
    "T8.R4C2": "99.19%（122/123）；app 69%（video 49%、pipeline 77%）",
    "T8.R4C3": "覆盖率按 pytest-cov 全量口径",
    "T8.R5C1": "2",
    "T8.R5C2": "4",
    "T8.R5C3": "依据：154 行/CC15 → 54 行/CC6，8 例缺陷回归；未评 5 分因同步推理仍阻塞事件循环",
})

# ---------- 表8 构建目标与耗时（数值由 build-canonical.json 覆盖） ----------
BUILD_CELL_KEYS = {
    "clean": ("T9.R1C1", "T9.R1C2"),
    "compile": ("T9.R2C1", "T9.R2C2", "T9.R2C3", "T9.R2C4"),
    "test": ("T9.R3C1", "T9.R3C2", "T9.R3C3", "T9.R3C4"),
    "package": ("T9.R4C1", "T9.R4C2", "T9.R4C3", "T9.R4C4"),
    "all": ("T9.R5C1", "T9.R5C2", "T9.R5C3", "T9.R5C4"),
}
BUILD_FIXED = {
    "clean": ("powershell -NoProfile -ExecutionPolicy Bypass -File scripts\\build.ps1 -Stage clean",),
    "compile": ("-Stage compile", "frontend/dist/（5 文件；主 JS 2,120.61 kB / gzip 624.84 kB）"),
    "test": ("-Stage test", "evidence/build/coverage-final.json（69%）"),
    "package": ("-Stage package", "dist/yolopest-1.0.0.zip"),
    "all": ("scripts\\build.ps1（clean→compile→test→package）", "dist/yolopest-1.0.0.zip"),
}

# ---------- 表9 构建系统比较 ----------
CELLS.update({
    "T10.R1C1": "lockfile 固定版本；tsc -b 增量编译；vite 每次全量打包 17.8–24.3 s",
    "T10.R1C2": "全局内容寻址 store + 硬链接；安装并发高，构建同样走 vite",
    "T10.R1C3": "本项目安装不是瓶颈，增量收益有限",
    "T10.R2C1": "安装并发保守；vite/rollup 单进程",
    "T10.R2C2": "安装并发高；无分布式构建",
    "T10.R2C3": "单包约 200 MB，规模差异小",
    "T10.R3C1": "生态最广；CI setup-node cache:npm 开箱即用",
    "T10.R3C2": "生态广；esbuild/rollup 原生包需 onlyBuiltDependencies 白名单",
    "T10.R3C3": "迁移 pnpm 需额外白名单与缓存配置",
    "T10.R4C1": ".npmrc + package-lock.json（v3）",
    "T10.R4C2": "pnpm-lock.yaml + store/hoist 配置",
    "T10.R4C3": "迁移需重建锁文件与 CI",
    "T10.R5C1": "低（团队已熟练，脚本与文档均围绕 npm）",
    "T10.R5C2": "中（symlink/store/严格模式）",
    "T10.R5C3": "课程周期短，迁移成本不划算",
    "T10.R6C1": "单包、小团队、CI 简单：npm",
    "T10.R6C2": "多包/大仓、追求磁盘与安装效率：pnpm",
    "T10.R6C3": "结论：继续 npm 10.9.4；pnpm 11.28.5 仅在独立克隆评估",
})

# ---------- 表10 依赖清单与风险处置 ----------
CELLS.update({
    "T11.R1C0": "axios",
    "T11.R1C1": "1.21.1",
    "T11.R1C3": "MIT",
    "T11.R1C4": "升级前 high：GHSA-4hjh-wcwx-xvwj 等 15 条；1.21.1 已消除",
    "T11.R1C5": "升级（1.8.2→1.21.1）：lock 变更 72 行、build/lint 通过、critical 归零；已合并 e450890",
    "T11.R2C0": "form-data",
    "T11.R2C1": "4.0.6",
    "T11.R2C3": "MIT",
    "T11.R2C4": "GHSA-fjxv-7rqg-78g4、GHSA-hmw2-7cc7-3qxx（critical，已消除）",
    "T11.R2C5": "随 axios 升级 4.0.2→4.0.6，消除唯一 critical",
    "T11.R3C0": "brace-expansion",
    "T11.R3C1": "1.1.11 / 2.0.1",
    "T11.R3C3": "MIT",
    "T11.R3C4": "GHSA-v6h2-p8h4-qcjw 等 9 条（high）",
    "T11.R3C5": "暂缓：无直接引入路径，随 eslint/minimatch 升级；Dependabot patch 分组跟进",
    "T11.R4C0": "vite",
    "T11.R4C1": "6.2.1",
    "T11.R4C3": "MIT",
    "T11.R4C4": "GHSA-x574-m823-4x7w 等 17 条（high，<=6.4.3）",
    "T11.R4C5": "暂缓：升级需重跑构建与全量回归；critical=0 门禁通过，登记跟进",
})

# ---------- 表11 依赖自动更新 ----------
CELLS.update({
    "T12.R1C1": "npm：/frontend；pip：/backend",
    "T12.R1C2": "前后端分别扫描，覆盖 package-lock.json 与 requirements",
    "T12.R2C1": "weekly（周一 09:00 / 09:30，Asia/Shanghai）",
    "T12.R2C2": "课程周期短，周检可及时跟进安全公告",
    "T12.R3C1": "open-pull-requests-limit: 5；patch 分组 npm-patch / pip-patch",
    "T12.R3C2": "限制 PR 噪音，补丁级合并减少评审次数",
    "T12.R4C1": "semver-major 全部忽略，由人工评估",
    "T12.R4C2": "避免主版本破坏兼容性",
    "T12.R5C1": "axios 1.8.2→1.21.1（form-data 4.0.2→4.0.6）；独立克隆分支 aaa0b4f，npm audit 25→22（critical 1→0），build/lint 通过",
    "T12.R5C2": "已合并（e450890）；仓库无 GitHub PR 对象，以本地分支与 evidence 替代",
})

# ---------- 表12 读者类型 ----------
CELLS.update({
    "T13.R1C1": "怎么启动？传图后如何进入风险预警？没有 DeepSeek Key 能用吗？为何 24 小时内复查？",
    "T13.R1C2": "README 快速开始/角色说明/FAQ、API §7 端到端示例、DEPLOYMENT §2",
    "T13.R1C3": "入门；README 5–10 分钟读完，单条 FAQ ≤120 字",
    "T13.R1C4": "修订前仅覆盖检测、环境版本过旧；已补离线降级与角色说明；仍无图文/视频教程",
    "T13.R2C1": "代码如何分层？98 分怎么算？6 部分/5 分支在哪？错误码？改完怎么验？",
    "T13.R2C2": "ARCHITECTURE、API、ADR-001/002、BUILD、ENVIRONMENT",
    "T13.R2C3": "进阶；ARCHITECTURE 348 行、API 545 行、ADR 96/112 行",
    "T13.R2C4": "原无架构/API/ADR；已补齐；仍无逐函数站点与 CONTRIBUTING",
    "T13.R3C1": "版本？建表？环境变量？起不来怎么查？LLM 401 会影响评估吗？",
    "T13.R3C2": "DEPLOYMENT、ENVIRONMENT、BUILD、README 配置表",
    "T13.R3C3": "操作型；DEPLOYMENT 181 行，命令可直接复制",
    "T13.R3C4": "原版本错误、无 env 表/排障；已补齐；Docker 未验证、无 systemd/Nginx 样例",
})

# ---------- 表13 文档即代码 ----------
CELLS.update({
    "T14.R1C1": "已落地",
    "T14.R1C2": "README、docs/**、CHANGELOG 与 VERSION=1.0.0 同仓；DESIGN_CONTRACT 为唯一事实源",
    "T14.R1C3": "—",
    "T14.R2C1": "部分落地",
    "T14.R2C2": "同工作区同变更集提交；docs.yml 已配置 pull_request 触发",
    "T14.R2C3": "仓库无 GitHub 远端，无法实际建 PR；接入后设为 required check",
    "T14.R3C1": "部分落地",
    "T14.R3C2": "FastAPI 自动生成 /docs 与 /openapi.json；API.md 为 AI 初稿+人工逐项核验",
    "T14.R3C3": "未引入 Sphinx/pdoc；改用 OpenAPI 与文档字段自动 diff",
    "T14.R4C1": "已落地",
    "T14.R4C2": "check_docs.py + .github/workflows/docs.yml；16 文件/50 链接/193 标题/44 代码块/2 workflow/0 错误",
    "T14.R4C3": "—",
    "T14.R5C1": "部分落地",
    "T14.R5C2": "json 代码块由脚本 json.loads 解析；风险样例由真实 domain 生成并被测试断言",
    "T14.R5C3": "curl 未端到端执行（需 DB/模型/账号）；用 TestClient 等价覆盖",
})

# ---------- 表14 AI 文档一致性 ----------
CELLS.update({
    "T15.R1C1": "5",
    "T15.R1C2": "3",
    "T15.R1C3": "60.00%",
    "T15.R1C4": "file 与 files、assign 漏 assignee_role/name、列表漏 limit（P1–P4）",
    "T15.R2C1": "8",
    "T15.R2C2": "5",
    "T15.R2C3": "62.50%",
    "T15.R2C4": "漏 assessment、risk_thresholds 位置、stats 字段、越权 403、confidence 行为（R1–R5/E1/E2）",
    "T15.R3C1": "3",
    "T15.R3C2": "2",
    "T15.R3C3": "66.67%",
    "T15.R3C4": "high/76 实为 severe/98；effectiveness 写成 effective（S1/S2）",
    "T15.R4C1": "4",
    "T15.R4C2": "3",
    "T15.R4C3": "75.00%",
    "T15.R4C4": "分支优先级颠倒、关闭权限仅被指派人、预警状态推导（B1/B3/B4）",
    "T15.R5C1": "20",
    "T15.R5C2": "13",
    "T15.R5C3": "65.00%",
    "T15.R5C4": "13/20；初查 12/20=60%，B4 冻结后复核新增 1 条；13 条修正复核 13/13",
})

# ---------- 表15 审查流程 ----------
CELLS.update({
    "T16.R1C2": "8 files/+1539/−1，单一目的（工单闭环 API），head 36da9d5 对 base f83ce45，可独立回滚",
    "T16.R2C2": "作者仅一行提交信息；QA 依 diff 与契约重建 pr-description.md（背景/改动/影响面/测试/风险）",
    "T16.R3C2": "17:21 开始、17:35 出首轮意见（约 14 分钟，满足 24 小时）",
    "T16.R4C2": "先看分层与状态机影响面，再按 22 项检查单逐文件核对，最后核测试与文档一致性",
    "T16.R5C2": "阻断 1（R1）、严重 1（R2）、建议 3（R3–R5）；检查单 C1–C22 另记",
    "T16.R6C2": "B4 修复后 Q4 复审：R1–R5 全关闭；复现 4 passed、工单 31 passed；未关闭 0",
})

# ---------- 表16 审查意见 ----------
CELLS.update({
    "T17.R1C1": "work_orders.py:394-418；domain/work_order.py:208-226",
    "T17.R1C2": "close 未校验被指派人，且不要求处置后照片",
    "T17.R1C3": "阻断",
    "T17.R1C4": "任一 operator 可关闭他人工单并写效果；无照片也能关闭，闭环证据与完成率失真",
    "T17.R1C5": "已修复",
    "T17.R2C1": "api/work_orders.py:296-298",
    "T17.R2C2": "assign 信任客户端 assignee_role，可把 user 伪装 operator",
    "T17.R2C3": "严重",
    "T17.R2C4": "权限提升 + 统计数据失真；被指派用户可写复核/照片",
    "T17.R2C5": "已修复",
    "T17.R3C1": "api/work_orders.py:345-391",
    "T17.R3C2": "照片先落盘后入库、无数量上限、仅扩展名校验",
    "T17.R3C3": "建议",
    "T17.R3C4": "多文件第二个失败留孤儿文件；磁盘/内存可放大；伪装图片可上传",
    "T17.R3C5": "已修复",
    "T17.R4C1": "api/work_orders.py:48-57",
    "T17.R4C2": "HTTP 状态码依赖中文消息子串",
    "T17.R4C3": "建议",
    "T17.R4C4": "契约随文案漂移，前端/测试断言易碎",
    "T17.R4C5": "已修复",
    "T17.R5C1": "api/work_orders.py:222,412-418,435-441",
    "T17.R5C2": "预警状态无条件回写，多工单/并发互相覆盖",
    "T17.R5C3": "建议",
    "T17.R5C4": "预警状态与工单事实不一致；并发关闭丢审计",
    "T17.R5C5": "已修复",
})

# ---------- 表17 三方对比 ----------
CELLS.update({
    "T18.R1C1": "5",
    "T18.R1C2": "2",
    "T18.R1C3": "0",
    "T18.R1C4": "R1 关闭越权与无照片关闭（复现 200）",
    "T18.R2C1": "143（可操作 5）",
    "T18.R2C2": "0",
    "T18.R2C3": "约 40（F401×7、E1102×1 等）",
    "T18.R2C4": "pylint unused-argument 'actor' 指向 R1",
    "T18.R3C1": "9",
    "T18.R3C2": "3",
    "T18.R3C3": "2",
    "T18.R3C4": "AI-3 角色伪造、AI-4 照片非原子",
    "T18.R4C4": "重合度：62.5%（人工↔AI）；人工↔静态 11.1%、AI↔静态 10.0%、三方 9.1%",
})

# ---------- 表18 任务完成汇总 ----------
CELLS.update({
    "T19.R1C2": "覆盖率 69%；复杂度 15 → 6",
    "T19.R1C3": "f83ce45 / af0e352",
    "T19.R1C4": "完成",
    "T19.R2C2": "首次构建 87.72 s；依赖 542 个；漏洞 22 个（npm）",
    "T19.R2C3": "3b0c315 / 28b6fff",
    "T19.R2C4": "完成",
    "T19.R3C2": "文档 16 份；AI 校验错误率 65%",
    "T19.R3C3": "0526d29 / e928b8b",
    "T19.R3C4": "完成",
    "T19.R4C2": "意见 5 条；重合度 62.5%",
    "T19.R4C3": "e780911 / 36a167c",
    "T19.R4C4": "完成",
})

# ---------- 表19 小组分工 ----------
CELLS.update({
    "T20.R1C0": "宋英豪",
    "T20.R1C1": "",
    "T20.R1C2": "后端领域与架构、构建与依赖治理、集成",
    "T20.R1C3": "知识库/风险评分/处置卡/工单领域与 API；构建脚本与 CI；依赖治理；集成联调",
    "T20.R1C4": "50%",
    "T20.R2C0": "周任龙",
    "T20.R2C1": "",
    "T20.R2C2": "前端、文档、测试与评审",
    "T20.R2C3": "风险/知识库/工单/区域看板前端；README 与 API/架构/ADR 文档；测试执行与代码评审",
    "T20.R2C4": "50%",
})

# ---------- 表20 过程证据清单 ----------
CELLS.update({
    "T21.R1C3": "evidence/build/build-1~7*.log、final-build.md、reproducibility.md",
    "T21.R2C3": "evidence/acceptance/backend-tests.log、coverage-final.json（69%）",
    "T21.R3C3": "evidence/deps/report-data.md、npm-audit.json、pip-audit.json",
    "T21.R4C3": "evidence/deps/dependabot-pr.md、dependabot/（分支 aaa0b4f）",
    "T21.R5C3": "evidence/analysis/call-chain.md §5（Mermaid 调用链/时序/依赖图）",
    "T21.R6C3": "evidence/review/review-record.md、ai-review.md、comparison.md、diff.patch",
})

# ---------- 表22 AI 使用声明 ----------
CELLS.update({
    "T22.R1C1": "DeepSeek Harness AgentTeams（DSH 桌面端）+ DeepSeek deepseek-chat",
    "T22.R1C2": "知识库/风险/建议/工单领域与 API 初稿、测试与修复",
    "T22.R1C3": "约 70%",
    "T22.R1C4": "23 项人工修正（逻辑7/边界8/风格3/安全5）；逐行复核 + 122 测试回归",
    "T22.R2C1": "同上",
    "T22.R2C2": "视频检测调用链与模块职责解释",
    "T22.R2C3": "约 80%",
    "T22.R2C4": "22 项逐项对源码核对：4 相符/3 部分/12 不符/3 遗漏，偏差全部人工修正",
    "T22.R3C1": "同上",
    "T22.R3C2": "D1–D3 定位假设与修复建议",
    "T22.R3C3": "约 60%",
    "T22.R3C4": "H1/H2/H3 三组首轮假设均被探针证伪；人工改写假设后定位",
    "T22.R4C1": "同上",
    "T22.R4C2": "API 文档初稿、README/架构说明",
    "T22.R4C3": "约 75%",
    "T22.R4C4": "20 项抽查 13 错（65%）全部人工修正；13/13 复核",
    "T22.R5C1": "同上（单会话盲审）",
    "T22.R5C2": "工单闭环 PR 的 diff 审查",
    "T22.R5C3": "约 80%",
    "T22.R5C4": "AI 9 条中 7 有效/2 误报，均经人工复核；最终以人工 R1–R5 与复审为准",
})

INNOVATION = (
    "本次实验对象为 YoloPest 农作物害虫检测平台。在保留原有图像/视频检测能力的基础上，新增三个创新点："
    "①知识增强的虫情风险预警——以 27 条结构化知识库（覆盖模型 46 类标签）为阈值与权重来源，综合数量、置信度、"
    "近 7 天趋势、作物生育期与温湿度输出低/中/高/严重四级风险，并给出含具体数字的可解释原因（示例场景 46 头、"
    "阈值 22、2.1 倍、+158%，判定 severe/98）；②知识库处置建议——按 6 部分生成处置卡，覆盖 standard、"
    "low_confidence、kb_missing、multi_pest、sudden_rise 五类分支，DeepSeek 只在检索到的知识库内容内补充专家说明"
    "并标注来源，未配置 Key 或调用失败时自动降级为模板；③检测—处置—反馈闭环——预警可生成工单，经指派、现场复核、"
    "处置后照片、关闭与效果统计形成闭环，并按农户/操作员/农技专家/管理员四种角色投影可见内容。配套新增前端页面 "
    "/risk、/knowledge、/work-orders、/admin/risk 与 15 个 API 端点，全部行为由 122 个后端测试（含 40 个 API 用例）验证。"
)

IMPORTANCE = (
    "缺少文档的后果在本项目中可直接指认：README 修订前仍写 Python 3.8+/Node 18+，与实测 3.11.17/22.22.1 不符，"
    "按此搭建会直接失败；没有 docs/API.md 时，AI 初稿在 20 项抽查中错 13 项，其中“关闭工单仅被指派人”“file 与 files”"
    "“high/76 与 severe/98”都会让调用方返工；没有 DEPLOYMENT.md 的环境变量表，部署者不知道 backend/.env 才是配置入口，"
    "会把 Redis 指向不可用的 localhost:6379。"
)

Q = {
    "1": (
        "结论：AI 最不可靠的是边界与异常路径，其次是把跨模块约束当成局部规则。本项目三轮迭代共人工修正 23 项："
        "边界 8、逻辑 7、安全 5、风格 3；第 1 轮 8 项里边界与逻辑各 3 项（如 confidence 越界、count<0、阈值≤0、"
        "历史乱序与未来日期）。识别方式是先写可执行验收用例再逐行复核：D1 时间戳偏差靠 60fps 对照用例（期望 0/33/67，"
        "实际 0/16/33）暴露；R1 关闭越权靠复现脚本（非指派人关闭返回 200）暴露。修正一律先补失败用例再改代码，"
        "test_defects.py 由 6 failed 变 8 passed。下次同类功能会把“输入域、状态前置条件、权限归属、异常返回码”"
        "写成表格式约束并各给 2 个反例，要求逐条对应测试，而不是只描述功能。"
    ),
    "2": (
        "结论：处置顺序应按“可利用性×影响面÷升级成本”排序，而不是按告警数量。本项目 npm 初始 25 个漏洞"
        "（1 critical/16 high/5 moderate/3 low），其中 form-data（critical）是 axios 的传递依赖，axios 本身是直接 high；"
        "两者可由一次 axios 1.8.2→1.21.1 升级同时消除，故列为第一优先：实测安装 3.38 s、lockfile 变更 72 行、"
        "build/lint 通过、critical 归零，已合并（e450890）。对间接依赖且无法直接排除的（如 brace-expansion "
        "1.1.11/2.0.1 多版本），采取锁定主版本 + Dependabot patch 分组观察，不强行 overrides。vite、react-router-dom、"
        "uuid 属直接依赖但升级跨 minor/major，需全量回归，暂缓跟进；pip-audit 87 包中 8 个有漏洞、共 156 条，"
        "pillow/torch 升级影响推理环境，登记为接受风险并限制在受控网络运行。"
    ),
    "3": (
        "结论：主要阻力是流程与责任划分，不是工具链。本项目工具很轻：check_docs.py 一次检查 16 个 Markdown、50 个链接、"
        "193 个标题、44 个代码块、2 个 workflow，exit 0；真正的问题是文档与代码不同步——docs 与 backend B4 冻结之间，"
        "AI 文档初稿 20 项抽查错 13 项（65%），其中 3 处业务语义错误（关闭权限、分支优先级、预警状态）都是“代码已变、"
        "文档没跟”。若在 10 人团队推行，第一步不是写更多文档，而是把“改接口必须同 PR 改 API.md 与 CHANGELOG，"
        "并由 check_docs 在 CI 阻断”设为合并门槛；可检查的准入标准是：新增/修改端点是否在 API.md 出现、错误码是否列全、"
        "示例 JSON 能否被 json.loads、内部链接是否可解析。责任上指定模块文档 owner 与代码 owner 为同一人。"
    ),
    "4": (
        "结论：重合度低不等于工具无用，而说明发现能力互补。同一 PR（8 文件/+1539/−1）上，人工 5 条"
        "（1 blocker/1 high/3 medium）、AI 9 条（7 有效/2 误报）、静态 143 条原始告警（仅 1 条高价值信号）；"
        "人工↔AI 的 Jaccard 62.5%，人工↔静态 11.1%，AI↔静态 10.0%，三方共同命中仅 1 项（关闭归属 Q1）。"
        "AI 在“读 diff 即可判定”的契约违背上命中好（AI-1/2/3 与人工 R1/R2 一致），但缺仓库上下文导致 2 条误报；"
        "静态只能提示 unused actor 这类症状；人工独有 R5（多工单+并发覆盖）必须结合预警生命周期推演。"
        "分工规则：静态做门禁（flake8 120 列、eslint 0/0），AI 先审可见语义与契约，人工最后聚焦跨模块、并发、权限与可复现验证。"
    ),
    "5": (
        "结论：达到了“内容可复现”，未达到“字节可复现”。本项目最终干净重建为 {total}、{entries} 个条目、"
        "{bytes}；此前同源码连续两次构建解包后，除 BUILD-INFO.txt 的 built_at 与日志路径外，其余业务文件逐一一致，"
        "故压缩包整体 SHA 必然不同（已如实说明，未伪造一致）。他人执行失败最可能的三个原因：一是环境版本漂移"
        "（Python 3.11.17/Node 22.22.1/npm 10.9.4，脚本还硬编码 D:\\anaconda\\envs\\yolov12，可用 -PythonPath 覆盖但需先读文档）；"
        "二是外部服务未就绪（PostgreSQL 17.11 与 Redis 5.0.7 不通时 test 阶段必失败）；三是 PowerShell 执行策略拦截"
        "（须 -ExecutionPolicy Bypass）。工程上应固定版本与锁文件、用容器或 CI service 提供数据库、把执行策略与命令写进 README。"
    ),
}

S8 = (
    "本次实验把第 5 章四个主题串成一条链：AI 生成能力必须被测试与度量约束，构建与依赖决定这条链能否被别人复现，"
    "文档决定链上的语义能否传递，审查决定缺陷在合并前是否被拦住。最明显的收益来自“用数据约束 AI”而不是“让 AI 多写”："
    "领域层把风险评分做成确定性公式后，严重场景稳定输出 98 分，并给出 46 头/阈值 22/2.1 倍/+158%/分蘖期 1.2 的可核对原因；"
    "DeepSeek 仅补充 393 字专家说明（2929.5 ms、1008 tokens），无 Key 或异常时降级为 278 字模板，系统始终可用。"
    "第二个收益是自动化门禁：check_docs 一次检查 16 个文档/50 个链接/193 个标题，verify.ps1 42/42，"
    "build.ps1 七次全流程 exit 0。不足同样清楚：AI 文档初稿 20 项抽查错 13 项（65%）、AI 审查 9 条中 2 条误报，"
    "说明“生成”不能替代“核对”；构建只达到内容可复现，zip 因 BUILD-INFO 时间戳无法字节复现；CI 无远端未真实触发，"
    "Docker 未验证。下一步：把 API 文档改为 OpenAPI 自动 diff、把“接口变更同 PR 更新文档”设为 CI 门槛、"
    "用 SOURCE_DATE_EPOCH 实现字节级复现，并轮换已暴露的密钥；表 22 的生成占比也需从“约值”改为按行数统计的实测值。"
)

CALL_CHAIN = (
    "HTTP POST /api/video/process-async\n"
    "  -> api/video.py：读取上传、100MB 校验（超限 400）\n"
    "  -> services/video.py: create_task：redis.ping -> SET video_task:{id}（repr）-> LPUSH（无消费者）\n"
    "  -> asyncio.create_task(_process_video)\n"
    "       -> eval(bytes) 取 task_info -> status=processing\n"
    "       -> cv2.VideoCapture -> VideoWriter(*.webm)；frame_interval=max(1,int(fps/30))\n"
    "       -> 逐帧：命中采样帧 -> detector.predict -> parse_results（class/conf/bbox）\n"
    "       -> results.append({timestamp, frame_index, detections, annotated_frame})；每帧写进度\n"
    "       -> 成功：cap/out.release -> 移到 app/static/videos -> status=completed（D1-D3 修复后异常路径也释放）\n"
    "       -> 异常：status=failed；修复前 finally 只删输入文件，不释放 cap/out（D2）"
)

APPENDIX_B = [
    ("表 2 环境版本", "docs/ENVIRONMENT.md、evidence/env/env-probe.json、evidence/acceptance/summary.md"),
    ("表 4 三轮提示词与 23 项修正", "evidence/ai/prompt-iterations.md、prompt-summary.json"),
    ("表 5 解释偏差 22 项核对", "evidence/analysis/call-chain.md §2、evidence/analysis/call-chain-firstpass.md"),
    ("表 6 D1–D3 最小复现", "evidence/debug/defects.md、repro-output.txt、backend/tests/test_defects.py"),
    ("表 7 重构前后度量", "evidence/refactor/metrics.md、logs/metrics-b3.json"),
    ("表 8 构建耗时与产物", "evidence/build/final-build.md §0.1（t15 干净重建口径）、reproducibility.md、build-run-*.json"),
    ("表 9 npm vs pnpm", "evidence/build/comparison.md"),
    ("表 10/11 依赖、漏洞与 Dependabot", "evidence/deps/report-data.md、npm-audit.json、pip-audit.json、dependabot-pr.md"),
    ("表 12 读者分析", "evidence/docs/readers-analysis.md、docs/READERS.md"),
    ("表 13 文档即代码", "evidence/docs/docs-as-code.md、evidence/docs/logs/check-docs.log"),
    ("表 14 AI 文档一致性 20 项", "evidence/docs/ai-consistency.md"),
    ("表 15/16/17 评审与三方对比", "evidence/review/review-record.md、ai-review.md、comparison.md、rereview.md"),
    ("测试与覆盖率", "evidence/acceptance/backend-tests.log、coverage-final.json（122 passed/1 skipped，69%）"),
    ("LLM 真实调用与降级", "evidence/acceptance/llm-live.json、evidence/llm/deepseek-live.json"),
    ("表 18 提交号", "evidence/security/commit-map.json、evidence/acceptance/summary.md"),
    ("测试、视频与 API 冒烟", "evidence/acceptance/video-smoke.log、api-smoke.log、verify.log"),
    ("AI 对话截图", "evidence/screenshots/README.md 与 ai-chat-01~05.png"),
]


def set_run_font(run, size_pt: float = 12.0, bold: bool = False) -> None:
    run.font.name = "Times New Roman"
    run.font.size = Pt(size_pt)
    run.bold = bold
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = rpr.makeelement(qn("w:rFonts"), {})
        rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), "Times New Roman")
    rfonts.set(qn("w:hAnsi"), "Times New Roman")
    rfonts.set(qn("w:eastAsia"), "宋体")


def write_cell(cell, text: str, size_pt: float = 10.5) -> None:
    """写入单元格：保留单元格/段落对齐与既有 run 格式，只替换文字。"""
    paras = cell.paragraphs
    para = paras[0]
    # 清空多余段落（本模板单元格均单段）
    for extra in paras[1:]:
        extra._p.getparent().remove(extra._p)
    runs = para.runs
    if runs:
        first = runs[0]
        first.text = text
        for r in runs[1:]:
            r._element.getparent().remove(r._element)
        if text and first.font.size is None:
            first.font.size = Pt(size_pt)
    else:
        run = para.add_run(text)
        set_run_font(run, size_pt)


def clear_paragraph(p: Paragraph) -> None:
    for r in list(p.runs):
        r._element.getparent().remove(r._element)


def add_text_paragraph_after(ref: Paragraph, text: str, body_pt: float = 12.0) -> Paragraph:
    """在 ref 后插入正文段落，复制 ref 的段落属性（缩进/间距/对齐）。"""
    new_el = deepcopy(ref._p)
    # 删除复制来的所有 run / 书签等运行级内容
    for child in list(new_el):
        if child.tag != qn("w:pPr"):
            new_el.remove(child)
    ref._p.addnext(new_el)
    p = Paragraph(new_el, ref._parent)
    run = p.add_run(text)
    set_run_font(run, body_pt)
    return p


def add_paragraph_copy_after(ref: Paragraph, text: str, template_p: Paragraph, body_pt: float = 12.0) -> Paragraph:
    new_el = deepcopy(template_p._p)
    for child in list(new_el):
        if child.tag != qn("w:pPr"):
            new_el.remove(child)
    ref._p.addnext(new_el)
    p = Paragraph(new_el, ref._parent)
    run = p.add_run(text)
    set_run_font(run, body_pt)
    return p


def chinese_chars(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", text))


def fill_tables(doc: Document, tjson: dict, build: dict) -> tuple[int, int, list[str]]:
    filled = 0
    blank = 0
    missing: list[str] = []
    for t in tjson["tables"]:
        table = doc.tables[t["docx_table_index"] - 1]
        for f in t["fill_cells"]:
            cid = f["cell_id"]
            text = CELLS.get(cid)
            if text is None:
                if cid.startswith("T9."):
                    continue  # 表8 由 build-canonical.json 统一写入
                missing.append(cid)
                continue
            m = re.match(r"T\d+\.R(\d+)C(\d+)$", cid)
            assert m, cid
            cell = table.cell(int(m.group(1)), int(m.group(2)))
            if text == "":
                write_cell(cell, "")
                blank += 1
            else:
                write_cell(cell, text)
                filled += 1
    # 表8 构建数据
    for stage, keys in BUILD_CELL_KEYS.items():
        first_cmd = BUILD_FIXED[stage][0]
        first_s = build["first"]["total"] if stage == "all" else build["first"][stage]
        inc_s = "—" if stage == "clean" else (build["incremental"]["total"] if stage == "all" else build["incremental"][stage])
        table = doc.tables[8]  # T9
        if stage == "clean":
            write_cell(table.cell(1, 1), first_cmd)
            write_cell(table.cell(1, 2), first_s)
        elif stage == "compile":
            write_cell(table.cell(2, 1), first_cmd)
            write_cell(table.cell(2, 2), first_s)
            write_cell(table.cell(2, 3), inc_s)
            write_cell(table.cell(2, 4), BUILD_FIXED[stage][1])
        elif stage == "test":
            write_cell(table.cell(3, 1), first_cmd)
            write_cell(table.cell(3, 2), first_s)
            write_cell(table.cell(3, 3), inc_s)
            write_cell(table.cell(3, 4), BUILD_FIXED[stage][1])
        elif stage == "package":
            write_cell(table.cell(4, 1), first_cmd)
            write_cell(table.cell(4, 2), first_s)
            write_cell(table.cell(4, 3), inc_s)
            write_cell(table.cell(4, 4), BUILD_FIXED[stage][1])
        else:
            write_cell(table.cell(5, 1), first_cmd)
            write_cell(table.cell(5, 2), first_s)
            write_cell(table.cell(5, 3), inc_s)
            write_cell(table.cell(5, 4), BUILD_FIXED[stage][1] + "（" + build["zip"] + "）")
    # 表18 首次构建同步为最终值
    t18 = doc.tables[18]
    write_cell(t18.cell(2, 2), f"首次构建 {build['first']['total']}；依赖 542 个；漏洞 22 个（npm）")
    return filled, blank, missing


def add_e7_row(doc: Document) -> None:
    table = doc.tables[20]  # 表20 过程证据清单
    src_tr = table.rows[-1]._tr
    new_tr = deepcopy(src_tr)
    table._tbl.append(new_tr)
    from docx.table import _Row

    row = _Row(new_tr, table)
    values = ["E7", "AI 对话记录截图", "任务一~四与安全处置", "evidence/screenshots/ai-chat-01~05.png、README.md"]
    for idx, val in enumerate(values):
        write_cell(row.cells[idx], val)


def append_appendix(doc: Document) -> None:
    h = doc.add_paragraph(style="Heading 1")
    r = h.add_run("附录　AI 对话记录截图")
    set_run_font(r, 16.0, bold=True)

    intro = doc.add_paragraph()
    intro.paragraph_format.first_line_indent = Pt(24)
    intro.paragraph_format.space_after = Pt(6)
    run = intro.add_run(
        "以下五张截图来自本机 DeepSeek Harness 桌面端窗口的真实截屏（2026-11-29 18:35–18:47，原始分辨率 1294×829；"
        "截屏时仅裁剪左侧会话列表以去除个人会话名称与账号信息，成品 1009×829，未拼接、未重绘、未修改任何对话内容）。"
        "会话 ID：session-b962c2f5-9d7d-461e-a7c7-ee451807c884；截图与原始会话日志可相互核对，"
        "出处、脱敏与哈希说明见 evidence/screenshots/README.md。截图不替代原始日志，仅作为 AI 协作过程的可核查证据。"
    )
    set_run_font(run, 12.0)

    captions = [
        ("图 A-1", "团队运行总览：18 个任务进度 16/18、右侧团队面板（t16 待依赖）、中间 AI 推理与工具调用记录",
         "ai-chat-01-team-overview.png"),
        ("图 A-2", "DeepSeek API 连通性实测对话：httpx GET https://api.deepseek.com 返回 401（可达），"
         "openai chat.completions（deepseek-chat）0.59 s 返回“收到”", "ai-chat-02-deepseek-api.png"),
        ("图 A-3", "B1 后端交付：知识库/风险评分/工单 API、PR 分支 pr/work-order-loop、96 passed/1 skipped、"
         "domain 覆盖率 92.88%、DeepSeek live 3.50 s", "ai-chat-03-b1-report.png"),
        ("图 A-4", "B2 重构结果与按要求保留的 D1/D2/D3 三个回归缺陷，以及 Q3 评审启动信息",
         "ai-chat-04-defects-and-q3.png"),
        ("图 A-5", "三轮提示词迭代统计（23 项人工修正，逻辑 7/边界 8/风格 3/安全 5）与 M3 安全告警原文"
         "（Key 泄漏位置与影响，不含 Key 值）", "ai-chat-05-security-alert.png"),
    ]
    for label, desc, fname in captions:
        pic_p = doc.add_paragraph()
        pic_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pic_p.paragraph_format.space_before = Pt(6)
        pic_p.paragraph_format.space_after = Pt(2)
        pic_p.add_run().add_picture(str(SHOTS / fname), width=Cm(16))

        cap = doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.paragraph_format.space_after = Pt(10)
        text = (
            f"{label}  DSH 桌面端窗口真实截屏（2026-11-29 18:35–18:47，1294×829；裁剪侧栏后 1009×829）：{desc}。"
            f"会话 ID session-b962c2f5-9d7d-461e-a7c7-ee451807c884；文件 evidence/screenshots/{fname}。"
        )
        cr = cap.add_run(text)
        set_run_font(cr, 10.5)

    h2 = doc.add_paragraph(style="Heading 1")
    r2 = h2.add_run("附录　报告数据与 evidence 对照（节选）")
    set_run_font(r2, 16.0, bold=True)
    lead = doc.add_paragraph()
    lead.paragraph_format.first_line_indent = Pt(24)
    lr = lead.add_run("下表列出报告关键数字的 evidence 出处；全部数字可在仓库中复核，未使用任何估算值（表 22 的生成占比为标注“约”的主观估计）。")
    set_run_font(lr, 12.0)

    table = doc.add_table(rows=1, cols=2)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0].cells
    for i, text in enumerate(("报告位置 / 条目", "数据与 evidence 出处（可核查）")):
        write_cell(hdr[i], text)
        for run in hdr[i].paragraphs[0].runs:
            run.bold = True
    for left, right in APPENDIX_B:
        cells = table.add_row().cells
        write_cell(cells[0], left)
        write_cell(cells[1], right)
    for row in table.rows:
        row.cells[0].width = Cm(5.0)
        row.cells[1].width = Cm(11.0)
        trPr = row._tr.get_or_add_trPr()
        cant = OxmlElement("w:cantSplit")
        trPr.append(cant)
    hdr_trPr = table.rows[0]._tr.get_or_add_trPr()
    hdr_trPr.append(OxmlElement("w:tblHeader"))


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    build_file = OUT_DIR / "build-canonical.json"
    build = json.loads(build_file.read_text(encoding="utf-8")) if build_file.exists() else DEFAULT_BUILD

    doc = Document(str(TEMPLATE))
    tjson = json.loads(TJSON.read_text(encoding="utf-8"))

    paras = list(doc.paragraphs)
    p13 = next(p for p in paras if p.text.startswith("本实验以教材第5章的四个主题为主线"))
    p79 = next(p for p in paras if p.text.startswith("结合本项目写一段不超过300字的论证"))
    slots = {s["para_no"]: s for s in tjson["answer_slots"]}
    slot_paras = {s["group"]: [] for s in tjson["answer_slots"]}
    for idx, p in enumerate(paras, start=1):
        if idx in slots:
            slot_paras[slots[idx]["group"]].append(p)

    # 1) 表格
    filled, blank, missing = fill_tables(doc, tjson, build)
    if missing:
        raise RuntimeError(f"未提供内容的待填单元格: {missing}")
    # 图 5-1 调用链（表5 之后）
    cap_p = doc.add_paragraph()
    cap_p.paragraph_format.space_before = Pt(6)
    cap_p.paragraph_format.space_after = Pt(2)
    cap_run = cap_p.add_run("图 5-1 视频检测端到端调用链（简化；完整 Mermaid 含行号版本见 evidence/analysis/call-chain.md §5.1）")
    set_run_font(cap_run, 10.5)
    doc.tables[5]._tbl.addnext(cap_p._p)

    code_p = doc.add_paragraph()
    code_p.paragraph_format.space_after = Pt(10)
    code_run = code_p.add_run(CALL_CHAIN)
    code_run.font.name = "Consolas"
    code_run.font.size = Pt(9)
    rpr = code_run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = rpr.makeelement(qn("w:rFonts"), {})
        rpr.append(rfonts)
    rfonts.set(qn("w:ascii"), "Consolas")
    rfonts.set(qn("w:hAnsi"), "Consolas")
    rfonts.set(qn("w:eastAsia"), "宋体")
    doc.tables[5]._tbl.addnext(code_p._p)
    # 调整顺序：先图注后代码，需要 code 在 cap 之后
    cap_p._p.addnext(code_p._p)

    add_e7_row(doc)
    write_cell(doc.tables[0].cell(0, 1), CELLS["T1.R0C1"])

    # 表8 口径注释（紧跟表格，说明首次/增量时点）
    note = doc.add_paragraph()
    note.paragraph_format.first_line_indent = Pt(21)
    note.paragraph_format.space_before = Pt(2)
    note.paragraph_format.space_after = Pt(6)
    note.paragraph_format.keep_together = True
    note_run = note.add_run(
        "注：表8“首次”为 t15 干净重建（" + build['first']['total'] + "、" + str(build['entries']) + " 条目/" + build['bytes']
        + "，产物含 backend/.coverage（pytest-cov 产物），见 final-build.md §0.1）；最终态未单独做第二次计时，"
        + "增量列标“—”，两次构建一致性见 final-build §0/§3 与 artifact-compare。"
    )
    set_run_font(note_run, 10.5)
    doc.tables[8]._tbl.addnext(note._p)

    # 2) 五（三）2 论证（≤300 字），插入到 P079 之后
    assert chinese_chars(IMPORTANCE) <= 300, chinese_chars(IMPORTANCE)
    add_text_paragraph_after(p79, IMPORTANCE)

    # 3) 正文创新点说明（P013 之后）
    add_text_paragraph_after(p13, INNOVATION)

    # 4) §7 五题与 §8：答案写首个空行，删除其余空行
    fmt = {"total": build["first"]["total"], "entries": build["entries"], "bytes": build["bytes"]}
    for q, text in Q.items():
        answer = text.format(**fmt)
        assert chinese_chars(answer) >= 150, (q, chinese_chars(answer))
        group = slot_paras[q]
        first = group[0]
        clear_paragraph(first)
        run = first.add_run(answer)
        set_run_font(run, 12.0)
        first.paragraph_format.first_line_indent = Pt(24)
        first.paragraph_format.space_before = Pt(6)
        first.paragraph_format.space_after = Pt(6)
        for extra in group[1:]:
            extra._p.getparent().remove(extra._p)
    s8 = slot_paras["S8"]
    clear_paragraph(s8[0])
    run = s8[0].add_run(S8)
    set_run_font(run, 12.0)
    s8[0].paragraph_format.first_line_indent = Pt(24)
    s8[0].paragraph_format.space_before = Pt(6)
    s8[0].paragraph_format.space_after = Pt(6)
    for extra in s8[1:]:
        extra._p.getparent().remove(extra._p)

    # 5) 附录截图 + 数据对照
    append_appendix(doc)

    doc.save(str(OUT_DOCX))
    print(f"saved: {OUT_DOCX}")
    print(f"filled={filled} blank={blank} missing={len(missing)}")
    print("chinese chars:", {k: chinese_chars(v.format(**fmt)) for k, v in Q.items()}, "S8=", chinese_chars(S8), "importance=", chinese_chars(IMPORTANCE))


if __name__ == "__main__":
    main()
