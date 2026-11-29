"""重构前后可维护性度量：函数行数、分支数（McCabe 近似）与模块行数。"""
from __future__ import annotations

import ast
import json
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BASELINE_COMMIT = "152762d"
VIDEO_FILE = "backend/app/services/video.py"
PIPELINE_FILE = "backend/app/services/video_pipeline.py"
OUTPUT = Path(__file__).with_name("logs") / "metrics-before-after.json"


def cyclomatic(node: ast.AST) -> int:
    """统计函数内部决策点，返回 1 + 决策点数量。"""
    score = 1
    for child in ast.walk(node):
        if isinstance(
            child,
            (
                ast.If,
                ast.For,
                ast.AsyncFor,
                ast.While,
                ast.ExceptHandler,
                ast.IfExp,
                ast.comprehension,
                ast.Assert,
            ),
        ):
            score += 1
        elif isinstance(child, ast.BoolOp):
            score += len(child.values) - 1
    return score


def function_metrics(source: str) -> dict[str, dict[str, int]]:
    tree = ast.parse(source)
    metrics: dict[str, dict[str, int]] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            metrics[node.name] = {
                "lines": getattr(node, "end_lineno", node.lineno) - node.lineno + 1,
                "cyclomatic": cyclomatic(node),
            }
    return metrics


def module_lines(source: str) -> int:
    return len(source.splitlines())


def baseline_source() -> str:
    result = subprocess.run(
        ["git", "show", f"{BASELINE_COMMIT}:{VIDEO_FILE}"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        check=True,
    )
    return result.stdout


def main() -> int:
    baseline = baseline_source()
    current_video = (REPO_ROOT / VIDEO_FILE).read_text(encoding="utf-8")
    pipeline = (REPO_ROOT / PIPELINE_FILE).read_text(encoding="utf-8")

    before_functions = function_metrics(baseline)
    after_video_functions = function_metrics(current_video)
    pipeline_functions = function_metrics(pipeline)

    payload = {
        "baseline_commit": BASELINE_COMMIT,
        "video_module": {
            "before_lines": module_lines(baseline),
            "after_lines": module_lines(current_video),
            "pipeline_lines": module_lines(pipeline),
        },
        "process_video": {
            "before": before_functions["_process_video"],
            "after": after_video_functions["_process_video"],
        },
        "video_functions_before": before_functions,
        "video_functions_after": after_video_functions,
        "pipeline_functions": pipeline_functions,
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
