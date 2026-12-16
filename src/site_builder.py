import glob
import json
import os
import re
import markdown

INLINE_LIMIT = 15

HTML_HEAD_CSS = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>🛰️ AI 开源与海外独立开发情报雷达</title>
<link rel="alternate" type="application/rss+xml" title="AI 开源与海外独立开发情报雷达" href="feed.xml" />
<style>
  :root {
    --bg-page: #F7F4EC; --bg-card: #FFFDF9; --gold-main: #D49B2A;
    --gold-dark: #7A5210; --gold-light: #FDF3D7; --border-soft: #EAE0C8;
    --text-main: #332C20; --text-muted: #786C56;
  }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--bg-page); color: var(--text-main); font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif; line-height: 1.75; }
  header { background: linear-gradient(135deg, #FDF6E2 0%, #FAF0D4 100%); border-bottom: 1px solid var(--border-soft); padding: 24px 16px; text-align: center; }
  header h1 { margin: 0 0 8px; font-size: 22px; color: #2B2214; }
  header p { margin: 0 auto 12px; max-width: 660px; font-size: 13.5px; color: var(--text-muted); }
  .repo-btn { display: inline-block; padding: 5px 14px; font-size: 12px; font-weight: 600; color: var(--gold-dark); background: #FFFDF9; border: 1px solid #E2C785; border-radius: 20px; text-decoration: none; }
  .layout { max-width: 1040px; margin: 20px auto; padding: 0 16px; display: grid; grid-template-columns: 240px 1fr; gap: 18px; align-items: start; }
  @media (max-width: 768px) { .layout { grid-template-columns: 1fr; } .sidebar { position: static !important; } }
  .sidebar { background: var(--bg-card); border: 1px solid var(--border-soft); border-radius: 12px; padding: 14px; position: sticky; top: 16px; }
  .search-box { width: 100%; padding: 8px 10px; margin-bottom: 10px; border: 1px solid #DFC994; border-radius: 8px; background: #FFFDF8; font-size: 13px; outline: none; }
  .sidebar-title { font-size: 13px; font-weight: bold; color: var(--gold-dark); margin-bottom: 8px; padding-bottom: 6px; border-bottom: 1px solid var(--border-soft); display: flex; justify-content: space-between; }
  .date-list { list-style: none; padding: 0; margin: 0; max-height: 60vh; overflow-y: auto; }
  .date-list li { padding: 7px 10px; margin-bottom: 4px; border-radius: 7px; font-size: 13.5px; cursor: pointer; display: flex; justify-content: space-between; align-items: center; }
  .date-list li:hover { background: #FAF3E0; }
  .date-list li.active { background: var(--gold-main); color: #FFF; font-weight: bold; }
  .badge { font-size: 11px; padding: 1px 6px; border-radius: 10px; background: rgba(212,155,42,0.16); color: var(--gold-dark); }
  .date-list li.active .badge { background: rgba(255,255,255,0.25); color: #FFF; }
  .main-card { background: var(--bg-card); border: 1px solid var(--border-soft); border-radius: 12px; padding: 22px 26px; min-height: 400px; }
  @media (max-width: 600px) { .main-card { padding: 16px 14px; } }
  .toolbar { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; padding-bottom: 12px; margin-bottom: 18px; border-bottom: 1px solid var(--border-soft); }
  .current-date { font-size: 17px; font-weight: bold; color: var(--gold-dark); }
  .btn-wb { background: var(--gold-main); color: #FFF; text-decoration: none; padding: 6px 13px; border-radius: 6px; font-size: 13px; font-weight: bold; }
  .report-body h3 { display: inline-block; background: var(--gold-light); border-left: 4px solid var(--gold-main); color: #4E3409; padding: 5px 12px; border-radius: 4px; font-size: 15.5px; margin: 20px 0 10px; }
  .report-body blockquote { margin: 0 0 16px; padding: 10px 14px; background: #FDF9EE; border-left: 3px solid var(--gold-main); color: var(--text-muted); font-size: 14px; border-radius: 4px; }
  .report-body ul { padding-left: 20px; }
  .report-body li { margin-bottom: 7px; }
  .report-body strong { color: #8A5207; }
  .report-body a { color: #B87314; word-break: break-all; }
  .report-body hr { border: none; border-top: 1px dashed #E5CFA0; margin: 24px 0; }
  .tip { text-align: center; color: var(--text-muted); padding: 20px 0; font-size: 13px; }
  footer { text-align: center; padding: 20px 16px 32px; font-size: 12px; color: var(--text-muted); }
</style>
</head>"""

HTML_BODY_JS = """<body>
<header>
  <h1>🛰️ AI 开源与海外独立开发情报雷达</h1>
  <p>每日自动扫描 GitHub Trending、Hacker News 与 Product Hunt，提炼零显卡、低成本可落地的工程与商业拆解。</p>
  <div style="display:flex; justify-content:center; gap:8px; flex-wrap:wrap;">
    <a class="repo-btn" href="__REPO_URL__" target="_blank">⭐ GitHub 开源仓库</a>
    <a class="repo-btn" href="feed.xml" target="_blank">📡 RSS 订阅</a>
  </div>
</header>
<div class="layout">
  <aside class="sidebar">
    <input type="text" id="search-input" class="search-box" placeholder="🔍 搜索历史项目 / 关键词..." />
    <div class="sidebar-title"><span>📅 历史归档</span><span id="archive-count"></span></div>
    <ul class="date-list" id="date-list"></ul>
  </aside>
  <main class="main-card">
    <div class="toolbar">
      <span class="current-date" id="current-date-title">加载中...</span>
      <a class="btn-wb" id="workbench-link" href="#" target="_blank" style="display:none;">🎨 打开当天公众号工作台</a>
    </div>
    <article class="report-body" id="report-container"></article>
  </main>
</div>
<footer>由 IM Indie Radar 多 Agent 自动化流水线每日构建 · 零服务器成本驱动</footer>
<script>
const MANIFEST = __MANIFEST_JSON__;
let activeDate = MANIFEST.length ? MANIFEST[0].date : "";
const dateListEl = document.getElementById('date-list');
const titleEl = document.getElementById('current-date-title');
const containerEl = document.getElementById('report-container');
const wbLinkEl = document.getElementById('workbench-link');
const searchInputEl = document.getElementById('search-input');
const countEl = document.getElementById('archive-count');

async function selectReport(item) {
  if (!item) return;
  activeDate = item.date;
  titleEl.textContent = "📡 " + item.date + " 每日精选拆解";
  wbLinkEl.style.display = item.workbench ? "inline-block" : "none";
  if (item.workbench) wbLinkEl.href = item.workbench;
  renderSidebar(searchInputEl.value.trim().toLowerCase());
  if (item.html) { containerEl.innerHTML = item.html; return; }
  containerEl.innerHTML = '<div class="tip">⏳ 正在加载历史情报归档...</div>';
  try {
    const resp = await fetch(item.frag);
    if (!resp.ok) throw new Error("HTTP " + resp.status);
    item.html = await resp.text();
    if (activeDate === item.date) containerEl.innerHTML = item.html;
  } catch (e) {
    containerEl.innerHTML = '<div class="tip">加载失败（' + e.message + '），请刷新重试。</div>';
  }
}

function renderSidebar(kw = "") {
  dateListEl.innerHTML = "";
  const list = kw ? MANIFEST.filter(m => m.searchText.includes(kw)) : MANIFEST;
  countEl.textContent = kw ? ("匹配 " + list.length + " 期") : ("共 " + MANIFEST.length + " 期");
  if (!list.length) { dateListEl.innerHTML = '<div class="tip">未找到匹配项</div>'; return; }
  list.forEach(rep => {
    const li = document.createElement('li');
    const isFirst = rep.date === MANIFEST[0].date;
    li.className = rep.date === activeDate ? 'active' : '';
    li.innerHTML = '<span>' + rep.date + '</span>' + (isFirst ? '<span class="badge">最新</span>' : '');
    li.onclick = () => selectReport(rep);
    dateListEl.appendChild(li);
  });
}

searchInputEl.addEventListener('input', e => renderSidebar(e.target.value.trim().toLowerCase()));
if (MANIFEST.length) {
  renderSidebar();
  const urlDate = new URLSearchParams(window.location.search).get('date');
  const targetItem = MANIFEST.find(m => m.date === urlDate) || MANIFEST[0];
  selectReport(targetItem);
}
</script>
</body>
</html>"""

def build_site_index():
    """扫描 output/*.md 生成支持【按需加载 + 跨期关键词搜索】的莫奈黄站点首页 index.html"""
    md_files = sorted(glob.glob(os.path.join("output", "20*.md")), reverse=True)
    if not md_files:
        print("ℹ️ 暂无历史简报文件，跳过首页 index.html 生成。")
        return

    frag_dir = os.path.join("output", "fragments")
    os.makedirs(frag_dir, exist_ok=True)

    gh_user = os.getenv("GITHUB_REPOSITORY_OWNER", "zerokkcoder")
    repo_name = os.getenv("GITHUB_REPOSITORY", "zerokkcoder/im-indie-radar").split("/")[-1]
    repo_url = "https://" + "github" + "." + "com" + f"/{gh_user}/{repo_name}"

    manifest = []
    for idx, path in enumerate(md_files):
        date_str = os.path.basename(path).replace(".md", "")
        with open(path, "r", encoding="utf-8") as f:
            raw_md = f.read()

        cleaned_md = re.sub(r"^#\s+.*?\n+", "", raw_md.strip(), count=1)
        html_content = markdown.markdown(cleaned_md, extensions=["extra", "sane_lists"])

        frag_rel_path = f"output/fragments/{date_str}.html"
        with open(frag_rel_path, "w", encoding="utf-8") as ff:
            ff.write(html_content)

        plain_text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html_content)).strip()[:600]
        wb_path = f"output/social/{date_str}_wechat.html"

        manifest.append({
            "date": date_str,
            "workbench": wb_path if os.path.exists(wb_path) else "",
            "frag": frag_rel_path,
            "searchText": f"{date_str} {plain_text}".lower(),
            "html": html_content if idx < INLINE_LIMIT else "",
        })

    body_rendered = HTML_BODY_JS.replace("__REPO_URL__", repo_url).replace(
        "__MANIFEST_JSON__", json.dumps(manifest, ensure_ascii=False)
    )

    with open("index.html", "w", encoding="utf-8") as f:
        f.write(HTML_HEAD_CSS + "\n" + body_rendered)

    print(f"🌐 静态站点主页 index.html 已更新（内嵌最近 {min(len(manifest), INLINE_LIMIT)} 期，其余支持按需加载）！")
