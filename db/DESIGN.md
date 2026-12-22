# 「新豆瓣」数据库设计文档

> 数据库：PostgreSQL 16.14　　模式：`douban`
> 建表脚本：`db/schema.sql`　　数据导入：`db/load_data.py`
> 本文回答作业第四部分"须说明"的全部问题。

---

## 1. 业务实体与需求分析

### 1.1 从需求到实体

逐条读"初始用户需求"，把它翻译成需要持久化的对象：

| 需求原文 | 要持久化的东西 | 实体 |
|---|---|---|
| 作品名称、年代、导演/作者、标签、简介、初始评分、示例短评 | 作品本身 | `movie` |
| 一个作品可有多个标签 | 标签 | `tag` |
| 导演/演员 | 人 | `person` |
| 注册/登录，用户名唯一，有昵称、注册时间 | 账号 | `app_user` |
| 标记想看/在看/看过 | 某人对某作品的状态 | `watch_status` |
| 打分 1~5 + 短评，同一人同一作品只能一次 | 评分与短评 | `review` |
| 短评点赞，同一人同一条只能一次 | 某人对某短评的点赞 | `review_like` |
| 片单：名称、简介、加入作品、推荐语 | 片单 + 片单条目 | `curated_list` / `list_item` |
| 关注，不能重复、不能关注自己 | 关注关系 | `follow` |

### 1.2 关键需求约束

| 编号 | 约束 | 落在哪 |
|---|---|---|
| C1 | 用户名唯一 | `app_user.username UNIQUE` |
| C2 | 同一用户对同一作品只能打分一次 | `review UNIQUE(user_id, movie_id)` |
| C3 | 评分必须在 1~5 | `review.rating CHECK (1..5)` |
| C4 | 同一用户对同一短评只能点赞一次 | `review_like PK(review_id, user_id)` |
| C5 | 不能重复关注同一人 | `follow PK(follower_id, followee_id)` |
| C6 | 不能关注自己 | `follow CHECK (follower_id <> followee_id)` |
| C7 | 平均分/评分人数随增删改准确更新 | 触发器 `fn_review_sync_movie_stats` |
| C8 | 点赞数随点赞/取消准确更新 | 触发器 `fn_like_sync_review_count` |

---

## 2. 表关系图（ER 图）

```mermaid
erDiagram
    movie ||--o{ movie_tag : "被标注"
    tag   ||--o{ movie_tag : "标注"

    movie ||--o{ movie_credit : "有"
    person ||--o{ movie_credit : "参与"

    movie ||--o{ douban_short_comment : "外部热门短评"

    app_user ||--o{ watch_status : "标记"
    movie    ||--o{ watch_status : "被标记"

    app_user ||--o{ review : "发表"
    movie    ||--o{ review : "被评论"

    review   ||--o{ review_like : "被点赞"
    app_user ||--o{ review_like : "点赞"

    app_user ||--o{ curated_list : "创建"
    curated_list ||--o{ list_item : "包含"
    movie    ||--o{ list_item : "被收录"

    app_user ||--o{ follow : "关注者"
    app_user ||--o{ follow : "被关注者"

    movie {
        bigint movie_id PK
        varchar douban_id UK
        varchar title
        smallint year
        varchar country
        smallint duration_min
        text summary
        varchar summary_source
        numeric douban_rating
        varchar media_type
        integer rating_count "冗余"
        numeric rating_avg "冗余"
    }
    tag {
        serial tag_id PK
        varchar name UK
        varchar source
    }
    movie_tag {
        bigint movie_id PK,FK
        integer tag_id PK,FK
    }
    person {
        serial person_id PK
        varchar name UK
    }
    movie_credit {
        bigint movie_id PK,FK
        integer person_id PK,FK
        varchar role PK
        smallint ord
    }
    douban_short_comment {
        bigserial comment_id PK
        bigint movie_id FK
        varchar author
        varchar content
    }
    app_user {
        bigint user_id PK
        varchar username UK
        varchar password_hash
        varchar nickname
        varchar bio
        timestamptz created_at
    }
    watch_status {
        bigint user_id PK,FK
        bigint movie_id PK,FK
        varchar status
    }
    review {
        bigint review_id PK
        bigint user_id FK
        bigint movie_id FK
        smallint rating
        varchar content
        integer like_count "冗余"
    }
    review_like {
        bigint review_id PK,FK
        bigint user_id PK,FK
    }
    curated_list {
        bigint list_id PK
        bigint owner_id FK
        varchar title
        varchar description
        boolean is_public
    }
    list_item {
        bigint list_id PK,FK
        bigint movie_id PK,FK
        varchar note
        smallint ord
    }
    follow {
        bigint follower_id PK,FK
        bigint followee_id PK,FK
    }
```

