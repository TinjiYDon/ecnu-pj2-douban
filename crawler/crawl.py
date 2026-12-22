"""豆瓣公开数据爬虫 v2 —— 只用官方公开 JSON 接口

v1 尝试抓详情页（movie.douban.com/subject/<id>/）失败：
  返回 3045 字节的「载入中 ...」页面，内含 tok/cha/sol 字段的 JS 验证挑战，
  随后连续请求被限流返回 429。
  这类挑战是豆瓣的访问控制措施。**本脚本不绕过它**（不做 PoW 求解、
  不伪造 Cookie、不换 IP），而是改用豆瓣自己暴露给前端的公开 JSON 接口。

v2 数据来源（全部是 GET + 正常 UA，无需登录）：
  · https://movie.douban.com/j/search_tags?type=movie&source=index
      可搜索标签
  · https://movie.douban.com/j/new_search_subjects?sort=S&range=<r>&tags=<t>&start=<n>
      条目列表：标题、评分、导演、主演、封面、豆瓣 ID

诚实声明：
  详情页里的「简介 / 类型 / 制片国家 / 片长」本脚本**抓不到**。
  因此：
    - 类型（genre）改用条目标题+导演+主演之外的信息填充的情况见 clean.py；
      能确定的才写，不能确定的一律留空，绝不用模型凭空生成。
    - 简介字段从「导语式描述」降级为**结构化摘要**（由已知事实拼接，
      并在数据库里用 summary_source 字段标注 'derived'）。
  清洗脚本里会对每条数据标注数据来源，便于溯源。

输出：
  raw/*.json        原始响应
  movies_raw.json   解析后的原始记录
"""
import json
import os
import random
import re
import time

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw")
os.makedirs(RAW, exist_ok=True)

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0 Safari/537.36")
S = requests.Session()
S.headers.update({
    "User-Agent": UA,
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Referer": "https://movie.douban.com/explore",
})

DELAY = 2.0
MAX_PER_CALL = 20


def get_json(url, name):
    time.sleep(DELAY + random.uniform(0, 0.6))
    try:
        r = S.get(url, timeout=20)
    except Exception as e:
        print("  EXC %-80s %s" % (url[:80], e))
        return None
    print("  GET %-88s -> %d (%6d B)" % (url[:88], r.status_code, len(r.content)))
    if r.status_code != 200:
        return None
    if name:
        with open(os.path.join(RAW, name), "w", encoding="utf-8") as f:
            f.write(r.text)
    try:
        return r.json()
    except Exception:
        return None


def search(sort, rng, tags, start):
    u = ("https://movie.douban.com/j/new_search_subjects?"
         "sort=%s&range=%s&tags=%s&start=%d" % (sort, rng, tags, start))
    name = "search_%s_%s_%s_%d.json" % (sort, rng.replace(",", "-"),
                                        tags or "all", start)
    return get_json(u, name)


def main():
    out = {"tags": [], "items": [], "source": "j/new_search_subjects"}

    print("=" * 72)
    print("步骤 1：可搜索标签")
    print("=" * 72)
    tj = get_json("https://movie.douban.com/j/search_tags?type=movie&source=index",
                  "search_tags.json")
    tags = []
    if tj:
        tags = [t if isinstance(t, str) else t.get("name") for t in tj.get("tags", [])]
        tags = [t for t in tags if t]
    print("  标签:", tags)
    out["tags"] = tags

    print("\n" + "=" * 72)
    print("步骤 2：按不同排序维度抓列表（每次 20 条）")
    print("=" * 72)
    # S = 综合排序, T = 按热度, U = 按时间；range=0,10 表示评分 0~10
    # 用几个不同的 tag 让样本覆盖不同类型，而不是清一色新片
    plans = [
        ("S", "0,10", "", 0),
        ("S", "0,10", "", 20),
        ("T", "0,10", "", 0),
        ("U", "0,10", "", 0),
        ("S", "8,10", "", 0),
        ("S", "8,10", "", 40),
        ("S", "7,9", "", 0),
        ("S", "6,8", "", 0),
    ]
    items = []
    for sort, rng, tg, start in plans:
        d = search(sort, rng, tg, start)
        if not d:
            continue
        data = d.get("data", [])
        print("       -> %d 条" % len(data))
        items.extend(data)

    # 去重
    seen, uniq = set(), []
    for it in items:
        i = it.get("id")
        if not i or i in seen:
            continue
        seen.add(i)
        uniq.append(it)
    print("\n  去重后 %d 条" % len(uniq))

    # 只保留字段完整的（标题、评分、导演至少一个）
    keep = []
    for it in uniq:
        if not it.get("title"):
            continue
        if not it.get("rate"):
            continue
        if not it.get("directors"):
            continue
        keep.append(it)
    print("  字段完整（标题+评分+导演）%d 条" % len(keep))

    print("\n" + "=" * 72)
    print("步骤 3：逐条抓 j/subject_abstract（补年份/类型/地区/片长/一条真实短评）")
    print("=" * 72)
    ok = fail = 0
    abstract = {}
    for i, it in enumerate(keep, 1):
        sid = it["id"]
        u = "https://movie.douban.com/j/subject_abstract?subject_id=%s" % sid
        d = get_json(u, "abstract_%s.json" % sid)
        if not d or not isinstance(d.get("subject"), dict):
            fail += 1
            print("  [%3d/%d] %-20s 失败" % (i, len(keep), sid))
            continue
        abstract[sid] = d["subject"]
        ok += 1
        s = d["subject"]
        print("  [%3d/%d] %-20s %s  %s  %s  %s"
              % (i, len(keep), s.get("title", "")[:20], s.get("release_year"),
                 "/".join(s.get("types") or []), s.get("region"), s.get("duration")))
    print("\n  成功 %d，失败 %d" % (ok, fail))

    out["abstract"] = abstract
    out["items"] = keep
    with open(os.path.join(HERE, "movies_raw.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("\n写入 movies_raw.json：%d 条条目 + %d 条 abstract" % (len(keep), len(abstract)))
    for it in keep[:10]:
        print("  %-24s %s  ★%s  导演=%s" % (it["title"][:24], it["id"],
                                          it["rate"], "/".join(it["directors"])))


if __name__ == "__main__":
    main()
