"""API 集成测试公共夹具：独立 PostgreSQL schema + 依赖覆盖。"""
from __future__ import annotations

import asyncio
import os
import uuid
from types import SimpleNamespace

import asyncpg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api import knowledge, risk, work_orders
from app.core.database import get_db
from app.core.users import current_active_user
from app.models.base import Base
from app.models.audit import AuditLog  # noqa: F401 - 建表需要
from app.models.detection import Detection  # noqa: F401 - 建表需要
from app.models.history import History  # noqa: F401 - 供 User.history 关系解析
from app.models.model_config import ModelConfig  # noqa: F401 - 建表需要
from app.models.risk_alert import RiskAlert  # noqa: F401 - 建表需要
from app.models.user import User
from app.models.work_order import WorkOrder  # noqa: F401 - 建表需要
from app.services.llm_advisor import LLMAdvisor

DSN = os.getenv("YOLOPEST_TEST_DSN", "postgresql://yolopest:yolopest@localhost:5432/yolopest")
ASYNC_DSN = DSN.replace("postgresql://", "postgresql+asyncpg://", 1)
USER_IDS = {"user": 1, "operator": 2, "expert": 3, "admin": 4}


async def _create_schema(schema: str) -> None:
    conn = await asyncpg.connect(DSN)
    try:
        await conn.execute(f'CREATE SCHEMA "{schema}"')
    finally:
        await conn.close()


async def _drop_schema(schema: str) -> None:
    conn = await asyncpg.connect(DSN)
    try:
        await conn.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
    finally:
        await conn.close()


async def _create_tables(engine) -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def _seed_users(maker) -> None:
    async with maker() as session:
        session.add_all(
            [
                User(
                    id=1,
                    email="farmer@test.local",
                    username="farmer",
                    hashed_password="x",
                    is_active=True,
                    is_superuser=False,
                    is_verified=True,
                    role="user",
                ),
                User(
                    id=2,
                    email="operator@test.local",
                    username="operator",
                    hashed_password="x",
                    is_active=True,
                    is_superuser=False,
                    is_verified=True,
                    role="operator",
                ),
                User(
                    id=3,
                    email="expert@test.local",
                    username="expert",
                    hashed_password="x",
                    is_active=True,
                    is_superuser=False,
                    is_verified=True,
                    role="expert",
                ),
                User(
                    id=4,
                    email="admin@test.local",
                    username="admin",
                    hashed_password="x",
                    is_active=True,
                    is_superuser=True,
                    is_verified=True,
                    role="admin",
                ),
            ]
        )
        await session.commit()


async def _clean_tables(engine) -> None:
    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM work_orders"))
        await conn.execute(text("DELETE FROM risk_alerts"))
        await conn.execute(text("DELETE FROM detections"))


@pytest.fixture(scope="session")
def db():
    """创建独立 schema、测试引擎与基础用户数据，结束时删除 schema。"""
    schema = f"test_{uuid.uuid4().hex[:10]}"
    asyncio.run(_create_schema(schema))
    engine = create_async_engine(
        ASYNC_DSN,
        poolclass=NullPool,
        connect_args={"server_settings": {"search_path": schema}},
    )
    maker = async_sessionmaker(engine, expire_on_commit=False)
    asyncio.run(_create_tables(engine))
    asyncio.run(_seed_users(maker))
    state = {"schema": schema, "engine": engine, "maker": maker, "dsn": ASYNC_DSN}
    try:
        yield state
    finally:
        asyncio.run(engine.dispose())
        asyncio.run(_drop_schema(schema))


@pytest.fixture(autouse=True)
def clean_db(db):
    """每个测试前后清空业务表，保留用户数据。"""
    asyncio.run(_clean_tables(db["engine"]))
    yield
    asyncio.run(_clean_tables(db["engine"]))


@pytest.fixture()
def client_factory(db):
    """返回按角色构造 TestClient 的工厂函数。"""
    clients: list[TestClient] = []

    def make(role: str = "expert", user_id: int | None = None, advisor: LLMAdvisor | None = None) -> TestClient:
        uid = user_id or USER_IDS.get(role, 1)
        current = SimpleNamespace(
            id=uid,
            role=role,
            username=f"{role}{uid}",
            email=f"{role}{uid}@test.local",
            is_active=True,
            is_superuser=role == "admin",
            is_verified=True,
        )
        app = FastAPI()
        app.include_router(knowledge.router, prefix="/api/knowledge")
        app.include_router(risk.router, prefix="/api/risk")
        app.include_router(work_orders.router, prefix="/api/work-orders")

        async def override_get_db():
            async with db["maker"]() as session:
                yield session

        async def override_user():
            return current

        advisor_instance = advisor or LLMAdvisor(api_key=" ")
        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[current_active_user] = override_user
        app.dependency_overrides[risk.get_advisor] = lambda: advisor_instance
        client = TestClient(app)
        clients.append(client)
        return client

    yield make
    for client in clients:
        client.close()


@pytest.fixture()
def detection_id(db):
    """插入一条检测记录，包含 2 个稻纵卷叶螟与 1 个蚜虫。"""
    async def _seed() -> int:
        async with db["maker"]() as session:
            detection = Detection(
                id=101,
                image_path="/uploads/demo.jpg",
                results=[
                    {"class": "rice leaf roller", "confidence": 0.80},
                    {"class": "rice leaf roller", "confidence": 0.90},
                    {"class": "aphids", "confidence": 0.60},
                ],
                user_id=1,
            )
            session.add(detection)
            await session.commit()
            return detection.id

    return str(asyncio.run(_seed()))


@pytest.fixture()
def alert_factory():
    """返回通过风险 API 创建预警的工厂函数。"""
    return create_alert


def create_alert(client: TestClient, **overrides) -> dict:
    """通过 API 创建一条风险预警，供工单测试复用。"""
    payload = {
        "plot_id": "A-03",
        "crop": "水稻",
        "growth_stage": "分蘖期",
        "items": [{"pest_name": "稻飞虱", "count": 46, "confidence": 0.92}],
        "history": [
            {"date": "2026-11-22", "count": 12},
            {"date": "2026-11-24", "count": 18},
            {"date": "2026-11-26", "count": 31},
        ],
        "temperature": 28.0,
        "humidity": 85.0,
    }
    payload.update(overrides)
    response = client.post("/api/risk/assess", json=payload)
    assert response.status_code == 200, response.text
    return response.json()
