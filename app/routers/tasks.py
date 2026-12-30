"""任务接口层：只收参数、调 service、组装响应，不写 SQL 和业务规则。"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, NaiveDatetime
from sqlmodel import Session

from ..constants import DEFAULT_PRIORITY, DEFAULT_TASK_TYPE
from ..db import get_session
from ..deps import get_current_user_id, verify_app_token
from ..services import task_service

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"], dependencies=[Depends(verify_app_token)])


class TaskCreate(BaseModel):
    title: str
    estimated_min: int
    notes: str = ""
    task_type: str = DEFAULT_TASK_TYPE
    hard_deadline: NaiveDatetime | None = None
    soft_deadline: NaiveDatetime | None = None
    priority: str = DEFAULT_PRIORITY
    lead_time_min: int | None = None
    scheduled_start: NaiveDatetime | None = None
    scheduled_end: NaiveDatetime | None = None


class TaskUpdate(BaseModel):
    title: str | None = None
    notes: str | None = None
    task_type: str | None = None
    estimated_min: int | None = None
    hard_deadline: NaiveDatetime | None = None
    soft_deadline: NaiveDatetime | None = None
    priority: str | None = None
    lead_time_min: int | None = None
    scheduled_start: NaiveDatetime | None = None
    scheduled_end: NaiveDatetime | None = None


class CompleteBody(BaseModel):
    actual_min: int | None = None


@router.post("")
def create_task(
    body: TaskCreate,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_current_user_id),
) -> dict:
    data = task_service.create_task(session, user_id, body.model_dump())
    return {"ok": True, "data": data}


@router.get("")
def list_tasks(
    status: str | None = None,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_current_user_id),
) -> dict:
    data = task_service.list_tasks(session, user_id, status)
    return {"ok": True, "data": data}


@router.get("/{task_id}")
def get_task(
    task_id: str,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_current_user_id),
) -> dict:
    return {"ok": True, "data": task_service.get_task(session, user_id, task_id)}


@router.patch("/{task_id}")
def update_task(
    task_id: str,
    body: TaskUpdate,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_current_user_id),
) -> dict:
    # exclude_unset：只提交用户真正改了的字段，未填的字段保持原值
    data = task_service.update_task(session, user_id, task_id, body.model_dump(exclude_unset=True))
    return {"ok": True, "data": data}


@router.post("/{task_id}/start")
def start_task(
    task_id: str,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_current_user_id),
) -> dict:
    return {"ok": True, "data": task_service.start_task(session, user_id, task_id)}


@router.post("/{task_id}/complete")
def complete_task(
    task_id: str,
    body: CompleteBody | None = None,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_current_user_id),
) -> dict:
    actual_min = body.actual_min if body else None
    data = task_service.complete_task(session, user_id, task_id, actual_min)
    return {"ok": True, "data": data}


@router.post("/{task_id}/defer")
def defer_task(
    task_id: str,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_current_user_id),
) -> dict:
    return {"ok": True, "data": task_service.defer_task(session, user_id, task_id)}


@router.post("/{task_id}/cancel")
def cancel_task(
    task_id: str,
    session: Session = Depends(get_session),
    user_id: str = Depends(get_current_user_id),
) -> dict:
    return {"ok": True, "data": task_service.cancel_task(session, user_id, task_id)}
