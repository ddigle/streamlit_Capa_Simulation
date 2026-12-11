// 레이아웃 인쇄(Space 층 도면 도구 줄 「레이아웃 인쇄」)의 맞추는 셈 — DOM 없는 순수 함수와 기본값 표.
//
// 등록 때 `editor.js` 앞에 이어 붙어 한 ES 모듈이 된다(`space_layout_editor._EDITOR`) — 맨 위 이름은 모두 `print` · `PRINT_` 로
// 시작하고 `import` · `export` 를 쓰지 않는다. 도면 재료를 받아 「1칸이 종이에서 몇 mm 인가 · 설비명을 어떤 꼴(한 줄 · 두 줄 · 공통
// 앞글자 뗌)로 몇 pt 에 쓰나 · 몇 장으로 나누나 · 모듈 묶음을 나눠 그리나 메인 설비 한 객체로 그리나 · Main 설비명 알약 · 영역
// 꼬리표 · 기둥 이름을 어디로 비키나 · 제목 칸을 어떻게 놓나(빠진 설비명 칸 포함)」 를 평범한 자료로 돌려준다. 「고른 곳」 범위는
// 편집기 「고른 곳 보기」 와 한 셈이다(`printFocusView`).
// 글자 폭은 `em(text, weight)`(글자 크기 1 일 때의 폭)로 받는다 — 인쇄 때 브라우저가 실제 글꼴로 재어 넘기고, node 시험은 어림을
// 넘긴다. 좌표는 도면 단위(칸)이고 위가 0 이다(`svgTop` 뒤 — y 아래로). 종이 쪽 값은 mm · pt 다.
// `tests/test_space_print_fit_js.py` 가 이 파일 전체를 node 로 돌린다. React 로 옮길 때 이 몫은 그대로 들고 간다.

