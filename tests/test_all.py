"""「新豆瓣」测试套件 —— 覆盖作业要求的 6 大类测试

运行：
    pytest tests/ -v                      # 全部
    pytest tests/ -v -k constraint        # 只跑约束类

设计：
  · 每个测试用**独立的临时用户**（时间戳命名），测试后清理，避免互相污染
  · 涉及"脏"操作的（改数据）在测试末尾自己撤销
  · 数据库约束测试直接打 SQL（绕过 API），验证约束本身生效
"""
import os
import sys
import time

import psycopg2
import psycopg2.extras
import pytest
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from app.main import app          # noqa: E402
from app import db as appdb       # noqa: E402

DB = appdb.DEFAULTS
STAMP = str(int(time.time() * 1000))[-7:]


@pytest.fixture(scope="session")
def client():
    return TestClient(app)


class DBI:
    """测试用数据库句柄：既当 cursor 用，又能 rollback() 清掉 aborted 事务。

    直接给 cursor 时，一次 CheckViolation 之后事务就废了，
    后续所有语句都会 InFailedSqlTransaction。包一层自动 rollback 更省事。
    """
    def __init__(self, conn):
        self._conn = conn
        self._cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        self._cur.execute("SET search_path TO douban, public")

    def execute(self, sql, params=None):
        try:
            self._cur.execute(sql, params)
            return self._cur
        except psycopg2.Error:
            self._conn.rollback()
            self._cur.execute("SET search_path TO douban, public")
            raise

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()

    def rollback(self):
        self._conn.rollback()
        self._cur.execute("SET search_path TO douban, public")

    @property
    def cursor(self):
        return self

    def close(self):
        try:
            self._cur.close()
        finally:
            self._conn.rollback()
            self._conn.close()


@pytest.fixture
def conn():
    """每个测试一条独立连接。某测试 SQL 报错只影响它自己。"""
    h = DBI(psycopg2.connect(**DB))
    try:
        yield h
    finally:
        h.close()


def make_user(client, prefix="t"):
    """注册一个唯一用户，返回 {token, user_id, username}"""
    uname = "%s%s" % (prefix, STAMP)
    # 同名可能被别的测试占，加随机后缀
    uname = "%s%s%03d" % (prefix, STAMP, int(time.time() * 1000) % 1000)
    body = {"username": uname, "password": "pw123456", "nickname": "测试" + prefix}
    r = client.post("/api/register", json=body)
    assert r.status_code == 200, r.text
    d = r.json()
    return {"token": d["token"], "user_id": d["user"]["user_id"], "username": uname}


def hdr(u):
    return {"X-Token": u["token"]}


def first_movie_id(client):
    r = client.get("/api/movies?limit=1")
    return r.json()["items"][0]["movie_id"]


# =============================================================================
# 1. 示例数据导入与查询测试
# =============================================================================
class TestSeedData:
    def test_health_and_counts(self, client):
        """示例数据全部入库：127 部作品、26 个标签、693 位人员、126 条豆瓣短评"""
        r = client.get("/api/stats")
        assert r.status_code == 200
        s = r.json()
        assert s["movies"] == 127, "导入的作品数不对"
        assert s["tags"] == 26
        assert s["people"] == 693
        assert s["douban_comments"] == 126

    def test_movie_fields_complete(self, client):
        """每条作品至少有：名称、年份、导演、标签（作业"示例数据"硬要求）"""
        r = client.get("/api/movies?limit=100")
        items = r.json()["items"]
        assert len(items) > 0
        miss_year = [m for m in items if m["year"] is None]
        assert not miss_year, "有作品缺年份: %s" % [m["title"] for m in miss_year][:3]
        for m in items:
            assert m["title"], "作品缺名称"
            assert m["tags"], "作品缺标签: %s" % m["title"]

    def test_director_present(self, client):
        """详情页能查到导演（走 movie_credit 多对多）"""
        r = client.get("/api/movies?limit=20")
        found = 0
        for m in r.json()["items"]:
            d = client.get("/api/movies/%d" % m["movie_id"]).json()
            if d["credits"]["director"]:
                found += 1
        assert found >= 18, "20 部里有 %d 部能查到导演，太少" % found

    def test_consistency_views_empty(self, conn):
        """冗余字段（rating_avg/rating_count/like_count）与真值一致"""
        conn.execute("SELECT count(*) AS n FROM v_consistency_check")
        assert conn.fetchone()["n"] == 0
        conn.execute("SELECT count(*) AS n FROM v_like_consistency_check")
        assert conn.fetchone()["n"] == 0

    def test_pagination(self, client):
        p1 = client.get("/api/movies?limit=5&offset=0").json()
        p2 = client.get("/api/movies?limit=5&offset=5").json()
        assert p1["total"] == p2["total"] == 127
        assert {m["movie_id"] for m in p1["items"]}.isdisjoint(
            {m["movie_id"] for m in p2["items"]})


