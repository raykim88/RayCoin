import re, sys
src = open(sys.argv[1], encoding="utf-8").read().split("\n")
L = lambda a, b: "\n".join(src[a-1:b])
head = L(1, 16).replace("RayTrade", "RayMusic")
css = L(17, 253)
css = css.replace("</style>", r"""
/* ---- RayMusic (12/10): tabs 내 노래 | 연도별 TOP20 | Shorts 추천 ---- */
.tabs button{background:var(--t-music)}
.tabs button#tabBtnChart{background:var(--t-stock)}
.tabs button#tabBtnRecs{background:var(--t-coin)}
.ctop{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-bottom:12px}
.ctop>*{height:40px}
.ynav{display:flex;gap:6px}
.ctop select{font:inherit;font-size:.95rem;font-weight:600;height:40px;padding:0 10px;border:1px solid var(--line);border-radius:8px;background:var(--panel);color:var(--ink);min-width:0}
.ynav select{width:110px}
.ctop .arrow{appearance:none;border:1px solid var(--line);background:var(--panel);color:var(--ink);width:40px;height:40px;border-radius:8px;cursor:pointer;font-size:.9rem;flex:none}
.ctop .arrow:disabled{opacity:.35;cursor:default}
.ctop .mbtn{height:40px}
.ctop .spacer{flex:1}
.ctop label{font-size:.82rem;color:var(--muted);display:inline-flex;gap:6px;align-items:center;margin-left:auto}
.ctop label select{font-size:.88rem;font-weight:500;width:130px}
@media (max-width:560px){
  .ctop{display:grid;grid-template-columns:1fr 1fr;gap:8px}
  .ctop .ynav{grid-column:1/-1}
  .ynav select{flex:1;width:auto}
  .ctop .mbtn{width:100%;padding:0 8px}
  .ctop label{margin:0;min-width:0}
  .ctop label select{flex:1;width:auto}
  .ctop .spacer{display:none}
  #tabRecs .ctop label{grid-column:1/-1}
}
.crow{display:grid;grid-template-columns:2.2em 64px minmax(0,1fr) auto;gap:10px;align-items:center;padding:8px 12px;border-bottom:1px solid var(--line)}
.crow:last-child{border-bottom:0}
.crow.now{background:var(--chip)}
.crow .rk{font:600 1rem var(--f-num);text-align:center;color:var(--muted)}
.crow .rk.top{color:var(--ink)}
.crow img{width:64px;height:48px;object-fit:cover;border-radius:6px;background:var(--chip);display:block}
.crow .mt b{white-space:normal;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.crow .tag{display:inline-block;margin-left:0 !important;font-size:.68rem;font-weight:600;padding:0 6px;border-radius:4px;margin-right:4px;vertical-align:1px}
.crow .tag.s{background:var(--up-bg);color:var(--up)}
.crow .tag.v{background:var(--chip);color:var(--muted)}
.crow .acts{display:flex;gap:2px}
.crow .acts button{appearance:none;background:none;border:0;color:var(--muted);cursor:pointer;width:38px;height:38px;border-radius:8px;font-size:1.15rem;line-height:1}
.crow .acts button:hover{background:var(--chip);color:var(--ink)}
.crow .acts button.fav[aria-pressed=true]{color:#e0a400}
.crow .acts button.sw{font-size:.95rem}
.crow .tag.o{background:var(--down-bg);color:var(--down)}
.crow .acts button:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
@media (max-width:480px){.crow{grid-template-columns:1.4em 48px minmax(0,1fr) auto;gap:8px;padding:8px 6px 8px 8px}.crow img{width:48px;height:36px}.crow .acts{gap:0}.crow .acts button{width:32px;height:36px;font-size:1rem}.crow .rk{font-size:.9rem}.crow .mt b{font-size:.95rem}}
.rslot h3 .mbtn{height:34px}
.rslot h3{font-size:1rem;margin:0 0 8px;display:flex;align-items:center;gap:8px;white-space:nowrap}
.crow .mt .ar,.crow .mt .src{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.crow .mt .src{font-size:.72rem;opacity:.85}
.rslot h3 span{font-size:.8rem;font-weight:500;color:var(--muted)}
.rmore{display:flex;flex-direction:column;gap:14px;margin-top:10px}
.cnote{font-size:.78rem;color:var(--muted);margin:8px 2px 0}
.mfctl #mFPlay{background:var(--ink);border-radius:8px}
.tabs button{white-space:nowrap}
@media (max-width:480px){.tabs button{font-size:.82rem;padding:4px 2px}}
</style>""")
splash_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
  <rect width="512" height="512" fill="#151a24"/>
  <circle cx="256" cy="256" r="178" fill="none" stroke="#2a3246" stroke-width="10"/>
  <path d="M206 140v190" stroke="#ff5c6c" stroke-width="22" stroke-linecap="round"/>
  <path d="M206 140l130 -30v190" fill="none" stroke="#ff5c6c" stroke-width="22" stroke-linecap="round" stroke-linejoin="round"/>
  <ellipse cx="176" cy="336" rx="44" ry="34" fill="#ff5c6c"/>
  <ellipse cx="306" cy="306" rx="44" ry="34" fill="#8a98ff"/>
  <text x="256" y="452" text-anchor="middle" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="70" fill="#ffffff" letter-spacing="2">RAY</text>
