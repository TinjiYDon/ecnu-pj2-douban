"""业务逻辑层：作品 / 评分 / 短评 / 片单 / 关注

所有 SQL 都写在这里，API 层只做参数校验与响应组装。
"""
import psycopg2
import psycopg2.errors as pgerr

from . import db

# ============================================================ 错误类型


class BizError(Exception):
    """业务错误：带 HTTP 状态码与机器可读 code"""
    def __init__(self, status, code, msg):
        super().__init__(msg)
        self.status = status
        self.code = code
        self.msg = msg


# ============================================================ 作品

MOVIE_COLS = """m.movie_id, m.title, m.original_title, m.year, m.country,
                m.duration_min, m.summary, m.summary_source, m.cover_url,
                m.douban_url, m.douban_rating, m.media_type,
                m.rating_count, m.rating_avg"""


def movie_tags(movie_ids):
    """一次查出多部作品的标签，避免 N+1"""
    if not movie_ids:
        return {}
    rows = db.all_("""SELECT mt.movie_id, t.name
                      FROM movie_tag mt JOIN tag t USING (tag_id)
                      WHERE mt.movie_id = ANY(%s)
                      ORDER BY t.name""", (list(movie_ids),))
    out = {}
    for r in rows:
        out.setdefault(r["movie_id"], []).append(r["name"])
    return out


def list_movies(q=None, tag=None, year=None, sort="rating", limit=20, offset=0):
    """作品列表。sort: rating(高分榜) | year(新片) | title"""
    where, params = ["TRUE"], []
    if q:
        where.append("m.title ILIKE %s")
        params.append("%" + q + "%")
    if tag:
        where.append("EXISTS (SELECT 1 FROM movie_tag mt JOIN tag t USING (tag_id) "
                     "WHERE mt.movie_id = m.movie_id AND t.name = %s)")
        params.append(tag)
    if year:
        where.append("m.year = %s")
        params.append(year)
    sql_where = " AND ".join(where)

    order = {
        "rating": "m.rating_avg DESC NULLS LAST, m.rating_count DESC, m.year DESC NULLS LAST",
        "year": "m.year DESC NULLS LAST, m.rating_avg DESC NULLS LAST",
        "title": "m.title ASC",
    }.get(sort, "m.rating_avg DESC NULLS LAST")

    total = db.one("SELECT count(*) AS n FROM movie m WHERE " + sql_where, params)["n"]
    rows = db.all_("SELECT " + MOVIE_COLS + " FROM movie m WHERE " + sql_where +
                   " ORDER BY " + order + " LIMIT %s OFFSET %s",
                   params + [limit, offset])
    items = [dict(r) for r in rows]
    tg = movie_tags([i["movie_id"] for i in items])
    for i in items:
        i["tags"] = tg.get(i["movie_id"], [])
    return {"total": total, "limit": limit, "offset": offset, "items": items}


def movie_detail(movie_id, viewer_id=None):
    r = db.one("SELECT " + MOVIE_COLS + " FROM movie m WHERE m.movie_id = %s", (movie_id,))
    if not r:
        raise BizError(404, "MOVIE_NOT_FOUND", "作品不存在")
    m = dict(r)
    m["tags"] = movie_tags([movie_id]).get(movie_id, [])
    # 星级分布：1~5 星各多少人
    dist = {i: 0 for i in range(1, 6)}
    for row in db.all_("SELECT rating, count(*) AS n FROM review WHERE movie_id = %s "
                       "GROUP BY rating", (movie_id,)):
        dist[row["rating"]] = row["n"]
    m["rating_distribution"] = [{"star": k, "count": dist[k]} for k in range(5, 0, -1)]
    m["credits"] = movie_credits(movie_id)
    m["reviews"] = list_reviews(movie_id=movie_id, limit=50, viewer_id=viewer_id)["items"]
    if viewer_id:
        w = db.one("SELECT status FROM watch_status WHERE user_id=%s AND movie_id=%s",
                   (viewer_id, movie_id))
        rv = db.one("SELECT review_id, rating, content FROM review WHERE user_id=%s AND movie_id=%s",
                    (viewer_id, movie_id))
        m["my_status"] = w["status"] if w else None
        m["my_review"] = dict(rv) if rv else None
    return m


def movie_credits(movie_id):
    rows = db.all_("""SELECT p.name, mc.role, mc.ord
                      FROM movie_credit mc JOIN person p USING (person_id)
                      WHERE mc.movie_id = %s ORDER BY mc.role, mc.ord""", (movie_id,))
    out = {"director": [], "actor": [], "writer": []}
    for r in rows:
        out[r["role"]].append(r["name"])
    return out


