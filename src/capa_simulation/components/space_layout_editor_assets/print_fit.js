// 레이아웃 인쇄(Space 층 도면 도구 줄 「레이아웃 인쇄」)의 맞추는 셈 — DOM 없는 순수 함수와 기본값 표.
//
// 등록 때 `editor.js` 앞에 이어 붙어 한 ES 모듈이 된다(`space_layout_editor._EDITOR`) — 맨 위 이름은 모두 `print` · `PRINT_` 로
// 시작하고 `import` · `export` 를 쓰지 않는다. 도면 재료를 받아 「1칸이 종이에서 몇 mm 인가 · 설비명을 어떤 꼴(한 줄 · 두 줄 · 공통
// 앞글자 뗌)로 몇 pt 에 쓰나 · 몇 장으로 나누나 · 기둥 이름을 어디로 비키나 · 제목 칸을 어떻게 놓나」 를 평범한 자료로 돌려준다.
// 글자 폭은 `em(text, weight)`(글자 크기 1 일 때의 폭)로 받는다 — 인쇄 때 브라우저가 실제 글꼴로 재어 넘기고, node 시험은 어림을
// 넘긴다. 좌표는 도면 단위(칸)이고 위가 0 이다(`svgTop` 뒤 — y 아래로). 종이 쪽 값은 mm · pt 다.
// `tests/test_space_print_fit_js.py` 가 이 파일 전체를 node 로 돌린다. React 로 옮길 때 이 몫은 그대로 들고 간다.

// 기본값 · 고를 값(2026-12-01 요청 첫 판 — 결정 보드 권장안을 임시 기본값으로 둔 표, 사용자 답 대기). 권장안을 바꾸면 이 표 한 곳을
// 고친다. 용지는 세로 기준 mm 이고 방향은 도면 모양에 맞춰 저절로 고른다(`printOrient`).
const PRINT_SETTINGS = Object.freeze({
  papers: Object.freeze([
    Object.freeze({ id: 'A4', w: 210, h: 297 }),
    Object.freeze({ id: 'A3', w: 297, h: 420 }),
  ]),
  paper: 'A4',
  minPts: Object.freeze([6, 7, 8]),
  minPt: 7,
  // 0 은 「여백 없음」(테두리 없는 인쇄가 되는 프린터 · 플로터). 기본 5mm 는 프린터가 못 찍는 가장자리 몫이다.
  margins: Object.freeze([5, 0]),
  margin: 5,
  // 층 전체 · 지금 고른 호기 범위(「고른 곳 보기」 와 같은 둘레 `pickPad`).
  scopes: Object.freeze(['floor', 'pick']),
  scope: 'floor',
  // 한 장에 안 들어가면 두 줄 → 공통 앞글자 떼기 → 여러 장(이 쪽 수까지). 그래도 남는 이름은 숨김 수로 알린다.
  maxSheets: 9,
  // 여러 장을 이어 붙일 겹침(mm).
  sheetOverlap: 10,
  // 글자(pt) — 설비명 상한 · Main 설비명 · 기둥 · 영역 · 그 밖 요소 이름표 · 제목 칸 · 제목.
  unitMaxPt: 9,
  groupPt: 8,
  columnPt: 7,
  zonePt: 8,
  markPt: 8,
  bandPt: 8,
  titlePt: 11,
  // 설비 상자 안 이름이 쓸 폭 · 높이 비율과 줄 간격.
  fillW: 0.92,
  fillH: 0.86,
  lineGap: 1.18,
  // 공통 앞글자 — 이 층 설비명의 이 몫 이상이 같이 가진, 구분자로 끝나는 앞글자(이 글자 수 이하).
  prefixShare: 0.8,
  prefixMax: 8,
  // 제목 칸 최소 높이 · 칸 사이 틈 · 줄 높이 배수(mm · 배).
  bandMin: 14,
  bandGap: 4,
  bandLine: 1.35,
  // 「!」 · 운영 비가동 표지 반지름(mm) — 상자 위 변에 반쯤 걸쳐 세우고, 이름 자리는 그만큼 내린다.
  badgeMm: 1.1,
  // 「고른 곳」 둘레(칸).
  pickPad: 3,
})