**共 12 张业务表**（另有 1 张外部数据表 `douban_short_comment`，全库 13 张），关系分三类：

- **一对多**：`app_user → review`、`app_user → curated_list`、`curated_list → list_item`、`movie → douban_short_comment`
- **多对多**（用中间表）：`movie ↔ tag`（`movie_tag`）、`movie ↔ person`（`movie_credit`）、`app_user ↔ app_user`（`follow`，自反）、`app_user ↔ movie`（`watch_status`/`review`，带属性）、`app_user ↔ review`（`review_like`）、`curated_list ↔ movie`（`list_item`，带推荐语）
- **无关系的独立表**：`person`、`tag`

---

## 3. 什么时候用中间表、什么时候合并进主表

这是设计里最需要讲清楚的一个选择，见 §3 的四个判定。

### 3.1 判定规则

| 情形 | 做法 | 本例 |
|---|---|---|
| 关系**只连接两方、无附加属性** | 独立中间表，主键 = 两外键 | `movie_tag`、`review_like`、`follow` |
| 关系**带附加属性** | 中间表 + 属性列 | `movie_credit` 带 `role`/`ord`；`list_item` 带 `note`/`ord`；`review` 带 `rating`/`content` |
| 关系**是"一对一的当前状态"** | 合并成带复合主键的表 | `watch_status` 用 `PK(user_id, movie_id)` |
| 多方**不同语义**不能合并 | 分表 | `review` 与 `douban_short_comment` 见 §3.3 |

### 3.2 为什么 `watch_status` 与 `review` 分开

看起来都能合并成一张 `user_movie` 表，但语义不同：

- 用户可以**只标记状态不评分**（想看），也可以**只评分不标记**。
- 合并后每一行都要判断"这两个字段是不是 NULL"，约束变成三元逻辑，`CHECK` 写起来极易出错。
- 查询模式也不同：个人页要"我标记过的作品"，作品页要"这个作品的评分分布"，分表各自有索引，互不干扰。

**代价**：想看"同时标记且评分的作品"要 `JOIN`。这个代价很小，换来两条写入路径各自干净。

### 3.3 为什么不把豆瓣短评塞进 `review`

豆瓣短评是抓来的**外部数据**，`review.user_id` 指向 `app_user`（本站用户）。如果为了省一张表而把豆瓣用户插进 `app_user`：

- 违反"本站用户"这个实体的语义（这些用户不能登录、没有密码）；
- 会污染统计（"注册用户数"变成假数）；
- 豆瓣用户名不唯一，无法作为账号。

因此单开 `douban_short_comment`：保留数据，维持 `review` 纯净，作品详情页分别展示两栏。

---

## 4. 详细表结构

### 4.1 `movie` 作品

| 字段 | 类型 | 主/外键 | 必填 | 约束 | 含义 |
|---|---|---|---|---|---|
| movie_id | BIGINT | PK | 是 | GENERATED ALWAYS AS IDENTITY | 代理主键 |
| douban_id | VARCHAR(20) | — | 否 | UNIQUE | 豆瓣条目 ID，用于溯源与幂等导入 |
| title | VARCHAR(200) | — | **是** | NOT NULL，`btrim(title) <> ''` | 作品名（不含年份后缀） |
| original_title | VARCHAR(200) | — | 否 | — | 原名（外文名） |
| year | SMALLINT | — | 否 | `BETWEEN 1888 AND 2100` | 年份 |
| country | VARCHAR(80) | — | 否 | — | 制片国家/地区 |
| duration_min | SMALLINT | — | 否 | `> 0` | 片长（分钟），剧集为单集时长 |
| summary | TEXT | — | 否 | — | 简介（本项目为结构化摘要，见 summary_source） |
| summary_source | VARCHAR(20) | — | **是** | `IN ('douban','derived','none')` | 简介来源，默认 none |
| cover_url | VARCHAR(500) | — | 否 | — | 封面地址 |
| douban_url | VARCHAR(200) | — | 否 | — | 豆瓣原始链接 |
| douban_rating | NUMERIC(3,1) | — | 否 | `BETWEEN 0 AND 10` | 豆瓣评分（外部参考值） |
| media_type | VARCHAR(10) | — | **是** | `IN ('movie','tv')`，默认 movie | 影片/剧集 |
| created_at | TIMESTAMPTZ | — | 是 | 默认 now() | 入库时间 |
| **rating_count** | INTEGER | — | 是 | `>= 0`，默认 0 | **冗余**：本站评分数 |
| **rating_avg** | NUMERIC(3,2) | — | 否 | `BETWEEN 1 AND 5` | **冗余**：本站平均分 |

