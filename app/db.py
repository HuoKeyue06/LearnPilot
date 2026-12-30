"""数据库 engine 与会话。SQLite 三个必坑点：check_same_thread=False、WAL、busy_timeout。"""

from collections.abc import Iterator

from sqlalchemy import event
from sqlmodel import Session, SQLModel, create_engine

from .config import BASE_DIR, DATABASE_URL

# SQLite 文件放在 data/ 下，启动前先保证目录存在
if DATABASE_URL.startswith("sqlite:///"):
    db_path = BASE_DIR / DATABASE_URL.removeprefix("sqlite:///")
    db_path.parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(
    DATABASE_URL,
    # 多线程（FastAPI 线程池 / 定时任务）共用 SQLite 必须关掉同线程检查；写锁最多等 15 秒
    connect_args={"check_same_thread": False, "timeout": 15},
)


@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")  # 读写不互锁
    cursor.execute("PRAGMA busy_timeout=15000")  # 并发写时等待而非立刻报 database is locked
    cursor.close()


def init_db() -> None:
    """建表。已存在的表不会重建，后续阶段新增表时自动补建。"""
    SQLModel.metadata.create_all(engine)


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session