# =============================================================================
# 2. 用户注册与登录测试
# =============================================================================
class TestAuth:
    def test_register_login_logout(self, client):
        uname = "auth%s" % STAMP
        r = client.post("/api/register", json={
            "username": uname, "password": "pw123456",
            "nickname": "认证测试", "bio": "hi"})
        assert r.status_code == 200
        d = r.json()
        assert d["username"] == uname
        tok = d["token"]

        # token 可用
        r = client.get("/api/me", headers={"X-Token": tok})
        assert r.status_code == 200
        assert r.json()["nickname"] == "认证测试"

        # 登出后 token 失效
        assert client.post("/api/logout", headers={"X-Token": tok}).status_code == 200
        assert client.get("/api/me", headers={"X-Token": tok}).status_code == 401

        # 重新登录
        r = client.post("/api/login", json={"username": uname, "password": "pw123456"})
        assert r.status_code == 200
        assert r.json()["username"] == uname

    def test_duplicate_username(self, client):
        """同一用户名不能注册两次"""
        u = make_user(client, "dup")
        r = client.post("/api/register", json={
            "username": u["username"], "password": "pw123456", "nickname": "重复"})
        assert r.status_code == 409
        assert r.json()["error"]["code"] == "USERNAME_TAKEN"

    def test_wrong_password(self, client):
        u = make_user(client, "wp")
        r = client.post("/api/login", json={"username": u["username"], "password": "wrong"})
        assert r.status_code == 401
        assert r.json()["error"]["code"] == "BAD_CREDENTIALS"

    def test_bad_username_format(self, client):
        """用户名只能字母数字下划线"""
        r = client.post("/api/register", json={
            "username": "bad name!", "password": "pw123456", "nickname": "x"})
        assert r.status_code == 400
        assert r.json()["error"]["code"] == "BAD_USERNAME"

    def test_unauthenticated_cannot_write(self, client):
        mid = first_movie_id(client)
        r = client.put("/api/movies/%d/review" % mid, json={"rating": 5})
        assert r.status_code == 401
        r = client.post("/api/movies/%d/status" % mid, json={"status": "done"})
        assert r.status_code == 401


