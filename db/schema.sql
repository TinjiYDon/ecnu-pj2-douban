-- =============================================================================
--  「新豆瓣」 PostgreSQL 建表脚本
--  数据库：PostgreSQL 16
--  设计要点见 db/DESIGN.md；本文件只负责把设计落实成可执行 DDL
--
--  执行顺序：本脚本 → db/load_data.py（示例数据导入）→ 应用启动
--  幂等性：DROP ... CASCADE 后重建，可反复执行
-- =============================================================================

DROP SCHEMA IF EXISTS douban CASCADE;
CREATE SCHEMA douban;
SET search_path TO douban, public;

-- =============================================================================
-- 一、作品域
-- =============================================================================

-- 作品（电影/剧集）。本系统只做影音，但用 media_type 预留扩展。
CREATE TABLE movie (
    movie_id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    douban_id       VARCHAR(20)  UNIQUE,              -- 豆瓣原始 ID，用于溯源去重
    title           VARCHAR(200) NOT NULL,
    original_title  VARCHAR(200),
    year            SMALLINT     CHECK (year IS NULL OR (year BETWEEN 1888 AND 2100)),
    country         VARCHAR(80),
    duration_min    SMALLINT     CHECK (duration_min IS NULL OR duration_min > 0),
    summary         TEXT,
    cover_url       VARCHAR(500),
    douban_url      VARCHAR(200),
    douban_rating   NUMERIC(3,1) CHECK (douban_rating IS NULL OR douban_rating BETWEEN 0 AND 10),
    media_type      VARCHAR(10)  NOT NULL DEFAULT 'movie'
                    CHECK (media_type IN ('movie','tv')),
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT now(),

    -- 冗余统计字段：由 trigger 维护，见 §四
    rating_count    INTEGER      NOT NULL DEFAULT 0 CHECK (rating_count >= 0),
    rating_avg      NUMERIC(3,2) CHECK (rating_avg IS NULL OR rating_avg BETWEEN 1 AND 5),

    CONSTRAINT movie_title_not_blank CHECK (btrim(title) <> '')
);

-- 记录冗余字段的来源，避免"清洗后忘了标注是不是原文"
ALTER TABLE movie ADD COLUMN summary_source VARCHAR(20) NOT NULL DEFAULT 'none'
    CHECK (summary_source IN ('douban','derived','none'));

COMMENT ON COLUMN movie.rating_avg   IS '冗余：应用用户给出的平均分（1~5），由 trigger 同步';
COMMENT ON COLUMN movie.rating_count IS '冗余：应用用户评分数，由 trigger 同步';
COMMENT ON COLUMN movie.summary_source IS 'summary 的来源：douban=豆瓣原文 / derived=脚本派生 / none=无';


-- 豆瓣热门短评（外部数据，与本站 review 严格分开）
-- 为什么不放进 review：review.user_id 指向 app_user，豆瓣用户不在本站用户表里。
-- 把外部用户塞进 app_user 会污染"本站用户"这个实体，且无法登录、无法 Follow。
-- 单开一张表，既保留数据，又维持 review 表的语义纯净。
CREATE TABLE douban_short_comment (
    comment_id  BIGSERIAL PRIMARY KEY,
    movie_id    BIGINT       NOT NULL REFERENCES movie(movie_id) ON DELETE CASCADE,
    author      VARCHAR(100),
    content     VARCHAR(600) NOT NULL,
    source      VARCHAR(60)  NOT NULL DEFAULT 'subject_abstract.short_comment',
    fetched_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT douban_short_comment_content_not_blank CHECK (btrim(content) <> '')
);



