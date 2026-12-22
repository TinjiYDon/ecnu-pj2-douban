"""认证：注册 / 登录 / 会话

密码用 PBKDF2-HMAC-SHA256 加盐哈希（标准库，无需额外依赖）。
演示项目用内存 token 表；生产应换 JWT + 持久化。
"""
import hashlib
import os
import secrets
import time

from . import db

PBKDF2_ROUNDS = 120_000
TOKEN_TTL = 12 * 3600

# token -> (user_id, expire_ts)
_SESSIONS = {}


def hash_password(pw: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, PBKDF2_ROUNDS)
    return "pbkdf2_sha256$%d$%s$%s" % (PBKDF2_ROUNDS, salt.hex(), dk.hex())


def verify_password(pw: str, stored: str) -> bool:
    try:
        algo, rounds, salt_hex, hash_hex = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt_hex), int(rounds))
        return secrets.compare_digest(dk.hex(), hash_hex)
    except Exception:
        return False


def register(username, password, nickname, bio=None):
    """返回 user_id；用户名冲突抛 ValueError（由 API 层转 409）"""
    row = db.one("SELECT 1 FROM app_user WHERE username = %s", (username,))
    if row:
        raise ValueError("用户名已被占用")
    r = db.one(
        """INSERT INTO app_user (username, password_hash, nickname, bio)
           VALUES (%s,%s,%s,%s) RETURNING user_id, username, nickname, created_at""",
        (username, hash_password(password), nickname, bio))
    return dict(r)


def login(username, password):
    r = db.one("SELECT user_id, username, nickname, password_hash FROM app_user WHERE username = %s",
               (username,))
    if not r or not verify_password(password, r["password_hash"]):
        return None
    token = secrets.token_urlsafe(32)
    _SESSIONS[token] = (r["user_id"], time.time() + TOKEN_TTL)
    return {"token": token, "user_id": r["user_id"], "username": r["username"],
            "nickname": r["nickname"]}


def logout(token):
    _SESSIONS.pop(token, None)


def user_from_token(token):
    if not token:
        return None
    v = _SESSIONS.get(token)
    if not v:
        return None
    uid, exp = v
    if time.time() > exp:
        _SESSIONS.pop(token, None)
        return None
    return uid


def session_count():
    now = time.time()
    return sum(1 for _, exp in _SESSIONS.values() if exp > now)
