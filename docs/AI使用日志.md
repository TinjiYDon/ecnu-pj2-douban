# AI 使用日志（作业 5.1）

> 要求记录：用了什么工具 / 用了什么提示词 / 得到了什么 / 是否修改、改了什么。
> **本日志如实记录，包括失败与返工。** 编号 A1…A14 按时间顺序。

## 使用工具

| 工具 | 用途 |
|---|---|
| DeepSeek Harness（DSH）+ ecnu-max 模型 | 爬虫、清洗、后端、前端、测试、文档 |
| 无其他（未用 Cursor / Copilot / ChatGPT） | — |

**使用方式**：人在一开始给出整体任务（"按作业 PDF 完成豆瓣系统"），
AI 自主分阶段执行并在每个阶段给出可验证证据（脚本输出、测试结果、SQL 查询）。
每个"AI 做错了"的条目都是**实际发生过的**，不是预设。

---

## A1　爬虫第一版：直接抓详情页

- **Prompt**：`请写一个爬虫，从豆瓣抓取少量电影条目作为示例数据，要有名称、年代、导演、标签、简介、评分、部分短评`
- **AI 产出**：`crawler/crawl.py` v1 —— 请求 `https://movie.douban.com/subject/<id>/` 详情页，用正则解析 `<span property="v:itemreviewed">`、`<div id="info">`、`<span property="v:summary">`。
- **实际结果**：**失败**。
  - 前 8 条返回 HTTP 200 但内容只有 3045 字节，`title` 抓到了但导演/类型/简介全是 `None`；
  - 第 9 条起返回 **429**（限流）。
  - 打开抓到的 HTML，发现是一个"载入中 ..."页面，内含 `tok` / `cha` / `sol` 三个隐藏字段，是 JS 工作量证明验证挑战。
- **修改**：**放弃了这条路线**，没有让 AI 去写绕过挑战的代码。
  理由：这类挑战是网站明确的访问控制措施，求解 PoW / 伪造 Cookie / 换 IP 属于规避访问控制，不合适。
- **记录**：这个决定写进了 `crawl.py` 文件头的注释，也写进 §A2。

---

## A2　改用公开 JSON 接口

- **Prompt**：`详情页有验证挑战，不要绕过。改用豆瓣自己暴露给前端的公开 JSON 接口，只要能公开访问、不需要登录的。写清楚哪些字段能拿到、哪些拿不到，不要编造。`
- **AI 产出**：`crawl.py` v2，改用两个端点：
  - `https://movie.douban.com/j/search_tags?type=movie&source=index` —— 可搜索标签
  - `https://movie.douban.com/j/new_search_subjects?sort=S&range=0,10&start=0` —— 条目列表（含标题、评分、导演、主演、封面）
- **实际结果**：列表接口可用，8 次请求拿到 134 条、去重后 127 条字段完整记录。
  但**仍缺**：年份、类型、地区、片长、简介正文。
- **修改**：AI 主动指出"缺字段"，并建议下一步试探 `j/subject_abstract`。

---

## A3　发现 `j/subject_abstract` 接口

- **Prompt**：`试试 https://movie.douban.com/j/subject_abstract?subject_id=1292052 能不能返回年份和类型`
- **AI 产出**：探测脚本，返回：
  ```json
  {"r":0,"subject":{"title":"肖申克的救赎 The Shawshank Redemption (1994)",
   "release_year":"1994","types":["犯罪","剧情"],"region":"美国",
   "duration":"142分钟","episodes_count":"","is_tv":false,
   "short_comment":{"content":"恐惧让你沦为囚犯，希望让你重获自由。","author":"如小果"}}}
  ```
- **实际结果**：**成功**。这个接口把缺的字段全部补齐，还额外给了一条**真实的**热门短评。
- **修改**：AI 把这步加进 `crawl.py` 步骤 3，逐条请求 127 次（间隔 2 秒）。
  实测 **127 成功 / 0 失败**，耗时约 5 分钟。

