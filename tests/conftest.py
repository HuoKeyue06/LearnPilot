"""公共 fixture：每个测试用独立的内存 SQLite，绝不碰真实 tasknest.db。"""

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app import models  # noqa: F401  导入以注册全部表定义

TEST_USER = "test-user"


@pytest.fixture()
def session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,  # 内存库必须让所有连接共用同一个连接，否则表会消失
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()
