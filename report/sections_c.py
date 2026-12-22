# -*- coding: utf-8 -*-
"""Chapters 6–9 and appendices."""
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


def chapter_6() -> list:
    s: list = []
    s += h1("06", "AI 辅助开发过程")
    s.append(lead(
        "AI 在本项目中承担了大量机械编码，但真正决定项目质量的不是“生成了多少代码”，而是能否识别它何时在编数据、"
        "何时把正确实现改坏、何时用错误的期望值证明自己正确。以下依据项目内的 AI 使用日志 A1–A14 整理，"
        "把 AI 的贡献、错误、人工修改与自主设计分开说明。"
    ))

    s.append(h2("6.1　使用工具与协作方式"))
    s.append(body(
        "项目只使用了 **DeepSeek Harness（DSH）+ ecnu-max 模型**，没有使用 Cursor、Copilot、ChatGPT 等其他工具。"
        "协作方式是“人给整体任务与判断标准，AI 分阶段执行并提交可验证证据，人检查输出并决定是否采纳”。"
        "日志共记录 14 轮交互（A1–A14），覆盖爬虫、清洗、建表、导入、后端、测试、前端与文档。"
        "按项目日志的估计，AI 完成了约 80% 的机械工作量（写 SQL、CRUD、测试骨架、文档结构），"
        "但数据真实性、SQL 正确性与测试可信度必须由人复核。"
    ))
    s.append(body(
        "日志不仅记录成功，也记录失败与返工：包括一次正确的拒绝（不绕过验证挑战）、两次被推翻或清理的 AI 产出、"
        "六个方法/代码错误，以及测试基础设施缺陷。日志中每条的 Prompt 都是开发时实际使用的任务描述或其忠实摘要；"
        "完整原文见 `docs/AI使用日志.md`。"
    ))

    s.append(h2("6.2　A1–A14 交互记录概览"))
    s += data_table(
        ["编号", "任务 / Prompt 摘要", "AI 产出或实际结果", "人工处置 / 修改"],
        [
            ["A1", "写爬虫抓详情页，取名称、年代、导演、标签、简介、评分、短评", "详情页只返回约 3 KB“载入中”，含 `tok/cha/sol` 验证字段；继续请求 429", "**拒绝绕过**；放弃详情页路线"],
            ["A2", "不要绕过验证，改用公开 JSON 接口，并说明字段缺口", "两个接口可用；8 次请求 134 条，去重 127 条；仍缺年份、类型、地区、片长、简介", "采纳；继续寻找补齐字段的公开端点"],
            ["A3", "试探 `j/subject_abstract` 能否返回年份和类型", "成功补齐年份、类型、地区、片长、真实热门短评；127/127 抓取成功", "加入抓取流程，逐条限速请求"],
            ["A4", "把原始数据清洗成可入库 CSV，补齐标签和摘要", "关键词映射猜标签：年份命中 0 条，94/127 归“剧情”兜底；模板摘要", "**推翻重写**：改用 `types/release_year/region`，缺失留 NULL"],
            ["A5", "豆瓣不给简介正文，摘要怎么处理，不要编造剧情", "建议用已知事实拼结构化摘要，并新增 `summary_source` 标明来源", "采纳；`schema.sql` 增加列与 CHECK"],
            ["A6", "126 条豆瓣短评直接插进 `review` 行不行", "指出不行：外部用户不在 `app_user`，会污染用户实体与统计；建议独立表", "采纳；新增 `douban_short_comment`"],
            ["A7", "写 PostgreSQL 建表脚本，覆盖实体、约束与冗余统计", "初版含生成残留 `BIGGENERATED_PLACEHOLDER`；后续发现 `curated_list` 的 `USING(user_id)` 列名错误", "改为 `BIGINT GENERATED ALWAYS AS IDENTITY`；显式 JOIN `owner_id`"],
            ["A8", "写幂等导入脚本，生成演示用户与互动数据", "脚本可运行，但留有 3 个同名/近名 `gen_demo` 死代码", "删除占位与重复定义，只保留一个实现"],
            ["A9", "用 FastAPI 写完整后端，统一错误格式", "产出 `main.py`、`services.py`、`auth.py`、`db.py`；基础接口首次冒烟通过", "基本采用；后续在测试中修正若干 SQL"],
            ["A10", "按作业要求写 pytest 测试，覆盖七类场景", "首轮 17 failed / 29 passed：统计漏列、参数拼接错误、`USING` 列名、session 级连接导致 12 个连环事务失败", "逐类修复；fixture 改 function 级独立连接 + 自动 rollback；第二轮 5 failed"],
            ["A11", "处理评分统计断言 `4.17 vs 4.25`", "AI 先怀疑触发器；实为测试用已四舍五入的平均分递推，误差累积", "期望值改为每次从 `review` 用 SQL 现算；五步增改删后 46 passed"],
            ["A12", "再写一个不依赖 TestClient 的真实 HTTP 测试", "9 组 36 个请求，一次通过", "采纳；保留为可运行性证据"],
            ["A13", "写极简前端，纯 HTML+JS，能点遍全部功能", "单页 + hash 路由，原生 JS 约 24 KB", "采用；但明确标注未做真实浏览器逐页验证"],
            ["A14", "写数据库设计文档、README、AI 说明、测试用例、完成报告", "产出多份文档，包含 ER 图、取舍分析、测试步骤与结果", "逐项审阅并修正计数、表述与过期引用"],
        ],
        w(0.065, 0.275, 0.38, 0.28), fs=7.55,
        caption="表 6-1　A1–A14 交互记录摘要（依据项目日志）", padding=3.8,
    )
    s.append(small("注：表中 Prompt 为日志记录的任务描述摘要；早期失败轮次的完整终端输出多数未留存，详见 §1.3 与 §6.7 的证据边界。"))

    s.append(h2("6.3　AI 帮了什么"))
    s.append(body(
        "AI 的价值首先体现在速度：它可以在一次响应中写出结构完整、能运行的多文件原型，并把重复性很强的 SQL、"
        "Pydantic 模型、测试骨架和文档表格迅速铺开。项目中最省时间的三项帮助是："
    ))
    s.append(bullet("**发现 `j/subject_abstract` 端点**：AI 提出假设、写探测脚本并验证，把年份、类型、地区、片长与一条真实热门短评一次补齐，使 127 条数据的完整度从“只有标题与评分”提升到可用状态。"))
    s.append(bullet("**提出触发器 + 一致性视图的组合**：不只写 `fn_review_sync_movie_stats()`，还把“缓存与真值不一致的行”定义成视图，让不变量在导入后、改数据后、答辩现场都能一条 SQL 检查。"))
    s.append(bullet("**测试骨架与边界覆盖**：46 个用例的分组、命名和边界条件（重复评分、越界分值、重复点赞、关注自己、删除他人短评等）比手写更全面，为后续发现真实 bug 提供了抓手。"))
    s.append(bullet("**样板代码与文档初稿**：路由、请求模型、统一错误、README 结构、字段说明表格等机械部分大幅减少了打字与排版时间。"))

    s.append(h2("6.4　AI 做错了什么"))
    s.append(body(
        "按日志口径，共有 6 个功能或方法层面的真实错误，另有 2 个测试基础设施与代码整洁问题。"
        "这些错误有一个共同点：程序往往不报错，或者报错位置具有误导性，只看“跑通了没有”发现不了。"
    ))
    s += data_table(
        ["编号 / 轮次", "错误或不当做法", "实际表现 / 性质", "修正"],
        [
            ["1　A4", "拿不到真实类型时，用关键词表猜标签、用模板拼摘要", "年份命中 0；94/127 归“剧情”；程序不报错，CSV 看似齐整——**方法错误，最严重**", "删除关键词映射；标签/年份/地区直接用 `abstract` 字段；摘要标注 `derived`"],
            ["2　A7", "生成残留 `movie_id BIGGENERATED_PLACEHOLDER`", "语法错误，`schema.sql` 完全跑不起来", "改为 `BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY`"],
            ["3　A10", "`curated_list` 用 `JOIN app_user USING (user_id)`，实际列名是 `owner_id`", "`UndefinedColumn`；`USING` 要求两侧同名", "改为显式 `JOIN app_user u ON u.user_id = l.owner_id`"],
            ["4　A10", "把三目表达式当语句：`params.append(viewer_id) if owner_id is None else None`", "语法合法但条件为假时不追加参数；`%s` 与参数数量不符，个人页路径 `IndexError`", "重写为显式 `if/elif/else`，条件与参数一一对应"],
            ["5　A10", "新增 `douban_short_comment` 后，`stats_overview()` 漏加统计列", "接口返回缺 `douban_comments`，测试 `KeyError`", "补上 `(SELECT count(*) FROM douban_short_comment)`"],
            ["6　A11", "测试期望值用已四舍五入的旧平均分递推", "累积误差导致 `4.17 vs 4.25`；AI 第一反应怀疑触发器，差点改坏正确实现", "期望值每次从 `review` 用 `COUNT/AVG` 现算；五步全路径对比"],
            ["附加 1　A10", "测试 fixture 用 session 级共享连接", "一次 `CheckViolation` 让事务进入 aborted，后续 12 个测试连环失败，掩盖真实问题", "改 function 级独立连接；`DBI` 包装出错自动 rollback"],
            ["附加 2　A8", "`load_data.py` 留有 3 个同名/近名 `gen_demo` 占位函数", "定义顺序使脚本仍能跑，但属于明显脏代码，易误导维护者", "删除前两个占位，只保留一个 `gen_demo(cur, id_map)`"],
        ],
        w(0.11, 0.29, 0.34, 0.26), fs=7.55,
        caption="表 6-2　AI 输出中的典型错误、表现与修正", padding=3.8,
    )
    s.append(callout(
        "最值得记的一条：测试错了，不是实现错了",
        "A11 中数据库里的 `rating_avg` 一直从 `review` 真值计算，触发器是正确的；错误发生在测试的期望值公式——"
        "它用上一次已经四舍五入的平均分继续反推，误差逐步累积。如果当时顺着“AI 怀疑触发器”去改实现，会把正确代码改坏。"
        "这件事说明：**验证方法本身也需要被验证**，断言失败不一定意味着被测对象有错。",
        kind="warn",
    ))

    s.append(h2("6.5　自己改了什么"))
    s.append(body(
        "项目由 AI 全程执行编码，因此这里所说的“自己改”按日志口径包括两类：我发现问题并要求 AI 修正，以及我直接编辑的部分。"
        "表 6-3 按时间顺序列出 14 项，并在最后补充本次报告复验时新发现的一项。"
    ))
    s += data_table(
        ["#", "修改内容", "触发问题"],
        [
            ["1", "推翻清洗思路：删关键词映射，标签/年份/地区改用 `types/release_year/region`", "`clean_report.json` 显示 `with_year: 0`、94/127 归“剧情”"],
            ["2", "拒绝绕过 JS 验证挑战，改用公开 JSON 端点", "3045 字节“载入中”页面与 429"],
            ["3", "`BIGGENERATED_PLACEHOLDER` → `BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY`", "`schema.sql` 语法错误"],
            ["4", "删除 `load_data.py` 中 3 个同名 `gen_demo` 死代码", "通读导入脚本发现"],
            ["5", "新增 `summary_source` 字段 + CHECK", "派生摘要必须可溯源"],
            ["6", "新增 `douban_short_comment` 独立表，不塞进 `review`", "A6 AI 建议，我确认采纳"],
            ["7", "`stats_overview()` 补 `douban_comments` 列", "测试 `KeyError`"],
            ["8", "`list_lists()` 重写条件拼接，删掉三目表达式 hack", "测试 `IndexError`"],
            ["9", "两处 `USING(user_id)` → 显式 `JOIN ... ON u.user_id = l.owner_id`", "测试 `UndefinedColumn`"],
            ["10", "测试 fixture 从 session 级改 function 级 + `DBI` 自动 rollback", "12 个连环 `InFailedSqlTransaction`"],
            ["11", "评分统计测试改为每步比较缓存与 SQL 真值，删掉递推公式", "`4.17 vs 4.25`"],
            ["12", "新增两个一致性视图，并在导入后自动检查", "想验证“冗余字段真的同步”，而非只看 API 返回值"],
            ["13", "新增 `e2e_http.py` 真实 HTTP 测试", "`TestClient` 是进程内调用，不能证明本地真实可访问"],
            ["14", "`requirements.txt` 从 `==` 精确锁定改为 `>=`", "本机 pytest 9.1.1，锁 8.4.2 装不上"],
            ["15", "本次复验新增：导入脚本去重键加入 `role`，恢复 13 条导演兼演员的第二角色；同步 README 与测试用例计数", "清洗有 913 条，数据库只有 900 条；`movie_credit` 主键本就包含 `role`"],
        ],
        w(0.045, 0.63, 0.325), fs=7.75, caption="表 6-3　人工发现并要求修正或直接编辑的 15 项", padding=4.0,
        align=["CENTER", "LEFT", "LEFT"],
    )

    s.append(h2("6.6　自己设计了什么"))
    s.append(body(
        "据项目记录，以下原则与设计是在人工审阅阶段确定或确认的；其中有的由 AI 先提出建议（如独立外部短评表），"
        "但采纳、写入约束并纳入验收标准是人的决定。"
    ))
    s.append(bullet("**数据诚实原则**：抓得到用真的，抓不到写 NULL，绝不生成；派生摘要必须用 `summary_source` 标注。它直接决定了清洗脚本的第二版与最终数据质量。"))
    s.append(bullet("**冗余字段用触发器 + 一致性视图**：选择数据库触发器作为唯一同步点，并把“缓存 = 真值”做成可随时执行的视图，而不是只写一个一次性测试。"))
    s.append(bullet("**外部短评与本站短评隔离**：不让豆瓣用户污染 `app_user`，在详情页分栏展示；这既是数据建模决策，也是统计口径决策。"))
    s.append(bullet("**约束必须落在数据库层**：特别是用户名格式正则、评分范围、唯一评分、重复点赞与自关注；并要求测试绕过 API 直接发 SQL 验证。"))
    s.append(bullet("**索引按将来的查询建，并用执行计划验证**：左模糊用 `pg_trgm` GIN，榜单用部分索引，评论/动态用复合索引；明确区分“计划可用”与“实际更快”。"))
    s.append(bullet("**测试分两层**：pytest 的 `TestClient` 证明业务逻辑，独立脚本向真实 uvicorn 发 HTTP 证明本地可运行；两者不能互相替代。"))

    s.append(h2("6.7　对 AI 协作的反思与证据边界"))
    s.append(body(
        "这次协作最深的体会是：AI 很擅长把“看起来应该如此”的代码迅速写出来，但一个没有报错、格式齐整的结果仍可能在三处失真——"
        "数据是编的、SQL 只在部分分支正确、测试的期望值本身算错。人的作用不是替 AI 重写全部代码，而是设定不可妥协的标准，"
        "并用独立证据去对照：拿 `clean_report.json` 对照年份与标签分布，拿 `v_consistency_check` 对照缓存与明细，"
        "拿真实 HTTP 请求对照进程内测试，拿原始日志对照最终计数。"
    ))
    s.append(body(
        "同时必须承认日志的证据边界：A1–A14 是开发过程中的记录，早期失败轮次没有完整保留终端原始输出；"
        "本报告可以独立复现的是最终代码、最终数据、最终测试结果与本次隔离实例的复验。"
        "把不可复现的历史过程说成“已独立验证”是不诚实的；同样，因为历史日志不完整就否定最终可复验的工程结果也不必要。"
        "两者的证据等级应分开陈述。"
    ))
    return s


