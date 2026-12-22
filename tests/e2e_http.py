"""真实 HTTP 端到端测试：对运行中的 uvicorn 发请求（不是 TestClient）

用途：证明"本地可运行"不是只靠进程内测试。
用法：先启动 uvicorn app.main:app --port 8765，再 py e2e_http.py
"""
import json
import time
import urllib.request
import urllib.error

BASE = "http://127.0.0.1:8765"
STAMP = str(int(time.time()))[-6:]
OK = []
FAIL = []


def call(method, path, body=None, token=None, expect=200):
    url = BASE + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("X-Token", token)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            code, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        code, raw = e.code, e.read()
    try:
        js = json.loads(raw)
    except Exception:
        js = raw.decode("utf-8", "replace")[:200]
    ok = (code == expect)
    tag = "PASS" if ok else "FAIL"
    label = "%s %-34s %s" % (method, path[:34], code)
    if ok:
        OK.append(label)
        print("  [%s] %s" % (tag, label))
    else:
        FAIL.append((label, expect, js))
        print("  [%s] %s  期望 %d，实得 %s" % (tag, label, expect, js))
    return js


print("=" * 72)
print("真实 HTTP 端到端测试（BASE=%s）" % BASE)
print("=" * 72)

print("\n[1] 健康检查与示例数据")
h = call("GET", "/api/health")
assert h["ok"] and h["db"] == "douban"
s = call("GET", "/api/stats")
print("     库内：作品 %d / 标签 %d / 人员 %d / 豆瓣短评 %d"
      % (s["movies"], s["tags"], s["people"], s["douban_comments"]))

print("\n[2] 注册 / 登录 / 退出")
uname = "e2e" + STAMP
reg = call("POST", "/api/register",
           {"username": uname, "password": "pw123456", "nickname": "端到端"})
tok = reg["token"]
uid = reg["user"]["user_id"]
call("GET", "/api/me", token=tok)
lg = call("POST", "/api/login", {"username": uname, "password": "pw123456"})
call("POST", "/api/login", {"username": uname, "password": "bad"}, expect=401)

print("\n[3] 检索与筛选")
m = call("GET", "/api/movies?limit=5&sort=rating")
mid = m["items"][0]["movie_id"]
call("GET", "/api/movies?q=%E8%80%81%E5%8F%8B%E8%AE%B0")      # 老友记
call("GET", "/api/movies?tag=%E5%8A%A8%E7%94%BB")               # 动画
call("GET", "/api/movies/%d" % mid)

print("\n[4] 评分与短评（发表/修改/删除）")
r1 = call("PUT", "/api/movies/%d/review" % mid, {"rating": 5, "content": "端到端测试"},
          token=tok)
rid = r1["review_id"]
print("     发表后 movie_stats =", r1["movie_stats"])
r2 = call("PUT", "/api/movies/%d/review" % mid, {"rating": 2, "content": "改评分"},
          token=tok)
assert r2["review_id"] == rid, "修改应复用同一条"
print("     修改后 movie_stats =", r2["movie_stats"])

print("\n[5] 约束：重复打分不会新增、非法分值被拒")
n_before = len(call("GET", "/api/reviews?user_id=%d&limit=100" % uid)["items"])
call("PUT", "/api/movies/%d/review" % mid, {"rating": 3}, token=tok)
n_after = len(call("GET", "/api/reviews?user_id=%d&limit=100" % uid)["items"])
print("     该用户评分数：%d → %d %s" % (n_before, n_after,
                                    "✔ 未重复" if n_before == n_after else "✘ 重复了"))
for bad in (0, 6):
    call("PUT", "/api/movies/%d/review" % mid, {"rating": bad}, token=tok, expect=400)

print("\n[6] 点赞（含重复点赞拦截）")
allrev = call("GET", "/api/reviews?limit=1")
first_rid = allrev["items"][0]["review_id"]
lk = call("POST", "/api/reviews/%d/like" % first_rid, token=tok)
print("     点赞后 like_count =", lk["like_count"])
call("POST", "/api/reviews/%d/like" % first_rid, token=tok, expect=409)
call("DELETE", "/api/reviews/%d/like" % first_rid, token=tok)

print("\n[7] 片单（创建/加作品/移除/删除）")
lst = call("POST", "/api/lists", {"title": "E2E片单" + STAMP, "description": "端到端"},
           token=tok)
lid = lst["list_id"]
call("POST", "/api/lists/%d/items" % lid, {"movie_id": mid, "note": "推荐"}, token=tok)
call("POST", "/api/lists/%d/items" % lid, {"movie_id": mid}, token=tok, expect=409)
call("GET", "/api/lists/%d" % lid)
call("DELETE", "/api/lists/%d/items/%d" % (lid, mid), token=tok)
call("DELETE", "/api/lists/%d" % lid, token=tok)

print("\n[8] 关注与动态（含关注自己拦截）")
other = call("POST", "/api/register",
             {"username": "e2b" + STAMP, "password": "pw123456", "nickname": "对方"})
otok = other["token"]
oid = other["user"]["user_id"]
call("POST", "/api/users/%d/follow" % oid, token=tok)
call("POST", "/api/users/%d/follow" % oid, token=tok, expect=409)
call("POST", "/api/users/%d/follow" % uid, token=tok, expect=400)
call("GET", "/api/users/%d/following" % uid)
call("GET", "/api/users/%d/followers" % oid)
call("GET", "/api/feed", token=tok)

print("\n[9] 删除评分并确认统计回退")
call("DELETE", "/api/reviews/%d" % rid, token=tok)
d = call("GET", "/api/movies/%d" % mid)
print("     删除后该作品：rating_count=%s rating_avg=%s"
      % (d["rating_count"], d["rating_avg"]))

print("\n" + "=" * 72)
print("结果：%d 通过，%d 失败" % (len(OK), len(FAIL)))
if FAIL:
    for label, exp, got in FAIL:
        print("  失败：%s 期望 %s 得到 %s" % (label, exp, got))
    raise SystemExit(1)
print("全部通过。")
