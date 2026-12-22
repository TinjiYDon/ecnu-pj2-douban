# 新豆瓣 —— 基于 PostgreSQL 的影音评分与兴趣社区

当代数据管理系统 第二次大作业
唐竟涵 / 10245501470

> GitHub 仓库：<https://github.com/TinjiYDon/ecnu-pj2-douban>

一个简化版"豆瓣"：浏览检索作品、注册登录、评分写短评、创建片单、点赞、关注与动态。
**所有业务数据存 PostgreSQL**，无其他数据库。前端极简（不考察美观）。

---

## 目录结构

```
douban_project/
├─ README.md                    ← 本文件
├─ requirements.txt
├─ app/                         后端（FastAPI）
│  ├─ main.py                   路由、请求校验、错误处理
│  ├─ services.py               业务逻辑与全部 SQL
│  ├─ auth.py                   注册/登录/PBKDF2 口令哈希
│  └─ db.py                     连接池、事务上下文、通用查询
├─ web/                         极简前端（原生 JS，无构建）
│  ├─ index.html
│  ├─ app.js
│  └─ style.css
├─ crawler/                     爬虫与清洗
│  ├─ crawl.py                  抓豆瓣公开 JSON 接口
│  ├─ clean.py                  清洗 → CSV
│  ├─ raw/                      原始响应（溯源用）
│  └─ *.csv / clean_report.json 清洗产物
├─ db/
│  ├─ schema.sql                建表脚本（13 表 + 7 触发器 + 11 索引 + 4 视图）
│  ├─ load_data.py              数据导入（含演示数据）
│  └─ DESIGN.md                 ★ 数据库设计文档
├─ tests/
│  ├─ test_all.py               46 个 pytest 用例
│  ├─ e2e_http.py               36 个真实 HTTP 请求
│  ├─ test_result.txt           测试结果存档
│  └─ e2e_http_result.txt
├─ docs/
│  ├─ AI使用日志.md             ★ 5.1 要求
│  ├─ AI使用说明.md             ★ 5.2 要求
│  └─ 测试用例.md               ★ 测试步骤/输入/预期/实际
├─ report/                      实验报告生成源文件、图表、复验证据与最终 PDF
└─ 项目完成报告.md              ★ 提交水杉的报告
```

---

## 环境要求

| 组件 | 版本（实测） |
|---|---|
| PostgreSQL | 16.14 |
| Python | 3.12.10 |
| FastAPI | 0.133.1 |
| uvicorn | 0.41.0 |
| psycopg2 | 2.9.13 |

---

## 一、建库

```powershell
# 创建数据库（UTF8）
psql -h 127.0.0.1 -U postgres -d postgres `
  -c "CREATE DATABASE douban WITH ENCODING 'UTF8' TEMPLATE template0"

# 启用 pg_trgm（作品名模糊搜索要用，只需一次）
psql -h 127.0.0.1 -U postgres -d douban `
  -c "CREATE EXTENSION IF NOT EXISTS pg_trgm"
```

> 如果 `psql` 不在 PATH 里，用全路径
> `"C:\Program Files\PostgreSQL\16\bin\psql.exe"`，并先设 `$env:PGPASSWORD="postgres"`。

---

## 二、建表

```powershell
psql -h 127.0.0.1 -U postgres -d douban -v ON_ERROR_STOP=1 -f db/schema.sql
```

执行后应看到约 45 行 `CREATE ...`，最后是 4 个视图。
首次执行会打印一句 `注意: 模式 "douban" 不存在`——这是 `DROP SCHEMA IF EXISTS` 的正常提示，不是错误。

**schema.sql 是幂等的**：它先 `DROP SCHEMA douban CASCADE` 再重建，可反复执行。
⚠ 重复执行会清空数据。

---

## 三、导入示例数据

```powershell
# 只导作品数据
python db/load_data.py

# 同时生成 5 个演示用户 + 评分/点赞/关注/片单
python db/load_data.py --with-demo
```

预期输出：

```
  movie        : 127 行
  tag          : 26 行
  movie_tag    : 316 行
  person       : 693 行
  movie_credit : 913 行
  douban_short_comment : 126 行
  app_user : 5 行（密码统一 demo123456）
  ...
  冗余字段一致性检查：movie 不一致 0 行，review.like_count 不一致 0 行 ✔ 通过
```

数据来自 `crawler/*.csv`（已随仓库提交，**无需重跑爬虫**）。
如需重新抓取，见 §七。

---

## 四、启动

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

浏览器打开 <http://127.0.0.1:8000/>

接口文档（FastAPI 自动生成）：<http://127.0.0.1:8000/docs>

### 演示账号

