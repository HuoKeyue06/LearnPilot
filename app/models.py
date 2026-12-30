"""SQLModel 数据表定义。P0 只建 5 张表：User / Task / TaskEvent / Notification / UserSettings。

通用约定：主键为 str UUID；业务表都带 user_id 索引；时间一律 datetime.now() 本地时间。
"""

from datetime import datetime
from uuid import uuid4

from pydantic import NaiveDatetime
from sqlalchemy import Index
from sqlmodel import Field, SQLModel

from .constants import DEFAULT_PRIORITY, DEFAULT_TASK_TYPE, STATUS_TODO

# 全项目统一本地无时区时间（datetime.now()）。新版 sqlmodel 默认把 datetime 当 UTC 存储，
# 必须用 NaiveDatetime 标注才会按本地时间原样存取，否则排程会差 8 小时。


def new_uuid() -> str:
    return str(uuid4())


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    username: str = ""
    created_at: NaiveDatetime = Field(default_factory=datetime.now)


class Task(SQLModel, table=True):
    __tablename__ = "tasks"
    # PERF-01：提醒扫描与列表查询走复合索引，避免全表扫描
    __table_args__ = (
        Index("ix_tasks_user_status", "user_id", "status"),
        Index("ix_tasks_user_scheduled_start", "user_id", "scheduled_start"),
    )

    id: str = Field(default_factory=new_uuid, primary_key=True)
    user_id: str = Field(index=True)
    title: str
    notes: str = ""
    task_type: str = DEFAULT_TASK_TYPE
    estimated_min: int
    actual_min: int | None = None
    hard_deadline: NaiveDatetime | None = None
    soft_deadline: NaiveDatetime | None = None
    priority: str = DEFAULT_PRIORITY
    status: str = Field(default=STATUS_TODO, index=True)
    scheduled_start: NaiveDatetime | None = None
    scheduled_end: NaiveDatetime | None = None
    is_shrunk: bool = False
    defer_count: int = 0
    # P2 学习路线节点关联，P0 阶段恒为空，仅预留字段
    node_id: str | None = None
    lead_time_min: int | None = None
    source: str = "form"
    created_at: NaiveDatetime = Field(default_factory=datetime.now)
    completed_at: NaiveDatetime | None = None


class TaskEvent(SQLModel, table=True):
    __tablename__ = "task_events"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    user_id: str = Field(index=True)
    task_id: str = Field(index=True)
    event_type: str
    detail_json: str = "{}"
    created_at: NaiveDatetime = Field(default_factory=datetime.now)


class Notification(SQLModel, table=True):
    __tablename__ = "notifications"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    user_id: str = Field(index=True)
    # FR-10 防重发：靠数据库唯一约束 + 捕获 IntegrityError，而不是先查后插
    dedupe_key: str = Field(unique=True, index=True)
    channel: str
    event_type: str
    status: str
    error_msg: str = ""
    created_at: NaiveDatetime = Field(default_factory=datetime.now)


class UserSettings(SQLModel, table=True):
    __tablename__ = "user_settings"

    user_id: str = Field(primary_key=True)
    wake_time: str = "07:30"
    sleep_time: str = "23:30"
    morning_brief_time: str = "08:00"
    evening_review_time: str = "21:30"
    quiet_start: str = "23:00"
    quiet_end: str = "07:00"
    daily_notify_cap: int = 8
    autonomy_level: str = "L1"
    llm_enabled: bool = True
    feishu_open_id: str = ""
