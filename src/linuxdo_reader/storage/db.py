from __future__ import annotations

import sqlite3
from pathlib import Path

from ..config.settings import load_settings
from .schema import SCHEMA_SQL


def db_path() -> Path:
    """解析数据库路径。"""
    database_url = load_settings().database_url
    raw = database_url[5:] if database_url.startswith("file:") else database_url
    path = Path(raw)
    return path if path.is_absolute() else Path.cwd() / path


def connect() -> sqlite3.Connection:
    """创建数据库连接。"""
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_database() -> None:
    """初始化数据库表结构。"""
    with connect() as conn:
        conn.executescript(SCHEMA_SQL)
