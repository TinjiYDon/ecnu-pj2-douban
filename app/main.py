"""「新豆瓣」后端 API —— FastAPI + PostgreSQL

启动：
    uvicorn app.main:app --host 127.0.0.1 --port 8000

所有接口统一返回 JSON；错误统一为 {"error": {"code": ..., "message": ...}}
"""
import os
import sys

from fastapi import FastAPI, Request, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import auth, db, services as svc          # noqa: E402

app = FastAPI(title="新豆瓣 API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
                   allow_headers=["*"])


# ------------------------------------------------------------ 统一错误
@app.exception_handler(svc.BizError)
async def biz_error_handler(request: Request, exc: svc.BizError):
    return JSONResponse(status_code=exc.status,
                        content={"error": {"code": exc.code, "message": exc.msg}})


# ------------------------------------------------------------ 认证依赖
def current_user(request: Request):
    tok = request.headers.get("X-Token") or request.query_params.get("token")
    if not tok:
        authz = request.headers.get("Authorization", "")
        if authz.startswith("Bearer "):
            tok = authz[7:]
    uid = auth.user_from_token(tok)
    if uid is None:
        raise svc.BizError(401, "UNAUTHORIZED", "请先登录")
    return uid


def optional_user(request: Request):
    tok = request.headers.get("X-Token") or request.query_params.get("token")
    if not tok:
        authz = request.headers.get("Authorization", "")
        if authz.startswith("Bearer "):
            tok = authz[7:]
    return auth.user_from_token(tok)


# ------------------------------------------------------------ 请求体
class RegisterIn(BaseModel):
    username: str = Field(..., min_length=3, max_length=30)
    password: str = Field(..., min_length=6, max_length=72)
    nickname: str = Field(..., min_length=1, max_length=50)
    bio: str | None = Field(None, max_length=300)


class LoginIn(BaseModel):
    username: str
    password: str


class StatusIn(BaseModel):
    status: str


class ReviewIn(BaseModel):
    rating: int
    content: str | None = Field(None, max_length=600)


class ListIn(BaseModel):
    title: str = Field(..., min_length=1, max_length=100)
    description: str | None = Field(None, max_length=500)
    is_public: bool = True


class ListItemIn(BaseModel):
    movie_id: int
    note: str | None = Field(None, max_length=300)


# ============================================================ 健康检查
@app.get("/api/health")
def health():
    info = db.ping()
    return {"ok": True, "db": info["db"], "schema": info["s"],
            "server": info["v"].split(",")[0], "sessions": auth.session_count()}


@app.get("/api/stats")
def stats():
    return dict(svc.stats_overview())


# ============================================================ 账号
@app.post("/api/register")
def api_register(body: RegisterIn):
    try:
        u = auth.register(body.username, body.password, body.nickname, body.bio)
    except ValueError as e:
        raise svc.BizError(409, "USERNAME_TAKEN", str(e))
    except Exception as e:
        msg = str(e)
        if "app_user_username_format" in msg:
            raise svc.BizError(400, "BAD_USERNAME", "用户名只能由字母数字下划线组成，长度 3~30")
        if "unique" in msg.lower() or "duplicate" in msg.lower():
            raise svc.BizError(409, "USERNAME_TAKEN", "用户名已被占用")
        if "app_user_nickname_not_blank" in msg:
            raise svc.BizError(400, "BAD_NICKNAME", "昵称不能为空")
        raise svc.BizError(500, "DB_ERROR", msg)
    sess = auth.login(body.username, body.password)
    return {"user": u, **sess}


@app.post("/api/login")
def api_login(body: LoginIn):
    r = auth.login(body.username, body.password)
    if not r:
        raise svc.BizError(401, "BAD_CREDENTIALS", "用户名或密码错误")
    return r


@app.post("/api/logout")
def api_logout(request: Request):
    tok = request.headers.get("X-Token") or request.query_params.get("token")
    auth.logout(tok)
    return {"ok": True}


@app.get("/api/me")
def api_me(request: Request):
    uid = current_user(request)
    return svc.profile(uid, viewer_id=uid)


@app.get("/api/users/{user_id}")
def api_user(user_id: int, request: Request):
    return svc.profile(user_id, viewer_id=optional_user(request))