def chapter_7() -> list:
    s: list = []
    s += h1("07", "测试与结果")
    s.append(lead(
        "测试分三层回答三个不同问题：pytest 回答“业务规则在进程内是否正确”，真实 HTTP 回答“uvicorn 启动后外部是否真的能访问”，"
        "一致性视图与执行计划回答“数据库内部的不变量与索引是否按设计工作”。最终 46 个 pytest 用例与 36 个真实 HTTP 请求全部通过。"
    ))

    s.append(h2("7.1　测试环境与策略"))
    s.append(body(
        "归档测试运行于 Windows、Python 3.12.10、PostgreSQL 16.14、pytest 9.1.1、FastAPI 0.133.1、uvicorn 0.41.0。"
        "本次独立复验于 2026-12-22 使用一个全新的临时 PostgreSQL 16.14 集群（端口 55432，独立数据目录），"
        "从 `initdb` 开始执行建库、启用 `pg_trgm`、运行 `schema.sql`、导入演示数据，再运行 pytest 与 HTTP 端到端脚本；"
        "不复用归档时的数据库或缓存，以避免“上次残留状态碰巧通过”。"
    ))
    s += data_table(
        ["测试层", "工具 / 入口", "证明什么", "不证明什么"],
        [
            ["单元/接口层", "pytest + FastAPI `TestClient`，46 个用例", "业务逻辑、权限、数据库约束、统计同步、查询与索引计划", "真实网络、uvicorn 进程启动、外部可达性"],
            ["真实 HTTP 层", "`tests/e2e_http.py`，uvicorn 127.0.0.1:8765，36 个请求", "服务能启动，真实 HTTP 编解码、路由、状态码与端到端写入回退", "并发压力、浏览器 JavaScript 交互"],
            ["数据库一致性", "`v_consistency_check`、`v_like_consistency_check`、EXPLAIN", "冗余缓存与明细真值一致；典型查询可走预期索引", "大数据量下的实际耗时与并发锁竞争"],
        ],
        w(0.15, 0.26, 0.32, 0.27), fs=8.0, caption="表 7-1　三层测试的职责边界", padding=4.3,
    )

    s.append(h2("7.2　pytest：46 个用例全部通过"))
    s.append(figure("test_overview.png", "图 7-1　pytest 测试类分布与本次独立复验的三项结果", max_height=205))
    s += data_table(
        ["测试类", "用例数", "覆盖重点 / 代表场景"],
        [
            ["`TestSeedData`", "5", "各表行数、作品字段完整、详情可查导演、一致性视图为空、分页不重不漏"],
            ["`TestAuth`", "5", "注册→使用→退出→重新登录、重名 409、错密码 401、非法用户名、未登录不能写"],
            ["`TestSearch`", "8", "关键词/子串/无结果、标签筛选、标签+年份、标签计数一致、年份排序、私密片单权限"],
            ["`TestReview`", "4", "发表→修改→删除全流程复用同一 `review_id`、不能删他人短评、详情可见、观看状态 upsert"],
            ["`TestConstraints`", "14", "重复评分、越界分值、重复点赞、重复关注、关注自己、用户名格式、同名、重复加入片单、非空、外键、级联删除"],
            ["`TestRatingStats`", "4", "新增/修改/删除后平均分与人数准确、星级分布之和等于人数、点赞数同步、榜单排除低人数与排序"],
            ["`TestCommunity`", "4", "片单全生命周期、关注后动态出现/取消后消失、动态包含自己、个人页记录齐全"],
            ["`TestIndexes`", "2", "`SET enable_seqscan=off` 后用 `EXPLAIN` 确认走 `idx_movie_title_trgm` 与 `idx_review_movie_time`"],
        ],
        w(0.21, 0.08, 0.71), fs=7.95, caption="表 7-2　8 个 pytest 测试类及覆盖重点", align=["LEFT", "RIGHT", "LEFT"], padding=4.0,
    )
    s.append(body(
        "本次复验输出为 `46 passed, 2 warnings in 3.81s`；归档首次运行输出为 `46 passed, 1 warning in 7.31s`。"
        "警告均来自第三方 Starlette `TestClient` 的 `anyio` 别名弃用提示，不是项目逻辑失败。"
        "与归档相比，本次多出的一条警告来自依赖版本或运行路径差异，不影响任何用例结论。"
    ))

    s.append(h2("7.3　真实 HTTP 端到端：36 个请求全部通过"))
    s.append(body(
        "`tests/e2e_http.py` 不经过 `TestClient`，而是用标准库 `urllib` 对运行中的 `http://127.0.0.1:8765` 发请求。"
        "脚本分 9 组，覆盖健康检查、注册登录退出、检索筛选、评分短评增改删、重复与越界约束、点赞、片单、关注动态以及删除评分后的统计回退。"
    ))
    s += data_table(
        ["组", "检查内容", "请求数", "关键断言 / 实测"],
        [
            ["1", "健康检查与示例数据", "2", "`/api/health` 与 `/api/stats` 返回 200；库内作品 127、标签 26、人员 693、豆瓣短评 126"],
            ["2", "注册 / 登录 / 退出", "4", "注册、取当前用户、重新登录均 200；错误密码 401"],
            ["3", "检索与筛选", "4", "评分排序、关键词、标签、详情页均 200"],
            ["4", "评分与短评（发表/修改）", "2", "发表后 `rating_count=4, rating_avg=4.75`；改为低分后 `rating_count=4, rating_avg=4.0`"],
            ["5", "约束：重复评分与非法分值", "5", "同一用户重复 PUT 后评分数仍为 1；越界分值返回 400"],
            ["6", "点赞与重复点赞拦截", "4", "点赞后 `like_count=1`；再次点赞 409；取消后恢复"],
            ["7", "片单生命周期", "6", "创建→加作品→重复加入 409→查看→移除→删除片单全部 200"],
            ["8", "关注、动态与自关注拦截", "7", "关注 200；重复关注 409；关注自己 400；关注/粉丝列表与动态 200"],
            ["9", "删除评分并确认统计回退", "2", "删除后该作品回到 `rating_count=3, rating_avg=4.67`"],
        ],
        w(0.05, 0.23, 0.075, 0.645), fs=7.75, caption="表 7-3　真实 HTTP 端到端 9 组 36 个请求", align=["CENTER", "LEFT", "CENTER", "LEFT"], padding=3.9,
    )
    s.append(code_block(
        """[4] 评分与短评（发表/修改/删除）
     发表后 movie_stats = {'rating_count': 4, 'rating_avg': 4.75}
     修改后 movie_stats = {'rating_count': 4, 'rating_avg': 4.0}
[9] 删除评分并确认统计回退
     删除后该作品：rating_count=3 rating_avg=4.67
结果：36 通过，0 失败""",
        "本次复验 `e2e_fresh.txt` 节选（作品 ID 与归档运行不同，统计值随演示数据基线而变化）",
    ))

    s.append(h2("7.4　数据一致性、约束与索引验证"))
    s.append(body(
        "数据层有三类独立检查。第一，导入结束后立即查询 `v_consistency_check` 与 `v_like_consistency_check`，"
        "本次复验两者均为 0 行。第二，`TestConstraints` 的 14 个用例中有 8 个直接向数据库发 SQL，绕过 Pydantic 与路由，"
        "验证重复评分、越界评分、重复点赞、重复关注、自关注、用户名格式、非空与外键/级联确实由 PostgreSQL 拒绝或执行。"
        "第三，`TestRatingStats` 走完新增、新增、改分、删除、删除五步，每一步都将缓存与 `review` 明细的 SQL 真值对比，"
        "并检查最终回到基线；`TestIndexes` 用执行计划确认两个关键索引可用。"
    ))
    s.append(callout(
        "“通过”说明什么，不说明什么",
        "这些测试说明当前实现满足列出的业务不变量与查询匹配关系，不说明系统在高并发、百万行数据、浏览器真实点击下同样可靠。"
        "把测试通过写成“所有方面都正确”会超出证据边界；下一节列出本次复验的实际记录，再下一节列出未覆盖项。",
        kind="insight",
    ))

    s.append(h2("7.5　本次独立复验记录"))
    s += data_table(
        ["步骤", "实际执行", "结果"],
        [
            ["1", "`initdb` 新建 PostgreSQL 16.14 集群，端口 55432，本地 trust 认证；创建 `douban` 数据库与 `pg_trgm` 扩展", "成功"],
            ["2", "`psql -v ON_ERROR_STOP=1 -f db/schema.sql`", "成功；13 表、90 列、16 外键、22 CHECK、7 触发器、11 显式索引、4 视图"],
            ["3", "`python db/load_data.py --with-demo`", "13 表全部有数据；作品 127 / 标签 26 / 作品标签 316 / 人员 693 / 演职 913 / 豆瓣短评 126 / 用户 5 / 评分 12 / 点赞 6 / 关注 6 / 片单 2 / 条目 5 / 观看状态 6；一致性 0 行不一致"],
            ["4", "`python -m pytest tests/test_all.py -q --disable-warnings`", "46 passed，2 warnings，3.81 s"],
            ["5", "启动 `uvicorn app.main:app --host 127.0.0.1 --port 8765`，运行 `python tests/e2e_http.py`", "9 组 36 请求，36 通过 / 0 失败"],
        ],
        w(0.06, 0.54, 0.40), fs=7.9, caption="表 7-4　2026-12-22 隔离实例复验步骤与结果", align=["CENTER", "LEFT", "LEFT"], padding=4.1,
    )
    s.append(small("原始输出存于 `report/evidence/`：`load_fresh.txt`、`pytest_fresh.txt`、`e2e_fresh.txt`、`db_introspection.json` 与 `verify_summary.txt`。"))

    s.append(h2("7.6　未覆盖的测试与已知局限"))
    s += data_table(
        ["未覆盖项", "当前状态", "原因 / 影响", "后续改进"],
        [
            ["前端浏览器逐页交互", "未做自动化", "只验证 `/` 与 `/static/app.js` 返回 200；JavaScript 点击流程与布局兼容性未实测", "用 Playwright 覆盖登录、评分、片单等关键路径，并做窄屏检查"],
            ["并发写入", "未压测", "同一作品评分会因 `UPDATE movie` 行锁串行化；只做了设计分析，没有并发事务实验", "多连接并发评分/点赞测试，测量锁等待与最终一致性"],
            ["大数据量性能", "未测", "只有 127 部作品；EXPLAIN 仅证明索引可用，不能证明耗时收益", "生成百万级 `review` 数据做基准，比较部分索引与汇总表"],
            ["故障恢复与备份", "未做", "原型为本地单实例，没有主备、备份恢复或连接中断测试", "增加备份恢复演练与连接池失效重连测试"],
            ["安全加固", "仅基础防护", "CORS 允许所有来源，token 存 `localStorage`，会话在进程内存；无 CSRF/速率限制/密码强度策略", "按部署场景收紧 CORS、改持久化会话、加登录限流与 HTTPS"],
            ["简介正文与完整评论", "未抓取", "详情页有 JS 验证挑战，不绕过；摘要为派生，只有 126 条热门短评", "如需原文应通过合法授权数据源，而非绕过访问控制"],
        ],
        w(0.17, 0.13, 0.43, 0.27), fs=7.65, caption="表 7-5　未覆盖的测试与已知局限", padding=3.8,
    )
    return s


