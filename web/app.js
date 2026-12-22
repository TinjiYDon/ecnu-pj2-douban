/* 新豆瓣极简前端
 * 设计原则：不做框架、不做构建，纯 DOM + fetch。
 * 目的只是"能把后端全部功能点一遍"，界面美观度不在考察范围。
 */

const API = "/api";
let TOKEN = localStorage.getItem("token") || "";
let ME = null;

// ---------------------------------------------------------------- 基础工具
function esc(s) {
  return String(s == null ? "" : s).replace(/[&<>"']/g,
    c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function toast(msg, kind) {
  const d = document.createElement("div");
  d.className = kind || "";
  d.textContent = msg;
  document.getElementById("toast").appendChild(d);
  setTimeout(() => d.remove(), 2600);
}

async function api(path, opts = {}) {
  const headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
  if (TOKEN) headers["X-Token"] = TOKEN;
  const r = await fetch(API + path, Object.assign({}, opts, { headers }));
  let body = null;
  try { body = await r.json(); } catch (e) { /* 204 等 */ }
  if (!r.ok) {
    const err = (body && body.error) || {};
    const e = new Error(err.message || ("HTTP " + r.status));
    e.code = err.code;
    e.status = r.status;
    throw e;
  }
  return body;
}

function fmtTime(s) {
  if (!s) return "";
  const d = new Date(s);
  const p = n => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

function stars(v) {
  if (v == null) return '<span class="meta">暂无评分</span>';
  const n = Math.round(Number(v));
  return `<span class="stars">${"★".repeat(n)}${"☆".repeat(5 - n)}</span> <span class="meta">${Number(v).toFixed(2)}</span>`;
}

const STATUS_TEXT = { wish: "想看", doing: "在看", done: "看过" };

// ---------------------------------------------------------------- 用户栏
function renderUserbar() {
  const el = document.getElementById("userbar");
  if (ME) {
    el.innerHTML = `<span>${esc(ME.nickname)}</span>
      <button onclick="logout()">退出</button>`;
  } else {
    el.innerHTML = `<button onclick="go('login')">登录</button>
      <button onclick="go('register')">注册</button>`;
  }
}

async function refreshMe() {
  if (!TOKEN) { ME = null; renderUserbar(); return; }
  try {
    ME = await api("/me");
  } catch (e) {
    ME = null; TOKEN = ""; localStorage.removeItem("token");
  }
  renderUserbar();
}

async function logout() {
  try { await api("/logout", { method: "POST" }); } catch (e) {}
  TOKEN = ""; ME = null; localStorage.removeItem("token");
  renderUserbar();
  go("home");
}

// ---------------------------------------------------------------- 路由
const routes = {};

function go(name, arg) {
  const f = routes[name] || routes.home;
  document.getElementById("app").innerHTML = '<div class="empty">加载中…</div>';
  f(arg).catch(e => {
    document.getElementById("app").innerHTML =
      `<div class="panel">出错了：${esc(e.message)}</div>`;
  });
}

// ---------------------------------------------------------------- 登录/注册
routes.login = async function () {
  document.getElementById("app").innerHTML = `
    <div class="panel narrow">
      <h2>登录</h2>
      <div class="row"><input id="u" type="text" placeholder="用户名" value="alice"></div>
      <div class="row"><input id="p" type="password" placeholder="密码" value="demo123456"></div>
      <div class="row"><button class="primary" onclick="doLogin()">登录</button>
        <span class="hint">演示账号 alice/bob/carol/dave/erin，密码 demo123456</span></div>
    </div>`;
  document.getElementById("p").addEventListener("keydown", e => {
    if (e.key === "Enter") doLogin();
  });
};

async function doLogin() {
  try {
    const r = await api("/login", {
      method: "POST",
      body: JSON.stringify({
        username: document.getElementById("u").value.trim(),
        password: document.getElementById("p").value,
      }),
    });
    TOKEN = r.token;
    localStorage.setItem("token", TOKEN);
    await refreshMe();
    toast("欢迎，" + r.nickname, "ok");
    go("home");
  } catch (e) { toast(e.message, "err"); }
}

routes.register = async function () {
  document.getElementById("app").innerHTML = `
    <div class="panel narrow">
      <h2>注册</h2>
      <div class="row"><input id="u" type="text" placeholder="用户名（字母数字下划线，3-30）"></div>
      <div class="row"><input id="n" type="text" placeholder="昵称"></div>
      <div class="row"><input id="p" type="password" placeholder="密码（至少 6 位）"></div>
      <div class="row"><input id="b" type="text" placeholder="一句话简介（可选）"></div>
      <div class="row"><button class="primary" onclick="doRegister()">注册并登录</button></div>
    </div>`;
};

async function doRegister() {
  try {
    const r = await api("/register", {
      method: "POST",
      body: JSON.stringify({
        username: document.getElementById("u").value.trim(),
        password: document.getElementById("p").value,
        nickname: document.getElementById("n").value.trim(),
        bio: document.getElementById("b").value.trim() || null,
      }),
    });
    TOKEN = r.token;
    localStorage.setItem("token", TOKEN);
    await refreshMe();
    toast("注册成功", "ok");
    go("home");
  } catch (e) { toast(e.message, "err"); }
}

// ---------------------------------------------------------------- 作品列表
let homeState = { q: "", tag: "", year: "", sort: "rating", offset: 0, limit: 24 };

routes.home = async function () {
  const s = homeState;
  const qs = new URLSearchParams({ sort: s.sort, limit: s.limit, offset: s.offset });
  if (s.q) qs.set("q", s.q);
  if (s.tag) qs.set("tag", s.tag);
  if (s.year) qs.set("year", s.year);
  const [data, tags] = await Promise.all([api("/movies?" + qs), api("/tags")]);

  const cards = data.items.map(m => `
    <div class="card">
      <h4><a href="#" onclick="go('movie',${m.movie_id});return false">${esc(m.title)}</a></h4>
      <div class="meta">${m.year || "—"} · ${esc(m.country || "")} · ${m.media_type === "tv" ? "剧集" : "电影"}</div>
      <div style="margin:4px 0">${stars(m.rating_avg)}
        <span class="meta">（${m.rating_count} 人）</span></div>
      <div>${m.tags.slice(0, 4).map(t =>
        `<span class="tag" onclick="filterTag('${esc(t)}')" style="cursor:pointer">${esc(t)}</span>`).join("")}</div>
    </div>`).join("") || '<div class="empty">没有符合条件的作品</div>';

  const pageNav = [];
  if (s.offset > 0) pageNav.push(`<button onclick="pageHome(-1)">上一页</button>`);
  if (s.offset + s.limit < data.total) pageNav.push(`<button onclick="pageHome(1)">下一页</button>`);

  document.getElementById("app").innerHTML = `
    <div class="panel">
      <div class="row">
        <input id="q" type="text" placeholder="按作品名搜索" value="${esc(s.q)}">
        <select id="tag"><option value="">全部标签</option>
          ${tags.map(t => `<option value="${esc(t.name)}" ${s.tag === t.name ? "selected" : ""}>
            ${esc(t.name)}（${t.movie_count}）</option>`).join("")}
        </select>
        <input id="year" type="text" placeholder="年份" style="width:80px" value="${esc(s.year)}">
        <select id="sort">
          <option value="rating" ${s.sort === "rating" ? "selected" : ""}>按评分</option>
          <option value="year" ${s.sort === "year" ? "selected" : ""}>按年份</option>
          <option value="title" ${s.sort === "title" ? "selected" : ""}>按名称</option>
        </select>
        <button class="primary" onclick="applyHome()">搜索</button>
        <button onclick="resetHome()">重置</button>
      </div>
      <div class="hint">共 ${data.total} 部作品，当前第 ${s.offset + 1}–${Math.min(s.offset + s.limit, data.total)} 条</div>
    </div>
    <div class="grid">${cards}</div>
    <div class="row" style="justify-content:center">${pageNav.join("")}</div>`;
};

function applyHome() {
  homeState.q = document.getElementById("q").value.trim();
  homeState.tag = document.getElementById("tag").value;
  homeState.year = document.getElementById("year").value.trim();
  homeState.sort = document.getElementById("sort").value;
  homeState.offset = 0;
  go("home");
}
function resetHome() { homeState = { q: "", tag: "", year: "", sort: "rating", offset: 0, limit: 24 }; go("home"); }
function filterTag(t) { homeState.tag = t; homeState.offset = 0; go("home"); }
function pageHome(d) {
  homeState.offset = Math.max(0, homeState.offset + d * homeState.limit);
  go("home");
}

// ---------------------------------------------------------------- 作品详情
routes.movie = async function (id) {
  const m = await api("/movies/" + id);
  const total = m.rating_count || 0;
  const dist = m.rating_distribution.map(d => {
    const pct = total ? (d.count / total * 100) : 0;
    return `<div class="bar"><span style="width:44px">${d.star} 星</span>
      <div class="fill" style="width:${pct}%"></div>
      <span class="meta">${d.count} 人</span></div>`;
  }).join("");

  const credits = Object.entries(m.credits)
    .filter(([, v]) => v.length)
    .map(([k, v]) => `<div><span class="meta">${{director:"导演",actor:"主演",writer:"编剧"}[k]}：</span>${v.map(esc).join("、")}</div>`)
    .join("") || '<div class="meta">无演职人员信息</div>';

  const reviews = m.reviews.map(r => reviewHtml(r, true)).join("") ||
    '<div class="empty">还没有短评</div>';

  const my = m.my_review;
  const mine = ME ? `
    <h3>我来评价</h3>
    <div class="row">
      <span>状态：</span>
      ${Object.entries(STATUS_TEXT).map(([k, v]) =>
        `<button onclick="setStatus(${m.movie_id},'${k}')"
          class="${m.my_status === k ? "primary" : ""}">${v}</button>`).join("")}
    </div>
    <div class="row">
      <span>评分：</span>
      <select id="rating">${[5, 4, 3, 2, 1].map(v =>
        `<option value="${v}" ${my && my.rating === v ? "selected" : ""}>${v} 星</option>`).join("")}</select>
    </div>
    <div class="row"><textarea id="content" placeholder="写点短评（可选，600 字以内）">${esc(my ? my.content || "" : "")}</textarea></div>
    <div class="row">
      <button class="primary" onclick="submitReview(${m.movie_id})">${my ? "更新我的评价" : "发表评价"}</button>
      ${my ? `<button class="danger" onclick="delReview(${my.review_id},${m.movie_id})">删除我的评价</button>` : ""}
      <span class="hint">同一作品只能评分一次，再次提交为修改</span>
    </div>
    <div class="row">
      <button onclick="addToListDialog(${m.movie_id})">加入我的片单</button>
    </div>` : `<div class="panel"><a href="#" onclick="go('login');return false">登录</a> 后可评分、写短评、加片单</div>`;

  document.getElementById("app").innerHTML = `
    <div class="crumb"><a href="#" onclick="go('home');return false">作品</a> / ${esc(m.title)}</div>
    <div class="panel">
      <h2>${esc(m.title)} ${m.original_title ? `<span class="meta">${esc(m.original_title)}</span>` : ""}</h2>
      <div class="meta">
        ${m.year || "—"} · ${esc(m.country || "—")} · ${m.duration_min ? m.duration_min + " 分钟" : "—"}
        · ${m.media_type === "tv" ? "剧集" : "电影"}
        ${m.douban_rating ? ` · 豆瓣 ${m.douban_rating}` : ""}
      </div>
      <div style="margin:8px 0">${m.tags.map(t => `<span class="tag">${esc(t)}</span>`).join("")}</div>
      <div style="margin:10px 0">
        <b>${m.rating_avg != null ? Number(m.rating_avg).toFixed(2) : "—"}</b>
        <span class="meta">（${total} 人评分）</span>
      </div>
      <div class="dist">${dist}</div>
      <h3>简介</h3>
      <div class="meta">${esc(m.summary || "暂无简介")}</div>
      <div class="hint">来源标记：${esc(m.summary_source)}</div>
      <h3>演职人员</h3>
      ${credits}
    </div>
    ${mine}
    <div class="panel">
      <h3 style="margin-top:0">全部短评（${m.reviews.length}）</h3>
      ${reviews}
    </div>`;
};

function reviewHtml(r, showMovie) {
  return `<div class="review">
    <div><span class="who" onclick="go('user',${r.user_id})" style="cursor:pointer">${esc(r.nickname)}</span>
      <span class="meta">@${esc(r.username)}</span>
      <span class="time">${fmtTime(r.created_at)}</span></div>
    ${showMovie ? "" : `<div class="meta">《${esc(r.movie_title)}》</div>`}
    <div>${stars(r.rating)}</div>
    <div class="body">${esc(r.content || "")}</div>
    <div class="acts">
      <button onclick="like(${r.review_id},this)">
        ${r.liked_by_me ? "已点赞" : "有用"}</button>
      <span class="meta">${r.like_count} 人觉得有用</span>
    </div>
  </div>`;
}

async function setStatus(mid, st) {
  try {
    await api(`/movies/${mid}/status`, { method: "POST", body: JSON.stringify({ status: st }) });
    toast("已标记为" + STATUS_TEXT[st], "ok");
    go("movie", mid);
  } catch (e) { toast(e.message, "err"); }
}

async function submitReview(mid) {
  try {
    const rating = Number(document.getElementById("rating").value);
    const content = document.getElementById("content").value.trim() || null;
    await api(`/movies/${mid}/review`, {
      method: "PUT", body: JSON.stringify({ rating, content }),
    });
    toast("已保存", "ok");
    go("movie", mid);
  } catch (e) { toast(e.message, "err"); }
}

async function delReview(rid, mid) {
  if (!confirm("确定删除这条评价？")) return;
  try {
    await api("/reviews/" + rid, { method: "DELETE" });
    toast("已删除", "ok");
    go("movie", mid);
  } catch (e) { toast(e.message, "err"); }
}

async function like(rid, btn) {
  if (!ME) { toast("请先登录", "err"); return; }
  try {
    const liked = btn.textContent.trim() === "已点赞";
    if (liked) {
      const r = await api("/reviews/" + rid + "/like", { method: "DELETE" });
      btn.textContent = "有用";
      btn.parentElement.querySelector(".meta").textContent = r.like_count + " 人觉得有用";
    } else {
      const r = await api("/reviews/" + rid + "/like", { method: "POST" });
      btn.textContent = "已点赞";
      btn.parentElement.querySelector(".meta").textContent = r.like_count + " 人觉得有用";
    }
  } catch (e) { toast(e.message, "err"); }
}

// ---------------------------------------------------------------- 片单
async function addToListDialog(mid) {
  try {
    const lists = await api("/lists?owner_id=" + ME.user_id);
    if (!lists.length) {
      const t = prompt("你还没有片单，输入新片单名称：");
      if (!t) return;
      const l = await api("/lists", { method: "POST", body: JSON.stringify({ title: t }) });
      await api(`/lists/${l.list_id}/items`, { method: "POST", body: JSON.stringify({ movie_id: mid }) });
      toast("已加入片单", "ok");
      return;
    }
    const names = lists.map((l, i) => `${i + 1}. ${l.title}`).join("\n");
    const pick = prompt("加入哪个片单？输入序号：\n" + names, "1");
    const idx = Number(pick) - 1;
    if (!(idx >= 0 && idx < lists.length)) return;
    const note = prompt("推荐语（可选）") || null;
    await api(`/lists/${lists[idx].list_id}/items`, {
      method: "POST", body: JSON.stringify({ movie_id: mid, note }),
    });
    toast("已加入片单", "ok");
  } catch (e) { toast(e.message, "err"); }
}

routes.lists = async function () {
  const lists = await api("/lists");
  const rows = lists.map(l => `
    <tr>
      <td><a href="#" onclick="go('list',${l.list_id});return false">${esc(l.title)}</a>
        ${l.is_public ? "" : '<span class="tag">私密</span>'}</td>
      <td>${esc(l.nickname)}</td>
      <td>${l.item_count}</td>
      <td class="meta">${fmtTime(l.created_at)}</td>
    </tr>`).join("") || '<tr><td colspan="4" class="empty">还没有片单</td></tr>';

  document.getElementById("app").innerHTML = `
    <div class="panel">
      <h2>片单广场</h2>
      <div class="row">
        <input id="lt" type="text" placeholder="新片单名称">
        <input id="ld" type="text" placeholder="简介（可选）">
        <button class="primary" onclick="createList()">创建片单</button>
        <span class="hint">私密片单只有自己可见</span>
      </div>
      <table><tr><th>名称</th><th>创建者</th><th>作品数</th><th>创建时间</th></tr>${rows}</table>
    </div>`;
};

async function createList() {
  if (!ME) { toast("请先登录", "err"); return; }
  const title = document.getElementById("lt").value.trim();
  if (!title) { toast("请填片单名称", "err"); return; }
  try {
    await api("/lists", {
      method: "POST",
      body: JSON.stringify({
        title, description: document.getElementById("ld").value.trim() || null,
      }),
    });
    toast("已创建", "ok");
    go("lists");
  } catch (e) { toast(e.message, "err"); }
}

routes.list = async function (id) {
  const l = await api("/lists/" + id);
  const mine = ME && ME.user_id === l.owner_id;
  const items = l.items.map(i => `
    <tr>
      <td><a href="#" onclick="go('movie',${i.movie_id});return false">${esc(i.title)}</a></td>
      <td>${i.year || "—"}</td>
      <td>${stars(i.rating_avg)}</td>
      <td>${esc(i.note || "")}</td>
      ${mine ? `<td><button class="danger" onclick="rmItem(${l.list_id},${i.movie_id})">移除</button></td>` : ""}
    </tr>`).join("") || `<tr><td colspan="${mine ? 5 : 4}" class="empty">还是个空片单</td></tr>`;

  document.getElementById("app").innerHTML = `
    <div class="crumb"><a href="#" onclick="go('lists');return false">片单</a> / ${esc(l.title)}</div>
    <div class="panel">
      <h2>${esc(l.title)} ${l.is_public ? "" : '<span class="tag">私密</span>'}</h2>
      <div class="meta">创建者 ${esc(l.nickname)} · ${fmtTime(l.created_at)}</div>
      <p>${esc(l.description || "")}</p>
      ${mine ? `<button class="danger" onclick="delList(${l.list_id})">删除整个片单</button>` : ""}
      <table style="margin-top:12px">
        <tr><th>作品</th><th>年份</th><th>评分</th><th>推荐语</th>${mine ? "<th>操作</th>" : ""}</tr>
        ${items}
      </table>
    </div>`;
};

async function rmItem(lid, mid) {
  try {
    await api(`/lists/${lid}/items/${mid}`, { method: "DELETE" });
    toast("已移除", "ok");
    go("list", lid);
  } catch (e) { toast(e.message, "err"); }
}

async function delList(lid) {
  if (!confirm("确定删除整个片单？")) return;
  try {
    await api("/lists/" + lid, { method: "DELETE" });
    toast("已删除", "ok");
    go("lists");
  } catch (e) { toast(e.message, "err"); }
}

// ---------------------------------------------------------------- 高分榜
routes.rank = async function () {
  const rows = await api("/ranking?limit=30&min_count=1");
  const html = rows.map((m, i) => `
    <tr>
      <td>${i + 1}</td>
      <td><a href="#" onclick="go('movie',${m.movie_id});return false">${esc(m.title)}</a></td>
      <td>${m.year || "—"}</td>
      <td>${stars(m.rating_avg)}</td>
      <td>${m.rating_count}</td>
    </tr>`).join("") || '<tr><td colspan="5" class="empty">暂无评分数据</td></tr>';

  document.getElementById("app").innerHTML = `
    <div class="panel">
      <h2>高分榜</h2>
      <div class="hint">按本站用户平均分排序，只统计至少 1 人评分的作品（并列时按评分人数）</div>
      <table style="margin-top:12px">
        <tr><th>#</th><th>作品</th><th>年份</th><th>平均分</th><th>评分人数</th></tr>
        ${html}
      </table>
    </div>`;
};

// ---------------------------------------------------------------- 动态
routes.feed = async function () {
  if (!ME) { go("login"); return; }
  const items = await api("/feed?limit=40");
  const html = items.map(r => `
    <div class="review">
      <div><span class="who">${esc(r.nickname)}</span>
        <span class="time">${fmtTime(r.created_at)}</span></div>
      <div class="meta">评价了《<a href="#" onclick="go('movie',${r.movie_id});return false">${esc(r.movie_title)}</a>》</div>
      <div>${stars(r.rating)}</div>
      <div class="body">${esc(r.content || "")}</div>
    </div>`).join("") || '<div class="empty">你关注的人还没有新动态</div>';

  document.getElementById("app").innerHTML = `
    <div class="panel">
      <h2>关注动态</h2>
      <div class="hint">包含你自己和你关注的用户最近发表的评分与短评</div>
      ${html}
    </div>`;
};

// ---------------------------------------------------------------- 个人页
routes.me = async function () {
  if (!ME) { go("login"); return; }
  return routes.user(ME.user_id);
};

routes.user = async function (id) {
  const u = await api("/users/" + id);
  const isMe = ME && ME.user_id === u.user_id;
  const statuses = u.statuses.map(s => `
    <tr><td><a href="#" onclick="go('movie',${s.movie_id});return false">${esc(s.title)}</a></td>
      <td>${s.year || "—"}</td><td>${STATUS_TEXT[s.status] || s.status}</td>
      <td class="meta">${fmtTime(s.updated_at)}</td></tr>`).join("") ||
    '<tr><td colspan="4" class="empty">还没有标记过作品</td></tr>';
  const reviews = u.reviews.map(r => reviewHtml(r, false)).join("") ||
    '<div class="empty">还没有发表过评分</div>';
  const lists = u.lists.map(l => `
    <a class="tag" href="#" onclick="go('list',${l.list_id});return false">${esc(l.title)}（${l.item_count}）</a>`).join("") ||
    '<span class="meta">还没有片单</span>';

  document.getElementById("app").innerHTML = `
    <div class="panel">
      <h2>${esc(u.nickname)} <span class="meta">@${esc(u.username)}</span></h2>
      <div class="meta">注册于 ${fmtTime(u.created_at)}</div>
      <p>${esc(u.bio || "")}</p>
      <div class="row">
        <span class="tag">评分 ${u.counts.reviews}</span>
        <span class="tag">标记 ${u.counts.statuses}</span>
        <span class="tag">片单 ${u.counts.lists}</span>
        <span class="tag">关注 ${u.counts.following}</span>
        <span class="tag">粉丝 ${u.counts.followers}</span>
      </div>
      ${!isMe && ME ? `<div class="row">
        <button class="${u.is_following ? "danger" : "primary"}"
          onclick="toggleFollow(${u.user_id},${!!u.is_following})">
          ${u.is_following ? "取消关注" : "关注"}</button>
      </div>` : ""}
      <h3>片单</h3>
      <div>${lists}</div>
    </div>
    <div class="panel">
      <h3 style="margin-top:0">标记过的作品</h3>
      <table><tr><th>作品</th><th>年份</th><th>状态</th><th>更新时间</th></tr>${statuses}</table>
    </div>
    <div class="panel">
      <h3 style="margin-top:0">评分与短评</h3>
      ${reviews}
    </div>
    <div class="panel">
      <h3 style="margin-top:0">社交</h3>
      <div class="row">
        <button onclick="showFollow(${u.user_id},'following')">关注列表</button>
        <button onclick="showFollow(${u.user_id},'followers')">粉丝列表</button>
      </div>
      <div id="followbox"></div>
    </div>`;
};

async function toggleFollow(uid, isFollowing) {
  try {
    if (isFollowing) await api(`/users/${uid}/follow`, { method: "DELETE" });
    else await api(`/users/${uid}/follow`, { method: "POST" });
    toast(isFollowing ? "已取消关注" : "已关注", "ok");
    go("user", uid);
  } catch (e) { toast(e.message, "err"); }
}

async function showFollow(uid, kind) {
  try {
    const rows = await api(`/users/${uid}/${kind}`);
    const html = rows.map(x => `
      <div class="review"><span class="who" onclick="go('user',${x.user_id})"
        style="cursor:pointer">${esc(x.nickname)}</span>
        <span class="meta">@${esc(x.username)} · ${fmtTime(x.created_at)}</span></div>`).join("") ||
      '<div class="empty">空</div>';
    document.getElementById("followbox").innerHTML = html;
  } catch (e) { toast(e.message, "err"); }
}

// ---------------------------------------------------------------- 启动
(async function init() {
  await refreshMe();
  go("home");
})();