</svg>"""
splash = L(256, 296)
splash = re.sub(r'<svg xmlns.*?</svg>', splash_svg, splash, flags=re.S).replace("<span>RayTrade</span>", "<span>RayMusic</span>")
header = L(300, 313)
header = re.sub(r'<h1>.*?</h1>', '<h1><small id="sub">유튜브 구간 플레이리스트</small>RayMusic</h1>', header)
header = re.sub(r'\s*<div class="meta">.*?</div>', '', header, count=1, flags=re.S)
music_pane = L(550, 587).replace('id="tabMusic"', 'id="tabMy"').replace('aria-labelledby="tabBtnMusic"', 'aria-labelledby="tabBtnMy"').replace(" hidden>", ">", 1)
music_pane = music_pane.replace("RayTrade", "RayMusic")
nav = """  <nav class="tabs" role="tablist" aria-label="메뉴">
    <button role="tab" id="tabBtnMy" aria-controls="tabMy" aria-selected="true">내 노래</button>
    <button role="tab" id="tabBtnChart" aria-controls="tabChart" aria-selected="false">연도별 TOP20</button>
    <button role="tab" id="tabBtnRecs" aria-controls="tabRecs" aria-selected="false">Shorts 추천</button>
  </nav>"""
chart_pane = """  <div id="tabChart" class="tabpane" role="tabpanel" aria-labelledby="tabBtnChart" hidden>
    <section>
      <div class="ctop">
        <div class="ynav">
          <button type="button" class="arrow" id="cPrev" aria-label="이전 연도">◀</button>
          <select id="cYear" aria-label="연도"></select>
          <button type="button" class="arrow" id="cNext" aria-label="다음 연도">▶</button>
        </div>
        <button type="button" class="mbtn" id="cPlayAll">▶ 20곡 전체 재생</button>
        <label>☆ 폴더 <select id="cFolder" aria-label="즐겨찾기 담을 폴더"></select></label>
      </div>
      <div class="mlist" id="cList"><div class="empty">불러오는 중…</div></div>
      <p class="cnote" id="cNote"></p>
    </section>
    <footer>멜론 연간 K-pop 차트 기준 1~20위입니다. 링크는 유튜브 Shorts에서 그 노래가 나오는 조회수 많은 영상을 먼저 고르고, 없으면 일반 영상을 씁니다. Shorts는 1분 안팎의 짧은 영상이라 노래 일부만 나옵니다. ☆를 누르면 고른 폴더(내 노래 탭)에 담기고, 한 번 더 누르면 빠집니다. 오른쪽 화살표 버튼을 누르고 다른 Shorts(유튜브) 링크를 붙여 넣으면 그 곡의 영상이 바뀝니다(이 기기에 저장, 비우면 원래대로).</footer>
  </div>
  <div id="tabRecs" class="tabpane" role="tabpanel" aria-labelledby="tabBtnRecs" hidden>
    <section>
      <div class="ctop"><span class="spacer"></span><label>☆ 폴더 <select id="rFolder" aria-label="즐겨찾기 폴더"></select></label></div>
      <div id="rNow"><div class="empty">불러오는 중…</div></div>
    </section>
    <details id="rOld" hidden><summary>지난 추천 (최근 7일)</summary><div class="rmore" id="rMore"></div></details>
    <footer>하루 네 번(08 · 12 · 18 · 22시 무렵) 지금 멜론 TOP100과 연도별 명곡 가운데, 유튜브 Shorts에서 많이 본 영상이 있는 노래 5곡을 골라 둡니다. 최근 3일 안에 추천한 노래는 다시 고르지 않습니다. 오른쪽 화살표 버튼으로 다른 Shorts 링크로 바꿀 수 있습니다.</footer>
  </div>"""
music_js = L(1335, 1737)
# temp (not saved) songs for chart / recs playback; public hooks for the other tabs
music_js = music_js.replace("const song = id => st.songs.find(s => s.id === id);",
  "const tmp = new Map();\n  const song = id => st.songs.find(s => s.id === id) || tmp.get(id);")
music_js = music_js.replace('$m("tabBtnMusic").addEventListener("click", () => api(), {once: true});',
r"""["tabBtnMy", "tabBtnChart", "tabBtnRecs"].forEach(b => $m(b).addEventListener("click", () => api(), {once: true}));
  // ---------- hooks for 연도별 TOP20 / Shorts 추천 ----------
  const label = x => `${x.a} - ${x.t}`;
  window.RM = {
    folders: () => st.folders, cur: () => st.cur,
    favOf: vid => st.songs.find(s => s.vid === vid),
    toggleFav(x, fid) {
      const ex = st.songs.find(s => s.vid === x.vid);
      if (ex) { st.songs = st.songs.filter(s => s !== ex); st.queue = st.queue.filter(i => i !== ex.id); rebuildOrder(true); save(); renderList(); renderQueue(); return false; }
      if (!folder(fid)) fid = st.cur;
      st.songs.push({id: newId(), vid: x.vid, title: label(x), start: null, end: null, folder: fid}); save(); renderList(); return true;
    },
    newFolder: () => askNewFolder(),
    swapVid(oldVid, newVid) { let n = 0; st.songs.forEach(s => { if (s.vid === oldVid) { s.vid = newVid; n++; } }); if (n) { save(); renderList(); renderQueue(); } },
    playList(xs, i) {
      const ids = xs.map(x => { const f = st.songs.find(s => s.vid === x.vid); if (f) return f.id;
        const id = "t-" + x.vid; tmp.set(id, {id, vid: x.vid, title: label(x), start: null, end: null}); return id; });
      st.queue = ids; pos = -1; rebuildOrder(false);
      if (st.shuffle && i != null) { order.splice(order.indexOf(ids[i]), 1); order.unshift(ids[i]); }
      save(); renderQueue();
      go(st.shuffle ? 0 : (i || 0));
    },
    nowVid: () => { const c = cur(); return c && c.vid; }
  };
  window.dispatchEvent(new Event("rm-ready"));""")
music_js = music_js.replace("renderQueue(); renderList(); media(s);", "renderQueue(); renderList(); media(s); window.dispatchEvent(new Event(\"rm-now\"));")
music_js = music_js.replace('"RayTrade Music"', '"RayMusic"').replace('artist: "RayTrade"', 'artist: "RayMusic"')
tabs_js = r"""<script>
const $ = id => document.getElementById(id);
const SUB = {my: "유튜브 구간 플레이리스트", chart: "멜론 연간 K-pop TOP20 · 1995–2026", recs: "유튜브 Shorts 노래 추천 · 하루 네 번"};
const PANES = {my: "tabMy", chart: "tabChart", recs: "tabRecs"}, BTNS = {my: "tabBtnMy", chart: "tabBtnChart", recs: "tabBtnRecs"};
function showTab(t) {
  if (!SUB[t]) t = "my";
  for (const k in PANES) { $(PANES[k]).hidden = k !== t; $(BTNS[k]).setAttribute("aria-selected", String(k === t)); }
  $("sub").textContent = SUB[t];
  try { localStorage.setItem("rm-tab", t); } catch (_) {}
  if (location.hash.slice(1) !== t) history.replaceState(null, "", "#" + t);
}
for (const k in BTNS) $(BTNS[k]).onclick = () => showTab(k);
let firstTab = location.hash.slice(1);
if (!SUB[firstTab]) { try { firstTab = localStorage.getItem("rm-tab"); } catch (_) {} }
showTab(firstTab);
</script>"""
chart_js = r"""<script>
// ---- 연도별 TOP20 + Shorts 추천 (12/10) ----
{
  const esc = t => String(t ?? "").replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
  let charts = null, recs = null, year = null;
  const FKEY = "rm-fav-folder";
  let favFolder = null; try { favFolder = localStorage.getItem(FKEY); } catch (_) {}
  function folderOpts(selId) {
    const fs = window.RM ? RM.folders() : [];
    if (!fs.some(f => f.id === favFolder)) favFolder = fs.length ? (fs.find(f => f.name === "즐겨찾기") || fs[0]).id : null;
    $(selId).innerHTML = fs.map(f => `<option value="${f.id}"${f.id === favFolder ? " selected" : ""}>${esc(f.name)}</option>`).join("") + '<option value="__new">+ 새 폴더…</option>';
  }
  function onFolder(e) {
    if (e.target.value === "__new") { const id = RM.newFolder(); if (id) favFolder = id; }
    else favFolder = e.target.value;
    try { localStorage.setItem(FKEY, favFolder); } catch (_) {}
    folderOpts("cFolder"); folderOpts("rFolder");
  }
  $("cFolder").onchange = onFolder; $("rFolder").onchange = onFolder;
  const OKEY = "rm-ovr";
  let ovr = {}; try { ovr = JSON.parse(localStorage.getItem(OKEY) || "{}"); } catch (_) {}
  const okey = x => x.t + "|" + x.a;
  const eff = x => ovr[okey(x)] ? {...x, vid: ovr[okey(x)], mine: true, orig: x.vid} : x;
  const ytId = u => { const m = /(?:youtu\.be\/|[?&]v=|\/shorts\/|\/embed\/|\/live\/)([\w-]{11})/.exec(u || ""); return m ? m[1] : (/^[\w-]{11}$/.test((u || "").trim()) ? u.trim() : null); };
  function swap(x) {
    const cur = x.vid ? `https://youtube.com/shorts/${x.vid}` : "";
    const v = prompt(`‘${x.a} - ${x.t}’\n다른 Shorts(유튜브) 링크를 붙여 넣으세요.\n비우고 확인하면 원래 영상으로 돌아갑니다.`, x.mine ? cur : "");
    if (v === null) return;
    const base = x.mine ? x.orig : x.vid;
    if (!v.trim()) { delete ovr[okey(x)]; }
    else { const id = ytId(v); if (!id) { alert("유튜브 링크를 알아보지 못했습니다. 주소 전체를 붙여 넣어 주세요."); return; } if (id === base) delete ovr[okey(x)]; else ovr[okey(x)] = id; }
    try { localStorage.setItem(OKEY, JSON.stringify(ovr)); } catch (_) {}
    const nv = ovr[okey(x)] || base;
    if (x.vid && nv && nv !== x.vid) RM.swapVid(x.vid, nv);
  }
  function row(x, i, list, rankTxt) {
    const fav = window.RM && RM.favOf(x.vid), now = window.RM && RM.nowVid() === x.vid;
    const tag = x.mine ? '<span class="tag o">내 링크</span>' : x.short === false ? '<span class="tag v">영상</span>' : '<span class="tag s">Shorts</span>';
    return `<div class="crow${now ? " now" : ""}" data-i="${i}" data-l="${list}">
      <span class="rk${rankTxt && +rankTxt <= 3 ? " top" : ""}">${esc(rankTxt ?? "")}</span>
      ${x.vid ? `<img loading="lazy" alt="" src="https://i.ytimg.com/vi/${x.vid}/mqdefault.jpg">` : "<span></span>"}
      <div class="mt"><b>${esc(x.t)}</b><span class="ar">${x.vid ? tag : ""}${esc(x.a)}</span>${x.src ? `<span class="src">${esc(x.src)}</span>` : ""}</div>
      <div class="acts">${x.vid ? `<button data-a="play" aria-label="${esc(x.t)} 재생" title="재생">▶</button><button class="fav" data-a="fav" aria-pressed="${!!fav}" aria-label="${esc(x.t)} 즐겨찾기" title="${fav ? "즐겨찾기 빼기" : "즐겨찾기"}">${fav ? "★" : "☆"}</button>` : ""}<button class="sw" data-a="swap" aria-label="${esc(x.t)} 링크 바꾸기" title="다른 Shorts 링크로 바꾸기"><svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" style="fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;vertical-align:middle"><path d="M4 8h13l-3.5-3.5M20 16H7l3.5 3.5"/></svg></button></div>
    </div>`;
  }
  const lists = {};
  function clickList(e) {
    const b = e.target.closest("button[data-a]"); if (!b || !window.RM) return;
    const r = b.closest(".crow"), xs = lists[r.dataset.l], i = +r.dataset.i, x = xs[i];
    if (b.dataset.a === "play") { const ok = xs.filter(y => y.vid); RM.playList(ok, ok.indexOf(x)); }
    else if (b.dataset.a === "swap") { swap(x); }
    else { RM.toggleFav(x, favFolder); }
    renderAll();
  }
  $("cList").addEventListener("click", clickList);
  $("tabRecs").addEventListener("click", e => {
    const p = e.target.closest("button[data-play]");
    if (p && window.RM) { const xs = lists[p.dataset.play].filter(y => y.vid); RM.playList(xs, 0); renderAll(); return; }
    clickList(e);
  });
  function renderChart() {
    if (!charts) return;
    const ys = Object.keys(charts.years).sort();
    if (!year || !charts.years[year]) { try { year = localStorage.getItem("rm-year"); } catch (_) {} if (!charts.years[year]) year = ys[ys.length - 1]; }
    $("cYear").innerHTML = ys.slice().reverse().map(y => `<option value="${y}"${y === year ? " selected" : ""}>${y}년</option>`).join("");
    $("cPrev").disabled = year === ys[0]; $("cNext").disabled = year === ys[ys.length - 1];
    const Y = charts.years[year]; lists.c = Y.songs.map(eff);
    $("cList").innerHTML = lists.c.map((x, i) => row(x, i, "c", x.rank)).join("");
    $("cNote").textContent = `${year}년 · ${Y.note} · Shorts ${Y.songs.filter(s => s.short).length}곡 / 일반 영상 ${Y.songs.filter(s => s.vid && !s.short).length}곡`;
  }
  const stepYear = d => { const ys = Object.keys(charts.years).sort(), k = ys.indexOf(year) + d; if (ys[k]) { year = ys[k]; try { localStorage.setItem("rm-year", year); } catch (_) {} renderChart(); } };
  $("cPrev").onclick = () => stepYear(-1); $("cNext").onclick = () => stepYear(1);
  $("cYear").onchange = e => { year = e.target.value; try { localStorage.setItem("rm-year", year); } catch (_) {} renderChart(); };
  $("cPlayAll").onclick = () => { if (charts && window.RM) { RM.playList(lists.c.filter(s => s.vid), 0); renderAll(); } };
  const when = at => { const [d, t] = at.split(" "), [, m, dd] = d.split("-"); return `${+m}월 ${+dd}일 ${t}`; };
  function slotHtml(s, k) {
    const its = lists["r" + k] = s.items.map(eff);
    return `<div class="rslot"><h3>${k === 0 ? "지금 추천" : when(s.at)}<span>${k === 0 ? when(s.at) : ""}</span>
      <button type="button" class="mbtn ghost" data-play="r${k}" style="margin-left:auto">▶ 전체 재생</button></h3>
      <div class="mlist">${its.map((x, i) => row(x, i, "r" + k, i + 1)).join("")}</div></div>`;
  }
  function renderRecs() {
    if (!recs) return;
    const sl = recs.slots.slice().reverse();
    if (!sl.length) { $("rNow").innerHTML = '<div class="empty">아직 추천이 없습니다. 다음 업데이트(08 · 12 · 18 · 22시 무렵)를 기다려 주세요.</div>'; return; }
    const open = $("rOld").open;
    $("rNow").innerHTML = slotHtml(sl[0], 0);
    $("rOld").hidden = sl.length < 2;
    $("rMore").innerHTML = sl.slice(1).map((s, k) => slotHtml(s, k + 1)).join("");
    $("rOld").open = open;
  }
  function renderAll() { folderOpts("cFolder"); folderOpts("rFolder"); renderChart(); renderRecs(); }
  window.addEventListener("rm-now", renderAll);
  window.addEventListener("rm-ready", renderAll);
  async function load(path) { const r = await fetch(path + "?t=" + Date.now(), {cache: "no-store"}); if (!r.ok) throw new Error(r.status); return r.json(); }
  load("music/charts.json").then(j => { charts = j; renderAll(); }).catch(() => { $("cList").innerHTML = '<div class="empty">차트를 불러오지 못했습니다.</div>'; });
  const loadRecs = () => load("music/recs.json").then(j => { recs = j; renderAll(); }).catch(() => { if (!recs) $("rNow").innerHTML = '<div class="empty">아직 추천이 없습니다.</div>'; });
  loadRecs(); setInterval(loadRecs, 10 * 60 * 1000);
  renderAll();
}
</script>"""
install_js = L(1739, 1755)
out = "\n".join([head, css, "</head>\n<body>", splash, "", '<div class="wrap">', header, nav, music_pane, chart_pane, "</div>", "",
  '<div id="ytWrap" aria-hidden="true"><div id="ytPlayer"></div><div id="ytPlayer2"></div></div>',
  tabs_js, "<script>", music_js, "</script>", chart_js, install_js, "", "</body>", "</html>", ""])
open(sys.argv[2], "w", encoding="utf-8").write(out)
print(len(out))