def all_tags():
    return db.all_("""SELECT t.tag_id, t.name, t.source, count(mt.movie_id) AS movie_count
                      FROM tag t LEFT JOIN movie_tag mt USING (tag_id)
                      GROUP BY t.tag_id ORDER BY movie_count DESC, t.name""")


def ranking(limit=10, min_count=1):
    """高分榜单：只收评分人数 >= min_count 的，避免 1 人打 5 星霸榜"""
    rows = db.all_("""SELECT movie_id, title, year, rating_avg, rating_count, cover_url
                      FROM movie WHERE rating_count >= %s
                      ORDER BY rating_avg DESC, rating_count DESC LIMIT %s""",
                   (min_count, limit))
    return [dict(r) for r in rows]


# ============================================================ 状态 / 评分 / 短评

VALID_STATUS = ("wish", "doing", "done")


def set_status(user_id, movie_id, status):
    if status not in VALID_STATUS:
        raise BizError(400, "BAD_STATUS", "status 只能是 wish/doing/done")
    if not db.one("SELECT 1 FROM movie WHERE movie_id=%s", (movie_id,)):
        raise BizError(404, "MOVIE_NOT_FOUND", "作品不存在")
    db.exec_("""INSERT INTO watch_status (user_id, movie_id, status) VALUES (%s,%s,%s)
                ON CONFLICT (user_id, movie_id) DO UPDATE SET status = EXCLUDED.status""",
             (user_id, movie_id, status))
    return {"movie_id": movie_id, "status": status}


def upsert_review(user_id, movie_id, rating, content):
    if not isinstance(rating, int) or not (1 <= rating <= 5):
        raise BizError(400, "BAD_RATING", "评分必须是 1~5 的整数")
    if content is not None and len(content) > 600:
        raise BizError(400, "CONTENT_TOO_LONG", "短评最多 600 字")
    if not db.one("SELECT 1 FROM movie WHERE movie_id=%s", (movie_id,)):
        raise BizError(404, "MOVIE_NOT_FOUND", "作品不存在")
    try:
        r = db.one("""INSERT INTO review (user_id, movie_id, rating, content)
                      VALUES (%s,%s,%s,%s)
                      ON CONFLICT (user_id, movie_id)
                      DO UPDATE SET rating = EXCLUDED.rating, content = EXCLUDED.content
                      RETURNING review_id, rating, content, created_at, updated_at""",
                   (user_id, movie_id, rating, content))
    except psycopg2.Error as e:
        raise BizError(500, "DB_ERROR", str(e))
    out = dict(r)
    out["movie_stats"] = db.one("SELECT rating_count, rating_avg FROM movie WHERE movie_id=%s",
                                (movie_id,))
    return out


def delete_review(user_id, review_id):
    n = db.exec_("DELETE FROM review WHERE review_id=%s AND user_id=%s", (review_id, user_id))
    if n == 0:
        raise BizError(404, "REVIEW_NOT_FOUND", "短评不存在或不属于当前用户")
    return {"deleted": review_id}


def list_reviews(movie_id=None, user_id=None, limit=20, viewer_id=None):
    where, params = [], []
    if movie_id is not None:
        where.append("r.movie_id = %s")
        params.append(movie_id)
    if user_id is not None:
        where.append("r.user_id = %s")
        params.append(user_id)
    sql_where = " AND ".join(where) if where else "TRUE"
    rows = db.all_("""SELECT r.review_id, r.rating, r.content, r.like_count,
                             r.created_at, r.updated_at,
                             u.user_id, u.username, u.nickname,
                             m.movie_id, m.title AS movie_title
                      FROM review r
                      JOIN app_user u USING (user_id)
                      JOIN movie m USING (movie_id)
                      WHERE """ + sql_where + """
                      ORDER BY r.created_at DESC LIMIT %s""", params + [limit])
    items = [dict(r) for r in rows]
    if viewer_id and items:
        ids = [i["review_id"] for i in items]
        liked = db.all_("SELECT review_id FROM review_like WHERE user_id=%s AND review_id = ANY(%s)",
                        (viewer_id, ids))
        s = {r["review_id"] for r in liked}
        for i in items:
            i["liked_by_me"] = i["review_id"] in s
    return {"items": items}


# ============================================================ 点赞

def like_review(user_id, review_id):
    if not db.one("SELECT 1 FROM review WHERE review_id=%s", (review_id,)):
        raise BizError(404, "REVIEW_NOT_FOUND", "短评不存在")
    try:
        db.exec_("INSERT INTO review_like (review_id, user_id) VALUES (%s,%s)",
                 (review_id, user_id))
    except psycopg2.errors.UniqueViolation:
        raise BizError(409, "ALREADY_LIKED", "你已经点过赞了")
    return db.one("SELECT like_count FROM review WHERE review_id=%s", (review_id,))