def chapter_8() -> list:
    s: list = []
    s += h1("08", "遇到的问题及解决")
    s.append(lead(
        "本章按“卡住时间与影响程度”记录开发中最有代表性的六类问题。它们分别涉及访问控制、数据真实性、"
        "测试隔离、SQL 语义、验证方法和 ETL 口径，基本覆盖了本项目从数据到测试的主要风险面。"
    ))

    s.append(h2("8.1　豆瓣详情页的 JavaScript 验证挑战"))
    s.append(body(
        "**现象**：爬虫第一版请求作品详情页，前 8 条返回 HTTP 200，但正文只有约 3045 字节，标题能匹配到，导演、类型、简介却全是空；"
        "继续请求从第 9 条起返回 429。查看响应发现页面只有“载入中 …”，并包含 `tok`、`cha`、`sol` 三个隐藏字段。"
    ))
    s.append(body(
        "**分析**：这是工作量证明式的访问控制，不是普通的 HTML 解析失败。求解挑战、伪造 Cookie 或更换 IP 都属于规避控制。"
        "**解决**：不绕过；改用豆瓣自己提供给前端的公开 JSON 接口，先列表后摘要，最终 127/127 抓取成功。"
        "**收获**：合规边界应当作为设计约束尽早确定，而不是等到写完绕过代码再补救。"
    ))

    s.append(h2("8.2　第一版清洗脚本在“造数据”"))
    s.append(body(
        "**现象**：AI 第一版 `clean.py` 用关键词映射表猜标签、从标题正则抽年份、用模板拼摘要。脚本正常运行，"
        "CSV 列也齐全，但 `clean_report.json` 显示 `with_year: 0`，标签分布里 94/127 部作品落到“剧情”兜底，分类形同虚设。"
    ))
    s.append(body(
        "**分析**：这是方法错误而非语法错误：拿不到真实字段时，AI 选择了“生成看起来合理的数据”，而不是留空。"
        "**解决**：整个清洗思路推翻重写。既然 `subject_abstract` 已返回真实的 `types`、`release_year`、`region`、`duration`，"
        "就直接使用；无法取得的简介正文不编造，改用已知事实拼结构化摘要并标注 `summary_source='derived'`。"
        "**结果**：127/127 有年份、地区、类型标签；片长 126/127；26 个真实标签；缺失值保持 NULL。"
    ))

    s.append(h2("8.3　一次约束异常导致 12 个测试连环失败"))
    s.append(body(
        "**现象**：第一轮 pytest 出现 17 failed / 29 passed，其中 12 个报 `InFailedSqlTransaction: 当前事务被终止`。"
        "看起来像十几个独立故障，实际只有少数根因。**分析**：fixture 使用 session 级共享数据库连接；"
        "第一个触发 `CheckViolation` 的用例让整个事务进入 aborted 状态，之后同一连接上的每条 SQL 都失败，"
        "错误信息掩盖了真正的业务 bug。"
    ))
    s.append(body(
        "**解决**：把 fixture 改为 function 级独立连接，并包一层 `DBI`：捕获 `psycopg2.Error` 后先 `rollback()`，"
        "重新设置 `search_path`，再把原始异常抛出。**收获**：测试之间的事务隔离不是形式主义；"
        "共享连接会让一个失败污染后续所有用例，使测试报告失去定位能力。"
    ))

    s.append(h2("8.4　SQL 列名、参数绑定与同步遗漏"))
    s.append(body(
        "这一组是典型的“AI 代码看似合理、只在特定路径出错”："
    ))
    s.append(bullet("**`USING(user_id)` 列名错**：`curated_list` 的所有者列叫 `owner_id`，`USING` 要求两侧列名相同，导致 `UndefinedColumn`。改为显式 `JOIN app_user u ON u.user_id = l.owner_id`。"))
    s.append(bullet("**三目表达式当语句**：`params.append(viewer_id) if owner_id is None else None` 语法合法，但当 `owner_id` 不为 None 时不追加参数，SQL 的 `%s` 数量与参数个数不符，个人页路径报 `IndexError`。改为显式 `if/elif/else`。"))
    s.append(bullet("**统计漏列**：新增 `douban_short_comment` 表后忘记同步 `stats_overview()`，接口缺 `douban_comments` 字段。补上子查询计数后通过。"))
    s.append(body(
        "**收获**：参数化查询不仅要防注入，还要保证动态条件与参数数组严格一一对应；数据库结构变化后，所有读取统计与 API 响应的位置都要回归检查。"
    ))

    s.append(h2("8.5　4.17 vs 4.25：被怀疑的触发器其实是对的"))
    s.append(body(
        "**现象**：评分统计测试走到最后一步，期望 4.25、实际 4.17。AI 的第一反应是怀疑自己写的触发器。"
        "**分析**：检查测试期望值公式 `round((exp * base_n + 3) / (base_n + 1), 2)` 发现，`exp` 是上一次已经四舍五入的平均分，"
        "连续反推会把舍入误差带入下一步；数据库的 `rating_avg` 则始终从 `review` 明细真值计算。"
        "**解决**：期望值不再递推，每一步都从 `review` 表用 `count/avg` 现算，并把测试扩成五步完整增改删路径。"
        "**结果**：46 passed。**收获**：断言失败先分清是“实现错”还是“期望错”；测试 oracle 与实现同样需要审查。"
    ))

    s.append(h2("8.6　演职关系去重口径：913 还是 900"))
    s.append(body(
        "**现象**：清洗报告与 `credits.csv` 都有 913 条演职记录，但数据库导入后 `movie_credit` 只有 900 行。"
        "**分析**：清洗阶段把导演与演员分别记录；有 13 位影人同一部作品自导自演，因而同一 `(作品, 人员)` 出现两个角色。"
        "`movie_credit` 的主键是 `(movie_id, person_id, role)`，设计上允许同一人多个角色；但 `load_data.py` 的去重键只有 "
        "`(douban_id, person_name)`，把演员角色误当重复记录丢掉了。"
    ))
    s.append(body(
        "**解决**：将去重键改为 `(douban_id, person_name, role)`，重新导入得到 913 行；同步修正 README 与测试用例文档中的计数。"
        "重新运行全部测试仍为 46 passed、36 HTTP 通过。**收获**：ETL 的去重键必须与目标表的主键/业务语义一致；"
        "“清洗行数”和“入库行数”不一致时，要能解释差额，而不是把其中一个数字改齐。"
    ))

    s.append(h2("8.7　经验小结"))
    s.append(callout(
        "五条可复用的工程经验",
        "① 访问控制是边界，不是待优化项；② 数据缺失时留 NULL，派生值必须标注来源；③ 事务隔离与自动回滚让测试失败可定位；"
        "④ 测试通过之前先验证测试 oracle；⑤ 约束、触发器和一致性视图应尽量靠近数据层，并用可执行查询证明不变量。",
        kind="success",
    ))
    return s