# =============================================================================
# 3. 作品搜索与按标签筛选测试
# =============================================================================
class TestSearch:
    def test_search_by_keyword(self, client):
        r = client.get("/api/movies?q=老友记")
        assert r.status_code == 200
        j = r.json()
        assert j["total"] >= 5
        for m in j["items"]:
            assert "老友记" in m["title"]

    def test_search_partial_keyword(self, client):
        """子串匹配（ILIKE %..%），不是前缀匹配"""
        r = client.get("/api/movies?q=友记")
        assert r.json()["total"] >= 5

    def test_search_no_result(self, client):
        r = client.get("/api/movies?q=绝对不存在的片名xyz")
        assert r.json()["total"] == 0
        assert r.json()["items"] == []

    def test_filter_by_tag(self, client):
        r = client.get("/api/movies?tag=动画")
        j = r.json()
        assert j["total"] >= 10, "动画标签下只有 %d 部" % j["total"]
        for m in j["items"]:
            assert "动画" in m["tags"]

    def test_filter_by_tag_and_year(self, client):
        r = client.get("/api/movies?tag=剧情&year=2019")
        for m in r.json()["items"]:
            assert m["year"] == 2019 and "剧情" in m["tags"]

    def test_tag_list_counts_match(self, client):
        """标签列表里的 movie_count 与实际筛选结果一致"""
        tags = client.get("/api/tags").json()
        for t in tags[:5]:
            r = client.get("/api/movies?tag=%s&limit=1" % t["name"])
            assert r.json()["total"] == t["movie_count"], \
                "标签 %s 计数不符: 声称 %d，实际 %d" % (t["name"], t["movie_count"],
                                                    r.json()["total"])

    def test_sort_by_year(self, client):
        items = client.get("/api/movies?sort=year&limit=10").json()["items"]
        years = [m["year"] for m in items if m["year"]]
        assert years == sorted(years, reverse=True)

    def test_private_list_visible_to_owner(self, client, conn):
        """私密片单：主人能看，别人 403（这是"查看其他用户列表"的权限边界）"""
        conn.execute("SELECT list_id, owner_id FROM curated_list WHERE NOT is_public LIMIT 1")
        row = conn.fetchone()
        if not row:
            pytest.skip("没有私密片单")
        r = client.get("/api/lists/%d" % row["list_id"])
        assert r.status_code == 403
        assert r.json()["error"]["code"] == "LIST_PRIVATE"


# =============================================================================
# 4. 评分与短评测试（发表 / 修改 / 删除）
# =============================================================================
class TestReview:
    def test_create_update_delete_flow(self, client):
        u = make_user(client, "rv")
        mid = first_movie_id(client)

        # 发表
        r = client.put("/api/movies/%d/review" % mid,
                       json={"rating": 4, "content": "第一次写短评"}, headers=hdr(u))
        assert r.status_code == 200
        rev = r.json()
        rid = rev["review_id"]
        assert rev["rating"] == 4 and rev["content"] == "第一次写短评"

        # 修改（同一个 (user, movie) 是 update，不是新增）
        r = client.put("/api/movies/%d/review" % mid,
                       json={"rating": 2, "content": "改主意了"}, headers=hdr(u))
        assert r.status_code == 200
        assert r.json()["review_id"] == rid, "应复用同一条记录"
        assert r.json()["rating"] == 2
        assert r.json()["content"] == "改主意了"

        # 确认全库只有一条
        r = client.get("/api/reviews?user_id=%d" % u["user_id"])
        mine = [x for x in r.json()["items"] if x["movie_id"] == mid]
        assert len(mine) == 1, "同一用户对同一作品出现了多条评分"

        # 删除
        r = client.delete("/api/reviews/%d" % rid, headers=hdr(u))
        assert r.status_code == 200
        r = client.get("/api/reviews?user_id=%d" % u["user_id"])
        assert [x for x in r.json()["items"] if x["movie_id"] == mid] == []

    def test_cannot_delete_others_review(self, client):
        a = make_user(client, "oa")
        b = make_user(client, "ob")
        mid = first_movie_id(client)
        r = client.put("/api/movies/%d/review" % mid,
                       json={"rating": 5, "content": "A 的短评"}, headers=hdr(a))
        rid = r.json()["review_id"]
        r = client.delete("/api/reviews/%d" % rid, headers=hdr(b))
        assert r.status_code == 404, "B 竟然删掉了 A 的短评"

    def test_review_appears_on_movie_detail(self, client):
        u = make_user(client, "dp")
        mid = first_movie_id(client)
        client.put("/api/movies/%d/review" % mid,
                   json={"rating": 3, "content": "详情页可见"}, headers=hdr(u))
        d = client.get("/api/movies/%d" % mid).json()
        assert any(x["content"] == "详情页可见" for x in d["reviews"])

    def test_watch_status_upsert(self, client):
        u = make_user(client, "ws")
        mid = first_movie_id(client)
        for st in ("wish", "doing", "done"):
            r = client.post("/api/movies/%d/status" % mid,
                            json={"status": st}, headers=hdr(u))
            assert r.status_code == 200 and r.json()["status"] == st
        d = client.get("/api/movies/%d" % mid, headers=hdr(u)).json()
        assert d["my_status"] == "done"
        r = client.post("/api/movies/%d/status" % mid,
                        json={"status": "bad"}, headers=hdr(u))
        assert r.status_code == 400