def unlike_review(user_id, review_id):
    n = db.exec_("DELETE FROM review_like WHERE review_id=%s AND user_id=%s",
                 (review_id, user_id))
    if n == 0:
        raise BizError(404, "NOT_LIKED", "你还没有点赞")
    return db.one("SELECT like_count FROM review WHERE review_id=%s", (review_id,))


# ============================================================ 片单

def create_list(owner_id, title, description=None, is_public=True):
    r = db.one("""INSERT INTO curated_list (owner_id, title, description, is_public)
                  VALUES (%s,%s,%s,%s) RETURNING list_id, title, description, is_public, created_at""",
               (owner_id, title, description, is_public))
    return dict(r)


def list_lists(owner_id=None, viewer_id=None, limit=50):
    """列出片单。

    可见性规则：公开片单所有人可见；私密片单只有主人可见。
    """
    conds, params = [], []
    if owner_id is not None:
        conds.append("l.owner_id = %s")
        params.append(owner_id)
    if viewer_id is None:
        conds.append("l.is_public")
    else:
        conds.append("(l.is_public OR l.owner_id = %s)")
        params.append(viewer_id)
    sql_where = " AND ".join(conds) if conds else "TRUE"

    rows = db.all_("""SELECT l.list_id, l.title, l.description, l.is_public, l.created_at,
                             u.username, u.nickname, l.owner_id,
                             (SELECT count(*) FROM list_item li WHERE li.list_id = l.list_id) AS item_count
                      FROM curated_list l JOIN app_user u ON u.user_id = l.owner_id
                      WHERE """ + sql_where + " ORDER BY l.created_at DESC LIMIT %s",
                   params + [limit])
    return [dict(r) for r in rows]


def list_detail(list_id, viewer_id=None):
    r = db.one("""SELECT l.*, u.username, u.nickname FROM curated_list l
                  JOIN app_user u ON u.user_id = l.owner_id WHERE l.list_id = %s""", (list_id,))
    if not r:
        raise BizError(404, "LIST_NOT_FOUND", "片单不存在")
    if not r["is_public"] and r["owner_id"] != viewer_id:
        raise BizError(403, "LIST_PRIVATE", "这是私密片单")
    items = db.all_("""SELECT li.movie_id, li.note, li.ord, li.added_at,
                              m.title, m.year, m.rating_avg, m.rating_count, m.cover_url
                       FROM list_item li JOIN movie m USING (movie_id)
                       WHERE li.list_id = %s ORDER BY li.ord, li.added_at""", (list_id,))
    out = dict(r)
    out["items"] = [dict(i) for i in items]
    return out


def add_list_item(user_id, list_id, movie_id, note=None):
    owner = db.one("SELECT owner_id FROM curated_list WHERE list_id=%s", (list_id,))
    if not owner:
        raise BizError(404, "LIST_NOT_FOUND", "片单不存在")
    if owner["owner_id"] != user_id:
        raise BizError(403, "NOT_OWNER", "只能向自己的片单添加作品")
    if not db.one("SELECT 1 FROM movie WHERE movie_id=%s", (movie_id,)):
        raise BizError(404, "MOVIE_NOT_FOUND", "作品不存在")
    try:
        db.exec_("""INSERT INTO list_item (list_id, movie_id, note, ord)
                    VALUES (%s,%s,%s,
                            COALESCE((SELECT max(ord)+1 FROM list_item WHERE list_id=%s), 0))""",
                 (list_id, movie_id, note, list_id))
    except psycopg2.errors.UniqueViolation:
        raise BizError(409, "ALREADY_IN_LIST", "该作品已在片单中")
    return {"list_id": list_id, "movie_id": movie_id}


def remove_list_item(user_id, list_id, movie_id):
    n = db.exec_("""DELETE FROM list_item WHERE list_id=%s AND movie_id=%s
                    AND list_id IN (SELECT list_id FROM curated_list WHERE owner_id=%s)""",
                 (list_id, movie_id, user_id))
    if n == 0:
        raise BizError(404, "ITEM_NOT_FOUND", "片单中没有这条作品，或你不是片单主人")
    return {"removed": movie_id}


def delete_list(user_id, list_id):
    n = db.exec_("DELETE FROM curated_list WHERE list_id=%s AND owner_id=%s", (list_id, user_id))
    if n == 0:
        raise BizError(404, "LIST_NOT_FOUND", "片单不存在或不属于当前用户")
    return {"deleted": list_id}


# ============================================================ 关注与动态