// 1pt = 25.4 / 72 mm.
const PRINT_PT_MM = 25.4 / 72
// 공통 앞글자 · 두 줄을 끊는 구분자.
const PRINT_CUTS = '-_ /.'

// 이 브라우저가 기억한 값(`stored`)을 고를 수 있는 값으로 거른다 — 없거나 망가진 칸은 기본값.
function printChoice(stored) {
  const raw = stored && typeof stored === 'object' ? stored : {}
  const pick = (value, list, fallback) => (list.includes(value) ? value : fallback)
  return {
    paper: pick(raw.paper, PRINT_SETTINGS.papers.map((paper) => paper.id), PRINT_SETTINGS.paper),
    minPt: pick(raw.minPt, PRINT_SETTINGS.minPts, PRINT_SETTINGS.minPt),
    margin: pick(raw.margin, PRINT_SETTINGS.margins, PRINT_SETTINGS.margin),
    scope: pick(raw.scope, PRINT_SETTINGS.scopes, PRINT_SETTINGS.scope),
  }
}

// 용지 id → {id, w, h}(세로 기준). 모르는 id 는 기본 용지.
function printPaper(id) {
  return PRINT_SETTINGS.papers.find((paper) => paper.id === id)
    || PRINT_SETTINGS.papers.find((paper) => paper.id === PRINT_SETTINGS.paper)
}

// 한 장에 범위(view {w, h})를 넣을 때 1칸 = mm — 용지 w × h, 여백 margin, 아래 제목 칸 band.
function printFitMpu(view, w, h, margin, band) {
  const roomW = w - 2 * margin
  const roomH = h - 2 * margin - band
  if (!(view.w > 0) || !(view.h > 0) || roomW <= 0 || roomH <= 0) return 0
  return Math.min(roomW / view.w, roomH / view.h)
}

// 방향 고르기 — 가로 · 세로 가운데 1칸이 더 큰 쪽(같으면 범위가 넓적하면 가로). {w, h, landscape}.
function printOrient(view, paper, margin, band) {
  const portrait = printFitMpu(view, paper.w, paper.h, margin, band)
  const landscape = printFitMpu(view, paper.h, paper.w, margin, band)
  const wide = landscape > portrait + 1e-9 || (Math.abs(landscape - portrait) <= 1e-9 && view.w >= view.h)
  return wide ? { w: paper.h, h: paper.w, landscape: true } : { w: paper.w, h: paper.h, landscape: false }
}

// 두 줄로 끊기 — 구분자 뒤 자리 가운데 두 줄 중 긴 줄이 가장 짧은 곳. 구분자가 없으면 가운데 글자. 한 글자면 null.
function printSplitTwo(name, em) {
  const chars = [...name]
  if (chars.length < 2) return null
  const cuts = []
  for (let i = 1; i < chars.length; i += 1) if (PRINT_CUTS.includes(chars[i - 1])) cuts.push(i)
  if (!cuts.length) cuts.push(Math.ceil(chars.length / 2))
  let best = null
  for (const cut of cuts) {
    const lines = [chars.slice(0, cut).join('').trimEnd(), chars.slice(cut).join('').trimStart()]
    if (!lines[0] || !lines[1]) continue
    const wide = Math.max(em(lines[0], 600), em(lines[1], 600))
    if (!best || wide < best.em - 1e-9) best = { lines, em: wide }
  }
  return best ? best.lines : null
}

