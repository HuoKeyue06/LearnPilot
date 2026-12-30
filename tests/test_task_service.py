"""task_service 单测：状态流转、事件记录、user_id 隔离、输入校验。"""

from datetime import datetime, timedelta

import pytest
from fastapi import HTTPException
from sqlmodel import select

from app.constants import (
    EVENT_COMPLETED,
    EVENT_CREATED,
    EVENT_STARTED,
    STATUS_DONE,
    STATUS_IN_PROGRESS,
    TYPE_SUBMIT,
)
from app.models import TaskEvent
from app.services import task_service
from tests.conftest import TEST_USER


def _make_task(session, **extra):
    data = {"title": "写实验报告", "estimated_min": 120}
    data.update(extra)
    return task_service.create_task(session, TEST_USER, data)


def test_create_defaults_and_event(session):
    task = _make_task(session, task_type=TYPE_SUBMIT)
    assert task["status"] == "todo"
    # FR-17：提交类默认提前 1 天（1440 分钟）提醒
    assert task["lead_time_min"] == 1440
    events = session.exec(select(TaskEvent).where(TaskEvent.task_id == task["id"])).all()
    assert [e.event_type for e in events] == [EVENT_CREATED]


def test_create_requires_positive_estimate(session):
    with pytest.raises(HTTPException) as err:
        _make_task(session, estimated_min=0)
    assert err.value.status_code == 400


def test_start_then_complete_with_default_actual(session):
    task = _make_task(session)
    started = task_service.start_task(session, TEST_USER, task["id"])
    assert started["status"] == STATUS_IN_PROGRESS
    done = task_service.complete_task(session, TEST_USER, task["id"])
    assert done["status"] == STATUS_DONE
    assert done["actual_min"] == 120  # 未填实际耗时 → 同预估
    assert done["completed_at"] is not None
    events = session.exec(select(TaskEvent).where(TaskEvent.task_id == task["id"])).all()
    assert [e.event_type for e in events] == [EVENT_CREATED, EVENT_STARTED, EVENT_COMPLETED]


def test_complete_twice_rejected(session):
    task = _make_task(session)
    task_service.complete_task(session, TEST_USER, task["id"], actual_min=90)
    with pytest.raises(HTTPException) as err:
        task_service.complete_task(session, TEST_USER, task["id"])
    assert err.value.status_code == 400


def test_defer_clears_schedule_and_counts(session):
    start = datetime.now() + timedelta(hours=1)
    task = _make_task(session, scheduled_start=start, scheduled_end=start + timedelta(hours=2))
    deferred = task_service.defer_task(session, TEST_USER, task["id"])
    assert deferred["status"] == "deferred"
    assert deferred["defer_count"] == 1
    assert deferred["scheduled_start"] is None
    with pytest.raises(HTTPException):
        task_service.defer_task(session, TEST_USER, task["id"])


def test_user_id_isolation(session):
    task = _make_task(session)
    with pytest.raises(HTTPException) as err:
        task_service.get_task(session, "other-user", task["id"])
    assert err.value.status_code == 404
    assert task_service.list_tasks(session, "other-user") == []
    plan = task_service.get_today_plan(session, "other-user")
    assert plan["scheduled"] == [] and plan["unscheduled"] == []


def test_update_rejects_null_title_and_done_task(session):
    task = _make_task(session)
    with pytest.raises(HTTPException) as err:
        task_service.update_task(session, TEST_USER, task["id"], {"title": None})
    assert err.value.status_code == 400
    task_service.complete_task(session, TEST_USER, task["id"])
    with pytest.raises(HTTPException):
        task_service.update_task(session, TEST_USER, task["id"], {"title": "改标题"})


def test_today_plan_groups_and_overdue(session):
    now = datetime(2026, 1, 1, 12, 0)  # 固定基准时间，避免凌晨跑测试时跨天
    past = now - timedelta(hours=3)
    _make_task(
        session, title="逾期任务", scheduled_start=past, scheduled_end=past + timedelta(hours=1)
    )
    _make_task(
        session, title="今日任务", scheduled_start=now, scheduled_end=now + timedelta(hours=1)
    )
    _make_task(session, title="未排程任务")
    plan = task_service.get_today_plan(session, TEST_USER, now=now)
    assert [t["title"] for t in plan["overdue"]] == ["逾期任务"]
    assert [t["title"] for t in plan["unscheduled"]] == ["未排程任务"]
    assert plan["scheduled_count"] == 2
    assert plan["done_count"] == 0