def follow(user_id, target_id):
    if user_id == target_id:
        raise BizError(400, "FOLLOW_SELF", "不能关注自己")
    if not db.one("SELECT 1 FROM app_user WHERE user_id=%s", (target_id,)):
        raise BizError(404, "USER_NOT_FOUND", "用户不存在")
    try:
        db.exec_("INSERT INTO follow (follower_id, followee_id) VALUES (%s,%s)",
                 (user_id, target_id))
    except psycopg2.errors.UniqueViolation:
        raise BizError(409, "ALREADY_FOLLOWING", "已经关注过了")
    except psycopg2.errors.CheckViolation:
        raise BizError(400, "FOLLOW_SELF", "不能关注自己")
    return {"follower": user_id, "followee": target_id}


def unfollow(user_id, target_id):
    n = db.exec_("DELETE FROM follow WHERE follower_id=%s AND followee_id=%s",
                 (user_id, target_id))
    if n == 0:
        raise BizError(404, "NOT_FOLLOWING", "尚未关注该用户")
    return {"unfollowed": target_id}


def following(user_id):
    return db.all_("""SELECT u.user_id, u.username, u.nickname, f.created_at
                      FROM follow f JOIN app_user u ON u.user_id = f.followee_id
                      WHERE f.follower_id = %s ORDER BY f.created_at DESC""", (user_id,))


def followers(user_id):
    return db.all_("""SELECT u.user_id, u.username, u.nickname, f.created_at
                      FROM follow f JOIN app_user u ON u.user_id = f.follower_id
                      WHERE f.followee_id = %s ORDER BY f.created_at DESC""", (user_id,))


def feed(user_id, limit=30):
    """动态：我关注的人（含自己）最近发表的评分与短评"""
    rows = db.all_("""SELECT r.review_id, r.rating, r.content, r.created_at, r.like_count,
                             u.user_id, u.username, u.nickname,
                             m.movie_id, m.title AS movie_title
                      FROM review r
                      JOIN app_user u USING (user_id)
                      JOIN movie m USING (movie_id)
                      WHERE r.user_id = %s
                         OR r.user_id IN (SELECT followee_id FROM follow WHERE follower_id = %s)
                      ORDER BY r.created_at DESC LIMIT %s""", (user_id, user_id, limit))
    return [dict(r) for r in rows]


# ============================================================ 个人页

def profile(user_id, viewer_id=None):
    u = db.one("""SELECT user_id, username, nickname, bio, created_at FROM app_user
                  WHERE user_id = %s""", (user_id,))
    if not u:
        raise BizError(404, "USER_NOT_FOUND", "用户不存在")
    out = dict(u)
    out["counts"] = db.one("""SELECT
        (SELECT count(*) FROM review       WHERE user_id = %(u)s) AS reviews,
        (SELECT count(*) FROM watch_status WHERE user_id = %(u)s) AS statuses,
        (SELECT count(*) FROM curated_list WHERE owner_id = %(u)s) AS lists,
        (SELECT count(*) FROM follow WHERE follower_id = %(u)s) AS following,
        (SELECT count(*) FROM follow WHERE followee_id = %(u)s) AS followers""", {"u": user_id})
    out["statuses"] = [dict(r) for r in db.all_(
        """SELECT ws.status, ws.updated_at, m.movie_id, m.title, m.year, m.rating_avg
           FROM watch_status ws JOIN movie m USING (movie_id)
           WHERE ws.user_id = %s ORDER BY ws.updated_at DESC LIMIT 100""", (user_id,))]
    out["reviews"] = list_reviews(user_id=user_id, limit=100, viewer_id=viewer_id)["items"]
    out["lists"] = list_lists(owner_id=user_id, viewer_id=viewer_id)
    if viewer_id and viewer_id != user_id:
        out["is_following"] = bool(db.one(
            "SELECT 1 FROM follow WHERE follower_id=%s AND followee_id=%s",
            (viewer_id, user_id)))
    return out


def stats_overview():
    return db.one("""SELECT
        (SELECT count(*) FROM movie)        AS movies,
        (SELECT count(*) FROM tag)          AS tags,
        (SELECT count(*) FROM person)       AS people,
        (SELECT count(*) FROM movie_credit) AS credits,
        (SELECT count(*) FROM douban_short_comment) AS douban_comments,
        (SELECT count(*) FROM app_user)     AS users,
        (SELECT count(*) FROM review)       AS reviews,
        (SELECT count(*) FROM review_like)  AS likes,
        (SELECT count(*) FROM follow)       AS follows,
        (SELECT count(*) FROM curated_list) AS lists,
        (SELECT count(*) FROM list_item)    AS list_items""")
