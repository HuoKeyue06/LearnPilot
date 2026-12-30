"""今日计划接口层。P0 只做聚合展示；P1 再加重排 /recompute。"""

from fastapi import APIRouter, Depends
from sqlmodel import Session

from ..db import get_session
from ..deps import get_current_user_id, verify_app_token
from ..services import task_service

router = APIRouter(prefix="/api/v1/plans", tags=["plans"], dependencies=[Depends(verify_app_token)])


@router.get("/today")
def get_today_plan(
    session: Session = Depends(get_session),
    user_id: str = Depends(get_current_user_id),
) -> dict:
    return {"ok": True, "data": task_service.get_today_plan(session, user_id)}