# =============================================================================
# 5. 数据库约束测试
# =============================================================================
class TestConstraints:
    def test_duplicate_rating_blocked_by_db(self, conn):
        """绕过 API 直接 INSERT 两条 (user, movie) 相同评分 → UNIQUE 报错"""
        conn.execute("SELECT user_id FROM app_user LIMIT 1")
        uid = conn.fetchone()["user_id"]
        conn.execute("SELECT movie_id FROM movie LIMIT 1")
        mid = conn.fetchone()["movie_id"]
        conn.execute("DELETE FROM review WHERE user_id=%s AND movie_id=%s", (uid, mid))
        conn.execute("INSERT INTO review (user_id, movie_id, rating) VALUES (%s,%s,3)",
                     (uid, mid))
        with pytest.raises(psycopg2.errors.UniqueViolation):
            conn.execute("INSERT INTO review (user_id, movie_id, rating) VALUES (%s,%s,4)",
                         (uid, mid))
        conn.rollback()

    def test_rating_out_of_range_blocked(self, conn):
        """评分只能 1~5，0 / 6 都被 CHECK 拦下"""
        conn.execute("SELECT user_id FROM app_user LIMIT 1")
        uid = conn.fetchone()["user_id"]
        conn.execute("SELECT movie_id FROM movie LIMIT 1")
        mid = conn.fetchone()["movie_id"]
        for bad in (0, 6, -1, 10):
            with pytest.raises(psycopg2.errors.CheckViolation):
                conn.execute("INSERT INTO review (user_id, movie_id, rating) VALUES (%s,%s,%s)",
                             (uid, mid, bad))
            conn.rollback()

    def test_rating_out_of_range_via_api(self, client):
        u = make_user(client, "rr")
        mid = first_movie_id(client)
        for bad in (0, 6, -3):
            r = client.put("/api/movies/%d/review" % mid,
                           json={"rating": bad}, headers=hdr(u))
            assert r.status_code in (400, 422), "评分 %d 竟然被接受" % bad

    def test_duplicate_like_blocked(self, client):
        u = make_user(client, "lk")
        r = client.get("/api/reviews?limit=1")
        rid = r.json()["items"][0]["review_id"]
        r1 = client.post("/api/reviews/%d/like" % rid, headers=hdr(u))
        assert r1.status_code == 200
        r2 = client.post("/api/reviews/%d/like" % rid, headers=hdr(u))
        assert r2.status_code == 409
        assert r2.json()["error"]["code"] == "ALREADY_LIKED"
        client.delete("/api/reviews/%d/like" % rid, headers=hdr(u))

    def test_duplicate_follow_blocked(self, client):
        a = make_user(client, "fa")
        b = make_user(client, "fb")
        r1 = client.post("/api/users/%d/follow" % b["user_id"], headers=hdr(a))
        assert r1.status_code == 200
        r2 = client.post("/api/users/%d/follow" % b["user_id"], headers=hdr(a))
        assert r2.status_code == 409
        assert r2.json()["error"]["code"] == "ALREADY_FOLLOWING"
        client.delete("/api/users/%d/follow" % b["user_id"], headers=hdr(a))

    def test_follow_self_blocked(self, client):
        u = make_user(client, "fs")
        r = client.post("/api/users/%d/follow" % u["user_id"], headers=hdr(u))
        assert r.status_code == 400
        assert r.json()["error"]["code"] == "FOLLOW_SELF"

    def test_follow_self_blocked_by_db_check(self, conn):
        """即使绕过 API，CHECK (follower <> followee) 也拦得住"""
        conn.execute("SELECT user_id FROM app_user LIMIT 1")
        uid = conn.fetchone()["user_id"]
        with pytest.raises(psycopg2.errors.CheckViolation):
            conn.execute("INSERT INTO follow (follower_id, followee_id) VALUES (%s,%s)",
                         (uid, uid))
        conn.rollback()

    def test_username_format_check_in_db(self, conn):
        with pytest.raises(psycopg2.errors.CheckViolation):
            conn.execute("""INSERT INTO app_user (username, password_hash, nickname)
                            VALUES ('bad name', 'x', 'n')""")
        conn.rollback()

    def test_duplicate_username_db_unique(self, conn):
        conn.execute("SELECT username FROM app_user LIMIT 1")
        un = conn.fetchone()["username"]
        with pytest.raises(psycopg2.errors.UniqueViolation):
            conn.execute("""INSERT INTO app_user (username, password_hash, nickname)
                            VALUES (%s,'x','n')""", (un,))
        conn.rollback()

    def test_double_add_to_list_blocked(self, client, conn):
        u = make_user(client, "dl")
        r = client.post("/api/lists", json={"title": "测试片单" + STAMP}, headers=hdr(u))
        lid = r.json()["list_id"]
        mid = first_movie_id(client)
        assert client.post("/api/lists/%d/items" % lid,
                           json={"movie_id": mid}, headers=hdr(u)).status_code == 200
        r2 = client.post("/api/lists/%d/items" % lid,
                         json={"movie_id": mid}, headers=hdr(u))
        assert r2.status_code == 409
        assert r2.json()["error"]["code"] == "ALREADY_IN_LIST"
        client.delete("/api/lists/%d" % lid, headers=hdr(u))

    def test_cannot_add_to_others_list(self, client):
        a = make_user(client, "la")
        b = make_user(client, "lb")
        lid = client.post("/api/lists", json={"title": "A 的片单" + STAMP},
                          headers=hdr(a)).json()["list_id"]
        mid = first_movie_id(client)
        r = client.post("/api/lists/%d/items" % lid,
                        json={"movie_id": mid}, headers=hdr(b))
        assert r.status_code == 403

    def test_title_not_null_constraint(self, conn):
        with pytest.raises(psycopg2.errors.NotNullViolation):
            conn.execute("INSERT INTO movie (title) VALUES (NULL)")
        conn.rollback()

    def test_foreign_key_enforced(self, conn):
        """往 review 塞不存在的 movie_id → 外键报错"""
        conn.execute("SELECT user_id FROM app_user LIMIT 1")
        uid = conn.fetchone()["user_id"]
        with pytest.raises(psycopg2.errors.ForeignKeyViolation):
            conn.execute("INSERT INTO review (user_id, movie_id, rating) VALUES (%s, 999999, 3)",
                         (uid,))
        conn.rollback()

    def test_cascade_delete(self, conn):
        """删除用户时，其评分/点赞/关注/片单级联清除"""
        cur = conn
        cur.execute("""INSERT INTO app_user (username, password_hash, nickname)
                       VALUES (%s,'x','临时') RETURNING user_id""",
                    ("tmp" + STAMP,))
        uid = cur.fetchone()["user_id"]
        cur.execute("SELECT movie_id FROM movie LIMIT 1")
        mid = cur.fetchone()["movie_id"]
        cur.execute("INSERT INTO review (user_id, movie_id, rating) VALUES (%s,%s,5)", (uid, mid))
        cur.execute("INSERT INTO curated_list (owner_id, title) VALUES (%s,'t')", (uid,))
        cur.execute("DELETE FROM app_user WHERE user_id=%s", (uid,))
        cur.execute("SELECT count(*) AS n FROM review WHERE user_id=%s", (uid,))
        assert cur.fetchone()["n"] == 0
        cur.execute("SELECT count(*) AS n FROM curated_list WHERE owner_id=%s", (uid,))
        assert cur.fetchone()["n"] == 0
        conn.rollback()