**为什么用代理主键而不是 `douban_id` 当主键**：`douban_id` 是外部系统的标识，将来若导入非豆瓣数据（比如自建条目）就没有这个值。代理键让主键与业务无关，外键也不依赖外部编号的稳定性。

**为什么 `rating_avg` 允许 NULL**：0 人评分时没有平均分。若强制非空并填 0，会与"1 星"混淆。`rating_count = 0` 时才为 NULL，这个不变式由触发器与 `v_consistency_check` 共同保证。

### 4.2 `tag` / `movie_tag`

| tag 字段 | 类型 | 键 | 必填 | 约束 | 含义 |
|---|---|---|---|---|---|
| tag_id | SERIAL | PK | 是 | — | 标签 ID |
| name | VARCHAR(40) | — | 是 | **UNIQUE**，`btrim(name) <> ''` | 标签名（剧情/喜剧/动画…） |
| source | VARCHAR(10) | — | 是 | `IN ('douban','derived')` | 来源 |

| movie_tag 字段 | 类型 | 键 | 必填 | 含义 |
|---|---|---|---|---|
| movie_id | BIGINT | PK, FK→movie CASCADE | 是 | 作品 |
| tag_id | INTEGER | PK, FK→tag CASCADE | 是 | 标签 |

**复合主键 `(movie_id, tag_id)` 本身就是唯一约束**：同一作品不可能重复挂同一标签，不需要额外加 `UNIQUE`。

### 4.3 `person` / `movie_credit`

| person 字段 | 类型 | 键 | 必填 | 约束 | 含义 |
|---|---|---|---|---|---|
| person_id | SERIAL | PK | 是 | — | 人员 ID |
| name | VARCHAR(100) | — | 是 | **UNIQUE**，非空 | 姓名 |

| movie_credit 字段 | 类型 | 键 | 必填 | 约束 | 含义 |
|---|---|---|---|---|---|
| movie_id | BIGINT | PK, FK→movie | 是 | CASCADE | 作品 |
| person_id | INTEGER | PK, FK→person | 是 | CASCADE | 人员 |
| role | VARCHAR(10) | PK | 是 | `IN ('director','actor','writer')` | 角色 |
| ord | SMALLINT | — | 是 | `>= 0`，默认 0 | 排序（第几顺位主演） |

**为什么 `role` 进主键**：同一个人可能在一部片子里既是导演又是演员（如自导自演）。若主键只有 `(movie_id, person_id)`，第二种角色就插不进去。把 `role` 纳入主键后，同一人可在一部作品里承担多个角色，而"同一角色只能出现一次"仍被保证。

### 4.4 `douban_short_comment` 豆瓣热门短评

| 字段 | 类型 | 键 | 必填 | 约束 | 含义 |
|---|---|---|---|---|---|
| comment_id | BIGSERIAL | PK | 是 | — | ID |
| movie_id | BIGINT | FK→movie | 是 | CASCADE | 所属作品 |
| author | VARCHAR(100) | — | 否 | — | 豆瓣用户名（外部，非本站账号） |
| content | VARCHAR(600) | — | 是 | `btrim(content) <> ''` | 短评正文 |
| source | VARCHAR(60) | — | 是 | 默认 `subject_abstract.short_comment` | 抓取来源 |
| fetched_at | TIMESTAMPTZ | — | 是 | 默认 now() | 抓取时间 |

### 4.5 `app_user` 用户

| 字段 | 类型 | 键 | 必填 | 约束 | 含义 |
|---|---|---|---|---|---|
| user_id | BIGINT | PK | 是 | IDENTITY | 用户 ID |
| username | VARCHAR(30) | — | 是 | **UNIQUE**，`~ '^[A-Za-z0-9_]{3,30}$'` | 登录名 |
| password_hash | VARCHAR(200) | — | 是 | — | PBKDF2-SHA256 加盐哈希 |
| nickname | VARCHAR(50) | — | 是 | `btrim(nickname) <> ''` | 昵称 |
| bio | VARCHAR(300) | — | 否 | — | 一句话简介 |
| created_at | TIMESTAMPTZ | — | 是 | 默认 now() | 注册时间 |

