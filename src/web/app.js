const $ = id => document.getElementById(id);
const {issues,trends,weeks} = JSON.parse($('data').textContent);
const cards = issues.flatMap(issue => issue.cards.map(c => ({...c, date:issue.date})));
const params = new URLSearchParams(location.search);
let tab = params.has('date') ? 'daily' : 'cards';
let selected = issues.find(i => i.date === params.get('date')) || issues[0];
let focus = null;
let state = {};
const storageKey = 'indie-radar:' + location.pathname;
try { state = JSON.parse(localStorage.getItem(storageKey)) || {}; } catch {}
const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, c => ({
  '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
}[c]));
const e = escapeHTML;
const grades = {A:'A · README', B:'B · 网页', C:'C · 仅简介，待核实', 历史:'历史稿 · 未分级'};
const labels = ['已收藏','稍后读','已发布'];
const link = (url,text,cls='button') => /^https?:\/\/|^output\//.test(url) ?
  `<a class="${cls}" href="${e(url)}" target="_blank" rel="noopener">${e(text)} ↗</a>` : '';
const options = list => list.map(v => `<option>${e(v)}</option>`).join('');
const key = c => c.url || c.date + c.title;
const tagged = (c,name) => state[key(c)]?.includes(name);
const text = c => [c.date,c.title,c.summary,c.search,c.category,c.source,c.eval?.topic].join(' ').toLowerCase();
const interests = () => (state.interests || '').toLowerCase().split(/[,，\s]+/).filter(Boolean);
let toastTimer;
function toast(message) {
  $('toast').hidden = false;
  $('toast').textContent = message;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $('toast').hidden = true, 2300);
}
function save() {
  try { localStorage.setItem(storageKey,JSON.stringify(state)); }
  catch { toast('浏览器未启用存储，本次标记仅在当前页面有效'); }
}
function changeTab(next) {
  tab = next;
  focus = null;
  render();
}
function cardHTML(c) {
  const i = cards.indexOf(c);
  const metrics = c.eval ? `<details><summary>评分依据 · ${e(c.score)} / 10</summary>
    <div>变现 ${c.eval.business} · 创新 ${c.eval.innovation} · 复刻 ${c.eval.feasibility} · 传播 ${c.eval.reach} · 需求 ${c.eval.demand}</div>
    ${e(c.eval.reason)} · 预计难度 ${e(c.difficulty)}
    <div><b>需求假设</b>　${e(c.need)}</div><div><b>验证建议</b>　${e(c.experiment)}</div></details>` : '';
  return `<article class="panel card">
    <div class="row meta"><span class="tag">${e(c.source)}</span> ${e(c.date)} · ${e(grades[c.grade])}</div>
    <h2>${e(c.title)}</h2><p>${e(c.summary.replaceAll('**',''))}</p>
    ${metrics}
    <div class="row actions">
      <button class="strong" data-read="${i}">读简报</button>${link(c.url,'原址')}
      <button data-edit="${i}">写选题</button>
      ${labels.map((name,j) => `<button data-mark="${i}" data-label="${j}" aria-pressed="${!!tagged(c,name)}">${j === 0 && !tagged(c,name) ? '☆ 收藏' : name}</button>`).join('')}
    </div></article>`;
}
function drawCards() {
  const keyword = $('q').value.trim().toLowerCase();
  const tags = interests();
  const list = cards.filter(c => (!keyword || text(c).includes(keyword)) &&
    (!$('category').value || c.category === $('category').value) &&
    (!$('source').value || c.source === $('source').value) &&
    (!$('status').value || tagged(c,$('status').value)));
  const weight = c => tags.filter(t => text(c).includes(t)).length;
  if (tags.length) list.sort((a,b) => weight(b)-weight(a));
  const shown = list.slice(0,limit);
  $('body').innerHTML = `<details><summary>我的偏好 · ${tags.length ? '优先展示 ' + e(tags.join('、')) : '按最新日期排列'}</summary>
    <div class="row"><input id="interests" aria-label="偏好关键词" placeholder="用逗号分隔，如 MCP, 自动化" value="${e(state.interests)}">
    <button id="apply">保存排序偏好</button></div></details>
    <div class="row heading"><h2>${keyword ? '搜索结果' : '项目库'}</h2><small>共 ${list.length} 条</small></div>
    <div class="grid">${shown.map(cardHTML).join('') || '暂无匹配项目，请调整筛选条件。'}</div>
    ${list.length > limit ? '<button id="more">加载更多</button>' : ''}`;
}
async function daily() {
  const issue = selected;
  const target = focus;
  $('body').innerHTML = '<article class="panel prose" id="report">正在加载简报…</article>';
  const report = $('report');
  if (!issue.html) {
    try {
      const response = await fetch(issue.frag);
      if (!response.ok) throw new Error();
      issue.html = await response.text();
    } catch {
      report.textContent = '无法加载历史简报，请通过站点访问。';
      return;
    }
  }
  report.innerHTML = issue.html;
  if (target) report.querySelectorAll('h3')[issue.cards.findIndex(c => c.title === target.title)]?.scrollIntoView();
}
function studio() {
  const titles = selected.editorial?.titles || [];
  $('body').innerHTML = `<section class="panel prose">
    <h2>选题草稿</h2><small>根据原稿生成可编辑提纲。切换项目或风格会重置草稿，请先复制修改。</small>
    <div class="row"><select id="which" aria-label="选择项目">${options(selected.cards.map(c=>c.title))}</select>
    <select id="style" aria-label="选题角度">${options(['技术拆解','商业验证','体验计划'])}</select></div>
    <textarea id="draft" aria-label="草稿" rows="11"></textarea>
    <div class="row"><button class="strong" data-copy="draft">复制草稿</button><button id="vary">换一个切入点</button></div>
    <h3>封面提示词</h3><textarea id="cover" aria-label="封面" rows="3"></textarea><button data-copy="cover">复制提示词</button>
    ${titles.length ? '<h3>本期备选标题</h3>' + titles.map(t=>`<p><b>${e(t.title)}</b> · ${e(t.reason)}</p>`).join('') : ''}
    </section>`;
  $('which').selectedIndex = Math.max(0,selected.cards.findIndex(c=>c.title===focus?.title));
  let variant = 0;
  function draft() {
    const c = selected.cards[$('which').selectedIndex];
    if (!c) return;
    const idx = $('style').selectedIndex;
    const angles = [['哪些环节可以复用？','如何用最小成本复现？'],['谁愿意付费？','先验证哪一个需求？'],['第一次上手看什么？','它值得替换现有工具吗？']];
    const action = [c.approach || '查阅官方文档，画出数据流并验证最关键的一步。',
      c.experiment || '找三位潜在用户，询问现有替代方案和实际支出。',
      '选一个真实任务，记录上手时间、结果质量和失败情况。'][idx];
    $('draft').value = `${c.title} · ${angles[idx][variant]}\n\n资料范围 · ${grades[c.grade]}\n${c.summary}\n\n待验证的想法\n${action}\n\n${c.url}`;
    $('cover').value = `横版封面，主题「${c.title}」，围绕「${angles[idx][variant]}」画一幅金黄与炭黑双色的编辑插画，左侧留白放标题，右侧用简洁图示表现${['技术路径','需求与成本','操作过程'][idx]}，无文字。`;
  }
  $('which').onchange = $('style').onchange = draft;
  $('vary').onclick = () => {variant = 1-variant; draft();};
  draft();
}
function trendPage() {
  const links = (list, extra=()=> '') => (list || []).map(r=>`<p>${link(r.url,r.title,'')} ${e(extra(r))}</p>`).join('') || '暂无符合条件的记录。';
  $('body').innerHTML = `<section class="panel prose"><h2>七日趋势</h2>
    <p>${trends.day ? '统计截至 ' + e(trends.day) + (trends.archive ? '，仅按历史简报入选项目去重统计。' : '，按采集候选网址去重。') : '首次运行新版采集后，这里将展示趋势与需求线索。'}</p>
    <div class="row">${Object.entries(trends.topics || {}).map(([k,v])=>`<span class="tag">${e(k)} · ${v}</span>`).join('')}</div>
    <h3>需求线索</h3>${links(trends.demands)}
    <h3>多个来源同时提及</h3>${links(trends.multi,r=>r.sources.join(' / '))}
    <h3>GitHub Star 变化</h3><small>仅计算有对应日期快照的 1、7、30 日变化。</small>
    ${links(trends.growth,r=>Object.entries(r.changes).map(([n,v])=>`${n}日 ${v>=0?'+':''}${v}`).join(' · '))}</section>`;
}
function render() {
  if (tab !== 'daily' && location.search) history.replaceState(null,'',location.pathname);
  document.querySelectorAll('[data-tab]').forEach(b=>b.classList.toggle('active',b.dataset.tab===tab));
  $('filters').hidden = tab !== 'cards';
  $('datebar').hidden = !['daily','studio','week'].includes(tab);
  $('links').innerHTML = '';
  if (tab === 'trends') return trendPage();
  if (tab === 'week') {
    $('date').innerHTML = options(weeks.map(w=>w.day));
    $('date').onchange = () => $('body').innerHTML = `<article class="panel prose">${weeks[$('date').selectedIndex]?.html || '每周日根据近七天的简报汇总。'}</article>`;
    return $('date').onchange();
  }
  if (tab === 'cards') return drawCards();
  if (!selected) { $('body').textContent='暂无简报'; return; }
  $('date').innerHTML = options(issues.map(i=>i.date));
  $('date').value = selected.date;
  $('date').onchange = () => {selected=issues[$('date').selectedIndex]; changeTab(tab);};
  $('links').innerHTML = Object.entries(selected.files).map(([name,url])=>link(url,name)).join('');
  if (tab === 'daily') {
    history.replaceState(null,'','?date='+selected.date);
    daily();
  } else studio();
}
let limit = 24;
$('tabs').onclick = ev => {if (ev.target.dataset.tab) changeTab(ev.target.dataset.tab);};
$('filters').oninput = () => {limit=24; drawCards();};
$('body').onclick = async ev => {
  const b = ev.target, d = b.dataset;
  if (b.id === 'apply') {state.interests=$('interests').value;save();drawCards();}
  if (b.id === 'more') {limit+=24;drawCards();}
  if (d.mark !== undefined) {
    const c = cards[d.mark], name = labels[d.label], k = key(c);
    state[k] = tagged(c,name) ? state[k].filter(x=>x!==name) : [...(state[k]||[]),name];
    save();drawCards();
  }
  if (d.read !== undefined || d.edit !== undefined) {
    focus = cards[d.read ?? d.edit];
    selected = issues.find(i=>i.date===focus.date);
    tab = d.read !== undefined ? 'daily' : 'studio';
    window.scrollTo(0,0);render();
  }
  if (d.copy) {
    try { await navigator.clipboard.writeText($(d.copy).value); toast('已复制'); }
    catch { $(d.copy).select(); toast('已选中文本，请手动复制'); }
  }
};
$('stats').textContent = `${issues[0]?.date || ''}  /  ${issues.length} 期简报  /  ${cards.length} 个项目条目`;
for (const [id,title] of [['source','全部来源'],['category','全部分类']]) {
  $(id).innerHTML = `<option value="">${title}</option>` + options([...new Set(cards.map(c=>c[id]))]);
}
render();
