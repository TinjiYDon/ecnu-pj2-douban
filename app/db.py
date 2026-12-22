"""数据库连接与通用工具"""
import os

import psycopg2
import psycopg2.extras
from psycopg2.pool import SimpleConnectionPool

DEFAULTS = {
    "host": os.environ.get("DB_HOST", "127.0.0.1"),
    "port": int(os.environ.get("DB_PORT", "5432")),
    "dbname": os.environ.get("DB_NAME", "douban"),
    "user": os.environ.get("DB_USER", "postgres"),
    "password": os.environ.get("DB_PASSWORD", "postgres"),
}

# 连接池：4 个常驻连接，最多 16 个
_pool = None


def pool():
    global _pool
    if _pool is None:
        _pool = SimpleConnectionPool(1, 16, **DEFAULTS)
    return _pool


class tx:
    """with tx() as cur: ...  自动提交/回滚，search_path 已设好"""

    def __enter__(self):
        self.conn = pool().getconn()
        self.cur = self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        self.cur.execute("SET search_path TO douban, public")
        self.cur.execute("SET TIME ZONE 'Asia/Shanghai'")
        return self.cur

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self.conn.commit()
        else:
            self.conn.rollback()
        self.cur.close()
        pool().putconn(self.conn)
        return False


def one(sql, params=None):
    with tx() as cur:
        cur.execute(sql, params or ())
        return cur.fetchone()


def all_(sql, params=None):
    with tx() as cur:
        cur.execute(sql, params or ())
        return cur.fetchall()


def exec_(sql, params=None):
    with tx() as cur:
        cur.execute(sql, params or ())
        return cur.rowcount


def ping():
    with tx() as cur:
        cur.execute("SELECT current_database() AS db, version() AS v, current_schema() AS s")
        return cur.fetchone()
