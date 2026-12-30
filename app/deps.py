"""FastAPI 依赖：访问口令校验与当前用户。自用期只有一个本地用户。"""

import secrets

from fastapi import Header, HTTPException

from .config import APP_PASSWORD
from .constants import LOCAL_USER_ID


def get_current_user_id() -> str:
    """自用期固定返回本地用户；P3 多用户时改为从登录态解析，业务代码不用动。"""
    return LOCAL_USER_ID


def verify_app_token(x_app_token: str = Header(default="", alias="X-App-Token")) -> None:
    """SEC-01：所有业务接口必须带口令请求头。未配置口令时拒绝服务，绝不裸奔。"""
    if not APP_PASSWORD:
        raise HTTPException(status_code=500, detail="服务端未配置 APP_PASSWORD，请在 .env 中设置")
    # compare_digest 防时序攻击；功能上等价于 != 比较
    if not secrets.compare_digest(x_app_token, APP_PASSWORD):
        raise HTTPException(status_code=401, detail="未授权或口令错误")
