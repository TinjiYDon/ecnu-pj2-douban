"""清洗豆瓣原始数据 → 可直接入库的结构化数据

输入（crawler/crawl.py 产出）：
  movies_raw.json
    .items[id]      = j/new_search_subjects 的条目（标题、评分、导演、主演、封面、URL）
    .abstract[id]   = j/subject_abstract 的详情（年份、类型、地区、片长、真实短评、是否剧集）

输出：
  movies.csv        作品主表数据
  tags.csv          标签
  movies_tags.csv   作品-标签关联
  people.csv        演职人员
  credits.csv       作品-人员关联
  seed_comments.csv 豆瓣抓到的真实短评（**不是**系统的应用内短评，见下方说明）
  clean_report.json 清洗统计，供报告引用

**数据来源标注原则**
  · 直接来自豆瓣 JSON 的字段 → *_source = 'douban'
  · 由已知字段推导的（如剧集按 episodes 判断 media_type）→ 'derived'
  · 抓不到的一律 NULL，不编造

**关于短评**
  豆瓣 API 只随条目返回**一条**热门短评（abstract.short_comment）。
  这不是"某用户对某作品的评分记录"，因此**不写入 review 表**
  （review 表的 user_id 是本站用户，塞豆瓣用户进去是数据建模错误）。
  正确处理：落到独立表 douban_short_comment（外部引用数据），
  在作品详情页作为"豆瓣热门短评"展示，与本站短评分开。
"""
import csv
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))


def parse_year(s):
    if not s:
        return None
    m = re.search(r"((?:18|19|20)\d{2})", str(s))
    return int(m.group(1)) if m else None


def parse_duration_min(s):
    """'142分钟' / '42分钟' / '1小时30分钟' / '141分钟(中国大陆)' → 分钟数"""
    if not s:
        return None
    s = str(s)
    total = 0
    h = re.search(r"(\d+)\s*小时", s)
    if h:
        total += int(h.group(1)) * 60
    m = re.search(r"(\d+)\s*分钟", s)
    if m:
        total += int(m.group(1))
    if total == 0:
        m = re.match(r"^\s*(\d+)\s*$", s)
        if m:
            total = int(m.group(1))
    return total or None


def split_title(title):
    """'肖申克的救赎 The Shawshank Redemption‎ (1994)' → (中文名, 原名, 年份)"""
    t = (title or "").replace("\u200e", "").replace("\u200f", "").strip()
    year = None
    m = re.search(r"\((\d{4})\)\s*$", t)
    if m:
        year = int(m.group(1))
        t = t[:m.start()].strip()
    # 中文名与原名之间通常是空格；把第一个 ASCII 单词串当作原名
    parts = re.split(r"\s+(?=[A-Za-z0-9])", t, maxsplit=1)
    if len(parts) == 2 and re.search(r"[A-Za-z]", parts[1]) and len(parts[1]) > 1:
        return parts[0].strip(), parts[1].strip(), year
    return t.strip(), None, year


def person_key(name):
    return re.sub(r"\s+", "", name or "")