// 이 층 설비명의 공통 앞글자 — `prefixShare` 몫 이상이 같이 가진, 구분자로 끝나는 가장 긴 앞글자(`prefixMax` 글자 이하). 떼고 남는
// 글이 비는 이름은 그 앞글자를 갖지 않은 것으로 센다. 없으면 빈 글.
function printCommonPrefix(names) {
  const list = names.filter((name) => typeof name === 'string' && name)
  if (!list.length) return ''
  const counts = new Map()
  for (const name of list) {
    const chars = [...name]
    for (let i = 1; i < chars.length && i <= PRINT_SETTINGS.prefixMax; i += 1) {
      if (!PRINT_CUTS.includes(chars[i - 1])) continue
      const head = chars.slice(0, i).join('')
      counts.set(head, (counts.get(head) || 0) + 1)
    }
  }
  let prefix = ''
  for (const [head, count] of counts) {
    if (count >= list.length * PRINT_SETTINGS.prefixShare && [...head].length > [...prefix].length) prefix = head
  }
  return prefix
}

// 모듈 묶음 칸에 쓸 끝 글자 — 묶음 모듈 이름의 공통 앞부분을 뗀 나머지(구분자는 걷음). 앞부분이 숫자 가운데서 끊기면 그 숫자
// 처음으로 물린다(`M-10` · `M-11` → `10` · `11`). 나머지가 비면 이름 그대로. {이름: 끝 글자}.
function printModuleTails(names) {
  const list = names.map((name) => [...String(name)])
  const out = {}
  if (!list.length) return out
  let cut = Math.min(...list.map((chars) => chars.length))
  for (const chars of list) {
    let k = 0
    while (k < cut && chars[k] === list[0][k]) k += 1
    cut = k
  }
  const digit = (ch) => ch >= '0' && ch <= '9'
  if (list.length > 1) {
    while (cut > 0 && digit(list[0][cut - 1]) && list.some((chars) => cut < chars.length && digit(chars[cut]))) cut -= 1
  }
  names.forEach((name, i) => {
    let tail = list[i].slice(cut).join('')
    while (tail && PRINT_CUTS.includes(tail[0])) tail = tail.slice(1)
    out[String(name)] = tail || String(name)
  })
  return out
}

// 설비명이 시도할 꼴 — 한 줄 → 두 줄 → (공통 앞글자를 가졌으면) 뗀 한 줄 → 뗀 두 줄. 모듈 칸은 끝 글자 한 줄만(끝 글자가 이름
// 그대로면 — 묶음 이름이 서로 앞부분을 나누지 않으면 — 보통 차례).
function printLabelTries(name, prefix, tail, em) {
  if (tail && tail !== name) return [{ kind: 'module', lines: [tail] }]
  const tries = [{ kind: 'one', lines: [name] }]
  const two = printSplitTwo(name, em)
  if (two) tries.push({ kind: 'two', lines: two })
  if (prefix && name.startsWith(prefix) && name.length > prefix.length) {
    const short = name.slice(prefix.length)
    tries.push({ kind: 'prefix', lines: [short] })
    const shortTwo = printSplitTwo(short, em)
    if (shortTwo) tries.push({ kind: 'prefix', lines: shortTwo })
  }
  return tries
}

// 상자(이름 자리 {w, h} — 칸) 안에서 줄들이 설 글자 크기(pt, 0.5 단위로 내림, `maxPt` 위로 자름). 1칸 = mpu mm.
function printLabelPt(room, lines, mpu, em, maxPt) {
  const wide = Math.max(...lines.map((line) => em(line, 600)), 1e-9)
  const byW = (room.w * PRINT_SETTINGS.fillW * mpu) / (wide * PRINT_PT_MM)
  const byH = (room.h * PRINT_SETTINGS.fillH * mpu) / (lines.length * PRINT_SETTINGS.lineGap * PRINT_PT_MM)
  return Math.floor(Math.min(byW, byH, maxPt) * 2 + 1e-6) / 2
}