---

## A4　清洗脚本第一版：用关键词表编标签

- **Prompt**：`把抓到的数据清洗成能入库的 CSV，补齐标签和摘要。`
- **AI 产出**：`clean.py` v1，做法是：
  1. 用一张**手写关键词映射表**（"老友记"→"美剧"、"千与千寻"→"动画"…）推导标签；
  2. 从标题末尾正则提取年份；
  3. 用"标题+导演+主演"拼一段摘要。
- **实际结果**：**质量不合格**。
  - 有年份 **0 条**（标题里基本不带年份，提取规则形同虚设）；
  - 标签分布：`剧情 94 / 美剧 16 / 动画 9 / 纪录片 6 / 犯罪 2 / 科幻 2 / 国产剧 1 / 韩剧 1` —— 94 条落到"剧情"兜底，等于没分类；
  - 摘要全是模板句，且**自称**"非豆瓣简介原文"。
- **修改**：**整个思路推翻**。既然 A3 已经拿到了真实的 `types` 字段，就不该用关键词猜。
  AI 重写 `clean.py`：标签直接用 `abstract.types`，年份用 `release_year`，地区用 `region`，片长解析 `duration`。
  实测结果变成：**有年份 127/127、有地区 127/127、有片长 126/127、26 种真实类型标签**。

> **这条是本项目最重要的一次纠偏**：AI 第一版在"数据不够"的情况下选择了**造**（关键词映射 + 模板摘要），
> 而这恰恰是作业最不能接受的做法。纠正后改为"抓得到就用真的，抓不到就留空"。

---

## A5　摘要字段怎么办

- **Prompt**：`豆瓣不给简介正文。summary 字段怎么处理？不要编造剧情。`
- **AI 产出**：三个方案对比后建议：`summary` 用**已知事实拼接**的结构化摘要，
  并新增 `summary_source` 字段标注 `douban / derived / none`。
- **实际结果**：采纳。所有 127 条 `summary_source = 'derived'`，
  内容形如：`《大明王朝1566》｜2007 年｜中国大陆｜剧情/历史/古装｜45 分钟｜导演 张黎｜主演 陈宝国、黄志忠…。本条目摘要由豆瓣公开字段自动拼接，非豆瓣简介原文。`
- **修改**：`schema.sql` 增加 `summary_source` 列 + `CHECK` 约束；前端详情页显示"来源标记"。

---

## A6　豆瓣短评该不该进 `review` 表

- **Prompt**：`抓到 126 条豆瓣用户写的短评，直接插进 review 表行不行？`
- **AI 产出**：**指出不行**。理由：
  `review.user_id` 指向 `app_user`，而豆瓣用户不在本站用户表；若为了外键把豆瓣用户塞进 `app_user`，
  会污染"本站用户"实体（不能登录、无密码），也让 `stats` 的注册用户数变假。
  建议单开 `douban_short_comment` 表。
- **实际结果**：采纳。`schema.sql` 新增该表；`load_data.py` 单独导入 126 行。
- **修改**：无（这次 AI 的判断是对的，直接采用）。

---

## A7　建表脚本

- **Prompt**：`写 PostgreSQL 建表脚本。要 12 张表，覆盖用户、作品、标签、演职人员、评分、状态、点赞、片单、关注。评分 1~5，同一用户同一作品只能一条，同一短评只能赞一次，不能关注自己。平均分和评分人数用冗余字段并保证同步。`
- **AI 产出**：`db/schema.sql` 初版。
- **AI 做错的地方（我去找出来的）**：
  - 第 11 行写成了 `movie_id BIGGENERATED_PLACEHOLDER,` —— **明显的生成残留**，脚本完全跑不起来。
- **修改**：改成 `BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY`。
- **后续独立发现的问题**（见 A10、A12）：`USING (user_id)` 用在 `curated_list` 上是错的，
  因为该表的外键列叫 `owner_id` 不叫 `user_id`。

