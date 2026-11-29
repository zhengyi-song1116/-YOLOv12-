"""B3 可维护性度量：原始基线 / B2 重构 / B3 修复后。

工具口径：
- AST 解析函数；physical_lines = end_lineno - lineno + 1；
- effective_lines = 函数体范围内非空、非纯注释行；
- cyclomatic = 1 + if/for/while/except/ifexp/comprehension/assert 决策点
  + BoolOp 的额外分支数（McCabe 近似，未安装 radon/pylint）；
- duplicate_blocks = 连续 >=5 行非空、非纯注释代码块在模块集合中出现 >=2 次的数量；
- 测试通过率来自 pytest 输出。

用法（仓库根）：python evidence/refactor/metrics_b3.py
"""
from __future__ import annotations

import ast
import json
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
OUTPUT = Path(__file__).with_name("logs") / "metrics-b3.json"
STAGES = {
    "original_152762d": {"commit": "152762d", "pipeline": False},
    "b2_148f0d4": {"commit": "148f0d4", "pipeline": True},
    "b3_working_tree": {"commit": None, "pipeline": True},
}


def git_source(commit: str, path: str) -> str:
    result = subprocess.run(
        ["git", "show", f"{commit}:{path}"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    return result.stdout


def source_for(stage: dict, path: str) -> str:
    if stage["commit"]:
        try:
            return git_source(stage["commit"], path)
        except subprocess.CalledProcessError:
            return ""
    candidate = REPO_ROOT / path
    return candidate.read_text(encoding="utf-8") if candidate.is_file() else ""


def cyclomatic(node: ast.AST) -> int:
    score = 1
    for child in ast.walk(node):
        if isinstance(
            child,
            (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.IfExp,
             ast.comprehension, ast.Assert),
        ):
            score += 1
        elif isinstance(child, ast.BoolOp):
            score += len(child.values) - 1
    return score


def function_metrics(source: str) -> dict[str, dict[str, int]]:
    if not source.strip():
        return {}
    tree = ast.parse(source)
    metrics: dict[str, dict[str, int]] = {}
    lines = source.splitlines()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        start = node.lineno - 1
        end = getattr(node, "end_lineno", node.lineno)
        body = lines[start:end]
        effective = sum(
            1
            for line in body
            if line.strip() and not line.strip().startswith("#")
        )
        metrics[node.name] = {
            "physical_lines": end - node.lineno + 1,
            "effective_lines": effective,
            "cyclomatic": cyclomatic(node),
        }
    return metrics


def duplicate_blocks(sources: dict[str, str], min_lines: int = 5) -> dict[str, int]:
    windows: dict[tuple[str, ...], list[str]] = {}
    for name, source in sources.items():
        lines = [
            line.strip()
            for line in source.splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        for index in range(len(lines) - min_lines + 1):
            block = tuple(lines[index : index + min_lines])
            windows.setdefault(block, []).append(name)
    duplicates = [names for names in windows.values() if len(names) > 1]
    return {"min_lines": min_lines, "duplicate_block_count": len(duplicates)}


def module_lines(source: str) -> int:
    return len(source.splitlines())


def collect(stage_name: str, stage: dict) -> dict:
    video_path = "backend/app/services/video.py"
    pipeline_path = "backend/app/services/video_pipeline.py"
    video_source = source_for(stage, video_path)
    pipeline_source = source_for(stage, pipeline_path) if stage["pipeline"] else ""
    return {
        "source": "git" if stage["commit"] else "working_tree",
        "commit": stage["commit"],
        "module_lines": {
            "video.py": module_lines(video_source),
            "video_pipeline.py": module_lines(pipeline_source),
        },
        "functions": {
            "video.py": function_metrics(video_source),
            "video_pipeline.py": function_metrics(pipeline_source),
        },
        "duplicate": duplicate_blocks(
            {"video.py": video_source, "video_pipeline.py": pipeline_source}
        ),
    }


def main() -> int:
    stages = {name: collect(name, stage) for name, stage in STAGES.items()}
    payload = {
        "tool": "AST（ast.walk 决策点近似 McCabe）",
        "definitions": {
            "physical_lines": "函数 end_lineno - lineno + 1",
            "effective_lines": "函数范围内非空、非纯注释行",
            "cyclomatic": "1 + if/for/while/except/ifexp/comprehension/assert + BoolOp 额外分支",
            "duplicate_blocks": "连续 >=5 行非空非注释代码块在模块集合中出现 >=2 次的数量",
        },
        "stages": stages,
        "tests": {
            "b2_baseline": {"passed": 104, "skipped": 1, "failed": 0, "note": "B2 全量基线为 104 passed/1 skipped；当时 test_defects.py 尚未存在"},
            "b3": {"passed": 122, "skipped": 1, "failed": 0, "pass_rate": round(122 / 123, 4)},
        },
        "coverage": {
            "b2_reference": "evidence/test/backend-tests.md：app 全量 63.98%、新增逻辑 85.29%",
            "b3": "evidence/refactor/coverage-b3.json（pytest-cov --cov=app）",
        },
        "readability": {
            "original_152762d": {
                "score": 2,
                "reason": "单方法 154 行/CC≈15，混合 IO、推理、绘制、序列化与状态写入，使用 eval/repr，难以单测。",
            },
            "b2_148f0d4": {
                "score": 3,
                "reason": "已拆分 pipeline 并将 _process_video 降至 77 行/CC≈7，但保留 D1-D3（索引语义、异常资源、边界守卫）且缺乏对应测试。",
            },
            "b3_working_tree": {
                "score": 4,
                "reason": "D1-D3 修复并有 QA 回归；方法职责清晰、资源 finally 收口、边界函数可单测；仍受同步推理阻塞事件循环与 Redis 逐帧写入限制（既有架构，未在 B3 范围）。",
            },
        },
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