// 줄들이 minPt 로 서려면 1칸이 몇 mm 여야 하나. 이름 자리 높이에서 빼는 표지 몫(reserveMm — 종이 mm 고정)을 함께 본다.
function printNeedMpu(box, reserveMm, lines, minPt, em) {
  const wide = Math.max(...lines.map((line) => em(line, 600)), 1e-9)
  const byW = (wide * minPt * PRINT_PT_MM) / (box.w * PRINT_SETTINGS.fillW)
  const byH = (lines.length * PRINT_SETTINGS.lineGap * minPt * PRINT_PT_MM / PRINT_SETTINGS.fillH + reserveMm) / box.h
  return Math.max(byW, byH)
}

// 표지(「!」 · 운영 비가동) 자리 — 상자 위 변에 반쯤 걸친 원. 반지름은 종이 `badgeMm`(상자 폭 0.2 배 위로 자름), 이름 자리는 반지름만큼
// 내린다. 표지가 없으면 null. {r, top, flag {cx, cy}, offline {cx, cy}, reserve}(칸).
function printBadge(unit, mpu) {
  if (!unit.flag && !unit.offline) return null
  const r = Math.min(PRINT_SETTINGS.badgeMm / mpu, unit.w * 0.2, unit.h * 0.25)
  const cy = unit.top
  return {
    r,
    flag: unit.flag ? { cx: unit.x + unit.w - r * 1.2, cy } : null,
    offline: unit.offline ? { cx: unit.x + r * 1.2, cy } : null,
    reserve: r,
  }
}

// 두 상자 {x, y, w, h} 가 겹친 넓이.
function printOverlap(a, b) {
  const w = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x)
  const h = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y)
  return w > 0 && h > 0 ? w * h : 0
}

// 여러 장 나누기 — cols × rows ≤ maxSheets 가운데 1칸이 need 이상이 되는 가장 적은 쪽 수(같으면 1칸이 큰 쪽). 아무 나눔도
// need 에 못 미치면 1칸이 가장 큰 나눔. 쪽마다 겹침 overlap mm. {cols, rows, mpu}.
function printSplit(view, need, sheet, margin, band) {
  const tileW = sheet.w - 2 * margin
  const tileH = sheet.h - 2 * margin - band
  const overlap = PRINT_SETTINGS.sheetOverlap
  let best = null
  let biggest = null
  for (let cols = 1; cols <= PRINT_SETTINGS.maxSheets; cols += 1) {
    for (let rows = 1; cols * rows <= PRINT_SETTINGS.maxSheets; rows += 1) {
      const mpu = Math.min((tileW * cols - overlap * (cols - 1)) / view.w, (tileH * rows - overlap * (rows - 1)) / view.h)
      if (!(mpu > 0)) continue
      const pages = cols * rows
      const option = { cols, rows, mpu }
      if (mpu >= need - 1e-9 && (!best || pages < best.cols * best.rows || (pages === best.cols * best.rows && mpu > best.mpu))) best = option
      if (!biggest || mpu > biggest.mpu + 1e-9 || (Math.abs(mpu - biggest.mpu) <= 1e-9 && pages < biggest.cols * biggest.rows)) biggest = option
    }
  }
  return best || biggest
}

// 나눈 쪽마다 볼 범위(칸)와 종이 위 도면 자리(mm). 쪽이 하나인 방향은 범위 전체를 가운데에, 여럿인 방향은 같은 걸음으로 겹쳐 덮는다.
function printWindows(view, split, sheet, margin, band) {
  const { cols, rows, mpu } = split
  const roomW = sheet.w - 2 * margin
  const roomH = sheet.h - 2 * margin - band
  const winW = cols === 1 ? view.w : Math.min(view.w, roomW / mpu)
  const winH = rows === 1 ? view.h : Math.min(view.h, roomH / mpu)
  const stepX = cols > 1 ? (view.w - winW) / (cols - 1) : 0
  const stepY = rows > 1 ? (view.h - winH) / (rows - 1) : 0
  const out = []
  for (let r = 0; r < rows; r += 1) {
    for (let c = 0; c < cols; c += 1) {
      out.push({
        index: out.length,
        col: c,
        row: r,
        window: { x: view.x + c * stepX, top: view.top + r * stepY, w: winW, h: winH },
        map: { left: margin + (roomW - winW * mpu) / 2, top: margin, w: winW * mpu, h: winH * mpu },
      })
    }
  }
  return out
}