**用户名格式用数据库正则约束而不是只靠应用层**：应用层可以绕过（脚本、psql），数据库约束绕不过。这条在测试 `test_username_format_check_in_db` 里验证过。

### 4.6 `watch_status` 观看状态

| 字段 | 类型 | 键 | 必填 | 约束 | 含义 |
|---|---|---|---|---|---|
| user_id | BIGINT | PK, FK→app_user | 是 | CASCADE | 用户 |
| movie_id | BIGINT | PK, FK→movie | 是 | CASCADE | 作品 |
| status | VARCHAR(10) | — | 是 | `IN ('wish','doing','done')` | 想看/在看/看过 |
| updated_at | TIMESTAMPTZ | — | 是 | 默认 now()，触发器更新 | 变更时间 |

复合主键保证"一个用户对一个作品只有一条状态"，改状态走 `ON CONFLICT DO UPDATE`。

### 4.7 `review` 评分与短评

| 字段 | 类型 | 键 | 必填 | 约束 | 含义 |
|---|---|---|---|---|---|
| review_id | BIGINT | PK | 是 | IDENTITY | 短评 ID |
| user_id | BIGINT | FK→app_user | 是 | CASCADE | 作者 |
| movie_id | BIGINT | FK→movie | 是 | CASCADE | 作品 |
| rating | SMALLINT | — | 是 | **`BETWEEN 1 AND 5`** | 星级 |
| content | VARCHAR(600) | — | 否 | — | 短评正文（可只评分不写字） |
| **like_count** | INTEGER | — | 是 | `>= 0`，默认 0 | **冗余**：点赞数 |
| created_at | TIMESTAMPTZ | — | 是 | 默认 now() | 发表时间 |
| updated_at | TIMESTAMPTZ | — | 是 | 触发器自动更新 | 修改时间 |
| — | — | — | — | **UNIQUE(user_id, movie_id)** | C2：一人一片只能一条 |

**为什么不用 `(user_id, movie_id)` 当主键**：`review_like.review_id` 要引用它，用 `BIGINT` 单列外键比复合外键简单；且短评可能被独立引用（如举报、通知），需要稳定单标识。

### 4.8 `review_like` 点赞

| 字段 | 类型 | 键 | 必填 | 约束 | 含义 |
|---|---|---|---|---|---|
| review_id | BIGINT | PK, FK→review | 是 | CASCADE | 短评 |
| user_id | BIGINT | PK, FK→app_user | 是 | CASCADE | 点赞人 |
| created_at | TIMESTAMPTZ | — | 是 | 默认 now() | 时间 |

复合主键即 C4，重复点赞在数据库层直接冲突。

### 4.9 `curated_list` / `list_item` 片单

| curated_list 字段 | 类型 | 键 | 必填 | 约束 | 含义 |
|---|---|---|---|---|---|
| list_id | BIGINT | PK | 是 | IDENTITY | 片单 ID |
| owner_id | BIGINT | FK→app_user | 是 | CASCADE | 创建者 |
| title | VARCHAR(100) | — | 是 | 非空，`UNIQUE(owner_id, title)` | 片单名 |
| description | VARCHAR(500) | — | 否 | — | 简介 |
| is_public | BOOLEAN | — | 是 | 默认 TRUE | 是否公开 |
| created_at | TIMESTAMPTZ | — | 是 | 默认 now() | 创建时间 |

| list_item 字段 | 类型 | 键 | 必填 | 约束 | 含义 |
|---|---|---|---|---|---|
| list_id | BIGINT | PK, FK→curated_list | 是 | CASCADE | 片单 |
| movie_id | BIGINT | PK, FK→movie | 是 | CASCADE | 作品 |
| note | VARCHAR(300) | — | 否 | — | 推荐语 |
| ord | SMALLINT | — | 是 | `>= 0` | 排序 |
| added_at | TIMESTAMPTZ | — | 是 | 默认 now() | 加入时间 |

`UNIQUE(owner_id, title)` 允许不同用户有同名片单，但同一用户不能重复命名——符合直觉，也让"我创建的片单"下拉框不会出现两个同名项。

### 4.10 `follow` 关注

