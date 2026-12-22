# -*- coding: utf-8 -*-
"""Chapters 4–5: PostgreSQL design and application implementation."""
from __future__ import annotations

from theme import (
    CONTENT_W,
    body,
    bullet,
    callout,
    code_block,
    data_table,
    figure,
    h1,
    h2,
    h3,
    lead,
    small,
    spacer,
)


def w(*fractions: float) -> list[float]:
    return [CONTENT_W * f for f in fractions]


def chapter_4() -> list:
    s: list = []
    s += h1("04", "PostgreSQL 数据库设计")
    s.append(lead(
        "数据库设计的重点不是画出 13 个方框，而是解释每个方框为什么独立、每条关系靠什么约束保证、"
        "每个索引服务哪条查询，以及冗余字段由谁负责同步。本章按“实体拆分 → 关系 → 约束 → 索引 → 统计一致性”"
        "的顺序展开，并在最后复盘主要取舍。"
    ))

    s.append(h2("4.1　从需求到实体：为什么是 13 张表"))
    s.append(body(
        "最终数据库包含 **12 张业务表和 1 张外部数据表**。按职责可以分成三类：5 张实体表（`movie`、`tag`、`person`、"
        "`app_user`、`curated_list`）；7 张关系表，其中 `movie_tag`、`review_like`、`follow` 是纯关联，"
        "`movie_credit`、`list_item`、`review`、`watch_status` 带有关系自身的属性；`douban_short_comment` 单独存放外部短评。"
        "这种拆法让每个事实只出现一次，避免把多值属性塞进一个大表造成插入异常、更新异常和查询困难。"
    ))
    s.append(bullet("**标签为什么不用数组**：独立的 `tag` 表可以保证标签名唯一、按标签反查作品、统计每个标签的作品数，并为连接列建索引；`VARCHAR[]` 难以同时做到这些。"))
    s.append(bullet("**演职人员为什么不放进一个 TEXT 字段**：`person` 与 `movie_credit` 把“人”和“在该作品中的角色”分开，可以按导演查全部作品、按人员去重，并允许同一人自导自演时保留两个角色。"))
    s.append(bullet("**观看状态为什么与评分分表**：用户可以只想看而不评分，也可以直接评分而不标记状态；两种事实的出现条件不同、更新频率不同、查询模式也不同。分开后每条写入路径都干净，代价只是同时查询时要 JOIN。"))
    s.append(bullet("**豆瓣短评为什么独立**：外部短评没有本站 `user_id`，其作者不可登录；把外部用户塞进 `app_user` 会污染注册用户数、关注与点赞。单开 `douban_short_comment` 既保留数据，也保持 `review` 的语义纯净。"))
    s.append(bullet("**`review` 为什么用代理主键**：虽然 `(user_id, movie_id)` 唯一，但 `review_like.review_id` 需要一个稳定的单列外键；`movie_id`、`user_id` 等内部标识也统一使用代理键，不依赖外部豆瓣 ID。"))

    s.append(h2("4.2　表关系图"))
    s.append(body(
        "为了在 A4 页面上保持可读性，完整 ER 图按领域拆成两张：图 4-1 是作品内容域（作品、标签、人员、演职关系与外部短评），"
        "图 4-2 是用户与社区域（账号、评分、观看状态、点赞、片单、关注），其中 `movie` 作为被引用的实体再次出现。"
        "两图合起来覆盖全部 13 张表与 16 条外键；仓库中的 `db/DESIGN.md` 另保留一张 Mermaid 形式的全量 ER 图。"
    ))
    s.append(figure("er_content.png", "图 4-1　作品内容域 ER 图（箭头由“一”方指向“多”方）", max_height=285))
    s.append(figure("er_social.png", "图 4-2　用户与社区域 ER 图；`movie` 为跨域引用实体", max_height=310))

    s.append(h2("4.3　表结构速览"))
    s.append(body(
        "表 4-1 汇总每张表的职责、主键、关键约束与最终行数。字段级的完整说明（字段名、数据类型、主外键、可空性、"
        "默认值、含义与取舍）在 `db/DESIGN.md` 第 4 节逐表列出；数据库目录自省确认共有 90 个字段。"
    ))
    s += data_table(
        ["表名", "定位", "主键", "关键外键 / 约束", "行数"],
        [
            ["`movie`", "作品主表（实体）", "`movie_id`", "`douban_id` 唯一；年份、片长、豆瓣评分、媒体类型 CHECK；`rating_count/avg` 缓存", "127"],
            ["`tag`", "标签（实体）", "`tag_id`", "`name` 唯一且非空白；`source` 枚举 CHECK", "26"],
            ["`movie_tag`", "作品–标签（纯关系）", "`movie_id, tag_id`", "两个外键均 CASCADE；复合主键防重复挂标签", "316"],
            ["`person`", "导演/演员（实体）", "`person_id`", "`name` 唯一且非空白", "693"],
            ["`movie_credit`", "作品–人员（带角色）", "`movie_id, person_id, role`", "两外键 CASCADE；`role` 枚举、`ord >= 0`；同一人可多角色", "913"],
            ["`douban_short_comment`", "外部热门短评（外部数据）", "`comment_id`", "`movie_id` 外键 CASCADE；正文非空白；来源、抓取时间", "126"],
            ["`app_user`", "本站用户（实体）", "`user_id`", "`username` 唯一 + 格式正则 CHECK；昵称非空白；口令哈希", "5"],
            ["`watch_status`", "用户–作品观看状态", "`user_id, movie_id`", "两外键 CASCADE；`status ∈ {wish,doing,done}`；`updated_at`", "6"],
            ["`review`", "用户–作品评分短评", "`review_id`", "`UNIQUE(user_id,movie_id)`；`rating BETWEEN 1 AND 5`；`like_count >= 0`", "12"],
            ["`review_like`", "用户–短评点赞", "`review_id, user_id`", "两外键 CASCADE；复合主键防重复点赞", "6"],
            ["`curated_list`", "片单（实体）", "`list_id`", "`owner_id` 外键；`UNIQUE(owner_id,title)`；`is_public` 默认真", "2"],
            ["`list_item`", "片单–作品（带推荐语）", "`list_id, movie_id`", "两外键 CASCADE；`note`、`ord >= 0`、`added_at`", "5"],
            ["`follow`", "用户自反关注关系", "`follower_id, followee_id`", "两列均外键到 `app_user`；`CHECK(follower_id <> followee_id)`", "6"],
        ],
        w(0.165, 0.185, 0.165, 0.395, 0.09), fs=7.65,
        caption="表 4-1　13 张表的职责、键与最终行数（含 `--with-demo` 演示数据）",
        align=["LEFT", "LEFT", "LEFT", "LEFT", "RIGHT"], padding=3.7,
    )
    s.append(small(
        "注：`movie.summary_source` 由 `schema.sql` 的 `ALTER TABLE` 加入，取值 `douban/derived/none`；"
        "表中行数来自本次复验的 `report/evidence/db_introspection.json`。"
    ))

    s.append(h2("4.4　约束设计：把业务规则放在数据库层"))
    s.append(body(
        "数据库自省共识别出 13 个主键约束、16 个外键约束、6 个唯一约束和 22 个 CHECK 约束。"
        "这些约束不是装饰：它们保证即使有人绕过 FastAPI 直接用 psql 写入，非法数据仍然进不来。"
        "表 4-2 选取最核心的规则说明它们解决什么问题。"
    ))
    s += data_table(
        ["约束 / 位置", "解决的业务问题", "缺失时会发生什么"],
        [
            ["`PRIMARY KEY`（13 张表）", "唯一标识每一行，为外键提供被引用目标", "无法引用、无法去重，同一实体可能重复"],
            ["`FOREIGN KEY`（16 条）", "评分必须属于存在的用户与作品，点赞必须属于存在的短评等", "出现指向不存在主体的孤儿数据"],
            ["`app_user.username UNIQUE` + 正则 CHECK", "用户名唯一，且只允许 3–30 位字母、数字、下划线", "两人同名无法登录；出现空格/表情等难处理登录名"],
            ["`review UNIQUE(user_id, movie_id)`", "同一用户对同一作品只能有一条评分记录", "一人可反复刷 5 星，平均分失真"],
            ["`review.rating BETWEEN 1 AND 5`", "评分只能是 1–5 的整数", "出现 0 星、10 星，平均分与星级分布失去意义"],
            ["`review_like(review_id, user_id)` 复合主键", "同一用户对同一短评只能点赞一次", "一个人可把点赞数刷到任意大"],
            ["`follow(follower_id, followee_id)` 复合主键", "不能重复关注同一用户", "粉丝数虚高，关注列表出现重复"],
            ["`follow CHECK(follower_id <> followee_id)`", "不能关注自己", "自己给自己涨粉，破坏社交关系语义"],
            ["`curated_list UNIQUE(owner_id,title)`", "同一用户不能创建同名片单；不同用户可同名", "个人片单下拉框出现重复项"],
            ["枚举与范围 CHECK", "`role`、`status`、`media_type`、`tag.source` 等只能取有限值；计数、片长、排序不能为负", "拼写变体或负数写入后查询漏数、统计异常"],
            ["`*_not_blank` 类 CHECK", "标题、昵称、标签名、短评正文不能只由空白组成", "出现视觉上为空但能参与统计的实体"],
            ["外键 `ON DELETE CASCADE`", "删除用户、作品或片单时清理其从属记录", "留下大量孤儿评分、点赞和片单条目"],
        ],
        w(0.31, 0.40, 0.29), fs=7.9, caption="表 4-2　核心约束及其作用", padding=4.2,
    )
    s.append(callout(
        "约束测试为什么要绕过 API",
        "`TestConstraints` 的 14 个用例中有 8 个直接向数据库发送 SQL，而不是调用 HTTP 接口。"
        "例如直接插入重复评分、越界评分、重复关注、自己关注自己、重复用户名，或者删除用户验证级联。"
        "这证明约束确实存在于 PostgreSQL，而不是只存在于 Pydantic 或路由函数里。",
        kind="success",
    ))

    s.append(h2("4.5　索引设计：按“将来的查询”而不是当前数据量"))
    s.append(body(
        "127 部作品时，顺序扫描只要毫秒级，任何索引都看不出耗时差异。因此索引的选择依据是查询模式与数据增长："
        "哪些过滤条件出现得频繁、哪些排序会反复执行、哪些外键需要反向查找。数据库中共有 30 个索引，"
        "其中 19 个由主键/唯一约束自动创建，另有 **11 个显式索引**（表 4-3）。"
    ))
    s += data_table(
        ["显式索引", "对应查询", "设计理由"],
        [
            ["`idx_movie_title_trgm`（GIN）", "`title ILIKE '%关键词%'`", "左模糊无法使用 B-tree；`pg_trgm` 把标题拆成三元组建倒排索引"],
            ["`idx_movie_rating`（部分索引）", "高分榜按 `rating_avg DESC`", "`WHERE rating_count > 0` 排除无人评分作品；排序方向与查询一致，可免额外排序"],
            ["`idx_movie_tag_tag(tag_id,movie_id)`", "按标签筛选作品", "`movie_tag` 主键以 `movie_id` 开头；按标签反查需要反向索引"],
            ["`idx_movie_year(year)`", "按年份筛选/排序", "年份是常用过滤维度，单列 B-tree 足够"],
            ["`idx_review_movie_time(movie_id,created_at DESC)`", "作品详情页短评按时间倒序", "过滤列在前、排序列在后，同时服务 WHERE 与 ORDER BY"],
            ["`idx_review_user_time(user_id,created_at DESC)`", "个人页短评、关注动态", "动态查询按关注用户集合过滤并按时间倒序，是热点读路径"],
            ["`idx_follow_follower(follower_id)`", "我关注了谁", "主键已能覆盖该前缀；显式保留用于表达查询意图，属于可精简项"],
            ["`idx_follow_followee(followee_id)`", "谁关注了我（粉丝列表）", "主键第二列无法独立走索引，反向查需要它"],
            ["`idx_list_owner(owner_id,created_at DESC)`", "某用户创建的片单", "个人页按所有者过滤并按创建时间展示"],
            ["`idx_review_like_user(user_id)`", "某用户点过赞的短评", "`review_like` 主键以 `review_id` 开头，按用户反查需要单独索引"],
            ["`idx_douban_comment_movie(movie_id)`", "详情页展示外部短评", "外键列不会自动建索引，PostgreSQL 也不会为引用列自动补索引"],
        ],
        w(0.31, 0.26, 0.43), fs=7.65, caption="表 4-3　11 个显式索引与查询的对应关系", padding=3.9,
    )
    s.append(body(
        "验证分两层。第一层是结构检查：`pg_indexes` 确认索引定义存在且列顺序正确。第二层是执行计划检查："
        "`TestIndexes` 的两个用例在会话中设置 `SET enable_seqscan = off`，再对典型查询执行 `EXPLAIN`，"
        "断言计划中出现了 `idx_movie_title_trgm` 与 `idx_review_movie_time`。需要说明，这种验证证明的是"
        "“查询条件与索引匹配、优化器可以使用它”，并不等价于“在 127 行数据上实际更快”；"
        "真实收益需要在上百万行数据上做基准测试，本项目没有做，已列入未覆盖范围。"
    ))

    s.append(h2("4.6　冗余统计与触发器：让缓存始终等于真值"))
    s.append(body(
        "作品的平均分、评分人数与短评点赞数是典型冗余字段。每次榜单查询都从 `review` 现算 `AVG/COUNT` 最简单，"
        "但榜单是首页级查询，数据量上来后会反复扫描大表；若由应用层维护，写入路径又分散在新增、修改、删除、"
        "级联删除等多处，漏掉一条就会永久不一致。项目选择第三条路：**冗余列 + 数据库触发器维护**。"
        "触发器位于所有写入路径的必经之处，包括 psql 手工 SQL 与级联删除。"
    ))
    s.append(figure("trigger_flow.png", "图 4-3　触发器维护缓存与一致性视图校验的关系", max_height=230))
    s.append(body(
        "评分统计由 `fn_review_sync_movie_stats()` 负责，挂在 `review` 的 INSERT、UPDATE OF rating, movie_id、DELETE 三个 AFTER 触发器上。"
        "每次写入后，它从 `review` 明细重新聚合目标作品并回写 `movie.rating_count` 与 `movie.rating_avg`；"
        "平均分四舍五入到两位小数，人数为 0 时把平均分置为 NULL 而不是 0。UPDATE 同时处理 `NEW.movie_id` 与 `OLD.movie_id`，"
        "即使数据库层被直接改成“把评分换到另一部作品”，两边统计也会一起更新。"
    ))
    s.append(code_block(
        """UPDATE movie SET
    rating_count = s.cnt,
    rating_avg   = CASE WHEN s.cnt = 0 THEN NULL
                        ELSE round(s.avg_r::numeric, 2) END
FROM (SELECT count(*)::int AS cnt, avg(rating) AS avg_r
      FROM review WHERE movie_id = m) s
WHERE movie_id = m;""",
        "节选：fn_review_sync_movie_stats() 中对单个目标作品的重算语句",
    ))
    s.append(body(
        "点赞数由 `fn_like_sync_review_count()` 维护：`review_like` 的 INSERT 让 `review.like_count + 1`，"
        "DELETE 让 `like_count - 1`，并用 `GREATEST(..., 0)` 保证不会出现负数。另有 `fn_touch_updated_at()` "
        "挂在 `review` 与 `watch_status` 的 BEFORE UPDATE 上，自动刷新 `updated_at`。因此全库共 7 个触发器："
        "3 个评分统计 + 2 个点赞计数 + 2 个更新时间。"
    ))
    s.append(h3("一致性不是“相信触发器”，而是可执行的检查"))
    s.append(body(
        "两个视图 `v_consistency_check` 与 `v_like_consistency_check` 专门返回“缓存值与明细真值不一致”的行。"
        "前者把每部作品的缓存人数/平均分与 `review` 的 `COUNT/AVG` 对比，并检查“0 人时平均分必须为 NULL”；"
        "后者对比 `review.like_count` 与 `review_like` 的行数。正常状态下查询结果为空集，即 0 行差异。"
        "导入脚本在每次导入后自动查询并打印通过状态；pytest 既检查导入后的 0 行，也在 `test_stats_update_on_insert_update_delete` "
        "中走完“新增 → 新增 → 改分 → 删除 → 删除”五步，每一步都比较缓存与 SQL 真值，并验证最终回到基线。"
    ))
    s.append(callout(
        "这套方案的边界",
        "行级 AFTER 触发器对每条评分都重新聚合，批量导入 10 万条评分会明显变慢，生产上通常改为批量导入后一次性重算；"
        "`TRUNCATE` 不会触发行级触发器，所以脚本清空后会重新导入而不是指望触发器回填；"
        "并发写同一作品时 `UPDATE movie` 会加行锁，热门作品的评分写入会串行化。这些是选触发器方案必须接受的代价，"
        "在 `db/DESIGN.md` §6.5 中如实列出，而不是隐藏。",
        kind="warn",
    ))

    s.append(h2("4.7　视图与查询辅助"))
    s.append(body(
        "除两个一致性视图外，schema 还定义了 `v_movie_rank` 与 `v_movie_star_dist` 两个查询辅助视图。前者基于 `movie` 冗余统计，"
        "给出至少 3 人评分的排行（`RANK()` 按平均分降序、评分人数降序打破并列）；后者用 `generate_series(1,5)` 为每部作品补齐 1–5 星，"
        "即使某个星级没人评也返回 0。需要说明的是，当前 `/api/ranking` 直接查询 `movie` 并使用 `min_count` 参数（默认 1），"
        "详情页的星级分布由服务层在 Python 中补齐五个桶；这两个视图是可复用的查询与验收参考，并未被当前 API 强制调用。"
    ))
    s.append(body(
        "视图的价值在于把易错的聚合逻辑集中一次定义。应用层可以复用，也可以在 psql 中直接检查；"
        "但它们不是安全边界，真正的数据合法性仍由表约束、外键与触发器保证。"
    ))

    s.append(h2("4.8　设计决策复盘"))
    s += data_table(
        ["决策点", "采用", "放弃的替代", "主要理由"],
        [
            ["主键", "内部 `BIGINT` 代理键", "用 `douban_id` 或用户名作主键", "外部 ID 只对外部数据有效；代理键稳定，外键简单"],
            ["标签", "`tag` + `movie_tag` 中间表", "在 `movie` 中放数组或逗号字符串", "需要唯一性、反查、计数与索引；数组难以同时满足"],
            ["演职关系", "`person` + `movie_credit(role,ord)`", "把导演/主演写成文本字段", "按人查询、去重、允许同一人多个角色"],
            ["豆瓣短评", "独立 `douban_short_comment`", "把外部用户插入 `app_user` 后写入 `review`", "保持本站用户实体纯净，统计不被污染"],
            ["平均分/点赞数", "冗余列 + AFTER 触发器 + 一致性视图", "每次现算 / 只在应用层维护", "读快，且覆盖所有写入路径；用视图把不变量变成可执行检查"],
            ["评分与观看状态", "两张关系表", "合并成 `user_movie` 一张表", "两种事实可独立存在，约束与索引更清楚"],
            ["口令", "PBKDF2-HMAC-SHA256 + 每用户随机盐", "明文或快速哈希", "明文不可接受；慢哈希 + 随机盐抵抗离线字典攻击"],
        ],
        w(0.14, 0.24, 0.27, 0.35), fs=8.0, caption="表 4-4　主要设计决策与取舍", padding=4.3,
    )
    return s


