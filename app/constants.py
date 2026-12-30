"""状态、优先级、事件类型等字符串常量集中地，避免魔法字符串散落各处写错。"""

# 自用期唯一用户（由 deps.get_current_user_id 提供，业务函数不许硬编码）
LOCAL_USER_ID = "local-user"

# 任务状态（FR-03）：overdue 是实时计算的标记，不存库
STATUS_TODO = "todo"
STATUS_IN_PROGRESS = "in_progress"
STATUS_DONE = "done"
STATUS_DEFERRED = "deferred"
STATUS_CANCELLED = "cancelled"
TASK_STATUSES = (STATUS_TODO, STATUS_IN_PROGRESS, STATUS_DONE, STATUS_DEFERRED, STATUS_CANCELLED)
# 未完成状态：逾期标记只对这两种状态计算
ACTIVE_STATUSES = (STATUS_TODO, STATUS_IN_PROGRESS)

# 优先级：P0 最高；硬截止保护看 hard_deadline 字段，不看优先级
PRIORITIES = ("P0", "P1", "P2", "P3")
DEFAULT_PRIORITY = "P1"

# 任务类型：提交 / 作业 / 学习 / 琐事 / 个人 / 其他
TYPE_SUBMIT = "submit"
TYPE_HOMEWORK = "homework"
TYPE_STUDY = "study"
TYPE_CHORE = "chore"
TYPE_PERSONAL = "personal"
TYPE_OTHER = "other"
TASK_TYPES = (TYPE_SUBMIT, TYPE_HOMEWORK, TYPE_STUDY, TYPE_CHORE, TYPE_PERSONAL, TYPE_OTHER)
DEFAULT_TASK_TYPE = TYPE_STUDY

# FR-17：提交类默认提前 1 天提醒，作业类默认提前 2 天（单位：分钟）
DEFAULT_LEAD_MIN = {TYPE_SUBMIT: 24 * 60, TYPE_HOMEWORK: 2 * 24 * 60}

# task_events 事件类型
EVENT_CREATED = "created"
EVENT_UPDATED = "updated"
EVENT_STARTED = "started"
EVENT_COMPLETED = "completed"
EVENT_DEFERRED = "deferred"
EVENT_CANCELLED = "cancelled"

# 通知渠道与状态（P0 第二批飞书推送时使用）
CHANNEL_FEISHU = "feishu"
NOTIFY_PENDING = "pending"
NOTIFY_SENT = "sent"
NOTIFY_FAILED = "failed"