// 기둥 이름 자리 — 기둥 가운데에 서고, 다른 이름(설비명 · Main 설비명 · 영역 이름표 · 앞서 놓은 기둥 이름)과 겹치면 둘레 넷(위 ·
// 오른쪽 · 아래 · 왼쪽) 가운데 덜 겹치는 곳으로 비킨다(같으면 그 차례, 가운데가 가장 덜 겹치면 그대로). columns 는 [{id, label, x,
// top, w, h}], blockers 는 [{x, y, w, h}](칸), size(label) 는 이름표 {w, h}(칸). [{id, label, x, y, w, h, spot, overlap}] — x · y 는
// 이름표 가운데.
function printColumnSpots(columns, blockers, size) {
  const placed = []
  const out = []
  for (const column of columns) {
    const box = size(column.label)
    const cx = column.x + column.w / 2
    const cy = column.top + column.h / 2
    const gap = Math.max(box.h * 0.15, 0)
    const spots = [
      ['center', cx, cy],
      ['up', cx, column.top - gap - box.h / 2],
      ['right', column.x + column.w + gap + box.w / 2, cy],
      ['down', cx, column.top + column.h + gap + box.h / 2],
      ['left', column.x - gap - box.w / 2, cy],
    ]
    let best = null
    for (const [spot, x, y] of spots) {
      const rect = { x: x - box.w / 2, y: y - box.h / 2, w: box.w, h: box.h }
      let overlap = 0
      for (const other of blockers) overlap += printOverlap(rect, other)
      for (const other of placed) overlap += printOverlap(rect, other)
      if (!best || overlap < best.overlap - 1e-9) best = { spot, x, y, rect, overlap }
      if (spot === 'center' && overlap <= 1e-9) break
    }
    placed.push(best.rect)
    out.push({ id: column.id, label: column.label, x: best.x, y: best.y, w: box.w, h: box.h, spot: best.spot, overlap: best.overlap })
  }
  return out
}

// 템플릿 글(파이썬이 내려준 제목 칸 낱말 — `{date}` · `{mm}` · `{n}` 같은 자리)에 값을 끼운다. 없는 자리는 그대로 둔다.
function printWords(template, values) {
  return String(template || '').replace(/\{(\w+)\}/g, (whole, key) => (Object.hasOwn(values, key) ? String(values[key]) : whole))
}

// 제목 칸 놓기 — 칸 [{text, pt, weight, swatch?, row}] 을 폭 width(mm) 안에 왼쪽부터 늘어놓고 넘치면 다음 줄. row 가 바뀌면 새
// 줄에서 시작한다(제목 줄 · 범례 줄). 견본(swatch)은 글자 앞 정사각형(글자 높이)이다. {height, items: [{…칸, x, y, w}]}(mm, y 는
// 줄 가운데).
function printBand(cells, width, em) {
  const items = []
  let x = 0
  let y = 0
  let lineH = 0
  let row = null
  const gap = PRINT_SETTINGS.bandGap
  for (const cell of cells) {
    const size = cell.pt * PRINT_PT_MM
    const swatch = cell.swatch ? size * 1.15 + size * 0.45 : 0
    const w = swatch + em(cell.text, cell.weight || 400) * size
    const h = size * PRINT_SETTINGS.bandLine
    const fresh = row !== null && cell.row !== row
    if (fresh || (x > 0 && x + w > width + 1e-9)) {
      y += lineH
      x = 0
      lineH = 0
    }
    row = cell.row
    lineH = Math.max(lineH, h)
    items.push({ ...cell, x, w, line: y })
    x += w + gap
  }
  // 줄 가운데(y) — 같은 줄 칸은 그 줄 높이의 가운데에 맞춘다.
  const lines = new Map()
  for (const item of items) lines.set(item.line, Math.max(lines.get(item.line) || 0, item.pt * PRINT_PT_MM * PRINT_SETTINGS.bandLine))
  for (const item of items) item.y = item.line + lines.get(item.line) / 2
  return { height: y + lineH, items }
}