| 用户名 | 密码 | 说明 |
|---|---|---|
| alice | demo123456 | 有 5 条评分、1 个公开片单 |
| bob | demo123456 | 有私密片单（验证权限） |
| carol / dave / erin | demo123456 | 用于关注/动态演示 |

---

## 五、数据库连接配置

默认连接 `127.0.0.1:5432/douban`，用户 `postgres`，密码 `postgres`。
用环境变量覆盖：

```powershell
$env:DB_HOST="127.0.0.1"; $env:DB_PORT="5432"
$env:DB_NAME="douban"; $env:DB_USER="postgres"; $env:DB_PASSWORD="postgres"
```

`app/db.py`、`db/load_data.py`、`tests/test_all.py` 三处读同一组变量。

---

## 六、运行测试

```powershell
# 单元/接口测试（46 个）
python -m pytest tests/test_all.py -v

# 真实 HTTP 端到端（需先启动服务，端口 8765）
python -m uvicorn app.main:app --host 127.0.0.1 --port 8765     # 另开一个终端
python tests/e2e_http.py
```

实测结果：**46 passed** + **36 passed / 0 failed**。
存档见 `tests/test_result.txt` 与 `tests/e2e_http_result.txt`。

---

## 七、重新抓取数据（可选）

```powershell
cd crawler
python crawl.py     # 约 5 分钟（127 条 × 2 秒间隔）
python clean.py     # 生成 CSV
cd ..
python db/load_data.py --with-demo
```

**抓取策略说明**：只抓豆瓣官方公开 JSON 接口（`j/search_tags`、`j/new_search_subjects`、`j/subject_abstract`），
每条间隔 2 秒。详情页有 JS 验证挑战，**本项目不绕过**，详见 `crawler/crawl.py` 文件头。

---

## 八、常见问题

| 现象 | 原因 | 处理 |
|---|---|---|
| `ModuleNotFoundError: psycopg2` | 未装依赖 | `pip install -r requirements.txt` |
| `psycopg2.OperationalError: 数据库 "douban" 不存在` | 未建库 | 执行 §一 |
| `/api/health` 报 `schema: public` | 连接没切模式 | 服务端已强制 `search_path`，检查是否用了旧的连接 |
| 前端一直"加载中…" | 后端未启动或端口不对 | 打开 `/api/health` 确认 |
| 作品名搜索很慢 | 没装 `pg_trgm` | `CREATE EXTENSION pg_trgm` 后重建索引 |
| 私密片单返回 403 | 正常行为 | 只有主人可见 |
| `KeyError: 'PR(>F)'` 之类 | — | 与本项目无关，属另一门实验 |

---

## 九、接口速查

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查（含数据库版本） |
| GET | `/api/stats` | 各表行数 |
| POST | `/api/register` | 注册（返回 token） |
| POST | `/api/login` | 登录 |
| POST | `/api/logout` | 退出 |
| GET | `/api/me` | 我的完整记录 |
| GET | `/api/users/{id}` | 某用户主页 |
| GET | `/api/movies` | 列表：`q` 关键词 / `tag` 标签 / `year` / `sort` / `limit` / `offset` |
| GET | `/api/movies/{id}` | 详情：标签、星级分布、演职人员、全部短评 |
| GET | `/api/tags` | 标签及作品数 |
| GET | `/api/ranking` | 高分榜 |
| POST | `/api/movies/{id}/status` | 标记想看/在看/看过 |
| PUT | `/api/movies/{id}/review` | 发表或修改评分短评 |
| DELETE | `/api/reviews/{id}` | 删除自己的短评 |
| GET | `/api/reviews` | 短评列表（`movie_id` / `user_id`） |
| POST/DELETE | `/api/reviews/{id}/like` | 点赞 / 取消 |
| POST | `/api/lists` | 创建片单 |
| GET | `/api/lists` | 片单列表 |
| GET | `/api/lists/{id}` | 片单详情 |
| POST | `/api/lists/{id}/items` | 加作品（带推荐语） |
| DELETE | `/api/lists/{id}/items/{movie_id}` | 移除作品 |
| DELETE | `/api/lists/{id}` | 删除片单 |
| POST/DELETE | `/api/users/{id}/follow` | 关注 / 取消 |
| GET | `/api/users/{id}/following` | 关注列表 |
| GET | `/api/users/{id}/followers` | 粉丝列表 |
| GET | `/api/feed` | 我关注的人的动态 |

**认证方式**：请求头 `X-Token: <token>`（也支持 `Authorization: Bearer <token>` 或 `?token=`）。

**错误格式**：`{"error": {"code": "ALREADY_LIKED", "message": "你已经点过赞了"}}`，
HTTP 状态码 400/401/403/404/409/422/500 与语义对应。
