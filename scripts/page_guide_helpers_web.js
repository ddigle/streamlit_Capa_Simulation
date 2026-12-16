// Purpose: 따라하기 가이드 촬영기가 새 화면(React)에 심는 도우미 — window.__g 의 화면 이름에 기댄 몫만 새 화면 표지로 바꾼다.
// scripts/page_guide_capture_web.py 가 page_guide_helpers.js 바로 뒤에 붙인다. 낱말(계획의 표적 · 동작)은 지금 화면 판과 같다.
(()=>{ const g = window.__g; if (!g || g.web) return; g.web = true;
const ICON = '.capa-icon, .capa-badge-count, [class*="chevron"]';
const FIELD = 'input:not([type=hidden]),select,textarea,button:not([class*="help"])';
const keyed = (k, root)=> [...(root||document).querySelectorAll('[data-key="'+CSS.escape(k)+'"]')];
g.txt = (e)=>{ if(!e) return ''; let s=e.innerText||e.textContent||''; e.querySelectorAll(ICON).forEach(i=>{ const t=(i.innerText||i.textContent||''); if(t) s=s.replace(t,''); }); return g.norm(s); };
// 사이드바 조회 조건 칸(지금 key `condition_field_<이름>`)은 새 화면에서 이름표(data-slug)가 든 칸이다 — 이름 줄까지 한 칸.
const condition = (slug)=> [...document.querySelectorAll('.capa-condition[data-slug="'+slug+'"]')].filter(g.vis)[0] || null;
// HOME 그림(지금 key — 라벨 칸 · 달 칸)은 새 화면에서 라벨 줄 · 달 줄 안의 그림 차례다. 접힌 그림(상세 B/N)은 같은 자리의 마지막 것이 보인다.
const PLOTS = {production_lob:0, plan_detail:1, key_process_heatmap:2, bottleneck_detail:-1};
const plot = (k)=>{ const m=k.match(/^(production_lob|plan_detail|key_process_heatmap|bottleneck_detail)_(labels|months)$/); if(!m) return null; const row=document.querySelector(m[2]==='labels' ? '[data-key="production_lob_label_canvas"]' : '.capa-home-month-canvas'); return row ? [...row.querySelectorAll('.js-plotly-plot')].at(PLOTS[m[1]]) || null : null; };
// 새 화면이 이름표를 달지 않은 묶음 — 지금 key 이름으로 부른다
const PLACES = {space_color_groups:'.capa-space-groups'};
const place = (k)=> PLACES[k] ? [...document.querySelectorAll(PLACES[k])].filter(g.vis)[0] || null : null;
g.key = (k)=>{ const all=[...keyed(k), ...document.querySelectorAll('[data-testid="'+CSS.escape(k)+'"]')]; const slot=k.match(/^condition_field_(\w+)$/); return all.find(g.vis) || all[0] || (slot && condition(slot[1])) || plot(k) || place(k); };
g.main = ()=> [...document.querySelectorAll('section.capa-screen')].find(g.vis) || null;
g.idle = ()=>{ const a=document.querySelector('[data-testid="stApp"]'); if(!a) return 'noapp'; const busy=document.querySelector('.capa-progress[data-active]'); return busy ? 'running' : a.getAttribute('data-test-script-state'); };
g.toasts = ()=> [...document.querySelectorAll('[data-testid="capa-toasts"] > *')].filter(g.vis).length;
g.dialog = ()=> [...document.querySelectorAll('dialog[open],[role="dialog"]')].filter(g.vis).pop() || null;
// 글로 찾는 표적은 열린 팝업 · 팝오버 안부터(안쪽 저장 단추가 여는 단추와 이름이 같다)
g.dialogFirst = (fn)=>{ const d=g.dialog(), pop=g.popover(); return (pop && fn(pop)) || (d && fn(d)) || fn(null); };
// 누를 글 — 본문의 것부터(같은 글이 사이드바 카드에도 있을 수 있다), 그 안에서 문서 차례. 화면 탭 줄은 뺀다(본문 탭만 탭이다).
g.btns = (text, scope)=>{ const sc=g.scope(scope); if(!sc) return []; const m=g.main(); const all=[...sc.querySelectorAll('button,[role="button"],a,[role="tab"],label,summary')].filter(b=>!b.closest('.capa-page-tabs') && g.vis(b) && (g.txt(b)===text || b.getAttribute('aria-label')===text)); return m ? [...all.filter(b=>m.contains(b)), ...all.filter(b=>!m.contains(b))] : all; };
g.tab = (t, scope)=>{ const sc=g.scope(scope)||document; const tabs=[...sc.querySelectorAll('[role="tab"]')].filter(e=>!e.closest('.capa-page-tabs')&&g.vis(e)); return tabs.find(e=>g.txt(e)===t) || tabs.find(e=>g.txt(e).endsWith(t)||g.txt(e).startsWith(t)) || null; };
// 입력칸 하나 — 이름 글(label · legend · 이름 칸)에서 입력칸이 처음 드는 조상까지 올린다
g.widget = (label, scope)=>{ const sc=g.scope(scope)||document;
  const labs=[...sc.querySelectorAll('label,legend,[class*="label"],[class*="Label"],[class*="name"],[class*="caption"]')].filter(l=>g.vis(l)&&g.txt(l)===label);
  for(const lab of labs){ const w=g.up(lab, e=>e.querySelector(FIELD)); if(w && w!==document.body && !w.matches('section.capa-screen,.capa-shell')) return w; }
  const aria=[...sc.querySelectorAll('[aria-label]')].find(e=>g.vis(e)&&e.matches(FIELD)&&e.getAttribute('aria-label')===label);
  return aria ? aria.parentElement : null; };
g.widgetKind = (label)=>{ const c=g.fillInput(label); if(!c) return null; if(c.tagName==='SELECT') return 'select'; return c.tagName==='BUTTON' ? 'stSelectbox' : 'stTextInput'; };
g.fillInput = (label)=>{ const w=g.fillWidget(label); return w && [...w.querySelectorAll(FIELD)].filter(g.vis)[0]; };
// 고르기 칸(select) — 글에 값이 든 첫 항목을 골라 바뀜을 알린다
g.pickOption = (label, value)=>{ const c=g.fillInput(label); if(!c || c.tagName!=='SELECT') return false; const o=[...c.options].find(x=>g.norm(x.textContent).includes(value)); if(!o) return false; Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(c, o.value); c.dispatchEvent(new Event('change',{bubbles:true})); return true; };
g.optionFor = (v)=>{ const o=[...document.querySelectorAll('[role="option"],[class*="option"],[class*="menu"] li label')].filter(g.vis).find(x=>g.txt(x).includes(v)); return o ? g.R(o) : null; };
g.dialogQuiet = ()=>{ const d=g.dialog(); return d ? [...d.querySelectorAll('h1,h2,h3,p')].filter(g.vis)[0] || null : null; };
g.isActive = (b)=>{ if(!b) return false; const on=b.querySelector('input'); return !!(on && on.checked) || ['aria-checked','aria-pressed','aria-selected'].some(a=>b.getAttribute(a)==='true') || b.hasAttribute('data-checked'); };
g.sections = ()=>{ const d=g.dialog(); return d ? [...d.querySelectorAll('[role="tablist"],[role="radiogroup"],fieldset')].filter(g.vis)[0] || null : null; };
g.popover = ()=> [...document.querySelectorAll('[class*="popover-panel"],[class*="menu-panel"],[role="menu"]')].filter(g.vis).pop() || null;
g.chart = ()=>{ const m=g.main(); return m ? [...m.querySelectorAll('figure.capa-chart')].filter(g.vis)[0] || null : null; };
g.sectionButton = (t)=>{ const s=g.sections(); return s ? [...s.querySelectorAll('[role="tab"],label,button')].find(b=>g.vis(b)&&g.txt(b)===t) || null : null; };
g.box = (e)=> g.up(e && e.parentElement, x=> parseFloat(getComputedStyle(x).borderTopWidth)>0);
g.headerBand = ()=>{ const e=g.key('app_header'); if(!e) return null; const rs=[...e.querySelectorAll('div')].map(d=>{ const r=document.createRange(); r.selectNodeContents(d); return r.getBoundingClientRect(); }).filter(r=>r.width>0); const b=e.getBoundingClientRect(); const right=Math.max(b.x, ...rs.map(r=>Math.min(r.right, b.right))); return [b.x-12, b.y, right-b.x+18, b.height]; };
// 누를 자리 — 켜기 · 체크는 그 표시(이름 줄 끝 도움말 단추를 누르지 않게), 접기 상자는 머리 단추나 summary
g.clickable = (v)=>{ if(!v || Array.isArray(v) || /^(BUTTON|A|SUMMARY|INPUT)$/.test(v.tagName)) return v||null; if(v.tagName==='LABEL') return v.querySelector('[class*="track"],[class*="check-box"],[class*="checkbox-box"]') || v; if(v.tagName==='DETAILS') return v.querySelector('summary')||v; return v.querySelector(':scope > button[aria-expanded], :scope > [class*="head"] button[aria-expanded], :scope > button') || v; };
// 사이드바 아래 꼬리말이 덮은 칸도 화면 안이라고 세지 않는다 — 눌러서 닿지 않으면 가운데로 굴린다
const prep = g.prepClick;
g.prepClick = (v)=>{ const e=g.clickable(v); if(e && !Array.isArray(e) && g.hit(e)!=='ok') e.scrollIntoView({block:'center', inline:'nearest'}); return prep(v); };
g.mainTop = ()=>{ const m=g.main(); if(m) m.scrollTop=0; return 1; };
g.scrollTo = (v, o)=>{ if(!v||Array.isArray(v)) return false; v.scrollIntoView({block:o.block}); if(o.offset){ const m=g.up(v.parentElement, e=>/auto|scroll/.test(getComputedStyle(e).overflowY)&&e.scrollHeight>e.clientHeight+1); if(m) m.scrollBy(0,o.offset); } return true; };
g.navs = ()=> [...document.querySelectorAll('.capa-sidebar a[data-nav]')];
g.openGroupOf = (t)=>{ const heads=[...document.querySelectorAll('.capa-nav-box-head[aria-expanded="false"]')]; const a=g.navs().find(x=>g.txt(x)===t); if(a && g.vis(a)) return null; const box=a && a.closest('.capa-nav-box'); const head=box ? box.querySelector('.capa-nav-box-head[aria-expanded="false"]') : heads[0]; if(!head) return null; head.scrollIntoView({block:'center'}); return g.R(head); };
g.textBox = (t)=> g.dialogFirst(s=>g.text(t, s || g.main())) || g.text(t);
g.pageTitle = ()=>{ const e=document.querySelector('.capa-page-tab[data-active]'); return g.vis(e) ? e : null; };
g.mainLink = (t)=>{ const m=g.main(); return m ? [...m.querySelectorAll('a,button')].find(a=>g.vis(a)&&g.txt(a)===t) || null : null; };
g.mainAlert = (t)=>{ const m=g.main(); return m ? [...m.querySelectorAll('[role="alert"],[role="status"],[class*="alert"],[class*="notice"]')].filter(e=>g.vis(e)&&g.txt(e).includes(t))[0] || null : null; };
g.expander = (k)=> g.key(k);
g.keyButton = (k)=>{ const e=g.key(k); return e ? (e.tagName==='BUTTON' ? e : [...e.querySelectorAll('button')].filter(g.vis)[0] || null) : null; };
g.formOf = (label)=>{ const w=g.fillWidget(label); return w && (w.closest('form,[role="dialog"],[class*="panel"]') || w.parentElement); };
g.sidebarScen = ()=> condition('scenario');
g.sidebarBadge = ()=>{ const c=condition('scenario'); const s=c && c.querySelector('.capa-condition-status'); return g.vis(s) ? s : null; };
g.changesChip = ()=> [...document.querySelectorAll('[data-key="capa-changes-chip"] .capa-chip, #capa-changes-chip')].filter(g.vis)[0] || null;
// 읽기 표 · 편집 표 — 보이는 첫째 · 마지막
const tables = ()=>{ const m=g.dialog()||g.main(); return m ? [...m.querySelectorAll('.capa-table,.cg-root')].filter(g.vis) : []; };
g.grid = ()=> tables()[0] || null;
g.lastGrid = ()=> tables().pop() || null;
const heads = (el)=> [...el.querySelectorAll('[role="columnheader"],thead th')];
const headText = (h)=> g.txt(h.querySelector('.cg-head-label') || h);
g.colIndex = (el, title)=> el ? heads(el).findIndex(h=>headText(h)===String(title)) : -1;
const cellsOf = (row)=> [...row.querySelectorAll('[role="gridcell"],[role="rowheader"],td,tbody th')];
const bodyRows = (el)=> [...el.querySelectorAll('.cg-row,tbody tr')].filter(r=>!r.matches('.cg-head'));
const rowAt = (el, row)=>{ const named=[...el.querySelectorAll('[role="row"][aria-rowindex]')]; return named.length ? named.find(r=>Number(r.getAttribute('aria-rowindex'))===row+2) || null : bodyRows(el)[row] || null; };
const cellAt = (el, col, row)=>{ if(!el) return null; if(row<0) return heads(el)[col] || null; const r=rowAt(el, row); if(!r) return null; return cellsOf(r).find(c=>Number(c.getAttribute('aria-colindex'))===col+1) || cellsOf(r)[col] || null; };
g.cellRect = (el, col, row)=> g.R(cellAt(el, col, row));
g.cellText = (el, col, row)=>{ const c=cellAt(el, col, row); return c ? g.txt(c) : null; };
g.cellData = (el, col, row)=>{ const c=cellAt(el, col, row); const i=c && c.querySelector('input[type=checkbox]'); return i ? i.checked : g.cellText(el, col, row); };
g.revealCell = (el, col, row)=>{ const c=cellAt(el, col, row); if(!c) return false; c.scrollIntoView({block:'nearest', inline:'center'}); return true; };
g.locateCell = (el, s)=>{ if(!el) return null; const col=typeof s.column==='number' ? s.column : g.colIndex(el, s.column); if(col<0) return null; if(typeof s.row==='number') return {col, row:s.row};
  const at=s.rowColumn ? g.colIndex(el, s.rowColumn) : -1; const rows=bodyRows(el); const i=rows.findIndex(r=>{ const cs=cellsOf(r); return at>=0 ? cs[at] && g.txt(cs[at])===String(s.row) : cs.some(c=>g.txt(c)===String(s.row)); });
  if(i<0) return null; const named=rows[i].getAttribute('aria-rowindex'); return {col, row: named ? Number(named)-2 : i}; };
// 그리지 않은 줄을 찾으려고 표 안을 굴린다 — 맨 위로(top) 또는 한 화면 아래로. 더 굴릴 곳이 없으면 거짓
g.gridScroll = (el, top)=>{ const sc=el && (el.querySelector('.cg-scroll') || el); if(!sc) return false; if(top){ sc.scrollTop=0; return true; } const was=sc.scrollTop; sc.scrollTop += Math.max(sc.clientHeight-64, 30); return sc.scrollTop>was; };
g.editRow = (el, row)=>{ const r=el && rowAt(el, row); return r ? g.clip(g.R(r), el) : null; };
g.gridColumn = (el, title)=>{ const c=g.colIndex(el, title); if(c<0) return null; const h=cellAt(el,c,-1), b=cellAt(el,c,0); return h&&b ? g.union([h,b]) : null; };
// 범용 편집 그리드(기준 정보 · 생산 계획) — 지금 보이는 화면의 cg-root
g.egrid = ()=>{ const m=g.main(); const e=m && [...m.querySelectorAll('.cg-root .cg-frame')].find(g.vis); return e || null; };
g.egridFind = (s)=>{ const el=g.egrid(); if(!el) return null; const sc=el.querySelector('.cg-scroll'); const kc=s.rowColumn ? g.colIndex(el, s.rowColumn) : 0, vc=g.colIndex(el, s.column); if(!sc||kc<0||vc<0) return {found:false, end:true};
  const line=bodyRows(el).find(r=>{ const c=cellsOf(r).find(x=>Number(x.getAttribute('aria-colindex'))===kc+1); return c && g.txt(c)===String(s.row); });
  const cell=line && cellsOf(line).find(x=>Number(x.getAttribute('aria-colindex'))===vc+1); if(cell){ const r=cell.getBoundingClientRect(), b=sc.getBoundingClientRect(); if(r.bottom>b.bottom||r.right>b.right||r.left<b.left) cell.scrollIntoView({block:'nearest', inline:'center'}); return {found:true, rect:g.R(cell), text:g.txt(cell)}; }
  return {found:false, end: sc.scrollTop + sc.clientHeight >= sc.scrollHeight - 1}; };
g.egridScroll = (top)=>{ const el=g.egrid(); const sc=el && el.querySelector('.cg-scroll'); if(!sc) return false; if(top) sc.scrollTop=0; else sc.scrollTop += Math.max(sc.clientHeight-64, 30); return true; };
g.egridChanged = ()=>{ const el=g.egrid(); return el ? [...el.querySelectorAll('.cg-cell.is-dirty')].filter(g.vis)[0] || null : null; };
// 시나리오 관리 목록 표
const list = (k)=>{ const e=g.key(k); const t=e && e.querySelector('.smg-grid-table'); return g.vis(t) ? t : null; };
g.listTable = ()=> list('scenario_list_table');
g.listRevisions = ()=> list('scenario_list_revisions');
// 줄은 자리가 없는 묶음(display: contents)이라 칸들의 합이 줄의 자리다
const openRow = ()=>{ const t=g.listTable(); return t ? t.querySelector('.smg-grid-row[data-open]') : null; };
g.listOpenRow = ()=>{ const r=openRow(); return r ? g.union([...r.children]) : null; };
g.listHead = (label)=>{ const t=g.listTable(); return t ? [...t.querySelectorAll('[role="columnheader"]')].find(c=>g.txt(c)===String(label)) || null : null; };
const listAt = (row, label)=>{ const t=g.listTable(); if(!t||!row) return null; const at=[...t.querySelectorAll('[role="columnheader"]')].findIndex(c=>g.txt(c)===String(label)); return at<0 ? null : row.children[at] || null; };
g.listOpenCell = (label)=> listAt(openRow(), label);
g.listRowCell = (name)=>{ const t=g.listTable(); if(!t) return null; const row=[...t.querySelectorAll('.smg-grid-row')].find(r=>{ const c=listAt(r,'시나리오명'); return c && g.txt(c)===String(name); }); const cell=listAt(row,'최신'); if(!cell) return null; if(!g.inView(cell)) cell.scrollIntoView({block:'center'}); return g.R(cell); };
// Space 도면 머리 「설비 찾기」(도면 부품 그림자 DOM)
const shadows = ()=>{ const m=g.main(); return m ? [...m.querySelectorAll('*')].filter(e=>e.shadowRoot).map(e=>e.shadowRoot) : []; };
g.spaceFind = ()=>{ for(const r of shadows()){ const e=r.querySelector('.sle-find'); if(g.vis(e)) return e; } return null; };
// 굴림 칸 안에 보이는 몫만(가로 · 세로)
const inside = (v, region)=>{ if(!v||!region) return v||null; const a=g.asRect(v), b=g.R(region); const x=Math.max(a[0],b[0]), y=Math.max(a[1],b[1]); return [x, y, Math.min(a[0]+a[2],b[0]+b[2])-x, Math.min(a[1]+a[3],b[1]+b[3])-y]; };
// 상세 B/N 에서 누를 칸 — 칸 글 아래 얇은 막대(지금 판이 고르는 빨간 막대)가 든 달 칸 하나
const bar = g.bnCell;
g.bnCell = ()=>{ const r=bar(), keys=g.key('home_bn_keys'); if(!r||!keys) return r; const k=keys.getBoundingClientRect(), w=k.width/Number(keys.getAttribute('aria-colcount')||1); const x=k.left+Math.floor((r[0]-k.left)/w)*w; return [x+3, r[1]-24, w-6, r[3]+30]; };
g.procHead = ()=> g.key('process_detail_header');
g.procMonthCanvas = ()=>{ const box=g.key('process_detail_canvas_frame'), side=g.key('process_detail_side_left'); return side ? inside(box, side) : box; };
g.pfTiles = ()=>{ const d=g.dialog(); return d ? [...d.querySelectorAll('[role="listbox"],[class*="tiles"]')].filter(g.vis)[0] || null : null; };
})()