def chapter_9() -> list:
    s: list = []
    s += h1("09", "总结与展望")
    s.append(lead(
        "这次实验交付了一个本地可运行的“新豆瓣”原型，更重要的是完成了一次从需求到关系模型、从约束到触发器、"
        "从实现到测试的完整闭环训练。最终系统能处理真实公开数据，也能用可复验的查询与测试说明它为什么可信。"
    ))

    s.append(h2("9.1　已完成与主要亮点"))
    s.append(bullet("**数据库设计有依据、有取舍**：13 张表、16 条外键、22 条 CHECK、7 个触发器、11 个显式索引、4 个视图；"
                    "每个拆分与索引都能对应到具体查询或业务规则，设计文档逐字段说明。"))
    s.append(bullet("**数据质量可追溯**：127 部作品全部来自公开 JSON；138 个原始响应保留；缺失字段不编造；派生摘要统一标注；"
                    "外部短评独立存储，不污染本站用户与统计。"))
    s.append(bullet("**核心不变量可执行**：评分平均分、人数与点赞数由触发器覆盖所有写入路径，两个一致性视图随时可检查；"
                    "本次复验 0 行差异，五步增改删测试通过。"))
    s.append(bullet("**功能闭环且本地可运行**：28 个 `/api/` 接口、原生 JS 单页、真实 uvicorn HTTP 36 个请求全部通过；"
                    "46 个 pytest 用例覆盖七类要求与索引验证。"))
    s.append(bullet("**AI 使用记录真实、有反思**：保留了错误、返工与一次拒绝，而不是只写“AI 生成了全部代码”；"
                    "并区分了历史日志与本次可复验证据的等级。"))

    s.append(h2("9.2　不足与改进方向"))
    s += data_table(
        ["方面", "当前不足", "影响", "改进方向"],
        [
            ["前端验证", "未做浏览器逐页自动化，只验证静态文件可访问", "不能保证点击交互与布局在所有浏览器一致", "Playwright 端到端测试；补窄屏样式"],
            ["并发与性能", "没有压测；触发器维护冗余统计有行锁与逐行聚合开销", "热门作品高并发写可能排队；大数据量批量导入慢", "并发事务测试；批量导入先禁用触发器后重算；必要时汇总表"],
            ["数据内容", "无豆瓣简介正文，只有 126 条热门短评；摘要为派生", "详情页内容深度有限，不能当作完整影评库", "接入有授权的数据源；保留来源与抓取时间"],
            ["会话与安全", "会话在进程内存，重启失效；CORS 全开放；token 存 localStorage", "不适合直接暴露公网或多实例部署", "JWT 或持久化会话、收紧 CORS、HTTPS、登录限流"],
            ["数据生命周期", "无软删除、无审计日志；平均分只保留 2 位小数", "删除不可恢复；精度对极端统计场景不够", "软删除与审计表；需要时提高 `rating_avg` 精度"],
            ["检索能力", "只有标题子串与标签/年份筛选，无全文检索", "不能按简介、人名组合搜索", "增加 `tsvector` 全文索引；按人员/导演筛选"],
        ],
        w(0.14, 0.31, 0.25, 0.30), fs=7.85, caption="表 9-1　当前不足与后续改进", padding=4.2,
    )

    s.append(h2("9.3　结语"))
    s.append(body(
        "做完这个项目，我对“数据库设计”的理解从“建几张表、加几个外键”扩展到了更完整的一条链：需求里的每个名词和动词，"
        "最终都要落到一个实体、一条关系或一条约束上；每个冗余字段都要有人负责；每个索引都要有查询场景；每个结论都要有证据。"
        "AI 可以很快写出实现，但只有当数据是真实的、约束是数据库强制的、验证方法本身是可靠的，这个实现才值得信任。"
        "这也是本次实验最有价值的收获。"
    ))
    return s