-- 标签（多对多的一端）
CREATE TABLE tag (
    tag_id      SERIAL PRIMARY KEY,
    name        VARCHAR(40) NOT NULL UNIQUE,
    source      VARCHAR(10) NOT NULL DEFAULT 'derived'
                CHECK (source IN ('douban','derived')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT tag_name_not_blank CHECK (btrim(name) <> '')
);

-- 作品 ↔ 标签（多对多）。主键就是 (movie_id, tag_id)，天然防重复挂同一标签
CREATE TABLE movie_tag (
    movie_id  BIGINT  NOT NULL REFERENCES movie(movie_id) ON DELETE CASCADE,
    tag_id    INTEGER NOT NULL REFERENCES tag(tag_id)     ON DELETE CASCADE,
    PRIMARY KEY (movie_id, tag_id)
);


-- 演职人员：导演 / 演员 / 编剧等
CREATE TABLE person (
    person_id  SERIAL PRIMARY KEY,
    name       VARCHAR(100) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CONSTRAINT person_name_not_blank CHECK (btrim(name) <> '')
);

-- 作品 ↔ 人员（多对多，带角色和排序）
CREATE TABLE movie_credit (
    movie_id   BIGINT   NOT NULL REFERENCES movie(movie_id)   ON DELETE CASCADE,
    person_id  INTEGER  NOT NULL REFERENCES person(person_id) ON DELETE CASCADE,
    role       VARCHAR(10) NOT NULL CHECK (role IN ('director','actor','writer')),
    ord        SMALLINT  NOT NULL DEFAULT 0 CHECK (ord >= 0),
    PRIMARY KEY (movie_id, person_id, role)
);


-- =============================================================================
-- 二、用户域
-- =============================================================================

CREATE TABLE app_user (
    user_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username      VARCHAR(30) NOT NULL UNIQUE,
    password_hash VARCHAR(200) NOT NULL,
    nickname      VARCHAR(50) NOT NULL,
    bio           VARCHAR(300),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT app_user_username_format CHECK (username ~ '^[A-Za-z0-9_]{3,30}$'),
    CONSTRAINT app_user_nickname_not_blank CHECK (btrim(nickname) <> '')
);

-- 关注关系（自反多对多）
CREATE TABLE follow (
    follower_id BIGINT NOT NULL REFERENCES app_user(user_id) ON DELETE CASCADE,
    followee_id BIGINT NOT NULL REFERENCES app_user(user_id) ON DELETE CASCADE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (follower_id, followee_id),
    CONSTRAINT follow_no_self CHECK (follower_id <> followee_id)
);


-- =============================================================================
-- 三、评价与互动域
-- =============================================================================

-- 作品状态标记（想看/在看/看过）——每个用户对每个作品一条
CREATE TABLE watch_status (
    user_id    BIGINT  NOT NULL REFERENCES app_user(user_id) ON DELETE CASCADE,
    movie_id   BIGINT  NOT NULL REFERENCES movie(movie_id)   ON DELETE CASCADE,
    status     VARCHAR(10) NOT NULL CHECK (status IN ('wish','doing','done')),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, movie_id)
);

-- 评分 + 短评。同一用户对同一作品只能一条 → PK(user_id, movie_id) 保证
CREATE TABLE review (
    review_id  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id    BIGINT  NOT NULL REFERENCES app_user(user_id) ON DELETE CASCADE,
    movie_id   BIGINT  NOT NULL REFERENCES movie(movie_id)   ON DELETE CASCADE,
    rating     SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    content    VARCHAR(600),
    like_count INTEGER NOT NULL DEFAULT 0 CHECK (like_count >= 0),   -- 冗余
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT review_one_per_user_movie UNIQUE (user_id, movie_id)
);

-- 短评点赞（多对多）。PK 天然保证"同一用户对同一条短评只能点赞一次"
CREATE TABLE review_like (
    review_id  BIGINT NOT NULL REFERENCES review(review_id)  ON DELETE CASCADE,
    user_id    BIGINT NOT NULL REFERENCES app_user(user_id)  ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (review_id, user_id)
);

-- 片单 / 豆列
CREATE TABLE curated_list (
    list_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    owner_id    BIGINT NOT NULL REFERENCES app_user(user_id) ON DELETE CASCADE,
    title       VARCHAR(100) NOT NULL,
    description VARCHAR(500),
    is_public   BOOLEAN NOT NULL DEFAULT TRUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT curated_list_title_not_blank CHECK (btrim(title) <> ''),
    CONSTRAINT curated_list_owner_title_uniq UNIQUE (owner_id, title)
);

-- 片单 ↔ 作品（多对多 + 推荐语 + 排序）
CREATE TABLE list_item (
    list_id   BIGINT  NOT NULL REFERENCES curated_list(list_id) ON DELETE CASCADE,
    movie_id  BIGINT  NOT NULL REFERENCES movie(movie_id)       ON DELETE CASCADE,
    note      VARCHAR(300),
    ord       SMALLINT NOT NULL DEFAULT 0 CHECK (ord >= 0),
    added_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (list_id, movie_id)
);


-- =============================================================================
-- 四、冗余统计字段的同步：触发器
-- =============================================================================
-- 设计取舍：
--   方案 A 每次查询现算 AVG/COUNT —— 永远一致，但榜单页要扫全表 review
--   方案 B 冗余字段 + 应用层维护 —— 快，但写入路径多（发表/修改/删除）易漏
--   方案 C 冗余字段 + 触发器维护 —— 快，且一致性由数据库保证，任何写入路径都覆盖
-- 本系统选 C。见 DESIGN.md §5。

CREATE OR REPLACE FUNCTION fn_review_sync_movie_stats() RETURNS TRIGGER AS $$
DECLARE
    targets BIGINT[];
    m BIGINT;
BEGIN
    IF TG_OP = 'INSERT' THEN
        targets := ARRAY[NEW.movie_id];
    ELSIF TG_OP = 'DELETE' THEN
        targets := ARRAY[OLD.movie_id];
    ELSE  -- UPDATE：rating 可能改了，movie_id 理论上不变，但都处理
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

CREATE TRIGGER trg_review_ins AFTER INSERT ON review
    FOR EACH ROW EXECUTE FUNCTION fn_review_sync_movie_stats();
CREATE TRIGGER trg_review_upd AFTER UPDATE OF rating, movie_id ON review
    FOR EACH ROW EXECUTE FUNCTION fn_review_sync_movie_stats();
