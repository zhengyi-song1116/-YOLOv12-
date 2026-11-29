"""知识库 API 测试。"""
from __future__ import annotations


def test_list_pests_as_logged_in_user(client_factory):
    client = client_factory("user")
    response = client.get("/api/knowledge/pests")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] >= 14
    assert body["version"]
    assert body["items"][0]["display_name"]
    assert "thresholds" in body["items"][0]


def test_filter_pests_by_crop_and_query(client_factory):
    client = client_factory("user")
    by_crop = client.get("/api/knowledge/pests", params={"crop": "水稻"})
    assert by_crop.status_code == 200
    assert all("水稻" in item["crops"] for item in by_crop.json()["items"])
    by_query = client.get("/api/knowledge/pests", params={"q": "稻飞虱"})
    assert by_query.status_code == 200
    assert any(item["id"] == "rice_planthopper" for item in by_query.json()["items"])


def test_detail_by_id_chinese_name_and_english_alias(client_factory):
    client = client_factory("operator")
    for key in ("rice_planthopper", "稻飞虱", "brown planthopper"):
        response = client.get(f"/api/knowledge/pests/{key}")
        assert response.status_code == 200, key
        body = response.json()
        assert body["display_name"] == "稻飞虱"
        assert body["measures"]["immediate"]
        assert body["sources"]
        assert body["monitoring"]["recheck_after_hours"] == 24


def test_detail_unknown_pest_returns_404(client_factory):
    client = client_factory("user")
    response = client.get("/api/knowledge/pests/不存在的害虫")
    assert response.status_code == 404
    assert "知识库未收录" in response.json()["detail"]


def test_knowledge_requires_authentication():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api import knowledge

    app = FastAPI()
    app.include_router(knowledge.router, prefix="/api/knowledge")
    client = TestClient(app)
    response = client.get("/api/knowledge/pests")
    assert response.status_code == 401