| 字段 | 类型 | 键 | 必填 | 约束 | 含义 |
|---|---|---|---|---|---|
| follower_id | BIGINT | PK, FK→app_user | 是 | CASCADE | 关注者 |
| followee_id | BIGINT | PK, FK→app_user | 是 | CASCADE | 被关注者 |
| created_at | TIMESTAMPTZ | — | 是 | 默认 now() | 关注时间 |
| — | — | — | — | **`CHECK (follower_id <> followee_id)`** | C6：不能关注自己 |

自反多对多：两个外键都指向 `app_user`。注意方向——`follower → followee`，查询"我关注了谁"用 `follower_id`，"谁关注了我"用 `followee_id`，两个方向各建索引。

---

## 5. 约束与索引：分别解决什么问题

### 5.1 约束清单

| 类型 | 具体位置 | 解决什么问题 | 若缺失会怎样 |
|---|---|---|---|
| PRIMARY KEY | 全部 13 张表 | 唯一标识一行 | 无法引用、无法去重 |
| FOREIGN KEY | 见 §2 ER 图（共 16 条外键） | 防止指向不存在的主体 | 出现"评分了不存在的作品"这类孤儿数据 |
| UNIQUE | `app_user.username` | C1 用户名唯一 | 两人同名，登录时分不清 |
| UNIQUE | `review(user_id, movie_id)` | **C2 同一用户对同一作品只能打分一次** | 刷分：一人打 100 个 5 星 |
| UNIQUE | `curated_list(owner_id, title)` | 同一用户片单不重名 | 下拉框出现两个"想看" |
| UNIQUE | `tag.name`、`person.name`、`movie.douban_id` | 实体去重 | 重复标签、重复演员、重复导入作品 |
| PK（复合） | `review_like(review_id, user_id)` | **C4 不能重复点赞** | 点赞数可以被一个人刷到 100 |
| PK（复合） | `follow(follower_id, followee_id)` | **C5 不能重复关注** | 粉丝数虚高 |
| PK（复合） | `write_status(user_id, movie_id)` | 一人一片只有一条状态 | 状态互相矛盾（既想看又看过） |
| CHECK | `review.rating BETWEEN 1 AND 5` | **C3 评分合法范围** | 出现 0 星、10 星，平均分失真 |
| CHECK | `follow.follower_id <> followee_id` | **C6 不能关注自己** | 自己给自己涨粉 |
| CHECK | `app_user.username ~ '^[A-Za-z0-9_]{3,30}$'` | 登录名格式 | 用户名带空格/表情，URL 里难处理 |
| CHECK | `movie.year BETWEEN 1888 AND 2100` | 年份合理 | 抓到 9999 这种脏数据入库 |
| CHECK | `movie_credit.role IN (...)`、`watch_status.status IN (...)` | 枚举值有界 | 写入 'finished' 拼写变体，查询漏掉 |
| CHECK | `*_not_blank`（title/nickname/tag.name/content） | 不允许纯空白 | 出现名字是空格的标签 |
| CHECK | `rating_count >= 0`、`like_count >= 0`、`duration_min > 0`、`ord >= 0` | 计数/排序不为负 | 触发器写错时变成 -1 也无人察觉 |
| ON DELETE CASCADE | 所有从属外键 | 删主体时清理从属 | 删用户后留下一堆孤儿评分 |

**约束为什么放数据库而不是只放应用层**：应用层能被绕过（脚本、psql、别的服务），数据库约束绕不过。测试类 `TestConstraints` 里 14 个用例中有 8 个是**直接发 SQL** 验证的，就是证明约束在数据库层真的生效。

### 5.2 索引清单

数据量只有 127 部作品时，全表扫描只要 1ms，任何索引都"看不出效果"。但索引是为**将来**建的，判断依据是"这张表将来会长到多大、这个查询会跑多频繁"。