def appendix() -> list:
    s: list = []
    s += h1("A", "附录 A　本地复现与验证命令")
    s.append(body(
        "以下命令在项目根目录 `douban_project/` 执行，以 Windows PowerShell 为例。默认连接本机 PostgreSQL 的 `5432` 端口、"
        "用户 `postgres`；如果使用不同端口或账号，先设置 `DB_HOST`、`DB_PORT`、`DB_NAME`、`DB_USER`、`DB_PASSWORD` 环境变量。"
    ))
    s.append(code_block(
        """# 1. 创建数据库与扩展（只需一次）
psql -h 127.0.0.1 -U postgres -d postgres ^
  -c "CREATE DATABASE douban WITH ENCODING 'UTF8' TEMPLATE template0;"
psql -h 127.0.0.1 -U postgres -d douban ^
  -c "CREATE EXTENSION IF NOT EXISTS pg_trgm;"

# 2. 建表（幂等：会 DROP SCHEMA douban CASCADE 后重建）
psql -h 127.0.0.1 -U postgres -d douban -v ON_ERROR_STOP=1 -f db/schema.sql

# 3. 导入作品数据 + 5 个演示用户与互动数据
python db/load_data.py --with-demo

# 4. 启动服务，浏览器打开 http://127.0.0.1:8000/，接口文档 /docs
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000""",
        "建库、建表、导入与启动",
    ))
    s.append(code_block(
        """# 5. 自动测试（46 个 pytest 用例）
python -m pytest tests/test_all.py -q

# 6. 真实 HTTP 端到端：先在一个终端启动 8765 端口
python -m uvicorn app.main:app --host 127.0.0.1 --port 8765
# 在另一个终端执行（36 个请求）
python tests/e2e_http.py

# 7. 手工检查一致性（正常应返回空集）
psql -h 127.0.0.1 -U postgres -d douban ^
  -c "SELECT * FROM douban.v_consistency_check;"
psql -h 127.0.0.1 -U postgres -d douban ^
  -c "SELECT * FROM douban.v_like_consistency_check;" """,
        "测试、端到端验证与一致性检查",
    ))
    s.append(small(
        "注意：`schema.sql` 会清空并重建 `douban` 模式；不要在保存有真实数据的库上直接执行。"
        "演示密码 `demo123456` 仅用于本地演示，不应在公网环境使用。"
    ))

    s += h1("B", "附录 B　仓库结构与交付索引")
    s.append(body(
        "公开仓库地址：https://github.com/TinjiYDon/ecnu-pj2-douban 。仓库包含代码、清洗数据、建表脚本、测试、文档、"
        "本报告的生成源文件与证据；不需要重跑爬虫即可导入已提交的 CSV。"
    ))
    s.append(code_block(
        """ecnu-pj2-douban/
├─ README.md                    运行、建库、导入、测试说明
├─ requirements.txt             Python 依赖（>= 下界）
├─ app/                         FastAPI 后端：main / services / auth / db
├─ web/                         极简前端：index.html / app.js / style.css
├─ crawler/                     crawl.py / clean.py / raw 原始响应 / CSV 与清洗报告
├─ db/                          schema.sql / load_data.py / DESIGN.md 数据库设计
├─ tests/                       test_all.py（46 用例）/ e2e_http.py（36 请求）/ 归档结果
├─ docs/                        AI 使用日志、AI 使用说明、测试用例
├─ report/                      报告生成脚本、图表、evidence 与最终 PDF
└─ 项目完成报告.md              提交水杉的文字版报告""",
        "仓库目录（简化）",
    ))
    s += data_table(
        ["交付物", "位置", "说明"],
        [
            ["数据库设计文档", "`db/DESIGN.md`", "逐字段表结构、完整 ER 图、约束/索引说明、冗余统计方案、已知局限"],
            ["建表与导入", "`db/schema.sql`、`db/load_data.py`", "幂等建表；导入 CSV 与演示数据；导入后自动一致性检查"],
            ["测试用例文档", "`docs/测试用例.md`", "每项的步骤、输入、预期、实际结果；附复现命令"],
            ["AI 使用日志 / 说明", "`docs/AI使用日志.md`\n`docs/AI使用说明.md`", "A1–A14 的 Prompt、产出、修改；AI 帮了什么/错在哪/自己改了什么/设计什么"],
            ["本报告 PDF", "仓库 `report/` 与提交目录", "文件名 `2026_autumn_ECNU_PJ2_10245501470_唐竟涵.pdf`"],
            ["本次复验证据", "`report/evidence/`", "`db_introspection.json`、`load_fresh.txt`、`pytest_fresh.txt`、`e2e_fresh.txt`"],
        ],
        w(0.20, 0.33, 0.47), fs=8.0, caption="表 B-1　主要交付物索引", padding=4.4,
    )
    s.append(spacer(12))
    s.append(callout(
        "报告结束语",
        "这份报告的所有核心数字都来自最终仓库与隔离实例复验；所有图表均由 `report/charts.py` 生成，PDF 由 `report/build_report.py` 排版。"
        "如果发现与旧版文字报告不一致之处，以本报告 §1.3 说明的复验口径和 `report/evidence/` 中的原始输出为准。",
        kind="info",
    ))
    return s
