"""把清洗后的 CSV 导入 PostgreSQL

用法：
    python db/load_data.py                # 导入作品/标签/人员/豆瓣短评
    python db/load_data.py --with-demo    # 额外生成演示用户与互动数据

幂等：TRUNCATE ... RESTART IDENTITY CASCADE 后重建，可反复执行。
"""
import argparse
import csv
import os
import sys
from datetime import datetime, timedelta

import psycopg2
import psycopg2.extras

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "crawler")

DB = {
    "host": os.environ.get("DB_HOST", "127.0.0.1"),
    "port": int(os.environ.get("DB_PORT", "5432")),
    "dbname": os.environ.get("DB_NAME", "douban"),
    "user": os.environ.get("DB_USER", "postgres"),
    "password": os.environ.get("DB_PASSWORD", "postgres"),
}


def read_csv(name):
    p = os.path.join(DATA, name)
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def nullify(v):
    return None if v is None or v == "" else v


def to_int(v):
    v = nullify(v)
    return int(v) if v is not None else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--with-demo", action="store_true", help="同时生成演示用户与互动数据")
    args = ap.parse_args()

    conn = psycopg2.connect(**DB)
    conn.autocommit = False
    cur = conn.cursor()
    cur.execute("SET search_path TO douban, public")

    print("=" * 70)
    print("步骤 1：清空业务表（保留表结构）")
    print("=" * 70)
    cur.execute("""TRUNCATE review_like, review, watch_status, list_item, curated_list,
                          follow, app_user, douban_short_comment, movie_credit,
                          movie_tag, person, tag, movie
                   RESTART IDENTITY CASCADE""")
    print("  已清空 13 张表")

    # ---------------- 作品
    print("\n" + "=" * 70)
    print("步骤 2：导入作品")
    print("=" * 70)
    rows = read_csv("movies.csv")
    data = []
    for r in rows:
        data.append((
            r["douban_id"], r["title"], nullify(r["original_title"]),
            to_int(r["year"]), nullify(r["country"]), to_int(r["duration_min"]),
            nullify(r["summary"]), r["summary_source"] or "none",
            nullify(r["cover_url"]), nullify(r["douban_url"]),
            float(r["douban_rating"]) if nullify(r["douban_rating"]) else None,
            r["media_type"] or "movie"))
    psycopg2.extras.execute_values(cur, """
        INSERT INTO movie (douban_id, title, original_title, year, country, duration_min,
                           summary, summary_source, cover_url, douban_url,
                           douban_rating, media_type)
        VALUES %s""", data, page_size=200)
    print("  movie        : %d 行" % len(data))

    # ---------------- 标签
    print("\n" + "=" * 70)
    print("步骤 3：导入标签与作品-标签关联（多对多）")
    print("=" * 70)
    tags = read_csv("tags.csv")
    psycopg2.extras.execute_values(cur, "INSERT INTO tag (name, source) VALUES %s",
                                   [(t["name"], t["source"] or "douban") for t in tags])
    print("  tag          : %d 行" % len(tags))

    cur.execute("SELECT douban_id, movie_id FROM movie")
    id_map = {d: m for d, m in cur.fetchall()}
    cur.execute("SELECT name, tag_id FROM tag")
    tag_map = dict(cur.fetchall())

    mt = read_csv("movies_tags.csv")
    mt_data = [(id_map[r["douban_id"]], tag_map[r["tag_name"]])
               for r in mt if r["douban_id"] in id_map and r["tag_name"] in tag_map]
    psycopg2.extras.execute_values(cur,
                                   "INSERT INTO movie_tag (movie_id, tag_id) VALUES %s ON CONFLICT DO NOTHING",
                                   mt_data, page_size=500)
    print("  movie_tag    : %d 行" % len(mt_data))

    # ---------------- 人员
    print("\n" + "=" * 70)
    print("步骤 4：导入演职人员与作品-人员关联（多对多）")
    print("=" * 70)
    people = read_csv("people.csv")
    psycopg2.extras.execute_values(cur, "INSERT INTO person (name) VALUES %s ON CONFLICT DO NOTHING",
                                   [(p["name"],) for p in people], page_size=500)
    cur.execute("SELECT name, person_id FROM person")
    pmap = dict(cur.fetchall())
    print("  person       : %d 行" % len(people))

    credits = read_csv("credits.csv")
    seen = set()
    cr_data = []
    for c in credits:
        # role 也参与去重：同一人可能自导自演，两个角色都应保留
        # （与 movie_credit 的主键 (movie_id, person_id, role) 一致）。
        k = (c["douban_id"], c["person_name"], c["role"])
        if k in seen or c["douban_id"] not in id_map or c["person_name"] not in pmap:
            continue
        seen.add(k)
        cr_data.append((id_map[c["douban_id"]], pmap[c["person_name"]],
                        c["role"], int(c["ord"] or 0)))
    psycopg2.extras.execute_values(cur, """
        INSERT INTO movie_credit (movie_id, person_id, role, ord) VALUES %s
        ON CONFLICT DO NOTHING""", cr_data, page_size=500)
    print("  movie_credit : %d 行" % len(cr_data))

    # ---------------- 豆瓣热门短评
    print("\n" + "=" * 70)
    print("步骤 5：导入豆瓣热门短评（外部数据，独立表）")
    print("=" * 70)
    sc = read_csv("seed_comments.csv")
    sc_data = [(id_map[c["douban_id"]], nullify(c["author"]), c["content"], c["source"])
               for c in sc if c["douban_id"] in id_map]
    psycopg2.extras.execute_values(cur, """
        INSERT INTO douban_short_comment (movie_id, author, content, source)
        VALUES %s""", sc_data, page_size=200)
    print("  douban_short_comment : %d 行" % len(sc_data))

    # ---------------- 演示数据
    if args.with_demo:
        gen_demo(cur, id_map)

    # ---------------- 提交
    conn.commit()

    print("\n" + "=" * 70)
    print("步骤 6：导入后校验")
    print("=" * 70)
    cur.execute("""SELECT
        (SELECT count(*) FROM movie)                AS movies,
        (SELECT count(*) FROM tag)                  AS tags,
        (SELECT count(*) FROM movie_tag)            AS movie_tags,
        (SELECT count(*) FROM person)               AS people,
        (SELECT count(*) FROM movie_credit)         AS credits,
        (SELECT count(*) FROM douban_short_comment) AS douban_comments,
        (SELECT count(*) FROM app_user)             AS users,
        (SELECT count(*) FROM review)               AS reviews,
        (SELECT count(*) FROM review_like)          AS likes,
        (SELECT count(*) FROM follow)               AS follows,
        (SELECT count(*) FROM curated_list)         AS lists,
        (SELECT count(*) FROM list_item)            AS list_items""")
    cols = [d[0] for d in cur.description]
    vals = cur.fetchone()
    for c, v in zip(cols, vals):
        print("  %-16s %d" % (c, v))

    # 一致性视图必须为空
    cur.execute("SELECT count(*) FROM v_consistency_check")
    n1 = cur.fetchone()[0]
    cur.execute("SELECT count(*) FROM v_like_consistency_check")
    n2 = cur.fetchone()[0]
    print("\n  冗余字段一致性检查：movie 不一致 %d 行，review.like_count 不一致 %d 行 %s"
          % (n1, n2, "✔ 通过" if n1 == 0 and n2 == 0 else "✘ 失败"))

    # 抽查一条
    cur.execute("""SELECT m.title, m.year, m.rating_avg, m.rating_count,
                          (SELECT string_agg(t.name, ',') FROM movie_tag mt
                           JOIN tag t USING (tag_id) WHERE mt.movie_id = m.movie_id) AS tags
                   FROM movie m WHERE m.rating_count > 0 ORDER BY m.rating_avg DESC LIMIT 3""")
    print("\n  评分最高的 3 部（由本站用户评分）：")
    for t, y, a, n, tg in cur.fetchall():
        print("    %-24s %s  ★%s (%d 人)  %s" % (t[:24], y, a, n, tg))

    cur.close()
    conn.close()
    print("\n导入完成。")