| 索引 | 对应查询 | 为什么需要 |
|---|---|---|
| `GIN (title gin_trgm_ops)` | `WHERE title ILIKE '%关键词%'` | 子串搜索无法用 B-tree。`pg_trgm` 把字符串拆成三元组建倒排，`%老友记%` 也能命中 |
| `(rating_avg DESC NULLS LAST) WHERE rating_count > 0` | 高分榜 `ORDER BY rating_avg DESC` | 局部索引：0 人评分的作品不进索引，索引更小；`DESC NULLS LAST` 与查询排序严格一致，可直接走索引顺序免排序 |
| `movie_tag(tag_id, movie_id)` | `按标签筛选` | 主键是 `(movie_id, tag_id)`，按 tag 查是反向，需要单独索引 |
| `movie(year)` | `按年份筛选` | 详情页/筛选条件 |
| `review(movie_id, created_at DESC)` | 作品详情页"全部短评按时间倒序" | 复合索引同时满足过滤与排序，避免额外 Sort 节点 |
| `review(user_id, created_at DESC)` | 个人页"我发表的短评"、**关注动态** | 动态查询 `WHERE user_id IN (关注列表) ORDER BY created_at DESC` 走这个索引 |
| `follow(follower_id)` / `follow(followee_id)` | 关注列表 / 粉丝列表 | 主键 `(follower_id, followee_id)` 已覆盖前者，但 `followee_id` 反向查需要独立索引 |
| `curated_list(owner_id, created_at DESC)` | "我创建的片单" | 个人页、片单下拉框 |
| `review_like(user_id)` | "我点过赞的短评" | 主键 `(review_id, user_id)` 反向查需要 |
| `douban_short_comment(movie_id)` | 作品详情页展示豆瓣短评 | 外键列默认无索引 |

**索引不是越多越好**：每个索引都要在 INSERT/UPDATE/DELETE 时维护。本项目写入量最大的表是 `review`（用户评分），给它建了 2 个索引；`tag`（26 行、几乎不变）只靠唯一约束的隐式索引，没额外建。

**验证方式**：测试 `TestIndexes` 用 `SET enable_seqscan = off` + `EXPLAIN` 确认查询计划真的走到了 `idx_movie_title_trgm` 和 `idx_review_movie_time`，而不是"建了但没用上"。

### 5.3 `pg_trgm` 扩展

`ILIKE '%xx%'` 是左模糊匹配，B-tree 索引完全用不上（因为不知道前缀）。PostgreSQL 的解法是 `CREATE EXTENSION pg_trgm` + GIN 索引：

```sql
CREATE EXTENSION IF NOT EXISTS pg_trgm;          -- db/schema.sql 之外单独执行一次
CREATE INDEX idx_movie_title_trgm ON movie USING gin (title gin_trgm_ops);
```

这条扩展必须在建库时执行一次（`psql -d douban -c "CREATE EXTENSION pg_trgm"`），已写入 README 的建库步骤。

---

## 6. 平均分与评分人数如何统计 / 同步更新

这是作业第四条"须说明"的最后一项，也是本项目设计中**最需要取舍**的地方。

### 6.1 三种方案

| 方案 | 做法 | 优点 | 缺点 |
|---|---|---|---|
| **A 每次现算** | `SELECT avg(rating), count(*) FROM review WHERE movie_id=?` | 永远准确，零维护 | 榜单页要对全表 `review` 做 `GROUP BY`；评分到百万级时每次翻页都扫全表 |
| **B 应用层维护** | 发表/修改/删除时由后端代码 `UPDATE movie SET rating_avg=...` | 快 | 写入路径有 3 条（新增/修改/删除），漏一条就不一致；并发下 `avg` 读到中间态 |
| **C 冗余字段 + 触发器** | 冗余列由数据库触发器维护 | 快 + 一致 | 有触发器开销；`TRUNCATE`/批量导入时要注意 |

**本系统选 C**，理由：

1. 榜单是首页级功能，走 A 会让它成为最慢的查询，而 `rating_avg` 只是一次 `ORDER BY`；
2. B 的一致性靠人记，本项目写入路径分散在 `upsert_review`、`delete_review`、以及"删用户级联删评分"三条路径上，靠人维护必然漏；
3. 数据库触发器是**唯一能覆盖所有写入路径**的位置——包括 psql 手工插入、级联删除。

### 6.2 触发器的实现

```sql
CREATE OR REPLACE FUNCTION fn_review_sync_movie_stats() RETURNS TRIGGER AS $$
DECLARE
    targets BIGINT[];
    m BIGINT;
BEGIN
    IF TG_OP = 'INSERT' THEN
        targets := ARRAY[NEW.movie_id];
    ELSIF TG_OP = 'DELETE' THEN
        targets := ARRAY[OLD.movie_id];
    ELSE  -- UPDATE：改评分或改作品，两个 id 都要重算
        targets := ARRAY[NEW.movie_id, OLD.movie_id];
    END IF;

    FOREACH m IN ARRAY targets LOOP
        UPDATE movie SET
            rating_count = s.cnt,
            rating_avg   = CASE WHEN s.cnt = 0 THEN NULL
                                ELSE round(s.avg_r::numeric, 2) END
        FROM (SELECT count(*)::int AS cnt, avg(rating) AS avg_r
              FROM review WHERE movie_id = m) s
        WHERE movie_id = m;
    END LOOP;

    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
```