// 어두운 테마 회차의 그룹 색(인라인 #hex · rgb(…)) → 밝은 색. map 은 {대문자 #RRGGBB: 밝은 색}(파이썬 `print.recolor` — 밝은 회차는
// 빈 표). 표에 없거나 색이 아니면 그대로.
function printRecolor(value, map) {
  if (typeof value !== 'string' || !value) return value
  let hex = null
  const text = value.trim()
  if (/^#[0-9a-fA-F]{6}$/.test(text)) hex = text.toUpperCase()
  else {
    const m = /^rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)$/.exec(text)
    if (m) hex = `#${m.slice(1).map((v) => Number(v).toString(16).padStart(2, '0')).join('')}`.toUpperCase()
  }
  return hex && map && Object.hasOwn(map, hex) ? map[hex] : value
}

// 인쇄 짜기 — 도면 재료 · 고른 값 · 글자 폭에서 쪽 · 1칸 · 이름표 자리를 낸다.
// input = {
//   view: {x, top, w, h}                       찍을 범위(칸)
//   units: [{id, name, x, top, w, h, group, flag, offline}]   그 날 보이는 호기(group = 모듈 묶음 열쇠, 묶음이 아니면 null)
//   groups: [{key, name, x, top, w, h, names}] 보이는 모듈 묶음(범위 · 끝 글자를 낼 묶음 모듈 이름 전부 — 숨은 모듈 포함)
//   columns: [{id, label, x, top, w, h}]       이름 있는 기둥
//   zones: [{id, label, x, top, w, h, align}]  영역(이름표 글)
//   settings: printChoice(…)
//   band: [{text, pt, weight, swatch?, row}]   제목 칸 칸(쪽 글은 `bandPage` 자리 — 쪽 수가 정해진 뒤 바뀐다)
//   em(text, weight)
// }
// 돌려줌: {sheet {w, h, landscape, id}, margin, mpu, cols, rows, pages [{index, col, row, window, map}], band {height, top}, units
// [{id, lines, pt, x, y}], hidden [id], prefix, groups [{key, name, pt, x, y, w, h}], zones [{id, label, pt, x, y, w, h}], columns
// [{id, label, pt, x, y, w, h, spot}], badges {id: printBadge}}.
function printPlan(input) {
  const set = printChoice(input.settings)
  const em = input.em
  const view = input.view
  const paper = printPaper(set.paper)
  const margin = set.margin
  const minPt = set.minPt
  const inView = (box) => box.x < view.x + view.w && view.x < box.x + box.w && box.top < view.top + view.h && view.top < box.top + box.h
  const units = (input.units || []).filter(inView)
  // 제목 칸 높이는 1칸을 정하기 전에 잰다(폭은 여백 안 용지 폭 — 방향은 칸 최소 높이로 먼저 고른다).
  const first = printOrient(view, paper, margin, PRINT_SETTINGS.bandMin)
  const bandCells = input.band || []
  const bandLayout = printBand(bandCells, first.w - 2 * margin, em)
  const band = Math.max(PRINT_SETTINGS.bandMin, bandLayout.height + 2)
  const sheet = { ...printOrient(view, paper, margin, band), id: paper.id }
  // 공통 앞글자는 모듈 칸이 아닌 설비명에서 찾는다. 모듈 칸 끝 글자는 묶음마다 — 범위 · 기준일과 상관없이 묶음 모듈 이름 전부로
  // 낸다(「고른 곳」 에 모듈 하나만 걸려도 끝 글자가 이름 전체가 되지 않게). 묶음 이름 목록이 없으면 범위 안 모듈로.
  const byGroup = new Map()
  for (const group of input.groups || []) {
    if (Array.isArray(group.names) && group.names.length) byGroup.set(group.key, group.names.map(String))
  }
  for (const unit of units) {
    if (unit.group && !byGroup.has(unit.group)) {
      byGroup.set(unit.group, units.filter((other) => other.group === unit.group).map((other) => other.name))
    }
  }
  const tails = {}
  for (const names of byGroup.values()) Object.assign(tails, printModuleTails(names))
  const prefix = printCommonPrefix(units.filter((unit) => !unit.group).map((unit) => unit.name))
  const tries = new Map(units.map((unit) => [unit.id, printLabelTries(unit.name, prefix, unit.group ? tails[unit.name] : '', em)]))
  const reserveMm = (unit) => (unit.flag || unit.offline ? PRINT_SETTINGS.badgeMm : 0)
  // 한 장 → 모자라면 여러 장. 쪽 수 상한으로도 닿지 못하는 호기(가장 작은 상자 하나)는 쪽 수를 정하지 않는다 — 그 호기만 숨김
  // 수로 알리고 나머지가 서는 가장 적은 쪽을 고른다(상자 하나 때문에 층 전체가 상한 쪽 수가 되지 않게).
  const fit = printFitMpu(view, sheet.w, sheet.h, margin, band)
  const reach = printSplit(view, Infinity, sheet, margin, band).mpu
  let need = 0
  for (const unit of units) {
    const options = tries.get(unit.id)
    const own = Math.min(...options.map((option) => printNeedMpu(unit, reserveMm(unit), option.lines, minPt, em)))
    if (own <= reach + 1e-9) need = Math.max(need, own)
  }
  const split = need <= fit + 1e-9 ? { cols: 1, rows: 1, mpu: fit } : printSplit(view, need, sheet, margin, band)
  const mpu = split.mpu
  const pages = printWindows(view, split, sheet, margin, band)
  const unitPt = (pt) => (pt * PRINT_PT_MM) / mpu
  // 설비명.
  const placed = []
  const hidden = []
  const badges = {}
  let prefixUsed = false
  for (const unit of units) {
    const badge = printBadge(unit, mpu)
    if (badge) badges[unit.id] = badge
    const reserve = badge ? badge.reserve : 0
    const room = { w: unit.w, h: Math.max(unit.h - reserve, 0) }
    let chosen = null
    for (const option of tries.get(unit.id)) {
      const pt = printLabelPt(room, option.lines, mpu, em, PRINT_SETTINGS.unitMaxPt)
      if (pt >= minPt - 1e-9) { chosen = { ...option, pt }; break }
    }
    if (!chosen) { hidden.push(unit.id); continue }
    if (chosen.kind === 'prefix') prefixUsed = true
    const size = unitPt(chosen.pt)
    const wide = Math.max(...chosen.lines.map((line) => em(line, 600))) * size
    const tall = chosen.lines.length * size * PRINT_SETTINGS.lineGap
    const cx = unit.x + unit.w / 2
    const cy = unit.top + reserve + room.h / 2
    placed.push({ id: unit.id, lines: chosen.lines, pt: chosen.pt, x: cx, y: cy, box: { x: cx - wide / 2, y: cy - tall / 2, w: wide, h: tall } })
  }
  // Main 설비명 — 묶음 범위 위(캔버스 위 끝을 넘으면 아래, 그것도 넘으면 안쪽 위 띠)에 흰 알약으로 한 번.
  const groupPt = Math.min(Math.max(PRINT_SETTINGS.groupPt, minPt), PRINT_SETTINGS.unitMaxPt)
  const groups = []
  for (const group of input.groups || []) {
    if (!inView(group)) continue
    const size = unitPt(groupPt)
    const w = em(group.name, 800) * size + size * 0.9
    const h = size * 1.5
    const gap = size * 0.25
    const canvasH = input.canvasH ?? view.top + view.h
    let y = group.top - gap - h / 2
    if (y - h / 2 < 0) y = group.top + group.h + gap + h / 2
    if (y + h / 2 > canvasH) y = group.top + gap + h / 2
    groups.push({ key: group.key, name: group.name, pt: groupPt, x: group.x + group.w / 2, y, w, h })
  }
  // 영역 이름표 — 위 변 안쪽, 고른 정렬(왼쪽 · 가운데 · 오른쪽).
  const zonePt = Math.max(PRINT_SETTINGS.zonePt, minPt)
  const zones = []
  for (const zone of input.zones || []) {
    if (!zone.label || !inView(zone)) continue
    const size = unitPt(zonePt)
    const w = em(zone.label, 700) * size + size * 0.9
    const h = size * 1.6
    const left = zone.align === 'center' ? (zone.w - w) / 2 : zone.align === 'right' ? zone.w - w : 0
    zones.push({ id: zone.id, label: zone.label, pt: zonePt, x: zone.x + left, y: zone.top, w, h })
  }
  // 기둥 이름 — 위 이름표들을 피해 놓는다.
  const columnPt = Math.max(PRINT_SETTINGS.columnPt, minPt)
  const blockers = [
    ...placed.map((label) => label.box),
    ...groups.map((g) => ({ x: g.x - g.w / 2, y: g.y - g.h / 2, w: g.w, h: g.h })),
    ...zones.map((z) => ({ x: z.x, y: z.y, w: z.w, h: z.h })),
  ]
  const columnSize = (label) => {
    const size = unitPt(columnPt)
    return { w: em(label, 700) * size, h: size * 1.2 }
  }
  const columns = printColumnSpots((input.columns || []).filter((column) => column.label && inView(column)), blockers, columnSize)
    .map((spot) => ({ ...spot, pt: columnPt }))
  return {
    sheet,
    margin,
    mpu,
    cols: split.cols,
    rows: split.rows,
    pages,
    band: { height: band, top: margin + Math.max(...pages.map((page) => page.map.h)) },
    units: placed.map(({ box, ...rest }) => rest),
    hidden,
    prefix: prefixUsed ? prefix : '',
    groups,
    zones,
    columns,
    badges,
  }
}

