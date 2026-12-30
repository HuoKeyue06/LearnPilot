"""任务业务逻辑：CRUD、状态流转、写 task_events。

黄金规则：网页、飞书卡片、晚间清单最终都调用这里的同一批函数，业务规则只写一遍。
所有查询必须带 user_id 过滤（多用户隔离的地基）。
"""

import json
import logging
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlmodel import Session, select

from ..constants import (
    ACTIVE_STATUSES,
    DEFAULT_LEAD_MIN,
    EVENT_CANCELLED,
    EVENT_COMPLETED,
    EVENT_CREATED,
    EVENT_DEFERRED,
    EVENT_STARTED,
    EVENT_UPDATED,
    PRIORITIES,
    STATUS_CANCELLED,
    STATUS_DEFERRED,
    STATUS_DONE,
    STATUS_IN_PROGRESS,
    STATUS_TODO,
    TASK_TYPES,
)
from ..models import Task, TaskEvent

logger = logging.getLogger(__name__)

# 允许通过接口写入的字段白名单，防止调用方夹带 status/user_id 等敏感字段
EDITABLE_FIELDS = (
    "title",
    "notes",
    "task_type",
    "estimated_min",
    "hard_deadline",
    "soft_deadline",
    "priority",
    "lead_time_min",
    "scheduled_start",
    "scheduled_end",
)


def _validate_fields(data: dict, creating: bool) -> None:
    """校验用户输入。creating=True 时标题与预估时长必填（FR-02）。"""
    if creating and "estimated_min" not in data:
        raise HTTPException(status_code=400, detail="预估时长 estimated_min 必填")
    if "title" in data and (data["title"] is None or not str(data["title"]).strip()):
        raise HTTPException(status_code=400, detail="标题不能为空")
    if "notes" in data and data["notes"] is None:
        raise HTTPException(status_code=400, detail="备注不能为 null，清空请传空字符串")
    if "estimated_min" in data and (
        not isinstance(data["estimated_min"], int) or data["estimated_min"] <= 0
    ):
        raise HTTPException(status_code=400, detail="预估时长必须是大于 0 的整数分钟")
    if "task_type" in data and data["task_type"] not in TASK_TYPES:
        raise HTTPException(status_code=400, detail="任务类型不在允许范围内")
    if "priority" in data and data["priority"] not in PRIORITIES:
        raise HTTPException(status_code=400, detail="优先级必须是 P0/P1/P2/P3")


def _get_task(session: Session, user_id: str, task_id: str) -> Task:
    task = session.exec(select(Task).where(Task.id == task_id, Task.user_id == user_id)).first()
    if task is None:
        raise HTTPException(status_code=404, detail="资源不存在")
    return task


def _add_event(session: Session, user_id: str, task_id: str, event_type: str, detail: dict) -> None:
    session.add(
        TaskEvent(
            user_id=user_id,
            task_id=task_id,
            event_type=event_type,
            detail_json=json.dumps(detail, ensure_ascii=False, default=str),
        )
    )


def _task_dict(task: Task, now: datetime | None = None) -> dict:
    """离开 Session 前转成 dict，防止 DetachedInstanceError；逾期是实时计算的标记。"""
    now = now or datetime.now()
    data = task.model_dump()
    data["is_overdue"] = (
        task.status in ACTIVE_STATUSES
        and task.scheduled_end is not None
        and task.scheduled_end < now
    )
    return data


def create_task(session: Session, user_id: str, data: dict) -> dict:
    _validate_fields(data, creating=True)
    fields = {key: value for key, value in data.items() if key in EDITABLE_FIELDS}
    fields["title"] = fields["title"].strip()
    task = Task(user_id=user_id, **fields)
    if task.lead_time_min is None:
        # FR-17：提交类默认提前 1 天、作业类提前 2 天提醒，其他类型不默认提醒
        task.lead_time_min = DEFAULT_LEAD_MIN.get(task.task_type)
    session.add(task)
    _add_event(session, user_id, task.id, EVENT_CREATED, {"title": task.title})
    session.commit()
    session.refresh(task)
    return _task_dict(task)


def list_tasks(session: Session, user_id: str, status: str | None = None) -> list[dict]:
    query = select(Task).where(Task.user_id == user_id)
    if status is not None:
        query = query.where(Task.status == status)
    tasks = session.exec(query).all()
    tasks = sorted(tasks, key=lambda t: (t.scheduled_start or datetime.max, t.created_at))
    now = datetime.now()
    return [_task_dict(task, now) for task in tasks]


def get_task(session: Session, user_id: str, task_id: str) -> dict:
    return _task_dict(_get_task(session, user_id, task_id))


