# -*- coding: utf-8 -*-
"""Generate all vector-style raster figures used by the report (300 dpi)."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, PathPatch, Rectangle
from matplotlib.path import Path as MplPath

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
ASSETS.mkdir(exist_ok=True)

NAVY = "#132B45"
NAVY_SOFT = "#24425F"
TEAL = "#0E7490"
TEAL_DARK = "#155E75"
TEAL_BRIGHT = "#22A6B3"
AMBER = "#D97706"
GREEN = "#15803D"
INK = "#1F2937"
MUTED = "#5B6B7C"
LINE = "#D7E0E9"
PANEL = "#F3F7FA"
PANEL_TEAL = "#EEF8FA"
PANEL_AMBER = "#FFF8EA"
PANEL_GREEN = "#F0FAF4"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
    "axes.unicode_minus": False,
    "figure.facecolor": "white",
    "savefig.facecolor": "white",
    "text.color": INK,
})


def save(fig, name: str, dpi: int = 280):
    out = ASSETS / name
    fig.savefig(out, dpi=dpi, bbox_inches="tight", pad_inches=0.07, facecolor="white")
    plt.close(fig)
    print("wrote", out.name, out.stat().st_size)


def clean_axis(ax):
    for s in ["top", "right", "left", "bottom"]:
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="both", length=0, labelsize=8.5, colors=MUTED)


# --------------------------------------------------------------------------- 2-1
def architecture():
    fig, ax = plt.subplots(figsize=(11.2, 5.0))
    ax.set_xlim(0, 112)
    ax.set_ylim(0, 52)
    ax.axis("off")

    def lane(y, h, bg, label, color):
        ax.add_patch(FancyBboxPatch((1.2, y), 109.6, h, boxstyle="round,pad=0,rounding_size=1.6",
                                    facecolor=bg, edgecolor="none", zorder=0))
        ax.text(3.2, y + h - 2.2, label, fontsize=8.8, fontweight="bold", color=color, va="center")

    def box(x, y, w, h, title, sub, edge, fill, title_color, sub_color=MUTED):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.25",
                                    facecolor=fill, edgecolor=edge, linewidth=1.05, zorder=2))
        ax.text(x + w / 2, y + h * 0.64, title, ha="center", va="center", fontsize=8.8,
                fontweight="bold", color=title_color, zorder=3)
        ax.text(x + w / 2, y + h * 0.31, sub, ha="center", va="center", fontsize=7.25,
                color=sub_color, linespacing=1.32, zorder=3)

    lane(27.8, 23.0, PANEL_TEAL, "A  离线数据管线  /  可重复执行", TEAL_DARK)
    lane(1.6, 23.0, PANEL, "B  在线请求链路  /  本地 uvicorn 服务", NAVY)

    top = [
        ("豆瓣公开 JSON", "search_tags · new_search\nsubject_abstract"),
        ("crawl.py", "限速 2 s/条\n原始响应落盘"),
        ("clean.py", "清洗、去重、校验\n生成可追溯 CSV"),
        ("CSV 数据文件", "movies · tags · people\ncredits · comments"),
        ("load_data.py", "TRUNCATE 后重建\n--with-demo 演示数据"),
    ]
    xs = [5.0, 25.6, 46.2, 66.8, 87.4]
    for (title, sub), x in zip(top, xs):
        box(x, 30.0, 17.4, 14.8, title, sub, TEAL, "#FFFFFF", TEAL_DARK)
    for x in xs[:-1]:
        ax.add_patch(FancyArrowPatch((x + 17.4, 37.4), (x + 20.3, 37.4),
                                     arrowstyle="-|>", mutation_scale=9, color=TEAL, lw=1.25))

    bottom = [
        ("浏览器 SPA", "原生 HTML / CSS / JS\nhash 路由，无构建"),
        ("main.py", "FastAPI 路由\n校验 · 统一错误"),
        ("services.py / auth.py", "业务逻辑与 SQL\nPBKDF2 · 内存会话"),
        ("psycopg2 连接池", "事务上下文 tx()\nsearch_path = douban"),
        ("PostgreSQL 16.14", "schema douban\n13 表 · 7 触发器 · 4 视图"),
    ]
    for (title, sub), x in zip(bottom, xs):
        box(x, 3.9, 17.4, 14.8, title, sub, NAVY, "#FFFFFF", NAVY)
    for x in xs[:-1]:
        ax.add_patch(FancyArrowPatch((x + 17.4, 11.3), (x + 20.3, 11.3),
                                     arrowstyle="-|>", mutation_scale=9, color=NAVY, lw=1.25))

    # import arrow from load_data.py down to PostgreSQL
    ax.add_patch(FancyArrowPatch((96.1, 30.0), (96.1, 18.9),
                                 arrowstyle="-|>", mutation_scale=10, color=TEAL, lw=1.4,
                                 linestyle=(0, (4, 2)), connectionstyle="arc3,rad=0.0"))
    ax.text(98.2, 24.5, "批量导入", fontsize=7.4, color=TEAL_DARK, ha="left", va="center")
    save(fig, "architecture.png")


# --------------------------------------------------------------------------- 4-1 / 4-2
TITLE_H = 4.45
ROW_H = 2.78


def entity(ax, x, y, w, title, rows, accent=NAVY, fill="#FFFFFF", row_size=7.6):
    h = TITLE_H + len(rows) * ROW_H + 1.65
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.85",
                                facecolor=fill, edgecolor=accent, linewidth=1.05, zorder=3))
    ax.add_patch(FancyBboxPatch((x, y + h - TITLE_H), w, TITLE_H,
                                boxstyle="round,pad=0,rounding_size=0.85",
                                facecolor=accent, edgecolor=accent, linewidth=0, zorder=4))
    # square off the bottom corners of the title strip
    ax.add_patch(Rectangle((x, y + h - TITLE_H), w, 1.3, facecolor=accent, edgecolor="none", zorder=4))
    ax.text(x + 1.35, y + h - TITLE_H / 2 - 0.05, title, color="white", fontsize=9.0,
            fontweight="bold", ha="left", va="center", zorder=5)
    for i, row in enumerate(rows):
        yy = y + h - TITLE_H - 2.25 - i * ROW_H
        ax.text(x + 1.35, yy, row, color=INK, fontsize=row_size, ha="left", va="center", zorder=5)
    return h


def rel(ax, p1, p2, label=None, label_pos=None, rad=0.0, color=MUTED, lw=1.0):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=8.2,
                                 color=color, linewidth=lw, shrinkA=0, shrinkB=0,
                                 connectionstyle=f"arc3,rad={rad}", zorder=1))
    if label and label_pos:
        ax.text(label_pos[0], label_pos[1], label, fontsize=6.9, color=color, ha="center", va="center",
                bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="none", alpha=0.96),
                zorder=6)


def route(ax, pts, color=MUTED, lw=1.0):
    verts = pts
    codes = [MplPath.MOVETO] + [MplPath.LINETO] * (len(verts) - 1)
    ax.add_patch(FancyArrowPatch(path=MplPath(verts, codes), arrowstyle="-|>", mutation_scale=8.2,
                                 color=color, linewidth=lw, shrinkA=0, shrinkB=0, zorder=1))


def label(ax, x, y, s, color=MUTED):
    ax.text(x, y, s, fontsize=6.9, color=color, ha="center", va="center",
            bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="none", alpha=0.96),
            zorder=6)


def er_content():
    fig, ax = plt.subplots(figsize=(10.2, 5.9))
    ax.set_xlim(0, 102)
    ax.set_ylim(0, 59)
    ax.axis("off")

    entity(ax, 35.0, 23.0, 31.0, "movie  作品", [
        "PK  movie_id",
        "UK  douban_id",
        "title · original_title · year",
        "country · duration_min · summary",
        "media_type · douban_rating",
        "rating_count · rating_avg   （缓存）",
    ], accent=NAVY)
    entity(ax, 2.5, 40.2, 22.0, "tag  标签", [
        "PK  tag_id",
        "UK  name",
        "source",
    ], accent=TEAL_DARK)
    entity(ax, 2.5, 15.0, 22.0, "movie_tag", [
        "PK,FK  movie_id",
        "PK,FK  tag_id",
    ], accent=TEAL_DARK)
    entity(ax, 76.0, 40.2, 23.5, "person  人员", [
        "PK  person_id",
        "UK  name",
    ], accent=TEAL_DARK)
    entity(ax, 72.0, 13.6, 27.5, "movie_credit", [
        "PK,FK  movie_id · person_id",
        "PK  role ∈ {director, actor, writer}",
        "FK → movie / person",
        "ord   （演职顺位）",
    ], accent=TEAL_DARK)
    entity(ax, 34.0, 1.0, 33.0, "douban_short_comment  豆瓣热门短评", [
        "PK  comment_id   ·   FK → movie(movie_id)",
        "author · content · source · fetched_at",
    ], accent=AMBER, fill="#FFFCF5")

    rel(ax, (13.5, 40.2), (13.5, 26.66), "1 : N", (16.2, 33.4))
    rel(ax, (35.0, 31.0), (24.5, 22.5), "1 : N", (29.0, 26.3))
    rel(ax, (66.0, 34.0), (72.0, 25.0), "1 : N", (68.8, 29.8))
    rel(ax, (87.8, 40.2), (87.8, 30.82), "1 : N", (90.6, 35.5))
    rel(ax, (50.5, 23.0), (50.5, 12.66), "1 : N", (53.3, 17.8))

    ax.text(2.5, 57.6, "作品内容域", fontsize=12.5, fontweight="bold", color=NAVY, ha="left", va="center")
    ax.text(21.0, 57.5, "实体、属性与关系；箭头由“一”方指向“多”方", fontsize=7.8, color=MUTED, ha="left", va="center")
    save(fig, "er_content.png")


def er_social():
    fig, ax = plt.subplots(figsize=(10.4, 6.5))
    ax.set_xlim(0, 104)
    ax.set_ylim(0, 66)
    ax.axis("off")

    entity(ax, 38.0, 46.8, 27.5, "app_user  用户", [
        "PK  user_id   ·   UK  username",
        "password_hash   ·   nickname",
        "bio   ·   created_at",
    ], accent=NAVY)
    entity(ax, 39.0, 21.0, 27.0, "review  评分与短评", [
        "PK  review_id",
        "UK  (user_id, movie_id)",
        "FK → app_user / movie",
        "rating ∈ [1,5] · content",
        "like_count   （缓存）",
    ], accent=TEAL_DARK)
    entity(ax, 39.0, 4.0, 27.0, "watch_status  观看状态", [
        "PK  (user_id, movie_id)",
        "status ∈ {wish, doing, done}",
    ], accent=TEAL_DARK)
    entity(ax, 76.0, 50.3, 25.0, "follow  关注", [
        "PK  follower_id · followee_id",
        "FK → app_user（两列）",
        "CHECK  follower_id ≠ followee_id",
    ], accent=TEAL_DARK)
    entity(ax, 76.0, 34.3, 25.0, "review_like  点赞", [
        "PK  review_id · user_id",
        "FK → review / app_user",
    ], accent=TEAL_DARK)
    entity(ax, 76.0, 18.2, 25.0, "curated_list  片单", [
        "PK  list_id   ·   FK  owner_id",
        "title · description · is_public",
        "UNIQUE (owner_id, title)",
    ], accent=TEAL_DARK)
    entity(ax, 76.0, 2.0, 25.0, "list_item  片单条目", [
        "PK,FK  list_id · movie_id",
        "note   ·   ord   ·   added_at",
    ], accent=TEAL_DARK)
    entity(ax, 2.0, 2.0, 25.0, "movie  作品（引用）", [
        "PK  movie_id",
        "title · rating_avg · rating_count",
        "其余字段见图 4-1",
    ], accent=NAVY, fill="#F7F9FC")

    # app_user -> review
    rel(ax, (52.0, 46.8), (52.0, 41.0), "1 : N", (55.0, 43.9))
    # review -> review_like
    rel(ax, (66.0, 37.2), (76.0, 37.2), "1 : N", (71.0, 39.0))
    # app_user -> follow
    rel(ax, (65.5, 56.3), (76.0, 56.3), "1 : N（两列）", (70.7, 58.4))
    # app_user -> review_like
    rel(ax, (65.5, 48.0), (82.0, 45.96), "1 : N", (75.2, 48.3), rad=-0.12)
    # app_user -> curated_list
    route(ax, [(65.5, 52.2), (70.0, 52.2), (70.0, 25.0), (76.0, 25.0)])
    label(ax, 72.5, 27.0, "1 : N")
    # curated_list -> list_item
    rel(ax, (88.5, 18.2), (88.5, 13.66), "1 : N", (91.2, 15.9))
    # app_user -> watch_status (left route)
    route(ax, [(38.0, 50.0), (33.0, 50.0), (33.0, 10.0), (39.0, 10.0)])
    label(ax, 34.8, 33.0, "1 : N")
    # movie -> review (left route)
    route(ax, [(27.0, 12.0), (30.5, 12.0), (30.5, 34.0), (39.0, 34.0)])
    label(ax, 29.2, 29.0, "1 : N")
    # movie -> watch_status (bottom-left straight)
    rel(ax, (27.0, 8.0), (39.0, 8.0), "1 : N", (33.0, 9.7))
    # movie -> list_item along the bottom
    route(ax, [(14.5, 2.0), (14.5, 0.65), (88.5, 0.65), (88.5, 2.0)])
    label(ax, 56.0, 1.05, "1 : N（片单可收录多部作品）")

    ax.text(2.0, 64.3, "用户与社区域", fontsize=12.5, fontweight="bold", color=NAVY, ha="left", va="center")
    ax.text(21.0, 64.2, "movie 作为引用实体出现；完整字段见图 4-1", fontsize=7.8, color=MUTED, ha="left", va="center")
    # small legend
    ax.plot([2.4, 8.2], [59.6, 59.6], color=MUTED, lw=1.0)
    ax.add_patch(FancyArrowPatch((8.0, 59.6), (8.6, 59.6), arrowstyle="-|>", mutation_scale=7, color=MUTED))
    ax.text(9.4, 59.6, "外键关系（1 : N）", fontsize=7.2, color=MUTED, va="center")
    ax.text(2.4, 56.8, "review_like 同时引用 review 与 app_user；", fontsize=7.2, color=MUTED, va="center")
    ax.text(2.4, 54.7, "follow 的两列均引用 app_user，构成自反多对多。", fontsize=7.2, color=MUTED, va="center")
    save(fig, "er_social.png")


# --------------------------------------------------------------------------- 4-3
def trigger_flow():
    fig, ax = plt.subplots(figsize=(10.6, 4.9))
    ax.set_xlim(0, 105)
    ax.set_ylim(0, 48)
    ax.axis("off")

    def card(x, y, w, h, title, sub, edge, fill, title_color=None):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.15",
                                    facecolor=fill, edgecolor=edge, linewidth=1.0, zorder=2))
        ax.text(x + w / 2, y + h * 0.68, title, ha="center", va="center", fontsize=8.6,
                fontweight="bold", color=title_color or edge, zorder=3)
        ax.text(x + w / 2, y + h * 0.31, sub, ha="center", va="center", fontsize=7.1,
                color=MUTED, linespacing=1.35, zorder=3)

    def arrow(x1, y1, x2, y2, color=MUTED):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=9,
                                     color=color, lw=1.2, zorder=1))

    # rating stats lane
    card(2.0, 29.8, 20.0, 13.2, "review  评分明细", "真值来源：每行一条评分", NAVY, "#FFFFFF")
    card(28.0, 29.8, 30.0, 13.2, "AFTER 触发器 ×3", "INSERT / UPDATE / DELETE\nfn_review_sync_movie_stats()", TEAL, PANEL_TEAL)
    card(64.0, 29.8, 20.0, 13.2, "重新聚合", "COUNT(*)  ·  AVG(rating)\nROUND(…, 2)", AMBER, PANEL_AMBER)
    card(89.0, 29.8, 14.0, 13.2, "movie 缓存", "rating_count\nrating_avg", GREEN, PANEL_GREEN)
    arrow(22.0, 36.4, 28.0, 36.4)
    arrow(58.0, 36.4, 64.0, 36.4)
    arrow(84.0, 36.4, 89.0, 36.4)

    # like lane
    card(2.0, 11.4, 20.0, 12.4, "review_like  点赞明细", "PK(review_id, user_id)", NAVY, "#FFFFFF")
    card(28.0, 11.4, 30.0, 12.4, "AFTER 触发器 ×2", "INSERT / DELETE\nfn_like_sync_review_count()", TEAL, PANEL_TEAL)
    card(64.0, 11.4, 20.0, 12.4, "增量维护 ±1", "like_count + 1 / − 1\nGREATEST(…, 0)", AMBER, PANEL_AMBER)
    card(89.0, 11.4, 14.0, 12.4, "review 缓存", "like_count", GREEN, PANEL_GREEN)
    arrow(22.0, 17.6, 28.0, 17.6)
    arrow(58.0, 17.6, 64.0, 17.6)
    arrow(84.0, 17.6, 89.0, 17.6)

    # invariant banner
    ax.add_patch(FancyBboxPatch((2.0, 0.6), 101.0, 6.9, boxstyle="round,pad=0,rounding_size=1.1",
                                facecolor=PANEL, edgecolor="none", zorder=1))
    ax.text(52.5, 4.0, "可执行的不变量：v_consistency_check / v_like_consistency_check 比较“缓存值”与“明细真值”，返回不一致行；正常应为 0 行",
            ha="center", va="center", fontsize=7.9, color=NAVY, zorder=3)
    save(fig, "trigger_flow.png")


# --------------------------------------------------------------------------- 3-1
def data_overview():
    fig = plt.figure(figsize=(11.2, 4.35))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.16, 0.78, 1.18], wspace=0.42)

    ax1 = fig.add_subplot(gs[0, 0])
    fields = ["作品名称", "年份", "地区", "类型标签", "豆瓣评分", "片长"]
    vals = [127, 127, 127, 127, 127, 126]
    y = list(range(len(fields)))
    ax1.barh(y, vals, height=0.52, color=TEAL, alpha=0.92)
    ax1.set_yticks(y, fields)
    ax1.invert_yaxis()
    ax1.set_xlim(0, 142)
    for i, v in enumerate(vals):
        ax1.text(v + 2.5, i, f"{v}/127", va="center", fontsize=8.3, color=NAVY_SOFT)
    ax1.set_title("字段完整度（按 127 部作品）", loc="left", fontsize=11.2, color=NAVY, fontweight="bold", pad=10)
    clean_axis(ax1)

    ax2 = fig.add_subplot(gs[0, 1])
    sizes = [69, 58]
    wedges, _ = ax2.pie(sizes, colors=[NAVY, TEAL_BRIGHT], startangle=90, counterclock=False,
                        wedgeprops=dict(width=0.36, edgecolor="white", linewidth=1.5))
    ax2.text(0, 0.08, "127", ha="center", va="center", fontsize=21, fontweight="bold", color=NAVY)
    ax2.text(0, -0.19, "部作品", ha="center", va="center", fontsize=8.5, color=MUTED)
    ax2.set_title("媒体类型", loc="left", fontsize=11.2, color=NAVY, fontweight="bold", pad=10)
    ax2.text(1.04, 0.45, "■", color=NAVY, fontsize=10, transform=ax2.transData)
    ax2.text(1.27, 0.45, "电影 69", fontsize=8.5, color=INK, va="center")
    ax2.text(1.04, 0.10, "■", color=TEAL_BRIGHT, fontsize=10, transform=ax2.transData)
    ax2.text(1.27, 0.10, "剧集 58", fontsize=8.5, color=INK, va="center")

    ax3 = fig.add_subplot(gs[0, 2])
    tags = ["剧情", "喜剧", "爱情", "动画", "冒险", "科幻", "犯罪", "动作", "奇幻", "家庭"]
    counts = [68, 46, 30, 23, 18, 16, 16, 15, 15, 9]
    y = list(range(len(tags)))
    colors = [AMBER if i < 3 else TEAL for i in range(len(tags))]
    ax3.barh(y, counts, height=0.58, color=colors, alpha=0.94)
    ax3.set_yticks(y, tags)
    ax3.invert_yaxis()
    ax3.set_xlim(0, 80)
    for i, v in enumerate(counts):
        ax3.text(v + 1.6, i, str(v), va="center", fontsize=8.1, color=NAVY_SOFT)
    ax3.set_title("出现最多的 10 个类型标签（作品数）", loc="left", fontsize=11.2, color=NAVY, fontweight="bold", pad=10)
    clean_axis(ax3)
    fig.subplots_adjust(left=0.08, right=0.98, top=0.86, bottom=0.12)
    save(fig, "data_overview.png")


# --------------------------------------------------------------------------- 7-1
def test_overview():
    fig = plt.figure(figsize=(11.2, 4.15))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.35, 0.86], wspace=0.14)
    ax = fig.add_subplot(gs[0, 0])
    names = ["TestSeedData\n示例数据", "TestAuth\n注册登录", "TestSearch\n搜索筛选", "TestReview\n评分短评",
             "TestConstraints\n数据库约束", "TestRatingStats\n统计同步", "TestCommunity\n社区互动", "TestIndexes\n索引生效"]
    vals = [5, 5, 8, 4, 14, 4, 4, 2]
    y = list(range(len(names)))
    colors = [TEAL] * len(names)
    colors[4] = AMBER
    ax.barh(y, vals, height=0.56, color=colors, alpha=0.94)
    ax.set_yticks(y, names, fontsize=8.1)
    ax.invert_yaxis()
    ax.set_xlim(0, 16.2)
    for i, v in enumerate(vals):
        ax.text(v + 0.3, i, str(v), va="center", fontsize=8.4, color=NAVY_SOFT, fontweight="bold")
    ax.set_title("pytest：8 个测试类，46 个用例", loc="left", fontsize=11.2, color=NAVY, fontweight="bold", pad=10)
    clean_axis(ax)

    ax2 = fig.add_subplot(gs[0, 1])
    ax2.set_xlim(0, 1)
    ax2.set_ylim(0, 1)
    ax2.axis("off")
    cards = [
        (0.70, "46 / 46", "pytest 用例通过", TEAL, PANEL_TEAL),
        (0.38, "36 / 36", "真实 HTTP 请求通过（9 组）", NAVY, PANEL),
        (0.06, "0 行", "冗余字段一致性视图差异", GREEN, PANEL_GREEN),
    ]
    for y0, big, desc, color, bg in cards:
        ax2.add_patch(FancyBboxPatch((0.02, y0), 0.96, 0.255, boxstyle="round,pad=0,rounding_size=0.04",
                                     transform=ax2.transAxes, facecolor=bg, edgecolor="none", clip_on=False))
        ax2.text(0.10, y0 + 0.155, big, transform=ax2.transAxes, fontsize=21, fontweight="bold",
                 color=color, va="center", ha="left")
        ax2.text(0.10, y0 + 0.065, desc, transform=ax2.transAxes, fontsize=8.0, color=MUTED, va="center", ha="left")
    ax2.set_title("独立复验结果（2026-12-22）", loc="left", fontsize=11.2, color=NAVY, fontweight="bold", pad=10)
    fig.subplots_adjust(left=0.15, right=0.985, top=0.86, bottom=0.10)
    save(fig, "test_overview.png")


if __name__ == "__main__":
    architecture()
    er_content()
    er_social()
    trigger_flow()
    data_overview()
    test_overview()