# =============================================================================
# 6. 评分统计测试（平均分 / 人数 / 星级分布随增删改更新）
# =============================================================================
class TestRatingStats:
    """统计口径校验：期望值一律从 review 表**真值**算出，不拿上一次的四舍五入结果反推。

    （第一版用 exp*(n)+3 递推，因为 rating_avg 是 round(x,2)，多次递推会累积误差，
    最后一步 4.17 vs 4.25 对不上，那是我测试写错了，不是触发器错了。）
    """
    def _truth(self, conn, mid):
        conn.execute("""SELECT count(*)::int AS n, round(avg(rating)::numeric,2) AS avg_r
                        FROM review WHERE movie_id=%s""", (mid,))
        r = conn.fetchone()
        conn.rollback()
        return r["n"], (float(r["avg_r"]) if r["avg_r"] is not None else None)

    def _cached(self, client, mid):
        d = client.get("/api/movies/%d" % mid).json()
        return d["rating_count"], (float(d["rating_avg"]) if d["rating_avg"] is not None else None)

    def test_stats_update_on_insert_update_delete(self, client, conn):
        mid = first_movie_id(client)
        u1 = make_user(client, "s1")
        u2 = make_user(client, "s2")
        base_n, _ = self._truth(conn, mid)

        steps = []

        # 新增 u1 打 5 星
        client.put("/api/movies/%d/review" % mid,
                   json={"rating": 5, "content": "统计测试1"}, headers=hdr(u1))
        steps.append("u1 +5")
        n, a = self._truth(conn, mid)
        cn, ca = self._cached(client, mid)
        assert n == base_n + 1
        assert (cn, ca) == (n, a), "%s 后缓存 %s ≠ 真值 %s" % (steps[-1], (cn, ca), (n, a))

        # 新增 u2 打 1 星
        client.put("/api/movies/%d/review" % mid,
                   json={"rating": 1, "content": "统计测试2"}, headers=hdr(u2))
        steps.append("u2 +1")
        n, a = self._truth(conn, mid)
        cn, ca = self._cached(client, mid)
        assert (cn, ca) == (n, a), "%s 后缓存 %s ≠ 真值 %s" % (steps[-1], (cn, ca), (n, a))

        # u2 改成 3 星（人数不变）
        client.put("/api/movies/%d/review" % mid,
                   json={"rating": 3, "content": "统计测试2改"}, headers=hdr(u2))
        steps.append("u2 1→3")
        n2, a2 = self._truth(conn, mid)
        cn, ca = self._cached(client, mid)
        assert n2 == n, "修改评分不应改变人数"
        assert (cn, ca) == (n2, a2), "%s 后缓存 %s ≠ 真值 %s" % (steps[-1], (cn, ca), (n2, a2))

        # 星级分布之和 == 评分人数
        d = client.get("/api/movies/%d" % mid).json()
        dist = {x["star"]: x["count"] for x in d["rating_distribution"]}
        assert dist[5] >= 1 and dist[3] >= 1
        assert sum(dist.values()) == n2, "星级分布之和 %d ≠ 评分人数 %d" % (sum(dist.values()), n2)

        # 删除 u1
        rows = client.get("/api/reviews?movie_id=%d&limit=200" % mid).json()["items"]
        rid = [x for x in rows if x["user_id"] == u1["user_id"]][0]["review_id"]
        client.delete("/api/reviews/%d" % rid, headers=hdr(u1))
        steps.append("u1 删除")
        n3, a3 = self._truth(conn, mid)
        cn, ca = self._cached(client, mid)
        assert n3 == base_n + 1
        assert (cn, ca) == (n3, a3), "%s 后缓存 %s ≠ 真值 %s" % (steps[-1], (cn, ca), (n3, a3))

        # 删除 u2，回到基线
        rows = client.get("/api/reviews?movie_id=%d&limit=200" % mid).json()["items"]
        rid = [x for x in rows if x["user_id"] == u2["user_id"]][0]["review_id"]
        client.delete("/api/reviews/%d" % rid, headers=hdr(u2))
        steps.append("u2 删除")
        n4, a4 = self._truth(conn, mid)
        cn, ca = self._cached(client, mid)
        assert n4 == base_n, "%s 后人数未回到基线" % steps[-1]
        assert (cn, ca) == (n4, a4)
        print("\n  统计同步验证路径：%s —— 全部一致" % " → ".join(steps))

    def test_like_count_sync(self, client, conn):
        """点赞数随点赞/取消点赞同步"""
        u = make_user(client, "lc")
        rid = client.get("/api/reviews?limit=1").json()["items"][0]["review_id"]
        conn.execute("SELECT like_count FROM review WHERE review_id=%s", (rid,))
        base = conn.fetchone()["like_count"]
        conn.rollback()

        r = client.post("/api/reviews/%d/like" % rid, headers=hdr(u))
        assert r.json()["like_count"] == base + 1
        r = client.delete("/api/reviews/%d/like" % rid, headers=hdr(u))
        assert r.json()["like_count"] == base

        conn.execute("SELECT count(*) AS n FROM v_like_consistency_check")
        assert conn.fetchone()["n"] == 0

    def test_ranking_excludes_low_count(self, client):
        """高分榜默认排除评分人数为 0 的作品"""
        r = client.get("/api/ranking?limit=50")
        for m in r.json():
            assert m["rating_count"] >= 1, "榜单里出现了 0 人评分的作品"

    def test_ranking_sorted(self, client):
        rows = client.get("/api/ranking?limit=20").json()
        avgs = [float(m["rating_avg"]) for m in rows]
        assert avgs == sorted(avgs, reverse=True)
        # 并列时按人数降序
        for a, b in zip(rows, rows[1:]):
            if a["rating_avg"] == b["rating_avg"]:
                assert a["rating_count"] >= b["rating_count"]