def update_task(session: Session, user_id: str, task_id: str, data: dict) -> dict:
    task = _get_task(session, user_id, task_id)
    if task.status in (STATUS_DONE, STATUS_CANCELLED):
        raise HTTPException(status_code=400, detail="已完成或已取消的任务不能编辑")
    _validate_fields(data, creating=False)
    changed = {}
    for key, value in data.items():
        if key in EDITABLE_FIELDS:
            setattr(task, key, value.strip() if key == "title" else value)
            changed[key] = value
    session.add(task)
    _add_event(session, user_id, task_id, EVENT_UPDATED, {"changed": changed})
    session.commit()
    session.refresh(task)
    return _task_dict(task)


def start_task(session: Session, user_id: str, task_id: str) -> dict:
    task = _get_task(session, user_id, task_id)
    if task.status not in (STATUS_TODO, STATUS_DEFERRED):
        raise HTTPException(status_code=400, detail="只有待办或已顺延的任务可以开始")
    task.status = STATUS_IN_PROGRESS
    session.add(task)
    _add_event(session, user_id, task_id, EVENT_STARTED, {})
    session.commit()
    session.refresh(task)
    return _task_dict(task)


def complete_task(
    session: Session, user_id: str, task_id: str, actual_min: int | None = None
) -> dict:
    task = _get_task(session, user_id, task_id)
    if task.status == STATUS_DONE:
        raise HTTPException(status_code=400, detail="任务已完成，不能重复完成")
    if task.status == STATUS_CANCELLED:
        raise HTTPException(status_code=400, detail="已取消的任务不能完成")
    if actual_min is None:
        actual_min = task.estimated_min  # FR-03：一键「同预估」
    if actual_min <= 0:
        raise HTTPException(status_code=400, detail="实际耗时必须是大于 0 的整数分钟")
    task.status = STATUS_DONE
    task.actual_min = actual_min
    task.completed_at = datetime.now()
    session.add(task)
    _add_event(session, user_id, task_id, EVENT_COMPLETED, {"actual_min": actual_min})
    session.commit()
    session.refresh(task)
    return _task_dict(task)


def defer_task(session: Session, user_id: str, task_id: str) -> dict:
    task = _get_task(session, user_id, task_id)
    if task.status in (STATUS_DONE, STATUS_CANCELLED):
        raise HTTPException(status_code=400, detail="已完成或已取消的任务不能顺延")
    if task.status == STATUS_DEFERRED:
        raise HTTPException(status_code=400, detail="任务已顺延，不能重复顺延")
    # 硬截止保护只限制「自动」顺延；这里是用户手动点击，允许操作
    task.status = STATUS_DEFERRED
    task.defer_count += 1
    task.scheduled_start = None
    task.scheduled_end = None
    session.add(task)
    _add_event(session, user_id, task_id, EVENT_DEFERRED, {"defer_count": task.defer_count})
    session.commit()
    session.refresh(task)
    return _task_dict(task)


def cancel_task(session: Session, user_id: str, task_id: str) -> dict:
    task = _get_task(session, user_id, task_id)
    if task.status == STATUS_DONE:
        raise HTTPException(status_code=400, detail="已完成的任务不能取消")
    if task.status == STATUS_CANCELLED:
        raise HTTPException(status_code=400, detail="任务已取消，不能重复取消")
    task.status = STATUS_CANCELLED
    session.add(task)
    _add_event(session, user_id, task_id, EVENT_CANCELLED, {})
    session.commit()
    session.refresh(task)
    return _task_dict(task)


def get_today_plan(session: Session, user_id: str, now: datetime | None = None) -> dict:
    """今日聚合（FR-11 首屏数据）：今日已排程 + 未排程待办 + 逾期标记。P0 不做自动排程。"""
    now = now or datetime.now()
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    day_end = day_start + timedelta(days=1)
    tasks = session.exec(
        select(Task).where(Task.user_id == user_id, Task.status != STATUS_CANCELLED)
    ).all()
    scheduled, unscheduled, overdue = [], [], []
    for task in tasks:
        data = _task_dict(task, now)
        if task.scheduled_start is not None and day_start <= task.scheduled_start < day_end:
            scheduled.append(data)
        elif task.status in ACTIVE_STATUSES and task.scheduled_start is None:
            unscheduled.append(data)
        if data["is_overdue"]:
            overdue.append(data)
    scheduled.sort(key=lambda t: t["scheduled_start"])
    done_count = sum(1 for t in scheduled if t["status"] == STATUS_DONE)
    return {
        "date": str(now.date()),
        "scheduled": scheduled,
        "unscheduled": unscheduled,
        "overdue": overdue,
        "done_count": done_count,
        "scheduled_count": len(scheduled),
    }