挂三个触发器：

```sql
CREATE TRIGGER trg_review_ins AFTER INSERT ON review ... ;
CREATE TRIGGER trg_review_upd AFTER UPDATE OF rating, movie_id ON review ... ;
CREATE TRIGGER trg_review_del AFTER DELETE ON review ... ;
```

几个设计细节：

- **为什么用 `AFTER` 而不是 `BEFORE`**：`BEFORE` 时新行还没落盘，`SELECT count(*)` 查不到它。用 `AFTER` 才是在"数据已生效"的状态下重算。
- **为什么 `UPDATE` 要处理两个 `movie_id`**：如果允许把短评从 A 片改到 B 片（虽然 API 层没开放，但数据库层不应假设），那么 A 和 B 的平均分都要重算。`ARRAY[NEW, OLD]` 覆盖这种情况。
- **为什么 `round(..., 2)`**：`rating_avg` 是 `NUMERIC(3,2)`，不 round 会被截断而不是四舍五入。
- **为什么 0 人评分写 NULL 而不是 0**：见 §4.1。
- **为什么 `UPDATE OF rating, movie_id`**：只改 `content`（改短评文字）不该触发平均分重算，限定列可以少跑一次聚合。

### 6.3 点赞数同理

```sql
CREATE TRIGGER trg_like_ins AFTER INSERT ON review_like
    FOR EACH ROW EXECUTE FUNCTION fn_like_sync_review_count();   -- like_count + 1
CREATE TRIGGER trg_like_del AFTER DELETE ON review_like
    FOR EACH ROW EXECUTE FUNCTION fn_like_sync_review_count();   -- like_count - 1，下限 0
```

`GREATEST(like_count - 1, 0)` 防负数——即使 `review_like` 因为某种原因被手工删多了，`like_count` 也不会变成负数违反 `CHECK`。

### 6.4 怎么证明它是对的

光写触发器不够，要有**可执行的一致性检查**。本项目建了两个视图：

```sql
-- 冗余字段与真值不符的行（正常情况下应为空）
CREATE OR REPLACE VIEW v_consistency_check AS
SELECT m.movie_id, m.title, m.rating_count AS cached_count,
       COALESCE(t.cnt, 0) AS real_count,
       m.rating_avg AS cached_avg, t.avg_r AS real_avg
FROM movie m
LEFT JOIN (SELECT movie_id, count(*)::int AS cnt, round(avg(rating)::numeric, 2) AS avg_r
           FROM review GROUP BY movie_id) t USING (movie_id)
WHERE m.rating_count <> COALESCE(t.cnt, 0)
   OR (m.rating_count > 0 AND m.rating_avg IS DISTINCT FROM t.avg_r)
   OR (m.rating_count = 0 AND m.rating_avg IS NOT NULL);

CREATE OR REPLACE VIEW v_like_consistency_check AS ... ;   -- 同理检查 like_count
```

**这两条查询返回空集就是通过**。三处用到它们：

1. `db/load_data.py` 导入后自动检查并打印"✔ 通过 / ✘ 失败"；
2. 测试 `test_consistency_views_empty` 断言为空；
3. 测试 `test_stats_update_on_insert_update_delete` 走完整路径（新增→新增→改分→删除→删除），每一步都拿**缓存值 vs 真值**对比，并断言最终回到基线。

实测输出（导入后）：

```
冗余字段一致性检查：movie 不一致 0 行，review.like_count 不一致 0 行 ✔ 通过
```

### 6.5 这套方案的已知边界

诚实说明局限：

1. **`TRUNCATE review` 不触发 BEFORE/AFTER 行级触发器**，所以 `load_data.py` 里 `TRUNCATE ... CASCADE` 之后必须重新计算或重新导入。当前做法是清空后重新导入，`movie.rating_count` 因为 `movie` 表本身也被 TRUNCATE，不受影响。
2. **大批量导入时行级触发器是"每行一次聚合"**，导入 10 万条评分会慢。生产做法是先禁用触发器、批量导入、再一次性重算；本项目数据量小（12 条演示评分），不做这个优化，但写在局限性里。
3. **`rating_avg` 是 `NUMERIC(3,2)`**，精度 2 位小数。若想统计"精确平均分"，要改 `NUMERIC(6,4)`。
4. **并发**：两个事务同时给同一作品评分，`AFTER` 触发器各自重算，后者读到的是前者已提交的值 + 自己，最终一致；但因为 `UPDATE movie` 会加行锁，并发写同一作品会串行化。这是可接受的行为，也意味着**热门作品的评分写入会有锁竞争**——这是选 C 方案必须接受的代价，写在取舍里。