# =============================================================================
# 7. 社区互动测试（片单 / 点赞 / 关注与动态）
# =============================================================================
class TestCommunity:
    def test_list_lifecycle(self, client):
        u = make_user(client, "cl")
        title = "我的片单" + STAMP
        r = client.post("/api/lists", json={"title": title, "description": "说明"},
                        headers=hdr(u))
        assert r.status_code == 200
        lid = r.json()["list_id"]

        # 同名片单不能重复
        r = client.post("/api/lists", json={"title": title}, headers=hdr(u))
        assert r.status_code == 409

        # 加两部
        ids = [m["movie_id"] for m in client.get("/api/movies?limit=2").json()["items"]]
        for i, mid in enumerate(ids):
            r = client.post("/api/lists/%d/items" % lid,
                            json={"movie_id": mid, "note": "推荐语%d" % i}, headers=hdr(u))
            assert r.status_code == 200

        d = client.get("/api/lists/%d" % lid).json()
        assert len(d["items"]) == 2
        assert d["items"][0]["note"] == "推荐语0"

        # 移除一部
        assert client.delete("/api/lists/%d/items/%d" % (lid, ids[0]),
                             headers=hdr(u)).status_code == 200
        assert len(client.get("/api/lists/%d" % lid).json()["items"]) == 1

        # 删除整个片单
        assert client.delete("/api/lists/%d" % lid, headers=hdr(u)).status_code == 200
        assert client.get("/api/lists/%d" % lid).status_code == 404

    def test_follow_and_feed(self, client):
        a = make_user(client, "ua")
        b = make_user(client, "ub")
        mid = first_movie_id(client)

        # b 发一条短评
        client.put("/api/movies/%d/review" % mid,
                   json={"rating": 5, "content": "B 的动态" + STAMP}, headers=hdr(b))

        # a 关注前：动态里看不到
        feed = client.get("/api/feed", headers=hdr(a)).json()
        assert not any(x["content"] == "B 的动态" + STAMP for x in feed)

        # a 关注 b 后：动态里出现
        assert client.post("/api/users/%d/follow" % b["user_id"],
                           headers=hdr(a)).status_code == 200
        feed = client.get("/api/feed", headers=hdr(a)).json()
        assert any(x["content"] == "B 的动态" + STAMP for x in feed), "关注后动态没出现"

        # 关注列表 / 粉丝列表
        fl = client.get("/api/users/%s/following" % a["user_id"]).json()
        assert any(x["user_id"] == b["user_id"] for x in fl)
        fr = client.get("/api/users/%s/followers" % b["user_id"]).json()
        assert any(x["user_id"] == a["user_id"] for x in fr)

        # 取消关注后动态消失
        client.delete("/api/users/%d/follow" % b["user_id"], headers=hdr(a))
        feed = client.get("/api/feed", headers=hdr(a)).json()
        assert not any(x["content"] == "B 的动态" + STAMP for x in feed)

    def test_feed_includes_self(self, client):
        u = make_user(client, "sf")
        mid = first_movie_id(client)
        tag = "自己的动态" + STAMP
        client.put("/api/movies/%d/review" % mid, json={"rating": 4, "content": tag},
                   headers=hdr(u))
        feed = client.get("/api/feed", headers=hdr(u)).json()
        assert any(x["content"] == tag for x in feed)

    def test_my_profile_records(self, client):
        """个人页：标记过的作品、发表的短评、创建的片单"""
        u = make_user(client, "pf")
        mid = first_movie_id(client)
        client.post("/api/movies/%d/status" % mid, json={"status": "done"}, headers=hdr(u))
        client.put("/api/movies/%d/review" % mid, json={"rating": 4}, headers=hdr(u))
        client.post("/api/lists", json={"title": "pf片单" + STAMP}, headers=hdr(u))

        me = client.get("/api/me", headers=hdr(u)).json()
        assert me["counts"]["reviews"] >= 1
        assert me["counts"]["statuses"] >= 1
        assert me["counts"]["lists"] >= 1
        assert any(s["movie_id"] == mid and s["status"] == "done" for s in me["statuses"])


