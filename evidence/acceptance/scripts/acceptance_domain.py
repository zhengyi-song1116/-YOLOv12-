"""t15 [Q4] 独立验收：领域层三个创新点 + 工单闭环 + LLM 降级的最小可执行验收脚本。

运行（仓库根）：
  cd backend
  set PYTHONPATH=backend
  python ..\evidence\acceptance\scripts\acceptance_domain.py
输出由调用方 Tee 到 evidence/acceptance/domain-smoke.log。
不修改任何业务源码。
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
BACKEND = REPO / "backend"
sys.path.insert(0, str(BACKEND))

from app.domain.advice import AdviceContext, build_advice, project_for_role  # noqa: E402
from app.domain.knowledge import get_knowledge  # noqa: E402
from app.domain.risk import assess  # noqa: E402
from app.domain.work_order import (  # noqa: E402
    WorkOrderPermissionError,
    WorkOrderValidationError,
)
from app.domain import work_order as wo  # noqa: E402
from app.services.llm_advisor import LLMAdvisor  # noqa: E402

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(condition), detail))
    print(f"[{'PASS' if condition else 'FAIL'}] {name}" + (f" :: {detail}" if detail else ""))


def main() -> int:
    kb = get_knowledge()
    print("=" * 78)
    print("A. 知识库：27 条、46 标签映射、别名/大小写检索、引用来源")
    print("=" * 78)
    print(f"entries={len(kb.entries)} version={kb.version} updated_at={kb.updated_at}")
    check("知识库条目 27 条", len(kb.entries) == 27, f"实际 {len(kb.entries)}")
    union = sorted({label for entry in kb.entries for label in entry.model_labels})
    check("model_labels 覆盖 46 个模型类别", len(union) >= 46, f"union={len(union)}")
    contract_labels = [
        "rice leaf roller", "rice gall midge", "rice water weevil", "red spider",
        "corn borer", "aphids", "black cutworm", "grub", "mole cricket",
        "wireworm", "Thrips", "Prodenia litura",
    ]
    coverage = kb.model_label_coverage(contract_labels)
    missing = [label for label, hit in coverage.items() if hit is None]
    check("契约要求的 12 个英文标签全部有映射", not missing, f"missing={missing}")
    for query in ("稻飞虱", "rice planthopper", "RICE  PLANTHOPPER", "褐飞虱", "Rice_Planthopper"):
        entry = kb.find(query)
        check(f"检索命中 {query!r}", entry is not None, f"-> {entry.name if entry else None}")
    check("稻飞虱条目含 sources", bool(kb.find("稻飞虱") and kb.find("稻飞虱").sources),
          f"sources={kb.find('稻飞虱').sources if kb.find('稻飞虱') else None}")

    print()
    print("=" * 78)
    print("B. 四级风险 + 可核对原因（数字/阈值/趋势/生育期）")
    print("=" * 78)
    scenarios = [
        ("零检出", [{"pest_name": "稻飞虱", "count": 0, "confidence": 0.9}], None),
        ("低风险", [{"pest_name": "稻飞虱", "count": 5, "confidence": 0.9}], None),
        ("中风险", [{"pest_name": "稻飞虱", "count": 15, "confidence": 0.9}], None),
        ("高风险", [{"pest_name": "稻飞虱", "count": 30, "confidence": 0.9}], None),
        ("严重", [{"pest_name": "稻飞虱", "count": 46, "confidence": 0.92}],
         [{"date": "2026-11-22", "count": 12}, {"date": "2026-11-24", "count": 18},
          {"date": "2026-11-26", "count": 31}]),
    ]
    levels = {}
    for name, items, history in scenarios:
        assessment = assess(items, crop="水稻", growth_stage="分蘖期", plot_id="A-03",
                            history=history, temperature=28.0, humidity=85.0, kb=kb)
        levels[name] = (assessment.level, assessment.score, list(assessment.reasons))
        print(f"{name}: level={assessment.level} score={assessment.score}")
        for reason in assessment.reasons:
            print(f"    - {reason}")
    check("四级风险枚举均出现", {v[0] for v in levels.values()} <= {"low", "medium", "high", "severe"}
          and {"low", "severe"} <= {v[0] for v in levels.values()},
          f"levels={[v[0] for v in levels.values()]}")
    check("零检出为低风险且 score=0", levels["零检出"][0] == "low" and levels["零检出"][1] == 0,
          f"{levels['零检出'][:2]}")
    severe_reasons = " | ".join(levels["严重"][2])
    check("严重场景原因含数量/阈值数字", "46" in severe_reasons and "22" in severe_reasons,
          severe_reasons[:120])
    check("严重场景原因含近 7 天趋势", "增长" in severe_reasons or "上升" in severe_reasons,
          severe_reasons[:120])
    check("严重场景原因含生育期", "分蘖期" in severe_reasons, severe_reasons[:120])

    print()
    print("=" * 78)
    print("C. 5 类分支（standard/low_confidence/kb_missing/multi_pest/sudden_rise）")
    print("=" * 78)
    common = dict(crop="水稻", growth_stage="分蘖期", plot_id="A-03", temperature=28.0, humidity=85.0)
    branch_cases = {
        "standard": assess([{"pest_name": "稻飞虱", "count": 30, "confidence": 0.9}],
                           history=[{"date": "2026-11-22", "count": 10},
                                    {"date": "2026-11-24", "count": 10},
                                    {"date": "2026-11-26", "count": 10}], kb=kb, **common),
        "low_confidence": assess([{"pest_name": "稻飞虱", "count": 30, "confidence": 0.3}],
                                  kb=kb, **common),
        "kb_missing": assess([{"pest_name": "未知害虫", "count": 20, "confidence": 0.8}],
                              kb=kb, **common),
        "multi_pest": assess([{"pest_name": "稻飞虱", "count": 46, "confidence": 0.9},
                               {"pest_name": "稻纵卷叶螟", "count": 20, "confidence": 0.85}],
                              kb=kb, **common),
        "sudden_rise": assess([{"pest_name": "稻飞虱", "count": 40, "confidence": 0.9}],
                              history=[{"date": "2026-11-22", "count": 10},
                                       {"date": "2026-11-24", "count": 20},
                                       {"date": "2026-11-26", "count": 40}], kb=kb, **common),
    }
    advice_by_branch = {}
    for expected, assessment in branch_cases.items():
        ctx = AdviceContext(plot_id="A-03", crop="水稻", growth_stage="分蘖期",
                            history=tuple(assessment.trend_series), temperature=28.0, humidity=85.0)
        advice = build_advice(ctx, assessment, kb=kb, role="expert")
        advice_by_branch[expected] = advice
        print(f"case={expected:14s} actual_branch={advice['branch']:14s} "
              f"level={advice['risk_level']} score={advice['risk_score']}")
    check("5 类分支全部按预期解析", all(a["branch"] == b for b, a in advice_by_branch.items()),
          {b: a["branch"] for b, a in advice_by_branch.items()})
    low = advice_by_branch["low_confidence"]
    check("low_confidence 立即处置第一条要求农技确认",
          "农技" in low["immediate_actions"][0] and "确认" in low["immediate_actions"][0],
          low["immediate_actions"][0])
    kb_missing = advice_by_branch["kb_missing"]
    check("kb_missing 立即处置第一条为采样送检",
          "采集样本" in kb_missing["immediate_actions"][0] and "送检" in kb_missing["immediate_actions"][0],
          kb_missing["immediate_actions"][0])
    check("kb_missing sources 标明未收录",
          any("未收录" in s.get("title", "") for s in kb_missing["sources"]),
          kb_missing["sources"])
    multi = advice_by_branch["multi_pest"]
    check("multi_pest 输出优先级列表（降序）",
          len(multi["priority_list"]) == 2 and multi["priority_list"][0]["priority"] == 1,
          multi["priority_list"])
    check("multi_pest 风险判断第一项含优先级 1",
          "优先级 1" in multi["sections"]["risk_judgment"]["items"][0],
          multi["sections"]["risk_judgment"]["items"][:2])
    sudden = advice_by_branch["sudden_rise"]
    trend_text = " | ".join(sudden["sections"]["risk_judgment"]["items"][:2])
    check("sudden_rise 显式写出近 3 次数量",
          "10" in trend_text and "20" in trend_text and "40" in trend_text, trend_text[:120])

    print()
    print("=" * 78)
    print("D. 处置卡 6 部分 + 固定字段 + 4 角色视图")
    print("=" * 78)
    expert_advice = advice_by_branch["standard"]
    required = [
        "detection_id", "pest_name", "crop", "growth_stage", "risk_level", "risk_score",
        "risk_reasons", "immediate_actions", "short_term_actions", "monitoring_plan",
        "escalation", "sources", "disclaimer", "sections", "branch", "priority_list",
        "factor_breakdown", "trend_series", "work_order_id",
    ]
    missing = [key for key in required if key not in expert_advice]
    check("用户给定字段 + 新增字段齐全", not missing, f"missing={missing}")
    sections = expert_advice["sections"]
    expected_sections = ["risk_judgment", "immediate_actions", "short_term_actions",
                         "monitoring_plan", "escalation", "evidence_and_records"]
    check("sections 恰为 6 个分区", list(sections.keys()) == expected_sections, list(sections.keys()))
    check("disclaimer 为契约固定文案",
          expert_advice["disclaimer"] == "具体防治措施应遵循当地植保部门和农药标签要求。",
          expert_advice["disclaimer"])
    monitoring = expert_advice["monitoring_plan"]
    check("monitoring_plan 含复查/采样/升级阈值",
          {"recheck_after_hours", "sample_points", "upgrade_if_count_above"} <= set(monitoring),
          monitoring)
    check("evidence_and_records 含 sources/work_order_id/photos/feedback",
          {"sources", "work_order_id", "photos_before", "photos_after", "feedback"}
          <= set(sections["evidence_and_records"]), sorted(sections["evidence_and_records"]))
    check("sources 来自知识库（>=1 条）", len(expert_advice["sources"]) >= 1, expert_advice["sources"])

    role_views = {role: project_for_role(expert_advice, role)
                  for role in ("user", "operator", "expert", "admin")}
    for role, view in role_views.items():
        print(f"role={role:8s} detail={view['detail_level']:6s} visible={view['visible_sections']}")
    check("farmer 视图仅 4 部分且无因子拆解",
          role_views["user"]["visible_sections"] ==
          ["risk_judgment", "immediate_actions", "monitoring_plan", "escalation"]
          and "factor_breakdown" not in role_views["user"],
          role_views["user"]["visible_sections"])
    check("operator 视图含 field_tasks 且 5 部分",
          "field_tasks" in role_views["operator"] and len(role_views["operator"]["visible_sections"]) == 5,
          role_views["operator"].get("field_tasks"))
    check("expert 视图 6 部分 + factor_breakdown/trend_series/sources",
          len(role_views["expert"]["visible_sections"]) == 6
          and {"factor_breakdown", "trend_series", "sources"} <= set(role_views["expert"]),
          role_views["expert"]["visible_sections"])
    check("admin 视图含 admin_notes",
          "admin_notes" in role_views["admin"] and len(role_views["admin"]["admin_notes"]) >= 1,
          role_views["admin"].get("admin_notes"))

    print()
    print("=" * 78)
    print("E. LLM 无 Key 模板降级（不发起网络请求）")
    print("=" * 78)
    fallback = LLMAdvisor(api_key=" ").enrich(expert_advice, kb.find("稻飞虱"))
    print(json.dumps({k: fallback.get(k) for k in ("status", "provider", "error")},
                     ensure_ascii=False))
    print("expert_notes(前 80 字)=", (fallback.get("expert_notes") or "")[:80])
    check("无 Key 时 status=fallback_no_key", fallback.get("status") == "fallback_no_key",
          str(fallback.get("status")))
    check("无 Key 时 provider=template", fallback.get("provider") == "template",
          str(fallback.get("provider")))
    check("无 Key 时 expert_notes 非空", bool(fallback.get("expert_notes")),
          str(len(fallback.get("expert_notes") or "")))

    print()
    print("=" * 78)
    print("F. 工单闭环（创建→指派→复核→照片→关闭→统计）+ 越权/证据门槛")
    print("=" * 78)
    now = datetime(2026, 11, 29, 10, 0, tzinfo=timezone.utc)
    admin = {"id": 4, "role": "admin", "username": "admin"}
    expert = {"id": 3, "role": "expert", "username": "expert"}
    operator = {"id": 2, "role": "operator", "username": "operator"}
    other = {"id": 5, "role": "operator", "username": "other"}
    order = wo.create_work_order(order_id="wo-1", alert_id="alert-1", plot_id="A-03",
                                 pest_name="稻飞虱", risk_level="severe", created_by=1, now=now)
    order.assign(expert, 2, assignee_name="operator", assignee_role="operator", now=now)
    order.submit_review(operator, notes="现场复核", sample_points=5, observed_count=20,
                        photos_before=["/before.jpg"], now=now)
    order.add_after_photo(operator, "/api/static/disposal/wo-1/after.jpg", now=now)
    order.close(operator, effectiveness="improved", close_note="已处置", now=now)
    print(f"status={order.status} effectiveness={order.effectiveness} "
          f"closed_at={order.closed_at.isoformat() if order.closed_at else None}")
    check("工单闭环最终 closed", order.status == "closed", order.status)
    stats = wo.compute_stats([order], now=now)
    print(json.dumps(stats, ensure_ascii=False, default=str))
    check("统计完成率 1.0 且效果分布 improved=1",
          stats["completion_rate"] == 1.0 and stats["effectiveness_distribution"]["improved"] == 1,
          f"rate={stats['completion_rate']} eff={stats['effectiveness_distribution']}")
    check("预警状态按工单集合推导", wo.derive_alert_status([order.status]) == "closed",
          wo.derive_alert_status([order.status]))

    no_photo = wo.create_work_order(order_id="wo-2", alert_id="alert-2", plot_id="B-01",
                                    pest_name="稻飞虱", risk_level="high", created_by=1, now=now)
    no_photo.assign(expert, 2, now=now)
    no_photo.submit_review(operator, notes="ok", sample_points=1, now=now)
    try:
        no_photo.close(operator, effectiveness="improved", now=now)
        check("无处置后照片应拒绝关闭", False, "未抛异常")
    except WorkOrderValidationError as exc:
        check("无处置后照片应拒绝关闭", True, str(exc))

    unauthorized = wo.create_work_order(order_id="wo-3", alert_id="alert-3", plot_id="C-01",
                                        pest_name="稻飞虱", risk_level="high", created_by=1, now=now)
    unauthorized.assign(expert, 2, now=now)
    unauthorized.submit_review(operator, notes="ok", sample_points=1, now=now)
    unauthorized.add_after_photo(operator, "/after.jpg", now=now)
    try:
        unauthorized.close(other, effectiveness="improved", now=now)
        check("非指派人关闭应拒绝", False, "未抛异常")
    except WorkOrderPermissionError as exc:
        check("非指派人关闭应拒绝", True, str(exc))

    try:
        wo.create_work_order(order_id="wo-4", alert_id="a", plot_id="", pest_name="稻飞虱",
                             risk_level="low", created_by=1)
        check("空地块应拒绝", False, "未抛异常")
    except wo.WorkOrderError as exc:
        check("空地块应拒绝", True, str(exc))

    print()
    failed = [name for name, ok, _ in RESULTS if not ok]
    print("=" * 78)
    print(f"验收汇总：{len(RESULTS)} 项，PASS={len(RESULTS)-len(failed)}，FAIL={len(failed)}")
    if failed:
        print("FAILED:", failed)
    print("=" * 78)
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())