// 요소 이름표 글자(pt) — 고른 크기(fontSize — 도면 1칸이 화면 8px 일 때의 px)는 pt 로(× 0.75), 고르지 않으면 `markPt`. 늘 minPt 이상.
function printMarkPt(fontSize, minPt) {
  const chosen = Number(fontSize) > 0 ? Math.round(Number(fontSize) * 0.75 * 2) / 2 : PRINT_SETTINGS.markPt
  return Math.max(chosen, minPt)
}

// 인쇄 전용 문서의 쪽 서식 — 그 문서만의 용지 · 여백 0(앱 전역 인쇄 여백과 부딪히지 않는다). 쪽 안 여백은 도면 자리가 들인다.
function printPageCss(sheet) {
  const w = `${+sheet.w.toFixed(2)}mm`
  const h = `${+sheet.h.toFixed(2)}mm`
  return [
    `@page { size: ${w} ${h}; margin: 0; }`,
    'html, body { margin: 0; padding: 0; background: #fff; }',
    '* { -webkit-print-color-adjust: exact; print-color-adjust: exact; }',
    `.lp-sheet { position: relative; width: ${w}; height: ${h}; overflow: hidden; break-after: page; }`,
    '.lp-sheet:last-child { break-after: auto; }',
    '.lp-sheet > svg { position: absolute; display: block; overflow: hidden; }',
  ].join('\n')
}