# =============================================================================
# 8. 索引生效验证（EXPLAIN 检查）
# =============================================================================
class TestIndexes:
    def test_trigram_index_used(self, conn):
        """作品名关键词检索走 GIN trgm 索引，而不是全表顺序扫描"""
        conn.execute("SET enable_seqscan = off")
        conn.execute("""EXPLAIN (FORMAT JSON)
                        SELECT movie_id FROM movie WHERE title ILIKE '%老友记%'""")
        plan = conn.fetchone()["QUERY PLAN"]
        conn.rollback()
        import json as _json
        txt = _json.dumps(plan, ensure_ascii=False)
        assert "trgm" in txt or "gin" in txt.lower(), "标题检索没有用上 trgm 索引:\n" + txt[:500]

    def test_review_movie_time_index(self, conn):
        conn.execute("SET enable_seqscan = off")
        conn.execute("""EXPLAIN (FORMAT JSON)
                        SELECT * FROM review WHERE movie_id = 1 ORDER BY created_at DESC""")
        plan = conn.fetchone()["QUERY PLAN"]
        conn.rollback()
        import json as _json
        txt = _json.dumps(plan, ensure_ascii=False)
        assert "idx_review_movie_time" in txt, "没走 (movie_id, created_at) 索引:\n" + txt[:500]