---

## A8　数据导入脚本

- **Prompt**：`写导入脚本，从 CSV 灌进 PostgreSQL，要幂等。顺便生成几个演示用户和评分点赞关注片单。`
- **AI 产出**：`db/load_data.py`。
- **AI 做错的地方**：留了一段**死代码**——
  ```python
  def gen_demo(cur):
      raise NotImplementedError
  def _gen_demo(cur, id_map):
      pass
  def gen_demo(cur, id_map):   # noqa: F811
      ...
  ```
  三个同名/近名函数，前两个是占位，第三个才是真的。虽然因为定义顺序在最后能跑通，但这是脏代码。
- **修改**：删掉前两个，只留一个 `gen_demo(cur, id_map)`。
- **实际结果**：导入成功，13 张表全部有数，一致性检查 ✔ 通过。

---

## A9　后端 API

- **Prompt**：`用 FastAPI 写后端，覆盖注册登录、作品列表搜索筛选、详情、评分短评增改删、点赞、片单、关注与动态、个人页。错误统一返回 {"error":{"code","message"}}。`
- **AI 产出**：`app/main.py`、`app/services.py`、`app/auth.py`、`app/db.py`。
- **实际结果**：`/api/health`、`/api/stats`、`/api/movies`、`/api/tags`、`/api/ranking` 首次冒烟即通过。
- **修改**：无（这一轮质量较好）。

---

## A10　测试套件第一轮：17 个失败

- **Prompt**：`按作业第六部分写 pytest 测试，覆盖示例数据导入、注册登录、搜索筛选、评分短评、数据库约束、评分统计、社区互动`
- **AI 产出**：`tests/test_all.py`，46 个用例。
- **实际结果**：**17 failed / 29 passed**。逐个定位后分四类：

  | # | 现象 | 根因 | 属于 |
  |---|---|---|---|
  | 1 | `KeyError: 'douban_comments'` | `stats_overview()` 的 SQL 漏了这一列（A6 加了表但没加进统计） | **AI 代码 bug** |
  | 2 | `IndexError: list index out of range` | `list_lists()` 里 `params.append(viewer_id) if owner_id is None else None` —— 把**列表推导式**写进了 `if/else` 表达式位置，条件为假时参数没加，SQL 占位符与参数数量不符 | **AI 代码 bug** |
  | 3 | 12 个 `InFailedSqlTransaction` | **测试代码 bug**：session 级共享连接，一次 `CheckViolation` 让事务进入 aborted 状态，后面全挂 | **AI 测试 bug** |
  | 4 | `UndefinedColumn: USING 子句中指定的字段 "user_id" 在左边的表中不存在` | `curated_list` 的外键列是 `owner_id`，AI 却写 `JOIN app_user u USING (user_id)` | **AI SQL bug** |

- **修改**：
  1. `stats_overview` 补 `douban_comments` 列；
  2. `list_lists` 重写条件拼接，不再用表达式 hack：
     ```python
     conds, params = [], []
     if owner_id is not None: conds.append("l.owner_id = %s"); params.append(owner_id)
     if viewer_id is None:    conds.append("l.is_public")
     else:                    conds.append("(l.is_public OR l.owner_id = %s)"); params.append(viewer_id)
     ```
  3. 测试 fixture 改成 function 级独立连接 + `DBI` 包装类（出错自动 rollback）；
  4. 两处 `USING (user_id)` 改成 `JOIN app_user u ON u.user_id = l.owner_id`。

- **第二轮结果**：**5 failed / 41 passed**。
- **剩余 5 个**：其中 4 个由 #4 那处 SQL 引起（改完 #4 应该消失）；
  第 5 个是 `assert 4.17 == 4.25`。

---

## A11　`4.17 vs 4.25`：谁错了

