"""知识库领域测试。"""
from __future__ import annotations

import pytest

from app.domain.knowledge import KnowledgeBase, get_knowledge, normalize_name

MODEL_LABELS = [
    "rice leaf roller",
    "rice gall midge",
    "rice water weevil",
    "grub",
    "mole cricket",
    "wireworm",
    "black cutworm",
    "red spider",
    "corn borer",
    "aphids",
    "Potosiabre vitarsis",
    "peach borer",
    "penthaleus major",
    "longlegged spider mite",
    "wheat phloeothrips",
    "wheat sawfly",
    "beet fly",
    "flea beetle",
    "Locustoidea",
    "legume blister beetle",
    "blister beetle",
    "Thrips",
    "Viteus vitifoliae",
    "Colomerus vitis",
    "oides decempunctata",
    "Polyphagotars onemus latus",
    "Pseudococcus comstocki Kuwana",
    "parathrene regalis",
    "Ampelophaga",
    "Lycorma delicatula",
    "Xylotrechus",
    "Cicadella viridis",
    "Miridae",
    "Phyllocoptes oleiverus ashmead",
    "Icerya purchasi Maskell",
    "Unaspis yanonensis",
    "Ceroplastes rubens",
    "Parlatoria zizyphus Lucus",
    "Dacus dorsalis(Hendel)",
    "Prodenia litura",
    "Adristyrannus",
    "Phyllocnistis citrella Stainton",
    "Lawana imitata Melichar",
    "Salurnis marginella Guerr",
    "Rhytidodera bowrinii white",
    "Cicadellidae",
]


def test_knowledge_has_required_entries():
    kb = get_knowledge()
    assert len(kb.entries) >= 14
    assert kb.find("稻飞虱") is not None
    assert kb.find("rice leaf roller").display_name == "稻纵卷叶螟"
    assert kb.find("corn borer").name == "玉米螟"


def test_all_46_model_labels_map_to_entries():
    kb = get_knowledge()
    coverage = kb.model_label_coverage(MODEL_LABELS)
    missing = [label for label, entry_id in coverage.items() if entry_id is None]
    assert missing == []
    assert len(coverage) == 46


def test_find_is_case_space_and_underscore_insensitive():
    kb = get_knowledge()
    assert kb.find("Rice Leaf Roller").id == "rice_leaf_roller"
    assert kb.find(" rice_leaf_roller ").id == "rice_leaf_roller"
    assert kb.find("RICE-LEAF-ROLLER") is not None
    assert kb.find("褐飞虱").id == "rice_planthopper"
    assert kb.find("rice planthopper").id == "rice_planthopper"
    assert kb.find("不存在的害虫") is None
    assert kb.find("") is None


def test_entries_satisfy_content_minimums():
    kb = get_knowledge()
    for entry in kb.entries:
        assert len(entry.measure_items("immediate")) >= 2, entry.id
        assert len(entry.measure_items("short_term")) >= 2, entry.id
        assert len(entry.measure_items("escalation")) >= 2, entry.id
        assert len(entry.sources) >= 1, entry.id
        assert len(entry.cautions) >= 1, entry.id
        assert entry.symptoms, entry.id
        assert entry.crops, entry.id


def test_threshold_and_stage_lookup():
    kb = get_knowledge()
    planthopper = kb.find("稻飞虱")
    assert planthopper.threshold_for("水稻") == 22
    assert planthopper.threshold_for("玉米") == 22
    assert planthopper.stage_factor("分蘖期") == pytest.approx(1.2)
    assert planthopper.stage_factor("未知期") == pytest.approx(1.0)
    assert planthopper.monitoring["recheck_after_hours"] == 24
    assert kb.threshold_for("不存在的害虫") == 1.0


def test_threshold_falls_back_when_non_positive():
    payload = {
        "version": "test",
        "pests": [
            {
                "id": "demo",
                "name": "演示害虫",
                "display_name": "演示害虫",
                "aliases": [],
                "crops": ["水稻"],
                "hazard_weight": 1.0,
                "risk_thresholds": {"default": 0, "水稻": -5},
                "stage_risk": {},
                "measures": {
                    "immediate": ["a", "b"],
                    "short_term": ["c", "d"],
                    "escalation": ["e", "f"],
                },
                "cautions": ["注意"],
                "sources": [{"type": "knowledge_base", "title": "t"}],
            }
        ],
    }
    kb = KnowledgeBase.from_dict(payload)
    assert kb.find("演示害虫").threshold_for("水稻") == 1.0


def test_list_filter_by_crop_and_query():
    kb = get_knowledge()
    rice_entries = kb.list(crop="水稻")
    assert rice_entries
    assert all("水稻" in entry.crops for entry in rice_entries)
    matched = kb.list(q="稻飞虱")
    assert any(entry.id == "rice_planthopper" for entry in matched)
    assert kb.list(crop="不存在的作物") == []


def test_normalize_name_handles_none():
    assert normalize_name(None) == ""
    assert normalize_name(" Rice_Leaf-Roller ") == "riceleafroller"


def test_summary_contains_knowledge_fields():
    entry = get_knowledge().find("稻飞虱")
    summary = entry.summary()
    assert "稻飞虱" in summary
    assert "防治阈值" in summary
    assert entry.to_dict()["id"] == "rice_planthopper"