# ============================================================ 作品
@app.get("/api/movies")
def api_movies(q: str | None = None, tag: str | None = None,
               year: int | None = None, sort: str = "rating",
               limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
    return svc.list_movies(q=q, tag=tag, year=year, sort=sort, limit=limit, offset=offset)


@app.get("/api/movies/{movie_id}")
def api_movie(movie_id: int, request: Request):
    return svc.movie_detail(movie_id, viewer_id=optional_user(request))


@app.get("/api/tags")
def api_tags():
    return svc.all_tags()


@app.get("/api/ranking")
def api_ranking(limit: int = Query(10, ge=1, le=100), min_count: int = Query(1, ge=0)):
    return svc.ranking(limit=limit, min_count=min_count)


# ============================================================ 状态 / 评分
@app.post("/api/movies/{movie_id}/status")
def api_set_status(movie_id: int, body: StatusIn, request: Request):
    uid = current_user(request)
    return svc.set_status(uid, movie_id, body.status)


@app.put("/api/movies/{movie_id}/review")
def api_upsert_review(movie_id: int, body: ReviewIn, request: Request):
    uid = current_user(request)
    return svc.upsert_review(uid, movie_id, body.rating, body.content)


@app.delete("/api/reviews/{review_id}")
def api_delete_review(review_id: int, request: Request):
    uid = current_user(request)
    return svc.delete_review(uid, review_id)


@app.get("/api/reviews")
def api_reviews(movie_id: int | None = None, user_id: int | None = None,
                limit: int = Query(20, ge=1, le=200), request: Request = None):
    return svc.list_reviews(movie_id=movie_id, user_id=user_id, limit=limit,
                            viewer_id=optional_user(request))


# ============================================================ 点赞
@app.post("/api/reviews/{review_id}/like")
def api_like(review_id: int, request: Request):
    uid = current_user(request)
    return svc.like_review(uid, review_id)


@app.delete("/api/reviews/{review_id}/like")
def api_unlike(review_id: int, request: Request):
    uid = current_user(request)
    return svc.unlike_review(uid, review_id)


# ============================================================ 片单
@app.post("/api/lists")
def api_create_list(body: ListIn, request: Request):
    uid = current_user(request)
    try:
        return svc.create_list(uid, body.title, body.description, body.is_public)
    except Exception as e:
        if "curated_list_owner_title_uniq" in str(e):
            raise svc.BizError(409, "LIST_TITLE_TAKEN", "你已经有一个同名片单")
        raise


@app.get("/api/lists")
def api_lists(owner_id: int | None = None, request: Request = None):
    return svc.list_lists(owner_id=owner_id, viewer_id=optional_user(request))


@app.get("/api/lists/{list_id}")
def api_list_detail(list_id: int, request: Request):
    return svc.list_detail(list_id, viewer_id=optional_user(request))


@app.post("/api/lists/{list_id}/items")
def api_add_item(list_id: int, body: ListItemIn, request: Request):
    uid = current_user(request)
    return svc.add_list_item(uid, list_id, body.movie_id, body.note)


@app.delete("/api/lists/{list_id}/items/{movie_id}")
def api_remove_item(list_id: int, movie_id: int, request: Request):
    uid = current_user(request)
    return svc.remove_list_item(uid, list_id, movie_id)


@app.delete("/api/lists/{list_id}")
def api_delete_list(list_id: int, request: Request):
    uid = current_user(request)
    return svc.delete_list(uid, list_id)


# ============================================================ 关注与动态
@app.post("/api/users/{target_id}/follow")
def api_follow(target_id: int, request: Request):
    uid = current_user(request)
    return svc.follow(uid, target_id)


@app.delete("/api/users/{target_id}/follow")
def api_unfollow(target_id: int, request: Request):
    uid = current_user(request)
    return svc.unfollow(uid, target_id)


@app.get("/api/users/{user_id}/following")
def api_following(user_id: int):
    return svc.following(user_id)


@app.get("/api/users/{user_id}/followers")
def api_followers(user_id: int):
    return svc.followers(user_id)


@app.get("/api/feed")
def api_feed(request: Request, limit: int = Query(30, ge=1, le=100)):
    uid = current_user(request)
    return svc.feed(uid, limit=limit)


# ============================================================ 极简前端
STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")
if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", response_class=HTMLResponse)
def index():
    p = os.path.join(STATIC_DIR, "index.html")
    if not os.path.exists(p):
        return HTMLResponse("<h1>新豆瓣</h1><p>前端未安装</p>", status_code=404)
    with open(p, encoding="utf-8") as f:
        return HTMLResponse(f.read())
