"""FastAPI 装配：启动建表、注册路由、健康检查、全局异常兜底。"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlmodel import Session

from .constants import LOCAL_USER_ID
from .db import engine, init_db
from .models import User, UserSettings
from .routers import plans, tasks

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger(__name__)


def _ensure_local_user() -> None:
    """自用期启动时保证本地用户与默认设置存在。"""
    with Session(engine) as session:
        if session.get(User, LOCAL_USER_ID) is None:
            session.add(User(id=LOCAL_USER_ID, username="本地用户"))
        if session.get(UserSettings, LOCAL_USER_ID) is None:
            session.add(UserSettings(user_id=LOCAL_USER_ID))
        session.commit()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # FastAPI 要求 lifespan 必须是 async 上下文管理器，这是框架要求，业务代码仍全部用同步 def
    init_db()
    _ensure_local_user()
    yield


app = FastAPI(title="TaskNest（拾序）", lifespan=lifespan)
app.include_router(tasks.router)
app.include_router(plans.router)


@app.get("/api/v1/health", tags=["health"])
def health() -> dict:
    """健康检查不需要口令（EXT-06），其余 /api/v1/* 全部要过 verify_app_token。"""
    return {"ok": True, "data": {"status": "ok"}}


@app.exception_handler(Exception)
def unhandled_error(request: Request, _exc: Exception) -> JSONResponse:
    logger.exception("未处理异常: %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"ok": False, "detail": "服务器内部错误"})