- **现象**：评分统计测试最后一步对不上。
- **AI 判断**：先怀疑**自己写的触发器**错了。
- **排查**：把测试的期望值公式写出来看——
  ```python
  exp4 = round((exp * base_n + 3) / (base_n + 1), 2)
  ```
  其中 `exp` 是**上一次已经 round 过**的平均分。
  连续用四舍五入后的值反推，误差会累积。而数据库里 `rating_avg` 一直是从 `review` 表**真值**算的。
- **结论**：**是测试写错了，不是触发器错了**。
- **修改**：期望值一律从 `review` 表用 SQL 现算（`round(avg(rating),2)`），不再拿上一次结果递推：
  ```python
  def _truth(self, conn, mid):
      conn.execute("SELECT count(*)::int AS n, round(avg(rating)::numeric,2) AS avg_r FROM review WHERE movie_id=%s", (mid,))
      ...
  ```
  并把测试改成 5 步全路径：新增→新增→改分→删除→删除，**每一步都比"缓存值 vs 真值"**，最后断言回到基线。
- **最终**：**46 passed**。

> 这条值得单独记：AI 第一反应是怀疑自己的实现，但真正错的是它的**验证方法**。
> 如果当时直接去"修触发器"，会把正确的代码改坏。

---

## A12　真实 HTTP 端到端测试

- **Prompt**：`再写一个不依赖 TestClient 的测试，真的对 http://127.0.0.1:8765 发请求，证明本地真的能跑。`
- **AI 产出**：`tests/e2e_http.py`，9 组共 36 个请求。
- **实际结果**：**36 passed / 0 failed**，一次通过。
- **修改**：无。
- **意义**：`TestClient` 是进程内调用，不做真实 HTTP 编解码、不经过 uvicorn。
  这个脚本证明"启动 uvicorn 后外部能访问"，回应作业的"必须可运行"。

---

## A13　极简前端

- **Prompt**：`写一个极简前端，纯 HTML+JS，不要框架不要构建，能把后端所有功能点一遍就行。`
- **AI 产出**：`web/index.html`、`web/app.js`（约 560 行）、`web/style.css`。
  单页 + hash 式路由（`go('home')` / `go('movie', id)` / `go('user', id)`）。
- **实际结果**：`/` 返回 200（795 字节）、`/static/app.js` 返回 200（22,492 字节）。
- **修改**：无。
- **未验证的部分（如实说明）**：**没有在真实浏览器里逐页点击过**。
  已通过的是：静态文件能正常返回、API 全部可用。
  前端 JS 的交互逻辑（点击流程）**没有做浏览器自动化验证**。

---

## A14　文档

- **Prompt**：`写数据库设计文档，回答作业第四部分"须说明"的全部问题：为什么这样拆表、表间关系、约束和索引解决什么问题、平均分怎么同步。再写 README、AI 使用日志、AI 使用说明、测试用例、项目完成报告。`
- **AI 产出**：`db/DESIGN.md`、`README.md`、`docs/AI使用日志.md`、`docs/AI使用说明.md`、`docs/测试用例.md`、`项目完成报告.md`。
- **修改**：见 `docs/AI使用说明.md` §3（我自己改的部分）。

---

## 汇总统计

| 类别 | 数量 |
|---|---|
| 交互轮次（本日志记录的） | 14 |
| AI 产出后**被推翻重做**的 | 2（A4 清洗思路、A8 死代码） |
| AI 代码 bug | 4（A10 的 #1 #2 #4、A7 的占位符） |
| AI 测试代码 bug | 2（A10 的 #3、A11 的递推期望值） |
| AI 主动提出的正确判断 | 2（A6 短评分表、A5 summary_source） |
| AI 拒绝执行的操作 | 1（A1 绕过验证挑战） |
| 需要人兜底的 | 全部 bug 定位（AI 给的定位不全，逐个用报错栈反查） |

**净结论**：AI 能完成 80% 的机械工作量（写 SQL、写 CRUD、写测试骨架），
但**数据真实性、SQL 正确性、测试的可信度**这三块必须人来把关——
本项目的 6 个 bug 全部属于这三块。