DEMO_USERS = [
    ("alice", "Alice", "爱看科幻的美剧党"),
    ("bob", "Bob", "独立电影爱好者"),
    ("carol", "Carol", "只看高分片"),
    ("dave", "Dave", "纪录片与动画"),
    ("erin", "Erin", "追剧不快进会死"),
]

DEMO_REVIEWS = [
    (0, 0, 5, "看了三遍还是会哭，台词太扎实了。"),
    (0, 1, 4, "节奏略慢，但收尾很稳。"),
    (1, 0, 5, "越看越上头，人物立得住。"),
    (1, 2, 5, "国产剧的天花板之一。"),
    (2, 1, 3, "名场面很多，剧情就一般。"),
    (3, 2, 4, "画面和音乐都很享受。"),
    (4, 3, 5, "纪录片该有的样子：不煽情，只记录。"),
    (5, 3, 4, "信息量很大，值得二刷。"),
    (6, 4, 3, "笑点有点老派，但我还是笑了。"),
    (7, 4, 5, "没想到动画能拍到这种程度。"),
    (8, 0, 4, "设定有趣，结局稍微仓促。"),
    (9, 2, 2, "不太是我的菜，但确实有想法。"),
]


def gen_demo(cur, id_map):
    """生成演示用户、评分、点赞、关注、片单"""
    import hashlib
    import os as _os

    print("\n" + "=" * 70)
    print("步骤 5.5：生成演示数据（用户/评分/点赞/关注/片单）")
    print("=" * 70)

    def hpw(pw):
        salt = _os.urandom(16)
        dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 120_000)
        return "pbkdf2_sha256$120000$%s$%s" % (salt.hex(), dk.hex())

    ids = []
    for uname, nick, bio in DEMO_USERS:
        cur.execute("""INSERT INTO app_user (username, password_hash, nickname, bio)
                       VALUES (%s,%s,%s,%s) RETURNING user_id""",
                    (uname, hpw("demo123456"), nick, bio))
        ids.append(cur.fetchone()[0])
    print("  app_user : %d 行（密码统一 demo123456）" % len(ids))

    # 取一部片子给每条评分用
    cur.execute("SELECT movie_id, title FROM movie ORDER BY movie_id LIMIT 40")
    movies = cur.fetchall()
    base = datetime.now()

    n_rev = 0
    for k, (mi, ui, rating, content) in enumerate(DEMO_REVIEWS):
        if mi >= len(movies):
            break
        cur.execute("""INSERT INTO review (user_id, movie_id, rating, content, created_at)
                       VALUES (%s,%s,%s,%s,%s)
                       ON CONFLICT (user_id, movie_id) DO NOTHING""",
                    (ids[ui], movies[mi][0], rating, content,
                     base - timedelta(hours=k * 7)))
        n_rev += 1
    print("  review   : %d 行" % n_rev)

    # 点赞：让前 4 条短评各被 2~4 人点赞
    cur.execute("SELECT review_id FROM review ORDER BY review_id LIMIT 4")
    rvs = [r[0] for r in cur.fetchall()]
    n_like = 0
    for i, rid in enumerate(rvs):
        for j, uid in enumerate(ids):
            if (i + j) % 2 == 0 and uid != ids[i % len(ids)]:
                cur.execute("""INSERT INTO review_like (review_id, user_id) VALUES (%s,%s)
                               ON CONFLICT DO NOTHING""", (rid, uid))
                n_like += 1
    print("  review_like : %d 行" % n_like)

    # 关注：alice 关注 bob/carol；bob 关注 alice；carol 关注 alice
    fol = [(0, 1), (0, 2), (1, 0), (2, 0), (3, 0), (4, 1)]
    for a, b in fol:
        cur.execute("""INSERT INTO follow (follower_id, followee_id) VALUES (%s,%s)
                       ON CONFLICT DO NOTHING""", (ids[a], ids[b]))
    print("  follow   : %d 行" % len(fol))

    # 片单
    cur.execute("""INSERT INTO curated_list (owner_id, title, description)
                   VALUES (%s,'科幻入门五部','如果你刚开始看科幻，从这里入手')
                   RETURNING list_id""", (ids[0],))
    lst = cur.fetchone()[0]
    for k, m in enumerate(movies[:5]):
        cur.execute("""INSERT INTO list_item (list_id, movie_id, note, ord)
                       VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
                    (lst, m[0], "第%d 部推荐" % (k + 1), k))
    cur.execute("""INSERT INTO curated_list (owner_id, title, description, is_public)
                   VALUES (%s,'私藏片单','只有我自己能看', FALSE)""", (ids[1],))
    print("  curated_list : 2 行（1 公开 + 1 私密）")

    # 状态
    for ui, mi, st in [(0, 0, "done"), (0, 1, "doing"), (0, 5, "wish"),
                       (1, 2, "done"), (2, 0, "done"), (3, 4, "doing")]:
        if mi < len(movies):
            cur.execute("""INSERT INTO watch_status (user_id, movie_id, status)
                           VALUES (%s,%s,%s) ON CONFLICT DO NOTHING""",
                        (ids[ui], movies[mi][0], st))
    print("  watch_status : 6 行")


if __name__ == "__main__":
    main()
