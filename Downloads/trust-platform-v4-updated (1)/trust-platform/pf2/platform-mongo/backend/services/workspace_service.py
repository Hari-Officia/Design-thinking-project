"""
backend/services/workspace_service.py
Workspace + result persistence using MongoDB (Motor async).
Collections: workspaces, results
"""
from datetime import datetime
from uuid import uuid4
from loguru import logger
from backend.db.mongo import get_db


async def create(email: str, name: str, description: str = "") -> dict:
    db = get_db()
    ws = {
        "id":          str(uuid4())[:8],
        "owner":       email,
        "name":        name,
        "description": description,
        "created_at":  datetime.utcnow(),
    }
    await db.workspaces.insert_one(ws)
    ws.pop("_id", None)
    logger.info(f"Workspace created: [{name}] for {email}")
    return ws


async def list_ws(email: str) -> list:
    db      = get_db()
    cursor  = db.workspaces.find({"owner": email}, {"_id": 0})
    ws_list = await cursor.to_list(length=100)
    for w in ws_list:
        w["total"] = await db.results.count_documents(
            {"owner": email, "workspace_id": w["id"]}
        )
    return ws_list


async def delete(email: str, ws_id: str) -> dict:
    db = get_db()
    await db.workspaces.delete_one({"owner": email, "id": ws_id})
    res = await db.results.delete_many({"owner": email, "workspace_id": ws_id})
    logger.info(f"Deleted workspace {ws_id}, {res.deleted_count} results removed")
    return {"success": True}


async def save_result(email: str, ws_id: str, data: dict) -> None:
    db = get_db()
    # Remove non-serialisable keys
    data.pop("_id", None)
    data.update({
        "owner":        email,
        "workspace_id": ws_id,
        "saved_at":     datetime.utcnow(),
    })
    await db.results.insert_one(data)


async def get_results(email: str, ws_id: str) -> list:
    db     = get_db()
    cursor = db.results.find(
        {"owner": email, "workspace_id": ws_id},
        {"_id": 0}
    ).sort("saved_at", -1)
    return await cursor.to_list(length=500)


async def get_all_results(email: str) -> list:
    db     = get_db()
    cursor = db.results.find({"owner": email}, {"_id": 0})
    return await cursor.to_list(length=1000)