def main():
    with open(os.path.join(HERE, "movies_raw.json"), encoding="utf-8") as f:
        raw = json.load(f)
    items = raw["items"]
    abstracts = raw.get("abstract", {})
    print("原始条目 %d，abstract %d" % (len(items), len(abstracts)))

    movies = []
    tag_counter = {}
    people = {}          # name -> True
    credits = []         # (douban_id, person, role, ord)
    comments = []        # 豆瓣热门短评
    dropped = {"no_title": 0, "no_abstract": 0}

    for it in items:
        did = str(it["id"])
        ab = abstracts.get(did) or {}

        cn_title, orig_title, year_from_title = split_title(it.get("title"))
        year = parse_year(ab.get("release_year")) or year_from_title
        if not cn_title:
            dropped["no_title"] += 1
            continue
        if not ab:
            dropped["no_abstract"] += 1

        types = [t.strip() for t in (ab.get("types") or []) if t and t.strip()]
        if not types:
            types = []
        region = (ab.get("region") or "").strip() or None
        dur = parse_duration_min(ab.get("duration"))
        is_tv = bool(ab.get("is_tv")) or (ab.get("subtype") == "TV")
        try:
            rate = float(ab.get("rate") or it.get("rate") or 0) or None
        except ValueError:
            rate = None

        directors = [p.strip() for p in (ab.get("directors") or it.get("directors") or [])
                     if p and p.strip()]
        actors = [p.strip() for p in (it.get("casts") or ab.get("actors") or [])
                  if p and p.strip()]

        # summary：豆瓣不给简介正文 → 用可验证字段拼结构化摘要，并标注 derived
        bits = []
        if year:
            bits.append("%d 年" % year)
        if region:
            bits.append(region)
        if types:
            bits.append("/".join(types))
        if dur:
            bits.append("%d 分钟" % dur)
        if is_tv and ab.get("episodes_count"):
            bits.append("共 %s 集" % ab["episodes_count"])
        if directors:
            bits.append("导演 " + "、".join(directors[:3]))
        if actors:
            bits.append("主演 " + "、".join(actors[:5]))
        summary = ("《%s》｜%s。本条目摘要由豆瓣公开字段自动拼接，非豆瓣简介原文。"
                   % (cn_title, "｜".join(bits))) if bits else None

        movies.append({
            "douban_id": did,
            "title": cn_title[:200],
            "original_title": (orig_title or "")[:200] or None,
            "year": year,
            "country": (region or "")[:80] or None,
            "duration_min": dur,
            "summary": summary,
            "summary_source": "derived" if summary else "none",
            "cover_url": (it.get("cover") or "")[:500] or None,
            "douban_url": (ab.get("url") or it.get("url") or "")[:200] or None,
            "douban_rating": rate,
            "media_type": "tv" if is_tv else "movie",
        })

        for t in types:
            tag_counter[t] = tag_counter.get(t, 0) + 1
            credits_or_tag = t
            movies[-1].setdefault("_tags", []).append(t[:40])

        for i, p in enumerate(directors):
            k = person_key(p)
            if k:
                people[k] = True
                credits.append((did, k, "director", i))
        for i, p in enumerate(actors[:10]):
            k = person_key(p)
            if k:
                people[k] = True
                credits.append((did, k, "actor", i))

        sc = ab.get("short_comment") or {}
        if sc.get("content"):
            comments.append({
                "douban_id": did,
                "author": (sc.get("author") or "")[:100] or None,
                "content": re.sub(r"\s+", " ", sc["content"]).strip()[:600],
                "source": "subject_abstract.short_comment",
            })

    # ---------------- 写 CSV
    def w(name, header, rows):
        p = os.path.join(HERE, name)
        with open(p, "w", encoding="utf-8-sig", newline="") as f:
            wr = csv.writer(f)
            wr.writerow(header)
            for r in rows:
                wr.writerow(r)
        print("  %-20s %4d 行  %6d B" % (name, len(rows), os.path.getsize(p)))

    print("\n输出 CSV：")
    w("movies.csv",
      ["douban_id", "title", "original_title", "year", "country", "duration_min",
       "summary", "summary_source", "cover_url", "douban_url", "douban_rating", "media_type"],
      [[m["douban_id"], m["title"], m["original_title"] or "", m["year"] or "",
        m["country"] or "", m["duration_min"] or "", m["summary"] or "",
        m["summary_source"], m["cover_url"] or "", m["douban_url"] or "",
        m["douban_rating"] if m["douban_rating"] is not None else "", m["media_type"]]
       for m in movies])

    w("tags.csv", ["name", "movie_count", "source"],
      [[t, c, "douban"] for t, c in sorted(tag_counter.items(), key=lambda x: (-x[1], x[0]))])

    rows = []
    for m in movies:
        for t in m.get("_tags", []):
            rows.append([m["douban_id"], t])
    w("movies_tags.csv", ["douban_id", "tag_name"], rows)

    w("people.csv", ["name"], [[n] for n in sorted(people)])

    w("credits.csv", ["douban_id", "person_name", "role", "ord"],
      [[c[0], c[1], c[2], c[3]] for c in credits])

    w("seed_comments.csv", ["douban_id", "author", "content", "source"],
      [[c["douban_id"], c["author"] or "", c["content"], c["source"]] for c in comments])

    # ---------------- 清洗统计
    rep = {
        "raw_items": len(items),
        "raw_abstracts": len(abstracts),
        "clean_movies": len(movies),
        "dropped": dropped,
        "with_year": sum(1 for m in movies if m["year"]),
        "with_country": sum(1 for m in movies if m["country"]),
        "with_duration": sum(1 for m in movies if m["duration_min"]),
        "with_douban_rating": sum(1 for m in movies if m["douban_rating"] is not None),
        "with_tags": sum(1 for m in movies if m.get("_tags")),
        "summary_all_derived": all(m["summary_source"] == "derived" for m in movies),
        "media_type": {k: sum(1 for m in movies if m["media_type"] == k)
                       for k in ("movie", "tv")},
        "n_tags": len(tag_counter),
        "n_people": len(people),
        "n_credits": len(credits),
        "n_short_comments": len(comments),
        "tag_distribution": dict(sorted(tag_counter.items(), key=lambda x: -x[1])),
        "year_range": [min(m["year"] for m in movies if m["year"]),
                       max(m["year"] for m in movies if m["year"])],
        "rating_range": [min(m["douban_rating"] for m in movies if m["douban_rating"]),
                         max(m["douban_rating"] for m in movies if m["douban_rating"])],
    }
    with open(os.path.join(HERE, "clean_report.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)

    print("\n清洗统计：")
    print("  有效作品 %d（丢弃：%s）" % (rep["clean_movies"], dropped))
    print("  有年份 %d / 有地区 %d / 有片长 %d / 有豆瓣评分 %d"
          % (rep["with_year"], rep["with_country"], rep["with_duration"],
             rep["with_douban_rating"]))
    print("  年份范围 %s ~ %s，豆瓣评分范围 %s ~ %s"
          % (rep["year_range"][0], rep["year_range"][1],
             rep["rating_range"][0], rep["rating_range"][1]))
    print("  标签 %d 种，人员 %d 人，作品-人员关系 %d 条"
          % (rep["n_tags"], rep["n_people"], rep["n_credits"]))
    print("  豆瓣热门短评 %d 条" % rep["n_short_comments"])
    print("  影片/剧集：", rep["media_type"])
    print("  标签分布（前 12）：", dict(list(rep["tag_distribution"].items())[:12]))


if __name__ == "__main__":
    main()