---

## 7. 设计决策复盘

把几个"本来可以另一条路"的选择列出来，说明为什么不走。

| 决策 | 选了 | 放弃了 | 理由 |
|---|---|---|---|
| 主键类型 | `BIGINT IDENTITY` 代理键 | 用 `douban_id`/`username` 自然键当主键 | 自然键会变（豆瓣 ID 只对外部数据有效），代理键稳定，外键也不依赖业务 |
| 冗余统计 | 触发器维护 | 应用层维护 / 每次现算 | 见 §6.1 |
| 豆瓣短评 | 独立表 | 塞进 `review` | 见 §3.3 |
| 标签 | 独立 `tag` 表 + 中间表 | 用一个 `VARCHAR[]` 数组列 | 数组无法建"按标签反查"的高效索引、无法保证标签名唯一、无法做标签列表页的 count |
| 演职人员 | `person` + `movie_credit` | 在 `movie` 里放 `directors TEXT` | 无法按导演查全部作品、无法去重、无法统计 |
| 片单排序 | `ord SMALLINT` | 只按 `added_at` | 用户可能想手工调整顺序；`ord` 可以 `UPDATE` 交换 |
| 关注方向 | `follow(follower, followee)` 两列 | 两行互指 | 单向关注是行业惯例；双向需要两行，查询更绕 |
| 数据库 | PostgreSQL + `pg_trgm` | 用 `LIKE` + 无扩展 | 左模糊无法走 B-tree，将来数据量上去会全表扫 |
| 密码 | PBKDF2-SHA256 + 每用户随机盐 | 明文 / MD5 | 明文是安全缺陷；MD5 早已不可用于口令（彩虹表） |

---

## 8. 已知局限（如实列出）

| 局限 | 影响 | 若要修 |
|---|---|---|
| 豆瓣简介正文未抓到 | `movie.summary` 是结构化摘要（`summary_source='derived'`），不是豆瓣原文 | 详情页有 JS 验证挑战，本项目**不绕过**（见 `crawler/crawl.py` 文件头说明） |
| 只抓到每部作品 1 条豆瓣热门短评 | `douban_short_comment` 共 126 条，不是 127（有 1 部没有 short_comment） | 需要走评论列表页，同样有反爬 |
| 用户认证用进程内 token | 重启服务后需重新登录 | 换 JWT 或把 session 落表 |
| 无分页游标 | 深分页 `OFFSET 10000` 会慢 | 改 keyset 分页（`WHERE id < ?`） |
| 触发器在批量导入时慢 | 见 §6.5 | 禁用触发器 + 批量导入 + 一次性重算 |
| 无软删除 | 删用户后其短评真的消失，作品页评论数会掉 | 加 `deleted_at` + 视图过滤 |
| 无全文检索 | 搜"张黎 导演的作品"做不到 | 加 `tsvector` 列 + GIN 索引 |
| `rating_avg` 精度 2 位小数 | 平均分有舍入 | 改 `NUMERIC(6,4)` |

---

## 9. 快速验证命令

```powershell
# 1. 建库与扩展（只需一次）
psql -h 127.0.0.1 -U postgres -d postgres -c "CREATE DATABASE douban WITH ENCODING 'UTF8' TEMPLATE template0"
psql -h 127.0.0.1 -U postgres -d douban -c "CREATE EXTENSION IF NOT EXISTS pg_trgm"

# 2. 建表
psql -h 127.0.0.1 -U postgres -d douban -v ON_ERROR_STOP=1 -f db/schema.sql

# 3. 导数据（含 5 个演示用户）
python db/load_data.py --with-demo

# 4. 一致性自检（应返回空）
psql -h 127.0.0.1 -U postgres -d douban -c "SELECT * FROM douban.v_consistency_check"
psql -h 127.0.0.1 -U postgres -d douban -c "SELECT * FROM douban.v_like_consistency_check"

# 5. 看表结构
psql -h 127.0.0.1 -U postgres -d douban -c "\dt douban.*"
psql -h 127.0.0.1 -U postgres -d douban -c "\di douban.*"
```
