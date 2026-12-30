"""集中读取 .env 配置。全项目只有这里读环境变量，其他文件一律从本模块 import。"""

import os
from pathlib import Path

from dotenv import load_dotenv

# 项目根目录（app/ 的上一级），保证从任何位置启动都能找到 .env
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

APP_ENV: str = os.getenv("APP_ENV", "dev")
APP_PASSWORD: str = os.getenv("APP_PASSWORD", "")
DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///data/tasknest.db")