CREATE TRIGGER trg_review_del AFTER DELETE ON review
    FOR EACH ROW EXECUTE FUNCTION fn_review_sync_movie_stats();


-- 短评点赞数冗余字段
CREATE OR REPLACE FUNCTION fn_like_sync_review_count() RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        UPDATE review SET like_count = like_count + 1 WHERE review_id = NEW.review_id;
    ELSIF TG_OP = 'DELETE' THEN
        UPDATE review SET like_count = GREATEST(like_count - 1, 0) WHERE review_id = OLD.review_id;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_like_ins AFTER INSERT ON review_like
    FOR EACH ROW EXECUTE FUNCTION fn_like_sync_review_count();
CREATE TRIGGER trg_like_del AFTER DELETE ON review_like
    FOR EACH ROW EXECUTE FUNCTION fn_like_sync_review_count();


-- review.updated_at 自动更新
CREATE OR REPLACE FUNCTION fn_touch_updated_at() RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_review_touch BEFORE UPDATE ON review
    FOR EACH ROW EXECUTE FUNCTION fn_touch_updated_at();

CREATE TRIGGER trg_watch_status_touch BEFORE UPDATE ON watch_status
    FOR EACH ROW EXECUTE FUNCTION fn_touch_updated_at();


-- =============================================================================
-- 五、索引
-- =============================================================================
-- 常用检索：作品名关键词（ILIKE '%xx%'）
CREATE INDEX idx_movie_title_trgm ON movie USING gin (title gin_trgm_ops);
-- 榜单：按平均分排序（只索引有评分的）
CREATE INDEX idx_movie_rating ON movie (rating_avg DESC NULLS LAST) WHERE rating_count > 0;
-- 标签筛选：反向查 movie_tag
CREATE INDEX idx_movie_tag_tag ON movie_tag (tag_id, movie_id);
-- 作品详情页按年份/类型筛选
CREATE INDEX idx_movie_year ON movie (year);
-- 短评列表：某作品的全部短评按时间倒序
CREATE INDEX idx_review_movie_time ON review (movie_id, created_at DESC);
-- 用户个人页：某用户的全部短评按时间倒序
CREATE INDEX idx_review_user_time ON review (user_id, created_at DESC);
-- 关注动态：我关注的人最近发了什么 → 按 (user_id, created_at) 倒序
CREATE INDEX idx_follow_follower ON follow (follower_id);
CREATE INDEX idx_follow_followee ON follow (followee_id);
-- 片单归属
CREATE INDEX idx_list_owner ON curated_list (owner_id, created_at DESC);
-- 动态查询：按用户 + 时间排序，走 idx_review_user_time 即可
-- 点赞查询
CREATE INDEX idx_review_like_user ON review_like (user_id);
-- 豆瓣热门短评
CREATE INDEX idx_douban_comment_movie ON douban_short_comment (movie_id);

-- =============================================================================
-- 六、视图与查询辅助
-- =============================================================================

-- 榜单视图：直接用冗余字段，阈值 3 人评分以上才算数
CREATE OR REPLACE VIEW v_movie_rank AS
SELECT movie_id, title, year, media_type, rating_avg, rating_count,
       RANK() OVER (ORDER BY rating_avg DESC, rating_count DESC) AS rank_no
FROM movie
WHERE rating_count >= 3;

-- 星级分布视图
CREATE OR REPLACE VIEW v_movie_star_dist AS
SELECT m.movie_id, m.title, g.star,
       COALESCE(c.n, 0) AS cnt
FROM movie m
CROSS JOIN generate_series(1, 5) AS g(star)
LEFT JOIN (SELECT movie_id, rating AS star, count(*) AS n
           FROM review GROUP BY movie_id, rating) c
       ON c.movie_id = m.movie_id AND c.star = g.star;

-- 数据完整性自检视图：冗余字段与真值不符的行（应为空）
CREATE OR REPLACE VIEW v_consistency_check AS
SELECT m.movie_id, m.title,
       m.rating_count AS cached_count,
       COALESCE(t.cnt, 0) AS real_count,
       m.rating_avg   AS cached_avg,
       t.avg_r        AS real_avg
FROM movie m
LEFT JOIN (SELECT movie_id, count(*)::int AS cnt, round(avg(rating)::numeric, 2) AS avg_r
           FROM review GROUP BY movie_id) t USING (movie_id)
WHERE m.rating_count <> COALESCE(t.cnt, 0)
   OR (m.rating_count > 0 AND m.rating_avg IS DISTINCT FROM t.avg_r)
   OR (m.rating_count = 0 AND m.rating_avg IS NOT NULL);

CREATE OR REPLACE VIEW v_like_consistency_check AS
SELECT r.review_id, r.like_count AS cached, COALESCE(c.n, 0) AS real
FROM review r
LEFT JOIN (SELECT review_id, count(*)::int AS n FROM review_like GROUP BY review_id) c
       USING (review_id)
WHERE r.like_count <> COALESCE(c.n, 0);