def chapter_5() -> list:
    s: list = []
    s += h1("05", "后端与极简前端实现")
    s.append(lead(
        "后端采用 FastAPI 分层：路由层只做 HTTP 与输入校验，业务层承担权限判断和 SQL，认证层单独处理口令与会话。"
        "所有业务写入都在同一个事务上下文里完成，数据库约束是最后一道防线。"
    ))

    s.append(h2("5.1　后端分层与事务边界"))
    s += data_table(
        ["模块", "职责", "关键实现"],
        [
            ["`app/main.py`", "HTTP 路由、Pydantic 请求体、认证依赖、统一错误处理、静态文件", "`BizError` 异常处理器；`current_user`/`optional_user` 依赖；28 个 `/api/` 路由"],
            ["`app/services.py`", "主要业务规则与 SQL：作品、评分、点赞、片单、关注、动态、个人页", "参数化查询；所有权检查；`ON CONFLICT` upsert；聚合与分页"],
            ["`app/auth.py`", "注册、口令哈希与校验、token 会话", "PBKDF2-HMAC-SHA256，120,000 轮，16 字节随机盐；32 字节随机 token，TTL 12 小时"],
            ["`app/db.py`", "连接池、事务上下文、通用查询", "`SimpleConnectionPool(1,16)`；`tx()` 进入时设 `search_path` 与时区，正常提交、异常回滚"],
            ["`web/`", "极简单页前端", "原生 HTML/CSS/JS；hash 路由；`localStorage` 保存 token"],
        ],
        w(0.19, 0.36, 0.45), fs=8.1, caption="表 5-1　后端与前端模块职责", padding=4.5,
    )
    s.append(body(
        "所有 SQL 都通过 `%s` 占位符传参，不把用户输入拼进字符串；动态筛选（例如作品列表的 `q`、`tag`、`year`）"
        "通过条件数组与参数数组一一对应地构造，避免占位符与参数数量不匹配。连接池中的连接可能被不同请求复用，"
        "因此每个事务开始都重新设置 `search_path`，避免上一次连接的会话状态泄漏到下一次请求。"
    ))
    s.append(body(
        "以发表或修改评分为例，`PUT /api/movies/{id}/review` 进入 `services.upsert_review()`：先验证登录用户与作品存在，"
        "再校验分值范围，然后在同一事务中 `INSERT ... ON CONFLICT (user_id, movie_id) DO UPDATE`；"
        "语句结束的瞬间，`review` 上的 AFTER 触发器已经更新了 `movie.rating_count/rating_avg`，应用层不需要也不应该重复维护统计。"
        "如果请求体越界，Pydantic 或业务层先返回 422/400；即使有人绕过 API，数据库 CHECK 仍会拒绝。"
    ))

    s.append(h2("5.2　认证、会话与权限"))
    s.append(body(
        "口令使用标准库 `hashlib.pbkdf2_hmac` 计算：算法 PBKDF2-HMAC-SHA256，迭代 120,000 轮，每个用户注册时生成独立的 16 字节随机盐，"
        "存储格式为 `pbkdf2_sha256$轮数$盐$摘要`；登录校验用 `secrets.compare_digest` 做常量时间比较。"
        "登录成功后生成 32 字节随机 token，服务端内存表保存 `token → (user_id, 过期时间)`，有效期 12 小时；"
        "前端把 token 存进 `localStorage`，之后通过 `X-Token` 请求头携带，也兼容 `Authorization: Bearer` 与查询参数。"
    ))
    s.append(body(
        "权限判断放在业务层而不是只靠前端隐藏按钮：删除他人短评返回 403；修改或删除别人的片单、向别人的片单加作品被拒绝；"
        "私密片单对非所有者不可见；未登录写入返回 401。需要强调的是，当前会话保存在进程内存中，服务重启后所有用户需重新登录，"
        "这是原型阶段的明确局限，生产化应改为 JWT 或持久化会话表。"
    ))

    s.append(h2("5.3　核心 API 一览"))
    s.append(body(
        "后端共提供 28 个 `/api/` 接口，另有 `GET /` 返回前端页面、`/static` 托管脚本与样式、`/docs` 由 FastAPI 自动生成交互式接口文档。"
        "表 5-2 按业务域分组列出接口。"
    ))
    s += data_table(
        ["分组", "数量", "接口"],
        [
            ["系统", "2", "`GET /api/health`、`GET /api/stats`"],
            ["账号与会话", "4", "`POST /api/register`、`POST /api/login`、`POST /api/logout`、`GET /api/me`"],
            ["用户主页与社交列表", "3", "`GET /api/users/{id}`、`GET /api/users/{id}/following`、`GET /api/users/{id}/followers`"],
            ["作品浏览", "4", "`GET /api/movies`、`GET /api/movies/{id}`、`GET /api/tags`、`GET /api/ranking`"],
            ["状态与评分", "4", "`POST /api/movies/{id}/status`；`PUT /api/movies/{id}/review`；`DELETE /api/reviews/{id}`；`GET /api/reviews`"],
            ["短评点赞", "2", "`POST /api/reviews/{id}/like`；`DELETE /api/reviews/{id}/like`"],
            ["片单", "6", "`POST/GET /api/lists`；`GET/DELETE /api/lists/{id}`；`POST /api/lists/{id}/items`；`DELETE /api/lists/{id}/items/{movie_id}`"],
            ["关注 / 取关", "2", "`POST /api/users/{id}/follow`；`DELETE /api/users/{id}/follow`"],
            ["动态", "1", "`GET /api/feed`"],
        ],
        w(0.19, 0.075, 0.735), fs=7.8, caption="表 5-2　28 个 API 接口按业务域分组", padding=4.0,
        align=["LEFT", "CENTER", "LEFT"],
    )
    s.append(body(
        "几个接口的语义值得说明。`GET /api/movies` 支持 `q` 标题子串、`tag` 标签、`year` 年份、`sort` 排序与 `limit/offset` 分页，"
        "返回 `items/total/limit/offset`；`GET /api/movies/{id}` 同时返回标签、演职人员、当前平均分与人数、1–5 星分布、"
        "本站短评和豆瓣热门短评。`PUT .../review` 是幂等的“有则改、无则增”，同一用户不会产生第二条；"
        "`GET /api/feed` 返回当前用户及其关注对象的最近评分动态，取消关注后不再出现。"
    ))

    s.append(h2("5.4　统一错误模型"))
    s.append(body(
        "所有业务错误采用同一 JSON 结构 `{\"error\": {\"code\": \"...\", \"message\": \"...\"}}`，"
        "前端只需读取 `error.message` 即可展示；`code` 用于程序判断，例如 `ALREADY_LIKED`、`USERNAME_TAKEN`、"
        "`UNAUTHORIZED`、`LIST_TITLE_TAKEN`。状态码与语义对应如下："
    ))
    s += data_table(
        ["HTTP 状态", "含义", "典型场景"],
        [
            ["400", "请求语义不合法", "非法评分、关注自己、重复点赞等业务规则拒绝"],
            ["401", "未认证或凭证错误", "未携带 token、token 过期、用户名或密码错误"],
            ["403", "已登录但无权限", "删除他人短评、修改他人片单、访问他人私密片单"],
            ["404", "资源不存在", "作品、用户、片单或短评 ID 不存在"],
            ["409", "冲突", "用户名已占用、同名片单、重复点赞/关注/加入片单"],
            ["422", "请求体校验失败", "缺必填字段、类型不对、超过最大长度"],
            ["500", "未预期数据库错误", "兜底错误，正常测试路径不应出现"],
        ],
        w(0.13, 0.25, 0.62), fs=8.3, caption="表 5-3　统一错误状态码", align=["CENTER", "LEFT", "LEFT"], padding=4.2,
    )
    s.append(small("注：不同业务路径对同一冲突可能返回 400 或 409，以各路由的显式语义为准；端到端测试覆盖了重复点赞 409、关注自己 400、重复关注 409、越界评分 400 等关键分支。"))

    s.append(h2("5.5　极简前端与可运行性"))
    s.append(body(
        "前端由 `web/index.html`（约 0.8 KB）、`web/style.css`（约 3.9 KB）与 `web/app.js`（约 24 KB）组成，"
        "不引入框架、不需要打包。`app.js` 用 hash 路由在首页、作品详情、用户主页之间切换，维护登录状态与 token，"
        "并通过统一的 `fetch` 封装发送 `X-Token`。界面能完成注册登录、浏览检索、详情查看、评分短评、点赞、片单、关注与动态等操作。"
    ))
    s.append(callout(
        "验证边界：前端没有做真实浏览器逐页自动化",
        "已通过的证据是：`GET /` 与 `/static/app.js` 返回 200，后端 28 个接口与真实 HTTP 流程全部通过。"
        "但 JavaScript 的点击交互、布局和浏览器兼容性没有用 Playwright/Selenium 逐页验收。"
        "因此本报告只声称“前端代码与静态托管可访问、后端功能闭环”，不声称“所有页面交互均经自动化验证”。",
        kind="warn",
    ))
    s.append(body(
        "本地运行只需五步：创建 UTF8 数据库 `douban` → 启用 `pg_trgm` → 执行 `db/schema.sql` → "
        "运行 `python db/load_data.py --with-demo` → 启动 `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`。"
        "浏览器打开 `http://127.0.0.1:8000/`，接口文档在 `/docs`。完整命令与测试复现见附录 A。"
    ))
    return s