// 기본값 · 고를 값(2026-12-01 요청 — 결정 보드 답 B1 ~ B8 · 인쇄 물음 보드 답의 값). 값을 바꾸면 이 표 한 곳을 고친다. 용지는
// 세로 기준 mm 이고 방향은 도면 모양에 맞춰 저절로 고른다(`printOrient`). 최소 글자 기본은 용지마다다(용지 칸 `minPt` — A4 6pt ·
// A3 7pt, 칸이 없는 더 큰 용지는 `minPt`). 용지를 고르면 최소 글자가 그 용지 값으로 돌아가고, 그 뒤 고른 최소 글자는 기억한다.
const PRINT_SETTINGS = Object.freeze({
  papers: Object.freeze([
    Object.freeze({ id: 'A4', w: 210, h: 297, minPt: 6 }),
    Object.freeze({ id: 'A3', w: 297, h: 420, minPt: 7 }),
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
  // 제목 칸 최소 높이 · 칸 사이 틈 · 줄 높이 배수 · 글 위아래 띄움(mm · 배 · mm).
  bandMin: 14,
  bandGap: 4,
  bandLine: 1.35,
  bandLift: 1,
  // 여러 장이면 제목 칸 오른쪽 끝에 서는 전체 속 이 쪽 자리(작은 지도) — 높이(mm)와 띠 폭에서 넘지 않을 몫.
  miniMm: 12,
  miniShare: 0.3,
  // 「!」 · 운영 비가동 표지 반지름(mm) — 상자 위 변에 반쯤 걸쳐 세우고, 이름 자리는 그만큼 내린다.
  badgeMm: 1.1,
  // 「고른 곳」 둘레(칸).
  pickPad: 3,
  // 제목 칸 「이름 빠짐」 칸에 적을 설비명 수 상한 — 더 빠지면 「외 n」(띠에 안 들면 더 적게, 적어도 하나).
  missingMax: 3,
})

// 1pt = 25.4 / 72 mm.
const PRINT_PT_MM = 25.4 / 72
// 공통 앞글자 · 두 줄을 끊는 구분자.
const PRINT_CUTS = '-_ /.'

// 이 브라우저가 기억한 값(`stored`)을 고를 수 있는 값으로 거른다 — 없거나 망가진 칸은 기본값(최소 글자는 그 용지 값).
function printChoice(stored) {
  const raw = stored && typeof stored === 'object' ? stored : {}
  const pick = (value, list, fallback) => (list.includes(value) ? value : fallback)
  const paper = pick(raw.paper, PRINT_SETTINGS.papers.map((item) => item.id), PRINT_SETTINGS.paper)
  return {
    paper,
    minPt: pick(raw.minPt, PRINT_SETTINGS.minPts, printPaperMinPt(paper)),
    margin: pick(raw.margin, PRINT_SETTINGS.margins, PRINT_SETTINGS.margin),
    scope: pick(raw.scope, PRINT_SETTINGS.scopes, PRINT_SETTINGS.scope),
  }
}

// 용지 id → {id, w, h, minPt?}(세로 기준). 모르는 id 는 기본 용지.
function printPaper(id) {
  return PRINT_SETTINGS.papers.find((paper) => paper.id === id)
    || PRINT_SETTINGS.papers.find((paper) => paper.id === PRINT_SETTINGS.paper)
}

// 용지의 최소 글자 기본(pt) — 용지 칸 `minPt`, 칸이 없으면 `minPt`(A3 보다 큰 용지).
function printPaperMinPt(id) {
  const own = printPaper(id).minPt
  return PRINT_SETTINGS.minPts.includes(own) ? own : PRINT_SETTINGS.minPt
}

// 한 장에 범위(view {w, h})를 넣을 때 1칸 = mm — 용지 w × h, 여백 margin, 아래 제목 칸 band.
function printFitMpu(view, w, h, margin, band) {
  const roomW = w - 2 * margin
  const roomH = h - 2 * margin - band
  if (!(view.w > 0) || !(view.h > 0) || roomW <= 0 || roomH <= 0) return 0
  return Math.min(roomW / view.w, roomH / view.h)
}

// 방향 고르기 — 가로 · 세로 가운데 1칸이 더 큰 쪽(같으면 범위가 넓적하면 가로). 제목 칸 높이는 방향마다 다를 수 있다(세로
// band, 가로로 눕힌 용지 wideBand — 폭이 달라 줄 수가 다르다). {w, h, landscape}.
function printOrient(view, paper, margin, band, wideBand = band) {
  const portrait = printFitMpu(view, paper.w, paper.h, margin, band)
  const landscape = printFitMpu(view, paper.h, paper.w, margin, wideBand)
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

// 메인 설비 한 객체로 그리는 묶음의 상자 꼴 차례 — 가장 무거운 상태(2026-12-02 배포 점검 보드 답 D2 (다) — 반출 · 정지 > 반입 전 >
// 보통). 칸마다 보기 화면 호기의 상태 class(`paintUnit` — 반출/이설 예정 노란 테 · 정지 중 빗금 · 반입 전 점선 테)이고, 앞 칸부터
// 모듈 하나라도 그 칸의 꼴을 가지면 그 칸 꼴만 단다. 한 칸 안 꼴(노란 테 · 빗금)은 한 모듈 상자처럼 겹친다. 차례는 이 표 한 곳이다.
const PRINT_BUNDLE_LOOKS = Object.freeze([
  Object.freeze(['is-exitplan', 'is-stopped']),
  Object.freeze(['is-pre']),
])

// 한 객체 묶음 상자의 꼴(`PRINT_BUNDLE_LOOKS` class 목록) — mods 는 묶음 모듈 [{looks}](그 모듈 상자의 상태 class). 어느 칸에도
// 없으면 [](보통).
function printBundleLook(mods) {
  for (const tier of PRINT_BUNDLE_LOOKS) {
    const held = tier.filter((look) => mods.some((unit) => (unit.looks || []).includes(look)))
    if (held.length) return held
  }
  return []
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

// 「고른 곳 보기」 화면 범위 — 고른 것의 바깥 상자 box {minX, minY, maxR, maxT}(아래가 0 인 도면 좌표)에 둘레 `pickPad` 를 둔 상자가
// 전체 보기 상자 base {w, h}(편집기 `baseBox` — 영역 + 여백을 무대 비율로 넓힌 것)에 맞는 배율 z(1 ~ 확대 상한 cap)로 그 가운데를
// 보이고, 영역 canvas {w, h} 둘레 여백 edge 밖으로 나가지 않게 옮긴다(오른쪽은 reserve 만큼 더 — 좁은 편집 서랍, 편집기 `clampView`
// 와 같은 맞춤). 편집기 「고른 곳 보기」 · 목록 줄 찾아가기가 이 셈으로 화면을 옮기고 「고른 곳」 인쇄 범위(`printPickView`)도 이
// 셈이다. {z, x, top, w, h}(칸, 위가 0).
function printFocusView(box, base, canvas, edge, cap, reserve = 0) {
  const pad = PRINT_SETTINGS.pickPad
  const clampTo = (v, lo, hi) => Math.min(Math.max(v, lo), Math.max(lo, hi))
  const z = clampTo(Math.min(base.w / (box.maxR - box.minX + pad * 2), base.h / (box.maxT - box.minY + pad * 2)), 1, cap)
  const w = base.w / z
  const h = base.h / z
  const rawX = (box.minX + box.maxR) / 2 - w / 2
  const rawTop = canvas.h - (box.minY + box.maxT) / 2 - h / 2
  const center = (canvas.w - w) / 2
  const x = w >= canvas.w + edge * 2 ? clampTo(rawX, center, center + reserve) : clampTo(rawX, -edge, canvas.w + edge + reserve - w)
  const top = h >= canvas.h + edge * 2 ? (canvas.h - h) / 2 : clampTo(rawTop, -edge, canvas.h + edge - h)
  return { z, x, top, w, h }
}

// 「고른 곳」 인쇄 범위(칸, 위가 0) — 고른 호기(묶음째) [{x, y, w, h}](y 는 아래가 0 인 도면 좌표)의 「고른 곳 보기」 화면 범위
// (`printFocusView` — 전체 보기 상자 base · 여백 edge · 확대 상한 cap 을 화면과 같게 받는다)를 캔버스 canvas {w, h} 안으로 자른 것.
// 범위 끝에 걸린 곁 호기는 범위 안 몫에 이름을 쓴다(`printPlan`). 고른 것이 없거나 범위가 비면 null.
function printPickView(list, canvas, base, edge, cap) {
  if (!list.length) return null
  const box = {
    minX: Math.min(...list.map((m) => m.x)),
    minY: Math.min(...list.map((m) => m.y)),
    maxR: Math.max(...list.map((m) => m.x + m.w)),
    maxT: Math.max(...list.map((m) => m.y + m.h)),
  }
  const view = printFocusView(box, base, canvas, edge, cap)
  const x0 = Math.max(0, view.x)
  const x1 = Math.min(canvas.w, view.x + view.w)
  const t0 = Math.max(0, view.top)
  const t1 = Math.min(canvas.h, view.top + view.h)
  if (!(x1 > x0) || !(t1 > t0)) return null
  return { x: x0, top: t0, w: x1 - x0, h: t1 - t0 }
}

// 한 축에서 가운데 value · 길이 extent 인 이름표를 범위 [low, low + span] 안으로 민 가운데 — 범위보다 길면 범위 가운데(남는 몫은
// 양쪽으로 나간다).
function printInside(value, low, span, extent) {
  return span >= extent ? Math.min(Math.max(value, low + extent / 2), low + span - extent / 2) : low + span / 2
}

// 요소 이름표(「출입문」 같은 — 화면 자리 규칙대로 선 글) 자리를 찍을 범위 bounds {x, top, w, h} 안으로 — 글 가운데 줄 y, 글 폭 w ·
// 높이 h(칸), 기준 anchor(start · middle · end)는 그대로이고 그만큼 옮긴다(기둥 이름과 같은 밀기 `printInside`). {x, y}.
function printCaptionInside(caption, w, h, bounds) {
  const left = caption.anchor === 'start' ? caption.x : caption.anchor === 'end' ? caption.x - w : caption.x - w / 2
  const cx = printInside(left + w / 2, bounds.x, bounds.w, w)
  return { x: caption.x + (cx - (left + w / 2)), y: printInside(caption.y, bounds.top, bounds.h, h) }
}

// 세로 빈 자리 — 가로 [x0, x1] 에 걸친 막는 상자 blockers [{x, y, w, h, up?, down?}] 를 틈 clear 를 두고 피해, 높이 h 인 상자의 가운데가
// [lo, hi] 안에서 설 수 있는 곳 가운데 want 에 가장 가까운 곳(없으면 null). soft 면 막는 상자가 제 틈(up — 위로, down — 아래로)만큼
// 비킬 수 있는 것으로 본다(`printGroupSpot` 의 설비명 비키기).
function printFreeY(x0, x1, h, lo, hi, want, blockers, clear, soft) {
  if (hi < lo - 1e-9) return null
  const banned = []
  for (const b of blockers) {
    if (!(b.x < x1 + clear && x0 - clear < b.x + b.w)) continue
    const down = soft ? b.down || 0 : 0
    const up = soft ? b.up || 0 : 0
    banned.push([b.y + down - h / 2 - clear, b.y + b.h - up + h / 2 + clear])
  }
  banned.sort((a, b) => a[0] - b[0])
  let best = null
  const consider = (a, b) => {
    if (b < a - 1e-9) return
    const y = Math.min(Math.max(want, a), b)
    if (best === null || Math.abs(y - want) < Math.abs(best - want) - 1e-12) best = y
  }
  let at = lo
  for (const [start, end] of banned) {
    if (start > at) consider(at, Math.min(start, hi))
    at = Math.max(at, end)
    if (at > hi) return best
  }
  consider(at, hi)
  return best
}

// 상자 rect 가 상자들 list 와 겹친 넓이 합.
function printOverlapSum(rect, list) {
  let sum = 0
  for (const other of list) sum += printOverlap(rect, other)
  return sum
}

// Main 설비명 알약 자리 — 묶음 범위 group {x, top, w, h}(칸, 위가 0) 둘레에서 이름과 겹치지 않는 곳. pill {w, h} 는 알약 크기, gap 은 테와
// 띄울 틈, clear 는 이름과 둘 틈. labels 는 비킬 수 있는 설비명 상자 [{x, y, w, h, up, down}](up · down — 제 상자 안에서 위 · 아래로
// 비킬 수 있는 틈), fixed 는 비키지 않는 것(앞서 놓은 알약 · 표지) [{x, y, w, h}]. 갈래 차례:
//   1) 묶음 위 — 바깥 위(화면 자리)에서 테에 걸쳐 안쪽 위 띠까지, 가로는 가운데부터 묶음 · 알약 폭 안에서 비켜 가장 가까운 빈 곳
//   2) 묶음 아래 — 같은 꼴, 3) 테 밖 왼쪽 · 오른쪽 — 세로는 묶음 가운데부터
// 갈래마다 빈 곳이 없으면 설비명을 제 상자 안 틈만큼 비켜 빈 곳을 만들어 본 뒤 다음 갈래로 간다 — 비킨 설비명은 moves [{index,
// dy}](labels 차례 · 칸)이고, fixed 에 닿는 비키기는 쓰지 않는다. 어느 갈래도 안 되면 가장 덜 겹치는 후보. 모든 자리는 찍을 범위
// bounds {x, top, w, h} 안으로 민다.
// {x, y, overlap, moves}.
function printGroupSpot(group, pill, gap, labels, fixed, bounds, clear) {
  const half = { w: pill.w / 2, h: pill.h / 2 }
  const cx = group.x + group.w / 2
  const span = Math.max(pill.w, group.w)
  const shifts = [0]
  for (let k = 1; k * span / 8 <= span / 2 + 1e-9; k += 1) shifts.push((k * span) / 8, (-k * span) / 8)
  const bottom = group.top + group.h
  const middle = group.top + group.h / 2
  const sides = [
    { xs: shifts.map((d) => cx + d), lo: group.top - gap - pill.h, hi: group.top + gap + half.h, want: group.top - gap - half.h },
    { xs: shifts.map((d) => cx + d), lo: bottom - gap - half.h, hi: bottom + gap + pill.h, want: bottom + gap + half.h },
    { xs: [group.x - gap - half.w], lo: group.top, hi: bottom, want: middle },
    { xs: [group.x + group.w + gap + half.w], lo: group.top, hi: bottom, want: middle },
  ]
  // 범위 안으로 — 가로는 밀고, 세로는 범위 안 몫으로 좁힌다(위 끝 묶음의 위 갈래는 안쪽 위 띠가 된다).
  const yLo = bounds.top + half.h
  const yHi = bounds.top + bounds.h - half.h
  const toSpot = (side) => ({
    want: side.want,
    lo: Math.max(side.lo, yLo),
    hi: Math.min(side.hi, yHi),
    xs: side.xs.map((x) => printInside(x, bounds.x, bounds.w, pill.w)),
  })
  const spots = sides.map(toSpot)
  const all = [...labels, ...fixed]
  const rectAt = (x, y) => ({ x: x - half.w, y: y - half.h, w: pill.w, h: pill.h })
  // 갈래마다 비키지 않고 → 비켜 본 뒤 다음 갈래.
  const tries = spots.flatMap((side) => [false, true].map((soft) => [side, soft]))
  for (const [side, soft] of tries) {
    let best = null
    for (const x of side.xs) {
      const y = printFreeY(x - half.w, x + half.w, pill.h, side.lo, side.hi, side.want, all, clear, soft)
      if (y === null) continue
      const cost = Math.abs(y - side.want) + Math.abs(x - side.xs[0])
      if (!best || cost < best.cost - 1e-9) best = { x, y, cost }
    }
    if (!best) continue
    const moves = []
    if (soft) {
      // 알약과 (틈까지) 겹치는 설비명을 가까운 쪽으로 제 틈 안에서 비킨다.
      const top = best.y - half.h - clear
      const end = best.y + half.h + clear
      labels.forEach((label, index) => {
        if (!(label.x < best.x + half.w + clear && best.x - half.w - clear < label.x + label.w)) return
        if (!(label.y < end && top < label.y + label.h)) return
        const dy = label.y + label.h / 2 < best.y ? -Math.min(label.y + label.h - top, label.up || 0) : Math.min(end - label.y, label.down || 0)
        if (dy) moves.push({ index, dy })
      })
    }
    const moved = labels.map((label, index) => {
      const move = moves.find((m) => m.index === index)
      return move ? { ...label, y: label.y + move.dy } : label
    })
    const overlap = printOverlapSum(rectAt(best.x, best.y), [...moved, ...fixed])
    // 비킨 설비명이 앞서 놓은 알약 · 표지에 닿거나 비키고도 알약과 겹치면 이 갈래는 쓰지 않는다(앞선 알약의 겹침 0 을 지킨다).
    if (soft && (overlap > 1e-9 || moves.some((move) => printOverlapSum(moved[move.index], fixed) > 1e-9))) continue
    return { x: best.x, y: best.y, overlap, moves }
  }
  // 빈 곳이 없다 — 갈래마다 몇 자리를 재 가장 덜 겹치는 곳(같으면 앞 차례).
  let least = null
  for (const side of spots) {
    if (side.hi < side.lo - 1e-9) continue
    for (const x of side.xs) {
      for (let k = 0; k <= 8; k += 1) {
        const y = side.lo + ((side.hi - side.lo) * k) / 8
        const overlap = printOverlapSum(rectAt(x, y), all)
        if (!least || overlap < least.overlap - 1e-9) least = { x, y, overlap }
      }
    }
  }
  if (!least) {
    const x = printInside(cx, bounds.x, bounds.w, pill.w)
    const y = printInside(sides[0].want, bounds.top, bounds.h, pill.h)
    least = { x, y, overlap: printOverlapSum(rectAt(x, y), all) }
  }
  return { ...least, moves: [] }
}

// 영역 꼬리표 자리(왼쪽 위 {x, y}, 칸) — 영역 zone {x, top, w, h, align} 의 후보 가운데 이름(blockers — 설비명 · 알약 · 표지 · 앞서 놓은 꼬리표)과
// 덜 겹치는 곳, 같으면 기둥 자리(columns — 기둥 몸통과 기둥 이름이 먼저 설 가운데 자리)와, 그것도 같으면 설비 상자(boxes)와 덜 겹치는
// 곳, 다 같으면 차례. 차례: 고른 정렬의 위 변 안쪽(`top` — 화면 자리) → 그 정렬의 위 변 바로 바깥(`above` — 화면이 덮인 꼬리표를 올리는
// 자리) → 다른 정렬의 위 변 안쪽(`top-left` · `top-center` · `top-right`) · 바깥(`above-…`) → 아래 모서리 안쪽(`bottom-left` ·
// `bottom-right`). 자리마다 찍을 범위 bounds 안으로 민다(그래도 범위 밖으로 나가는 몫이 적은 곳이 먼저). tag {w, h}. {x, y, spot, overlap}.
function printZoneSpot(zone, tag, blockers, boxes, bounds, columns = []) {
  const along = { left: zone.x, center: zone.x + (zone.w - tag.w) / 2, right: zone.x + zone.w - tag.w }
  const chosen = zone.align === 'center' || zone.align === 'right' ? zone.align : 'left'
  const others = ['left', 'center', 'right'].filter((align) => align !== chosen)
  const tries = [
    ['top', along[chosen], zone.top],
    ['above', along[chosen], zone.top - tag.h],
    ...others.map((align) => [`top-${align}`, along[align], zone.top]),
    ...others.map((align) => [`above-${align}`, along[align], zone.top - tag.h]),
    ['bottom-left', along.left, zone.top + zone.h - tag.h],
    ['bottom-right', along.right, zone.top + zone.h - tag.h],
  ]
  const room = { x: bounds.x, y: bounds.top, w: bounds.w, h: bounds.h }
  // 앞 값부터 견준다(1e-9 안이면 같음).
  const less = (a, b) => {
    for (let k = 0; k < a.length; k += 1) if (Math.abs(a[k] - b[k]) > 1e-9) return a[k] < b[k]
    return false
  }
  // 왼쪽 위 끝 start · 길이 extent 를 범위 [low, low + span] 안으로(`printInside` 와 같은 밀기 — 끝 좌표로 셈).
  const inside = (start, extent, low, span) => (span >= extent ? Math.min(Math.max(start, low), low + span - extent) : low + (span - extent) / 2)
  let best = null
  for (const [spot, rawX, rawY] of tries) {
    const x = inside(rawX, tag.w, bounds.x, bounds.w)
    const y = inside(rawY, tag.h, bounds.top, bounds.h)
    const rect = { x, y, w: tag.w, h: tag.h }
    const overlap = printOverlapSum(rect, blockers)
    const score = [Math.max(tag.w * tag.h - printOverlap(rect, room), 0), overlap, printOverlapSum(rect, columns), printOverlapSum(rect, boxes)]
    if (!best || less(score, best.score)) best = { x, y, spot, overlap, score }
  }
  return { x: best.x, y: best.y, spot: best.spot, overlap: best.overlap }
}

// 기둥 이름 자리 — 기둥 가운데에 서고, 다른 이름(설비명 · Main 설비명 · 영역 이름표 · 앞서 놓은 기둥 이름)과 겹치면 둘레 넷(위 ·
// 오른쪽 · 아래 · 왼쪽) 가운데 덜 겹치는 곳으로 비킨다(같으면 그 차례, 가운데가 가장 덜 겹치면 그대로). 자리마다 찍을 범위 bounds
// {x, top, w, h} 안으로 밀어 넣는다 — 종이 끝에서 잘려 안 보이는 이름이 없게(캔버스 가장자리 기둥은 가운데여도 안쪽으로 든다). columns 는
// [{id, label, x, top, w, h}], blockers 는 [{x, y, w, h}](칸), size(label) 는 이름표 {w, h}(칸). [{id, label, x, y, w, h, spot,
// overlap, outside}] — x · y 는 이름표 가운데.
function printColumnSpots(columns, blockers, size, bounds = null) {
  const room = bounds ? { x: bounds.x, y: bounds.top, w: bounds.w, h: bounds.h } : null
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
    for (const [spot, rawX, rawY] of spots) {
      // 범위 밖으로 나가는 자리는 범위 안으로 밀어 넣는다(기둥 곁에 남는다). 이름표가 범위보다 크면 남는 몫이 `outside` 다.
      const x = room ? printInside(rawX, room.x, room.w, box.w) : rawX
      const y = room ? printInside(rawY, room.y, room.h, box.h) : rawY
      const rect = { x: x - box.w / 2, y: y - box.h / 2, w: box.w, h: box.h }
      let overlap = 0
      for (const other of blockers) overlap += printOverlap(rect, other)
      for (const other of placed) overlap += printOverlap(rect, other)
      const outside = room ? Math.max(rect.w * rect.h - printOverlap(rect, room), 0) : 0
      const better = !best || outside < best.outside - 1e-9
        || (Math.abs(outside - best.outside) <= 1e-9 && overlap < best.overlap - 1e-9)
      if (better) best = { spot, x, y, rect, overlap, outside }
      if (spot === 'center' && overlap <= 1e-9 && outside <= 1e-9) break
    }
    placed.push(best.rect)
    out.push({
      id: column.id, label: column.label, x: best.x, y: best.y, w: box.w, h: box.h, spot: best.spot, overlap: best.overlap, outside: best.outside,
    })
  }
  return out
}

// 템플릿 글(파이썬이 내려준 제목 칸 낱말 — `{date}` · `{mm}` · `{n}` 같은 자리)에 값을 끼운다. 없는 자리는 그대로 둔다.
function printWords(template, values) {
  return String(template || '').replace(/\{(\w+)\}/g, (whole, key) => (Object.hasOwn(values, key) ? String(values[key]) : whole))
}

// 띠 높이를 잴 때 1칸 자리에 넣는 가장 넓은 값 — 「고른 곳」 도 전체 보기의 확대 상한(8배) 범위보다 좁지 않아 층이 30칸보다 좁지
// 않으면 1칸은 100mm 를 넘지 않는다.
const PRINT_WIDEST = Object.freeze({ mm: '00.00' })

// 종이에 싣지 않는 화면 표지의 범례 칸 모양(`look`) — 「필요 단축」 배지의 임박 테는 배지째 종이에 싣지 않는다.
const PRINT_SCREEN_ONLY_LOOKS = Object.freeze(['imminent'])

// 제목 칸 「이름 빠짐」 칸 재료 — 빠진 설비명 names 가운데 앞 count 개(종이가 뗀 공통 앞글자 prefix 는 떼고 쓴다)와 나머지 수.
// {n, names, more}.
function printMissing(names, prefix, count) {
  const cut = (name) => (prefix && name.startsWith(prefix) && name.length > prefix.length ? name.slice(prefix.length) : name)
  const shown = names.slice(0, Math.max(count, 0)).map((name) => cut(String(name)))
  return { n: names.length, names: shown, more: names.length - shown.length }
}

// 제목 칸 칸 — 낱말 words(파이썬 `print.words` — 여기서는 `{…}` 자리에 값만 끼운다)와 범례 칸 entries(화면 범례 칸 — `look` ·
// `fill` 견본 재료)로 짓는다. values = {asOf, today, mm, page, pages, prefix, assumption, missing}: 값이 빈 칸은 싣지 않고, 쪽 글은
// 여러 장일 때만, 가정 배치 표지와 빠진 설비명 칸(missing — `printMissing`, 「이름 빠짐 n — A · B 외 k」)은 굵게(strong). 종이에
// 없는 표지의 범례 칸(`PRINT_SCREEN_ONLY_LOOKS`)은 뺀다.
// [{text, pt, weight, row, strong?, swatch? {look, fill}}].
function printTitleCells(words, values, entries) {
  const said = words || {}
  const cells = [{ text: String(said.title || ''), pt: PRINT_SETTINGS.titlePt, weight: 700, row: 0 }]
  const add = (text, extra) => { if (text) cells.push({ text, pt: PRINT_SETTINGS.bandPt, weight: 400, row: 0, ...extra }) }
  if (values.asOf) add(printWords(said.asOf, { date: values.asOf }))
  if (values.assumption) add(String(said.assumption || ''), { weight: 700, strong: true })
  add(String(said.scenario || ''))
  if (values.today) add(printWords(said.printed, { date: values.today }))
  add(printWords(said.scale, { mm: values.mm }))
  if (values.pages > 1) add(printWords(said.page, { n: values.page, N: values.pages }))
  if (values.prefix) add(printWords(said.prefix, { prefix: values.prefix }))
  const missing = values.missing
  if (missing && missing.n > 0) {
    const listed = missing.names.join(' · ')
    const names = missing.more > 0 ? printWords(said.missingMore, { names: listed, n: missing.more }) : listed
    add(printWords(said.missing, { n: missing.n, names }), { weight: 700, strong: true })
  }
  for (const entry of entries || []) {
    const look = String(entry.look || '')
    if (PRINT_SCREEN_ONLY_LOOKS.includes(look)) continue
    cells.push({ text: String(entry.label || ''), pt: PRINT_SETTINGS.bandPt, weight: 400, row: 1, swatch: { look, fill: String(entry.fill || '') } })
  }
  return cells
}

// 제목 칸 놓기 — 칸 [{text, pt, weight, swatch?, row}] 을 폭 width(mm) 안에 왼쪽부터 늘어놓고 넘치면 다음 줄. row 가 바뀌면 새
// 줄에서 시작한다(제목 줄 · 범례 줄). 견본(swatch)은 글자 앞 정사각형(글자 높이)이다. {height, items: [{…칸, x, y, w, tx}]}(mm, y 는
// 줄 가운데, tx 는 견본 뒤 글자가 서는 x).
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
    items.push({ ...cell, x, w, tx: x + swatch, line: y })
    x += w + gap
  }
  // 줄 가운데(y) — 같은 줄 칸은 그 줄 높이의 가운데에 맞춘다.
  const lines = new Map()
  for (const item of items) lines.set(item.line, Math.max(lines.get(item.line) || 0, item.pt * PRINT_PT_MM * PRINT_SETTINGS.bandLine))
  for (const item of items) item.y = item.line + lines.get(item.line) / 2
  return { height: y + lineH, items }
}

// 작은 지도 크기(mm) — 높이 `miniMm`, 폭은 범위 비율대로이되 띠 폭 width 의 `miniShare` 를 넘으면 그 폭에 맞춰 낮춘다. {w, h}.
function printMini(view, width) {
  let h = PRINT_SETTINGS.miniMm
  let w = (h * view.w) / view.h
  const most = width * PRINT_SETTINGS.miniShare
  if (w > most) {
    w = most
    h = (w * view.h) / view.w
  }
  return { w, h }
}

// 제목 칸 자리 — 그 방향 용지 폭 sheetW(여백 안)에 칸을 늘어놓은 높이(글 위아래 `bandLift`, 최소 `bandMin`). 여러 장(many)이면
// 오른쪽 끝 작은 지도 몫을 뺀 폭에 늘어놓는다 — 쪽마다 그리는 칸(`printBandPage`)과 같은 폭이라 띠가 모자라 글이 잘리지 않는다.
// {height, text(글 폭), mini {w, h} | null}(mm).
function printBandRoom(cells, sheetW, margin, view, many, em) {
  const width = sheetW - 2 * margin
  const mini = many ? printMini(view, width) : null
  const text = Math.max(width - (mini ? mini.w + PRINT_SETTINGS.bandGap : 0), 1)
  const lift = PRINT_SETTINGS.bandLift
  const height = Math.max(PRINT_SETTINGS.bandMin, printBand(cells, text, em).height + 2 * lift, mini ? mini.h + 2 * lift : 0)
  return { height, text, mini }
}

// 쪽 하나의 제목 칸 배치(mm, 띠 왼쪽 위가 0) — 칸 글은 짜기가 정한 글 폭(`plan.band.text`)에, 여러 장이면 오른쪽 끝에 작은 지도와
// 그 안의 이 쪽 자리(frame). {items: printBand 칸(y 는 `bandLift` 만큼 내림), mini {x, y, w, h, frame {x, y, w, h}} | null}.
function printBandPage(plan, cells, page, em) {
  const lift = PRINT_SETTINGS.bandLift
  const items = printBand(cells, plan.band.text, em).items.map((item) => ({ ...item, y: item.y + lift }))
  const box = plan.band.mini
  if (!box || plan.pages.length < 2) return { items, mini: null }
  const view = plan.view
  const left = plan.sheet.w - 2 * plan.margin - box.w
  const k = box.h / view.h
  const win = page.window
  return {
    items,
    mini: {
      x: left, y: lift, w: box.w, h: box.h,
      frame: { x: left + (win.x - view.x) * k, y: lift + (win.top - view.top) * k, w: win.w * k, h: win.h * k },
    },
  }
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
//   units: [{id, name, x, top, w, h, group, flag, offline, looks}]   그 날 보이는 호기(group = 모듈 묶음 열쇠, 묶음이 아니면 null ·
//                                              looks = 상자의 상태 class 가운데 `PRINT_BUNDLE_LOOKS` 것, 없으면 [])
//   groups: [{key, name, x, top, w, h, names}] 보이는 모듈 묶음(범위 · 끝 글자를 낼 묶음 모듈 이름 전부 — 숨은 모듈 포함)
//   columns: [{id, label, x, top, w, h}]       이름 있는 기둥
//   zones: [{id, label, x, top, w, h, align}]  영역(이름표 글)
//   settings: printChoice(…)
//   title: {words, entries, values}            제목 칸 재료(`printTitleCells` — values 는 asOf · today · assumption). 띠 높이는
//                                              값이 정해지기 전에 재므로 1칸 · 쪽 · 앞글자 자리는 가장 넓은 값(`PRINT_WIDEST`
//                                              · 상한 쪽 수 · 이 층의 공통 앞글자)으로 잰다
//   band: [{text, pt, weight, swatch?, row}]   (title 이 없을 때) 잴 제목 칸 칸 그대로
//   em(text, weight)
// }
// 돌려줌: {sheet {w, h, landscape, id}, view, margin, minPt(이 짜기가 지킨 최소 글자 — 요소 이름표 · 알림도 이 값), mpu, cols, rows,
// pages [{index, col, row, window, map}], band {height, top, text, mini} (`printBandRoom` — 쪽마다 `printBandPage` 가 놓는다), units
// [{id, lines, pt, x, y}], hidden [id](빠진 설비명 — 알림), missing(제목 칸 「이름 빠짐」 칸 재료 `printMissing` | null),
// cut [id](「고른 곳」 범위 끝에 걸려 범위 안 몫에 이름이 안 드는 곁 호기 — 고른 범위가 자른 것이라 알리지 않는다. 층 전체는
// 캔버스 끝에 걸린 호기도 hidden), prefix, groups [{key, name, pt, x, y, w, h, overlap}](나눠 그린 묶음의 Main 설비명 알약),
// merged [{key, name, lead, ids, look, x, top, w, h}](메인 설비 한 객체로 그린 묶음 — 설비명 · 표지는 lead 이름으로 units · badges ·
// hidden 에, look 은 상자 꼴 `printBundleLook`), zones [{id, label, pt, x, y, w, h, spot, overlap}](x · y 는 왼쪽 위), columns [{id, label, pt, x, y, w, h, spot,
// overlap, outside}], badges {id: printBadge}}.
//
// 빠진 설비명이 있으면 제목 칸에 「이름 빠짐 n — 이름 …」 칸을 단다(2026-12-02 인쇄 물음 보드 답 P4 (다) — 쪽 수는 그대로). 먼저 짠
// 띠 높이 안에 드는 가장 많은 이름(`missingMax` 까지, 적어도 하나)을 적고, 하나도 안 들면 그 칸을 넣어 띠를 다시 재 한 번 더 짠다.
function printPlan(input) {
  const finish = ({ bandPrefix, hiddenNames, ...plan }, missing) => ({ ...plan, missing })
  const first = printLayout(input, null)
  if (!first.hiddenNames.length) return finish(first, null)
  const most = Math.min(PRINT_SETTINGS.missingMax, first.hiddenNames.length)
  const title = input.title
  if (!title) return finish(first, printMissing(first.hiddenNames, first.prefix, most))
  const fitted = (layout) => {
    const top = Math.min(PRINT_SETTINGS.missingMax, layout.hiddenNames.length)
    for (let count = top; count >= 1; count -= 1) {
      const missing = printMissing(layout.hiddenNames, layout.prefix, count)
      const cells = printTitleCells(title.words, {
        ...(title.values || {}), mm: PRINT_WIDEST.mm, page: PRINT_SETTINGS.maxSheets, pages: PRINT_SETTINGS.maxSheets,
        prefix: layout.bandPrefix, missing,
      }, title.entries)
      const room = printBandRoom(cells, layout.sheet.w, layout.margin, layout.view, layout.pages.length > 1, input.em)
      if (room.height <= layout.band.height + 1e-9) return missing
    }
    return null
  }
  const kept = fitted(first)
  if (kept) return finish(first, kept)
  const again = printLayout(input, printMissing(first.hiddenNames, '', most))
  if (!again.hiddenNames.length) return finish(again, null)
  return finish(again, fitted(again) || printMissing(again.hiddenNames, again.prefix, 1))
}

// 한 번 짜기(`printPlan` 의 몸) — missing 은 띠 높이를 잴 때 넣을 「이름 빠짐」 칸(없으면 null). 돌려줌은 `printPlan` 의 것에 띠를
// 잰 공통 앞글자(bandPrefix)와 빠진 설비명 이름(hiddenNames — hidden 차례)을 더한 것.
//
// 모듈 묶음(2026-12-02 인쇄 물음 보드 답 P1 — 「스케일을 축소한 경우엔 모듈로 나누지말고 메인설비 기준으로 한 객체로」)은 쪽 수 ·
// 1칸을 메인 설비 한 객체(묶음 범위 상자 · 메인 설비명 · 모듈 「!」 · 운영 비가동을 합침 — 이름 꼴은 설비명과 같은 차례)로 정한다 —
// 모듈 칸이 쪽 수를 늘리지 않는다. 1칸이 정해진 뒤 묶음마다, 메인 설비명이 한 줄로 최소 글자에 묶음 범위 안에 들고 모듈 칸 글자도
// 최소 글자에 각 칸 안에 드는 배율이면 모듈을 나눠 그리고(칸마다 끝 글자 + Main 설비명 알약 — 크게 뽑는 「고른 곳」), 아니면 한
// 객체로 그린다(층 전체 A4 · A3 — 알약이 없어 알약 자리 때문에 설비명을 미는 일이 없다). 문턱은 최소 글자 기준이다 — 나눠 그리는
// 알약은 Main 설비명 글자(`groupPt`, 굵게 + 좌우 여백)라 문턱 바로 위 배율(시험 어림 글자 폭 · 12자 이름으로 문턱의 최소 글자 6pt
// 1.44 배 · 7pt 1.24 배 · 8pt 1.08 배까지)에서는 알약이 묶음 폭보다 조금 넓을 수 있다 — 그 알약도 설비명 · 표지 · 앞선 알약을
// 피해 놓는다(`printGroupSpot`).
function printLayout(input, missing) {
  const set = printChoice(input.settings)
  const em = input.em
  const view = input.view
  const paper = printPaper(set.paper)
  const margin = set.margin
  const minPt = set.minPt
  const inView = (box) => box.x < view.x + view.w && view.x < box.x + box.w && box.top < view.top + view.h && view.top < box.top + box.h
  // 범위 안에 온전히 든 상자(「고른 곳」 범위 끝에 걸린 곁 호기가 아닌 것).
  const whole = (box) => box.x >= view.x - 1e-9 && box.x + box.w <= view.x + view.w + 1e-9
    && box.top >= view.top - 1e-9 && box.top + box.h <= view.top + view.h + 1e-9
  const units = (input.units || []).filter(inView)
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
  // 메인 설비 한 객체 — 범위에 모듈이 걸린 묶음마다. 이름 · 표지 자리는 첫 모듈(lead) 이름으로 싣는다(그 상자의 면 · 글자 색을 쓴다).
  // 상자 꼴은 범위 안 모듈 가운데 가장 무거운 상태다(`printBundleLook`).
  const bundles = []
  for (const group of input.groups || []) {
    if (!inView(group)) continue
    const mods = units.filter((unit) => unit.group === group.key)
    if (!mods.length) continue
    const name = String(group.name)
    bundles.push({
      key: group.key,
      mods,
      box: {
        id: mods[0].id, name, x: group.x, top: group.top, w: group.w, h: group.h,
        flag: mods.some((unit) => unit.flag), offline: mods.some((unit) => unit.offline),
      },
      look: printBundleLook(mods),
      tries: printLabelTries(name, prefix, '', em),
    })
  }
  const bundleOf = new Map()
  for (const bundle of bundles) for (const unit of bundle.mods) bundleOf.set(unit.id, bundle)
  // 제목 칸 높이는 1칸을 정하기 전에 방향마다 잰다(그 방향 용지 폭에 늘어놓은 줄 수 — 여러 장이면 작은 지도 몫을 뺀 폭).
  const title = input.title
  const bandCells = title
    ? printTitleCells(title.words, {
      ...(title.values || {}), mm: PRINT_WIDEST.mm, page: PRINT_SETTINGS.maxSheets, pages: PRINT_SETTINGS.maxSheets, prefix, missing,
    }, title.entries)
    : input.band || []
  const portrait = { w: paper.w, h: paper.h, landscape: false, id: paper.id }
  const wide = { w: paper.h, h: paper.w, landscape: true, id: paper.id }
  const roomOf = (sheetOf, many) => printBandRoom(bandCells, sheetOf.w, margin, view, many, em)
  const single = [roomOf(portrait, false), roomOf(wide, false)]
  let sheet = printOrient(view, paper, margin, single[0].height, single[1].height).landscape ? wide : portrait
  let bandRoom = sheet.landscape ? single[1] : single[0]
  // 여러 장은 두 방향 모두 나눠 본다 — 한 장에 넓적한 범위도 세로 용지 두 장이 가로 넉 장보다 적을 수 있다.
  const tiled = [portrait, wide].map((sheetOf) => ({ sheet: sheetOf, band: roomOf(sheetOf, true) }))
  // 표지 몫 — 「!」 · 운영 비가동 표지를 단 상자는 이름 자리에서 표지 반지름을 뺀다.
  const reserveMm = (unit) => (unit.flag || unit.offline ? PRINT_SETTINGS.badgeMm : 0)
  // 한 장 → 모자라면 여러 장. 쪽 수 상한으로도 닿지 못하는 호기(가장 작은 상자 하나)는 쪽 수를 정하지 않는다 — 그 호기만 숨김
  // 수로 알리고 나머지가 서는 가장 적은 쪽을 고른다(상자 하나 때문에 층 전체가 상한 쪽 수가 되지 않게). 범위 끝에 걸린 곁 호기도
  // 쪽 수를 정하지 않는다(범위 안 몫에 들면 쓴다). 모듈 묶음은 메인 설비 한 객체로 센다(모듈 칸은 세지 않는다).
  const fit = printFitMpu(view, sheet.w, sheet.h, margin, bandRoom.height)
  const reach = Math.max(...tiled.map((option) => printSplit(view, Infinity, option.sheet, margin, option.band.height).mpu))
  // 범위 안 몫(칸) — 범위 끝에 걸린 호기는 그 몫에 이름을 쓴다.
  const insideOf = (box) => {
    const x0 = Math.max(box.x, view.x)
    const t0 = Math.max(box.top, view.top)
    const w = Math.max(Math.min(box.x + box.w, view.x + view.w) - x0, 0)
    return { x: x0, top: t0, w, h: Math.max(Math.min(box.top + box.h, view.top + view.h) - t0, 0) }
  }
  const needOf = (box, options) => Math.min(...options.map((option) => printNeedMpu(box, reserveMm(box), option.lines, minPt, em)))
  const sizing = [
    ...units.filter((unit) => !bundleOf.has(unit.id)).map((unit) => [unit, tries.get(unit.id)]),
    ...bundles.map((bundle) => [bundle.box, bundle.tries]),
  ]
  let need = 0
  for (const [box, options] of sizing) {
    if (!whole(box)) continue
    const own = needOf(box, options)
    if (own <= reach + 1e-9) need = Math.max(need, own)
  }
  let split = { cols: 1, rows: 1, mpu: fit }
  if (need > fit + 1e-9) {
    // 두 방향 가운데 need 에 닿는 가장 적은 쪽(같으면 1칸이 큰 쪽), 둘 다 못 닿으면 1칸이 큰 쪽.
    let best = null
    for (const option of tiled) {
      const cut = printSplit(view, need, option.sheet, margin, option.band.height)
      const ok = cut.mpu >= need - 1e-9
      const pagesOf = cut.cols * cut.rows
      const better = !best || (ok && !best.ok)
        || (ok === best.ok && (ok && pagesOf !== best.pages ? pagesOf < best.pages : cut.mpu > best.cut.mpu + 1e-9))
      if (better) best = { ...option, cut, ok, pages: pagesOf }
    }
    sheet = best.sheet
    bandRoom = best.band
    split = best.cut
    if (split.cols * split.rows === 1) {
      bandRoom = roomOf(sheet, false)
      split = { cols: 1, rows: 1, mpu: printFitMpu(view, sheet.w, sheet.h, margin, bandRoom.height) }
    }
  }
  const band = bandRoom.height
  const mpu = split.mpu
  const pages = printWindows(view, split, sheet, margin, band)
  const unitPt = (pt) => (pt * PRINT_PT_MM) / mpu
  // 묶음을 나눠 그릴 배율인가 — 메인 설비명 한 줄이 묶음 범위에, 모듈 칸 글자가 각 칸에 최소 글자로 드는가(범위가 자른 것과
  // 상관없이 상자 전체로 — 배율만 본다).
  const merged = new Set()
  for (const bundle of bundles) {
    const own = Math.max(
      printNeedMpu(bundle.box, 0, [bundle.box.name], minPt, em),
      ...bundle.mods.map((unit) => needOf(unit, tries.get(unit.id))),
    )
    if (mpu < own - 1e-9) merged.add(bundle.key)
  }
  // 이름을 쓸 것 — 호기 차례대로, 한 객체로 그리는 묶음은 첫 모듈 자리에 그 객체 하나.
  const named = []
  for (const unit of units) {
    const bundle = bundleOf.get(unit.id)
    if (!bundle || !merged.has(bundle.key)) named.push([unit, tries.get(unit.id)])
    else if (bundle.mods[0] === unit) named.push([bundle.box, bundle.tries])
  }
  // 설비명.
  const placed = []
  const hidden = []
  const hiddenNames = []
  const cut = []
  const badges = {}
  let prefixUsed = false
  for (const [unit, options] of named) {
    const badge = printBadge(unit, mpu)
    if (badge) badges[unit.id] = badge
    const reserve = badge ? badge.reserve : 0
    // 이름 자리 — 상자 안 표지 몫 아래. 범위 끝에 걸린 곁 호기는 그 가운데 범위 안 몫이다(범위 밖은 자른다 — 이름이 잘리지 않게).
    let spot = { x: unit.x, top: unit.top + reserve, w: unit.w, h: Math.max(unit.h - reserve, 0) }
    const cutBy = !whole(unit)
    if (cutBy) spot = insideOf(spot)
    const room = { w: spot.w, h: spot.h }
    let chosen = null
    for (const option of options) {
      const pt = printLabelPt(room, option.lines, mpu, em, PRINT_SETTINGS.unitMaxPt)
      if (pt >= minPt - 1e-9) { chosen = { ...option, pt }; break }
    }
    // 층 전체 범위는 캔버스 그대로라 거기 걸린 호기(받은 좌표가 캔버스 밖까지)는 고른 범위가 자른 것이 아니다 — 빠진 설비명으로 알린다.
    if (!chosen) {
      if (cutBy && set.scope === 'pick') cut.push(unit.id)
      else { hidden.push(unit.id); hiddenNames.push(String(unit.name)) }
      continue
    }
    if (chosen.kind === 'prefix') prefixUsed = true
    const size = unitPt(chosen.pt)
    const wide = Math.max(...chosen.lines.map((line) => em(line, 600))) * size
    const tall = chosen.lines.length * size * PRINT_SETTINGS.lineGap
    const cx = spot.x + spot.w / 2
    const cy = spot.top + spot.h / 2
    placed.push({
      id: unit.id, lines: chosen.lines, pt: chosen.pt, x: cx, y: cy, box: { x: cx - wide / 2, y: cy - tall / 2, w: wide, h: tall }, room: spot,
    })
  }
  // Main 설비명 — 나눠 그린 묶음마다 흰 알약 한 번. 설비명 위에 그리므로 설비명과 겹치지 않는 묶음 둘레 자리에 둔다(`printGroupSpot`
  // — 묶음 위 → 아래 → 테 밖 옆, 모자라면 설비명을 제 상자 안 틈만큼 비킴). 앞서 놓은 알약 · 「!」 · 운영 비가동 표지(상자 위 변에
  // 반쯤 걸쳐 줄 사이 틈으로 나온다 — 알약이 덮으면 표지가 사라진다)도 피한다(영역 테 밖으로 나가더라도 — 보드 답 P2 (가)). 이름과
  // 둘 틈(알약 글자의 0.2 배)은 설비명 자리 높이(줄 간격)보다 브라우저 글꼴 칸이 위아래로 더 큰 몫(글자의 0.13 배 남짓)을 덮는다 —
  // 알약 테가 글자에 닿지 않게.
  const badgeBoxes = []
  for (const badge of Object.values(badges)) {
    for (const mark of [badge.flag, badge.offline]) {
      if (mark) badgeBoxes.push({ x: mark.cx - badge.r, y: mark.cy - badge.r, w: badge.r * 2, h: badge.r * 2 })
    }
  }
  const groupPt = Math.min(Math.max(PRINT_SETTINGS.groupPt, minPt), PRINT_SETTINGS.unitMaxPt)
  const groups = []
  for (const group of input.groups || []) {
    if (!inView(group) || merged.has(group.key)) continue
    const size = unitPt(groupPt)
    const w = em(group.name, 800) * size + size * 0.9
    const h = size * 1.5
    const labels = placed.map((label) => ({
      ...label.box, up: label.box.y - label.room.top, down: label.room.top + label.room.h - (label.box.y + label.box.h),
    }))
    const fixed = [...badgeBoxes, ...groups.map((g) => ({ x: g.x - g.w / 2, y: g.y - g.h / 2, w: g.w, h: g.h }))]
    const spot = printGroupSpot(group, { w, h }, size * 0.25, labels, fixed, view, size * 0.2)
    for (const move of spot.moves) {
      const label = placed[move.index]
      label.y += move.dy
      label.box = { ...label.box, y: label.box.y + move.dy }
    }
    groups.push({ key: group.key, name: group.name, pt: groupPt, x: spot.x, y: spot.y, w, h, overlap: spot.overlap })
  }
  // 기둥 이름 글자 · 이름표 크기 — 아래 영역 꼬리표가 피할 기둥 자리와 기둥 이름 놓기가 함께 쓴다.
  const columnPt = Math.max(PRINT_SETTINGS.columnPt, minPt)
  const columnSize = (label) => {
    const size = unitPt(columnPt)
    return { w: em(label, 700) * size, h: size * 1.2 }
  }
  const columnsIn = (input.columns || []).filter(inView)
  // 기둥 자리 — 몸통과(이름이 있으면) 기둥 이름이 먼저 설 가운데 자리.
  const columnSpots = columnsIn.flatMap((column) => {
    const body = { x: column.x, y: column.top, w: column.w, h: column.h }
    if (!column.label) return [body]
    const box = columnSize(column.label)
    return [body, { x: column.x + (column.w - box.w) / 2, y: column.top + (column.h - box.h) / 2, w: box.w, h: box.h }]
  })
  // 영역 이름표(꼬리표) — 글자는 늘 표의 영역 글자 `zonePt`(보드 답 P3 (나) — 최소 글자 · 설비명 크기와 상관없이). 자리는 설비명 ·
  // 알약 · 표지를 덮지 않는 곳, 그다음 기둥 몸통 · 기둥 이름 자리를 덮지 않는 곳(`printZoneSpot` — 고른 정렬의 위 변 안쪽 → 위 변
  // 바로 바깥 → 다른 모서리).
  const zonePt = PRINT_SETTINGS.zonePt
  const pillBoxes = groups.map((g) => ({ x: g.x - g.w / 2, y: g.y - g.h / 2, w: g.w, h: g.h }))
  const unitBoxes = units.map((unit) => ({ x: unit.x, y: unit.top, w: unit.w, h: unit.h }))
  const zones = []
  for (const zone of input.zones || []) {
    if (!zone.label || !inView(zone)) continue
    const size = unitPt(zonePt)
    const w = em(zone.label, 700) * size + size * 0.9
    const h = size * 1.6
    const taken = [...placed.map((label) => label.box), ...pillBoxes, ...badgeBoxes, ...zones.map((z) => ({ x: z.x, y: z.y, w: z.w, h: z.h }))]
    const spot = printZoneSpot(zone, { w, h }, taken, unitBoxes, view, columnSpots)
    zones.push({ id: zone.id, label: zone.label, pt: zonePt, x: spot.x, y: spot.y, w, h, spot: spot.spot, overlap: spot.overlap })
  }
  // 기둥 이름 — 위 이름표들을 피해 놓는다.
  const blockers = [
    ...placed.map((label) => label.box),
    ...groups.map((g) => ({ x: g.x - g.w / 2, y: g.y - g.h / 2, w: g.w, h: g.h })),
    ...zones.map((z) => ({ x: z.x, y: z.y, w: z.w, h: z.h })),
  ]
  const columns = printColumnSpots(columnsIn.filter((column) => column.label), blockers, columnSize, view)
    .map((spot) => ({ ...spot, pt: columnPt }))
  return {
    sheet,
    view,
    margin,
    minPt,
    mpu,
    cols: split.cols,
    rows: split.rows,
    pages,
    band: {
      height: band,
      top: margin + Math.max(...pages.map((page) => page.map.h)),
      text: bandRoom.text,
      mini: pages.length > 1 ? bandRoom.mini : null,
    },
    units: placed.map(({ box, room, ...rest }) => rest),
    hidden,
    cut,
    prefix: prefixUsed ? prefix : '',
    groups,
    merged: bundles.filter((bundle) => merged.has(bundle.key)).map((bundle) => ({
      key: bundle.key, name: bundle.box.name, lead: bundle.box.id, ids: bundle.mods.map((unit) => unit.id), look: bundle.look,
      x: bundle.box.x, top: bundle.box.top, w: bundle.box.w, h: bundle.box.h,
    })),
    zones,
    columns,
    badges,
    bandPrefix: prefix,
    hiddenNames,
  }
}

// 요소 이름표 글자(pt) — 고른 크기(fontSize — 도면 1칸이 화면 8px 일 때의 px)는 pt 로(× 0.75), 고르지 않으면 `markPt`. 늘 minPt 이상.
function printMarkPt(fontSize, minPt) {
  const chosen = Number(fontSize) > 0 ? Math.round(Number(fontSize) * 0.75 * 2) / 2 : PRINT_SETTINGS.markPt
  return Math.max(chosen, minPt)
}

// 종이 위 자리 box {left, top, w, h}(mm) → 쪽 칸(`.lp-sheet`)에 견준 % 자리 글. 쪽 칸이 인쇄 쪽을 그대로 채우므로 1mm 가 종이의
// 1mm 로 찍히지 않는 인쇄(브라우저가 문서를 줄이거나 용지가 어긋날 때)에도 도면 · 제목 칸이 쪽을 따라가 여백 안을 다 쓴다.
function printPlace(sheet, box) {
  const part = (value, whole) => `${+((100 * value) / whole).toFixed(4)}%`
  return `left:${part(box.left, sheet.w)};top:${part(box.top, sheet.h)};width:${part(box.w, sheet.w)};height:${part(box.h, sheet.h)}`
}

// 인쇄 전용 문서의 쪽 서식 — 그 문서만의 용지 · 여백 0(앱 전역 인쇄 여백과 부딪히지 않는다). 쪽 칸은 mm 가 아니라 인쇄 쪽의
// 100%(뿌리까지 높이 100%)이고, 쪽 안 여백은 도면 자리(`printPlace`)가 들인다.
function printPageCss(sheet) {
  return [
    `@page { size: ${+sheet.w.toFixed(2)}mm ${+sheet.h.toFixed(2)}mm; margin: 0; }`,
    'html, body { margin: 0; padding: 0; background: #fff; }',
    'html, body, .lp-root { width: 100%; height: 100%; }',
    '* { -webkit-print-color-adjust: exact; print-color-adjust: exact; }',
    '.lp-sheet { position: relative; width: 100%; height: 100%; overflow: hidden; break-after: page; }',
    '.lp-sheet:last-child { break-after: auto; }',
    '.lp-sheet > svg { position: absolute; display: block; overflow: hidden; }',
  ].join('\n')
}
