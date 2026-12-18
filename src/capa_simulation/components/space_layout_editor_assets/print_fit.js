// 레이아웃 인쇄(Space 층 도면 도구 줄 「레이아웃 인쇄」)의 맞추는 셈 — DOM 없는 순수 함수와 기본값 표.
//
// 등록 때 `editor.js` 앞에 이어 붙어 한 ES 모듈이 된다(`space_layout_editor._EDITOR`) — 맨 위 이름은 모두 `print` · `PRINT_` 로
// 시작하고 `import` · `export` 를 쓰지 않는다. 도면 재료를 받아 「1칸이 종이에서 몇 mm 인가 · 설비명을 어떤 꼴(한 줄 · 두 줄 · 공통
// 앞글자 뗌)로 몇 pt 에 쓰나 · 판정 글(상태 · 차이)을 이름 아래 어디에 놓나 · 고른 장수로 어떻게 나누나 · 모듈로 나뉜 설비를 어떤 한
// 상자로 그리나 · 영역 꼬리표 · 기둥 이름을 어디로 비키나 · 제목 칸을 어떻게 놓나(빠진 설비명 칸 포함)」 를 평범한 자료로 돌려준다.
// 개선 지도 섬이 핀 재료를 얹으면 핀 겹(종이 mm 로 묶은 숫자 원 · 이름을 비킨 머리 자리 — 맨 아래 구획)도 낸다.
// 「고른 곳」 범위는 편집기 「고른 곳 보기」 와 한 셈이다(`printFocusView`).
// 글자 폭은 `em(text, weight)`(글자 크기 1 일 때의 폭)로 받는다 — 인쇄 때 브라우저가 실제 글꼴로 재어 넘기고, node 시험은 어림을
// 넘긴다. 좌표는 도면 단위(칸)이고 위가 0 이다(`svgTop` 뒤 — y 아래로). 종이 쪽 값은 mm · pt 다.
// `tests/test_space_print_fit_js.py` 가 이 파일 전체를 node 로 돌린다. React 로 옮길 때 이 몫은 그대로 들고 간다.

// 기본값 · 고를 값. 값을 바꾸면 이 표 한 곳을 고친다. 용지는 세로 기준 mm 이고 방향은 도면 모양과 장수에 맞춰 저절로 고른다
// (`printOrient`). 1칸은 용지 · 장수 · 여백 · 범위가 정한다 — 최소 글자는 장수를 바꾸지 않고, 그 1칸에서 이름마다 설 글자만
// 거른다(`printLabelPick`).
// `stamp` 는 용지의 짧은 변에 늘 비우는 자리(mm)다 — 프린터가 출력한 사람 정보를 찍는 자리라 도면 · 제목 칸을 두지 않는다. 세로 쪽은
// 아래이고, 가로로 눕힌 쪽은 `stampSides` 의 변(왼쪽 · 오른쪽)이다. A3 는 A4 와 같은 비율(√2 배)이고, 칸이 없는 더 큰 용지는 `stamp` 다.
const PRINT_SETTINGS = Object.freeze({
  papers: Object.freeze([
    Object.freeze({ id: 'A4', w: 210, h: 297, stamp: 10 }),
    Object.freeze({ id: 'A3', w: 297, h: 420, stamp: 14 }),
  ]),
  paper: 'A4',
  // 장수 — 고른 수만큼 나눠 찍는다(`printSplit`).
  pageCounts: Object.freeze([1, 2, 4, 6, 9]),
  pages: 1,
  // 최소 글자(pt, 정수) — 적을 수 있는 처음 · 끝. 비우면(null) 자동이고 처음 값까지 줄인다. 이름마다 `fitPt` 문턱부터 최소 글자까지 한
  // 단계씩 내려가며 본다(`printFloors`).
  minPtRange: Object.freeze([3, 20]),
  fitPt: 8,
  // 기둥 이름 · 그 밖 요소 이름표는 최소 글자를 이 안에서만 따른다 — 설비명을 작게 줄여도 읽히고, 크게 적어도 도면을 덮지 않게.
  markMinPt: Object.freeze([6, 8]),
  stamp: 14,
  // 눕힌 쪽에서 비울 짧은 변. 어느 쪽에 찍히는지 정해지면 그 하나만 둔다.
  stampSides: Object.freeze(['left', 'right']),
  // 나머지 변의 여백(비우는 변은 위 `stamp` 과 이 값 가운데 큰 쪽 — `printSheets`). 0 은 「표기 자리만」(테두리 없는 인쇄가 되는 프린터 ·
  // 플로터), 기본 5mm 는 프린터가 못 찍는 가장자리 몫이다.
  margins: Object.freeze([5, 0]),
  margin: 5,
  // 층 전체 · 지금 고른 호기 범위(「고른 곳 보기」 와 같은 둘레 `pickPad`).
  scopes: Object.freeze(['floor', 'pick']),
  scope: 'floor',
  // 여러 장을 이어 붙일 겹침(mm) — 이보다 넓은 설비명이 있으면 그 이름이 한 쪽에는 온전히 설 만큼 더 겹친다(`printAxisMpu`).
  sheetOverlap: 10,
  // 글자(pt) — 설비명(모듈로 나뉜 설비의 Main 설비명도) 상한 · 기둥 · 영역 · 그 밖 요소 이름표 · 제목 칸 · 제목. 최소 글자를 설비명
  // 상한보다 크게 적으면 그 값이 상한이다.
  unitMaxPt: 9,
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
  // 여러 장이면 제목 칸 오른쪽 끝에 서는 전체 속 이 쪽 자리(작은 지도) — 높이(mm)와 띠 폭에서 넘지 않을 몫, 지도 테 · 그 안 이 쪽 자리
  // 테 굵기(mm). 지도는 굵은 테 굵기의 절반만큼 띠 오른쪽 끝 안으로 들인다(`printBandPage` — 테가 쪽 밖으로 잘리지 않게).
  miniMm: 12,
  miniShare: 0.3,
  miniLine: 0.2,
  miniFrameLine: 0.3,
  // 「!」 · 운영 비가동 표지 반지름(mm) — 상자 위 변에 반쯤 걸쳐 세우고, 이름 자리는 그만큼 내린다.
  badgeMm: 1.1,
  // 「고른 곳」 둘레(칸).
  pickPad: 3,
  // 덩어리로 나뉜 모듈 설비에서 맞붙은 것으로 볼 틈(칸) — 이 안이면 이름을 한 번만 쓴다(`printObjects`).
  pieceGap: 1,
  // 제목 칸 「이름 빠짐」 칸에 적을 설비명 수 상한 — 더 빠지면 「외 n」(띠에 안 들면 더 적게, 적어도 하나).
  missingMax: 3,
})

// 1pt = 25.4 / 72 mm.
const PRINT_PT_MM = 25.4 / 72
// 공통 앞글자 · 두 줄을 끊는 구분자.
const PRINT_CUTS = '-_ /.'

// 이 브라우저가 기억한 값(`stored`)을 고를 수 있는 값으로 거른다 — 없거나 망가진 칸은 기본값. 장수 칸이 없는 옛 꼴(최소 글자가 장수를
// 정하던 값)은 용지 · 여백 · 범위만 살린다 — 거기 적힌 최소 글자는 고르지 않아도 늘 적히던 용지 기본값이라 버리고 자동으로 둔다.
function printChoice(stored) {
  const raw = stored && typeof stored === 'object' ? stored : {}
  const pick = (value, list, fallback) => (list.includes(value) ? value : fallback)
  return {
    paper: pick(raw.paper, PRINT_SETTINGS.papers.map((item) => item.id), PRINT_SETTINGS.paper),
    pages: pick(raw.pages, PRINT_SETTINGS.pageCounts, PRINT_SETTINGS.pages),
    minPt: 'pages' in raw ? printMinPt(raw.minPt) : null,
    margin: pick(raw.margin, PRINT_SETTINGS.margins, PRINT_SETTINGS.margin),
    scope: pick(raw.scope, PRINT_SETTINGS.scopes, PRINT_SETTINGS.scope),
  }
}

// 「최소 글자」 칸의 값 → 정수 pt(칸 범위 `minPtRange` 밖은 끝 값으로, 소수는 반올림). 비었거나 수가 아니면 null(자동).
function printMinPt(value) {
  if (!(typeof value === 'number' || (typeof value === 'string' && value.trim() !== '')) || !Number.isFinite(Number(value))) return null
  const [low, high] = PRINT_SETTINGS.minPtRange
  return Math.min(Math.max(Math.round(Number(value)), low), high)
}

// 용지 id → {id, w, h, stamp?}(세로 기준). 모르는 id 는 기본 용지.
function printPaper(id) {
  return PRINT_SETTINGS.papers.find((paper) => paper.id === id)
    || PRINT_SETTINGS.papers.find((paper) => paper.id === PRINT_SETTINGS.paper)
}

// 용지를 세로 · 가로로 놓은 쪽 [{w, h, landscape, id, left, right, foot}] — left · right · foot 은 그 쪽을 보는 방향의 왼쪽 · 오른쪽 · 아래
// 여백(mm, 위는 margin)이다. 출력한 사람 정보가 찍히는 짧은 변은 용지 칸 `stamp`(칸이 없으면 `PRINT_SETTINGS.stamp`)와 고른 여백 margin
// 가운데 큰 쪽이고(더하지 않는다), 나머지 변은 margin 이다.
function printSheets(paper, margin) {
  const stamp = Math.max(margin, paper.stamp ?? PRINT_SETTINGS.stamp)
  const side = (name) => (PRINT_SETTINGS.stampSides.includes(name) ? stamp : margin)
  return [
    { w: paper.w, h: paper.h, landscape: false, id: paper.id, left: margin, right: margin, foot: stamp },
    { w: paper.h, h: paper.w, landscape: true, id: paper.id, left: side('left'), right: side('right'), foot: margin },
  ]
}

// 쪽 안에서 도면 · 제목 칸이 쓸 폭(mm).
function printRoomW(sheet) {
  return sheet.w - sheet.left - sheet.right
}

// 한 방향으로 n 쪽(쪽마다 tile mm)을 이어 length 칸을 덮는 가장 큰 1칸(mm). 이웃 쪽은 `sheetOverlap` 이상이면서 이음매에 걸린
// 설비명이 적어도 한 쪽에는 온전히 설 만큼 겹친다 — 이름은 제 상자(가장 큰 것 cells 칸)와 가장 길게 쓴 때(mm)를 넘지 않으므로, 그
// 둘 가운데 하나를 겹침으로 잡은 두 1칸 중 큰 쪽이다.
function printAxisMpu(length, n, tile, cells, mm) {
  const across = tile * n
  const least = PRINT_SETTINGS.sheetOverlap * (n - 1)
  const byName = (across - Math.max(least, mm * (n - 1))) / length
  const byBox = Math.min((across - least) / length, across / (length + cells * (n - 1)))
  return Math.max(byName, byBox)
}

// 이름 자리 boxes [{w, h, em}](칸 · 한 줄로 쓴 글자 폭)와 글자 상한 maxPt 에서 이음매 겹침이 품을 설비명 크기 — 가로 · 세로 저마다
// 가장 큰 상자(칸)와 가장 길게 쓴 이름(mm, 세로는 두 줄). {w, h, wMm, hMm}.
function printSeam(boxes, maxPt) {
  const most = (list) => list.reduce((big, value) => Math.max(big, value), 0)
  const size = maxPt * PRINT_PT_MM
  return {
    w: most(boxes.map((box) => box.w)),
    h: most(boxes.map((box) => box.h)),
    wMm: most(boxes.map((box) => box.em)) * size,
    hMm: boxes.length ? 2 * PRINT_SETTINGS.lineGap * size : 0,
  }
}

// 고른 장수 pages 로 나누기 — cols × rows = pages 인 나눔 가운데 1칸이 가장 큰 것. 쪽 sheet(`printSheets` 의 것), 위 여백 margin,
// 아래 제목 칸 band, 이음매 겹침이 품을 설비명 seam(`printSeam`). 한 장이면 범위(view {w, h})가 쪽에 꽉 차는 1칸이다.
// {cols, rows, mpu}.
function printSplit(view, pages, sheet, margin, band, seam = printSeam([], 0)) {
  const tileW = printRoomW(sheet)
  const tileH = sheet.h - margin - sheet.foot - band
  let best = { cols: 1, rows: pages, mpu: 0 }
  if (!(view.w > 0) || !(view.h > 0) || tileW <= 0 || tileH <= 0) return best
  for (let cols = 1; cols <= pages; cols += 1) {
    if (pages % cols) continue
    const rows = pages / cols
    const mpu = Math.min(
      printAxisMpu(view.w, cols, tileW, seam.w, seam.wMm),
      printAxisMpu(view.h, rows, tileH, seam.h, seam.hMm),
    )
    if (mpu > best.mpu + 1e-9) best = { cols, rows, mpu }
  }
  return best
}

// 방향 고르기 — 고른 장수로 나눈 1칸이 더 큰 쪽(같으면 범위가 넓적하면 가로). 제목 칸은 방향마다 폭이 달라 줄 수가 다르므로
// bandOf(쪽) 로 그 방향의 {height, …}(`printBandRoom`)를 받는다. {sheet, band, split}.
function printOrient(view, paper, margin, pages, bandOf, seam) {
  const [tall, wide] = printSheets(paper, margin).map((sheet) => {
    const band = bandOf(sheet)
    return { sheet, band, split: printSplit(view, pages, sheet, margin, band.height, seam) }
  })
  const gain = wide.split.mpu - tall.split.mpu
  return gain > 1e-9 || (Math.abs(gain) <= 1e-9 && view.w >= view.h) ? wide : tall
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

// 설비명이 시도할 꼴 — 한 줄 → 두 줄 → (공통 앞글자를 가졌으면) 뗀 한 줄 → 뗀 두 줄.
function printLabelTries(name, prefix, em) {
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

// 이름이 볼 글자 문턱(pt, 큰 것부터) — `fitPt` 에서 최소 글자까지 1pt 씩. 비웠으면(null) 칸 범위의 처음 값까지, `fitPt` 보다 크게 적었으면
// 그 값 하나다. 최소 글자는 어디까지 줄이나만 정한다 — 작게 적어도 더 큰 글자로 설 이름을 줄이지 않는다.
function printFloors(minPt) {
  const low = minPt === null ? PRINT_SETTINGS.minPtRange[0] : minPt
  const top = Math.max(PRINT_SETTINGS.fitPt, low)
  return Array.from({ length: top - low + 1 }, (_, k) => top - k)
}

// 설비명 글자의 상한(pt) — `unitMaxPt`, 최소 글자를 더 크게 적었으면 그 값.
function printMaxPt(floors) {
  return Math.max(PRINT_SETTINGS.unitMaxPt, floors[0])
}

// 이름이 설 꼴 — 문턱 floors 를 큰 것부터 내려가며, 그 문턱에 드는 꼴 가운데 글자가 가장 큰 것이다(같으면 tries 차례 —
// `printLabelTries`). 드는 첫 꼴에서 멈추면 1칸이 커질 때 두 줄 9pt 로 설 이름이 한 줄 8pt 로 내려간다. 공통 앞글자를 뗀 꼴은 떼지
// 않고는 그 문턱에 안 들 때만 본다 — 온 이름이 글자 크기보다 먼저라, 앞글자가 돌아오는 1칸에서는 글자가 조금 작아질 수 있다. 이름마다
// 따로 내려가 작은 상자 하나가 다른 이름의 글자를 줄이지 않는다. 어느 문턱에도 안 들면 null. {kind, lines, pt}.
function printLabelPick(room, tries, floors, mpu, em) {
  const sized = tries.map((option) => ({ ...option, pt: printLabelPt(room, option.lines, mpu, em, printMaxPt(floors)) }))
  for (const floor of floors) {
    const fits = sized.filter((option) => option.pt >= floor - 1e-9)
    const full = fits.filter((option) => option.kind !== 'prefix')
    const pool = full.length ? full : fits
    if (pool.length) return pool.reduce((big, option) => (option.pt > big.pt + 1e-9 ? option : big))
  }
  return null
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

// 모듈로 나뉜 설비 한 객체의 상자 꼴 차례 — 가장 무거운 상태(2026-12-02 배포 점검 보드 답 D2 (다) — 반출 · 정지 > 반입 전 >
// 보통). 칸마다 보기 화면 호기의 상태 class(`paintUnit` — 반출/이설 예정 노란 테 · 정지 중 빗금 · 반입 전 점선 테)이고, 앞 칸부터
// 모듈 하나라도 그 칸의 꼴을 가지면 그 칸 꼴만 단다. 한 칸 안 꼴(노란 테 · 빗금)은 한 모듈 상자처럼 겹친다. 차례는 이 표 한 곳이다.
const PRINT_BUNDLE_LOOKS = Object.freeze([
  Object.freeze(['is-exitplan', 'is-stopped']),
  Object.freeze(['is-pre']),
])

// 한 객체 상자의 꼴(`PRINT_BUNDLE_LOOKS` class 목록) — mods 는 그 설비의 모듈 [{looks}](그 모듈 상자의 상태 class). 어느 칸에도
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

// 모듈 상자 mods 를 감싼 네모로 모은 덩어리들 — 모듈이 아닌 설비 · 다른 설비의 모듈(others)을 덮지 않는 한 하나다. 빠진 모듈 자리나
// 떨어진 모듈 사이에 다른 설비가 서 있으면 그 설비를 덮지 않는 네모끼리만 모은다(넓어지는 빈 몫이 적은 짝부터). 자료에서 이미 겹쳐 선
// 몫은 덮는 것으로 치지 않는다. [{x, top, w, h, mods}].
function printPieces(mods, others) {
  const rect = (box) => ({ x: box.x, y: box.top, w: box.w, h: box.h })
  const hull = (list) => {
    const x = Math.min(...list.map((box) => box.x))
    const top = Math.min(...list.map((box) => box.top))
    return {
      x,
      top,
      w: Math.max(...list.map((box) => box.x + box.w)) - x,
      h: Math.max(...list.map((box) => box.top + box.h)) - top,
      mods: list.flatMap((box) => box.mods),
    }
  }
  // 네모 whole 이 거기 모인 상자 parts 보다 다른 설비를 더 덮지 않는가.
  const clear = (whole, parts) => others.every((other) => {
    const held = parts.reduce((sum, part) => sum + printOverlap(rect(part), rect(other)), 0)
    return printOverlap(rect(whole), rect(other)) <= held + 1e-9
  })
  let pieces = mods.map((unit) => ({ x: unit.x, top: unit.top, w: unit.w, h: unit.h, mods: [unit] }))
  const all = hull(pieces)
  if (clear(all, pieces)) return [all]
  for (;;) {
    let best = null
    for (let a = 0; a < pieces.length; a += 1) {
      for (let b = a + 1; b < pieces.length; b += 1) {
        const pair = [pieces[a], pieces[b]]
        const whole = hull(pair)
        const waste = whole.w * whole.h - pair[0].w * pair[0].h - pair[1].w * pair[1].h
        if (best && waste >= best.waste - 1e-9) continue
        if (!clear(whole, pair)) continue
        if (pieces.some((piece) => !pair.includes(piece) && printOverlap(rect(whole), rect(piece)) > 1e-9)) continue
        best = { whole, pair, waste }
      }
    }
    if (!best) return pieces
    pieces = pieces.flatMap((piece) => (piece === best.pair[0] ? [best.whole] : piece === best.pair[1] ? [] : [piece]))
  }
}

// 종이에 그릴 설비 — 모듈로 나뉜 설비는 모듈로 나누지 않고 Main 설비 하나로 그린다. units 의 group(Main 설비 — 모듈이 아니면 빈 값)이
// 같은 것을 첫 모듈 자리에 하나로 모은다: 이름은 Main 설비명, 상자는 모듈을 모두 감싼 범위, 「!」 · 운영 비가동은 하나라도 있으면,
// 꼴(look)은 가장 무거운 상태(`printBundleLook`). 이름 꼴 · 글자 크기는 그 뒤 보통 설비와 같은 셈을 탄다. 감싼 범위가 다른
// 설비를 덮으면 덩어리로 나누고(split — `printPieces`), 이름은 맞붙은(틈 `pieceGap` 칸 안) 덩어리끼리 가장 넓은 것에 한 번 쓴다 —
// 나머지는 이름 없는 상자(bare)다. id 는 덩어리의 첫 모듈 것이고(상자의 면 · 글자 색을 그 모듈에서 쓴다) ids 는 모인 모듈 전부다. 보통 설비와,
// 그 층에 모듈이 하나만 선 설비(이름만 Main 설비명)는 ids 가 없다.
function printObjects(units) {
  const groups = new Map()
  for (const unit of units) {
    if (!unit.group) continue
    if (!groups.has(unit.group)) groups.set(unit.group, [])
    groups.get(unit.group).push(unit)
  }
  const gap = PRINT_SETTINGS.pieceGap
  const beside = (a, b) => a.x < b.x + b.w + gap && b.x < a.x + a.w + gap && a.top < b.top + b.h + gap && b.top < a.top + a.h + gap
  return units.flatMap((unit) => {
    if (!unit.group) return [unit]
    const mods = groups.get(unit.group)
    if (mods[0] !== unit) return []
    const name = String(unit.group)
    if (mods.length === 1) return [{ ...unit, name }]
    const look = printBundleLook(mods)
    const pieces = printPieces(mods, units.filter((other) => other.group !== unit.group))
    // 맞붙은 덩어리 무리마다 가장 넓은 것 하나에 이름.
    const left = new Set(pieces)
    const named = new Set()
    for (const piece of pieces) {
      if (!left.delete(piece)) continue
      const cluster = [piece]
      for (const at of cluster) for (const other of [...left]) if (beside(at, other)) { left.delete(other); cluster.push(other) }
      named.add(cluster.reduce((wide, other) => (other.w * other.h > wide.w * wide.h + 1e-9 ? other : wide)))
    }
    return pieces.map((piece) => ({
      id: piece.mods[0].id,
      name,
      split: pieces.length > 1,
      bare: !named.has(piece),
      x: piece.x,
      top: piece.top,
      w: piece.w,
      h: piece.h,
      flag: piece.mods.some((mod) => mod.flag),
      offline: piece.mods.some((mod) => mod.offline),
      look,
      ids: piece.mods.map((mod) => mod.id),
    }))
  })
}

// 나눈 쪽마다 볼 범위(칸)와 종이 위 도면 자리(mm). 쪽이 하나인 방향은 범위 전체를 가운데에, 여럿인 방향은 같은 걸음으로 겹쳐 덮는다.
function printWindows(view, split, sheet, margin, band) {
  const { cols, rows, mpu } = split
  const roomW = printRoomW(sheet)
  const roomH = sheet.h - margin - sheet.foot - band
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
        map: { left: sheet.left + (roomW - winW * mpu) / 2, top: margin, w: winW * mpu, h: winH * mpu },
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

// 상자 rect 가 상자들 list 와 겹친 넓이 합.
function printOverlapSum(rect, list) {
  let sum = 0
  for (const other of list) sum += printOverlap(rect, other)
  return sum
}

// 영역 꼬리표 자리(왼쪽 위 {x, y}, 칸) — 영역 zone {x, top, w, h, align} 의 후보 가운데 이름(blockers — 설비명 · 판정 글 · 표지 · 앞서
// 놓은 꼬리표)과 덜 겹치는 곳, 같으면 기둥 자리(columns — 기둥 몸통과 기둥 이름이 먼저 설 가운데 자리)와, 그것도 같으면 설비 상자(boxes)와
// 덜 겹치는 곳, 다 같으면 차례. 차례: 고른 정렬의 위 변 안쪽(`top` — 화면 자리) → 그 정렬의 위 변 바로 바깥(`above` — 화면이 덮인 꼬리표를 올리는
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

// 기둥 이름 자리 — 기둥 가운데에 서고, 다른 이름(설비명 · 판정 글 · 영역 이름표 · 앞서 놓은 기둥 이름)과 겹치면 둘레 넷(위 ·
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
// `fill` 견본 재료)로 짓는다. values = {asOf, today, mm, page, pages, prefix, assumption, missing, improveRange}: 값이 빈 칸은 싣지
// 않고, 쪽 글은 여러 장일 때만, 가정 배치 표지와 빠진 설비명 칸(missing — `printMissing`, 「이름 빠짐 n — A · B 외 k」)은 굵게(strong).
// 개선 섬의 조회 범위(improveRange {from, to} — 개선 섬만 준다)는 기준일 뒤 한 칸이다. 종이에 없는 표지의 범례 칸
// (`PRINT_SCREEN_ONLY_LOOKS`)은 뺀다. 견본 글자(letter — 개선 분류 견본만 준다)는 있을 때만 견본에 싣는다.
// [{text, pt, weight, row, strong?, swatch? {look, fill, hatch?, letter?}}].
function printTitleCells(words, values, entries) {
  const said = words || {}
  const cells = [{ text: String(said.title || ''), pt: PRINT_SETTINGS.titlePt, weight: 700, row: 0 }]
  const add = (text, extra) => { if (text) cells.push({ text, pt: PRINT_SETTINGS.bandPt, weight: 400, row: 0, ...extra }) }
  if (values.asOf) add(printWords(said.asOf, { date: values.asOf }))
  const range = values.improveRange
  if (range && range.from && range.to) add(printWords(said.improveRange, { from: range.from, to: range.to }))
  if (values.assumption) add(String(said.assumption || ''), { weight: 700, strong: true })
  const live = values.live || {}
  if (live.mark) add(String(live.mark), { weight: 700, strong: true })
  for (const note of live.notes || []) add(String(note))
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
    const swatch = { look, fill: String(entry.fill || ''), ...(entry.hatch === true ? { hatch: true } : {}), ...(entry.letter ? { letter: String(entry.letter) } : {}) }
    cells.push({ text: String(entry.label || ''), pt: PRINT_SETTINGS.bandPt, weight: 400, row: 1, swatch })
  }
  return cells
}

// 상태 · 차이 글자의 종이 자리(칸 단위 — 상자 box 는 테가 상자 안으로 들어온 몫을 뺀 것, 이름 label {y 가운데, half 이름 글 높이의
// 절반}) — 이름 아래 남은 띠에 선다. 이름 글자의 0.9 배 · 띠 높이를 넘지 않고 5pt 아래면 null(면 · 테 · 범례가 말한다). 글 가운데는
// 띠 위에서 `PRINT_LIVE_AT` 몫 자리라 글자 몸 아래(아랫변 · 테 안쪽)에도 띠의 1/5 이 빈다 — 위 틈은 이름 글자 몸 아래 빈 몫(half 에
// 든 몫)이 맡는다. em 은 글자 폭(em).
const PRINT_LIVE_MIN_PT = 5
const PRINT_LIVE_AT = 0.4
function printLiveSpot(box, label, em, mpu, namePt) {
  const from = label.y + label.half
  const room = box.top + box.h - from
  const pt = Math.min(namePt * 0.9, (room * mpu) / PRINT_PT_MM, (box.w * 0.9 * mpu) / Math.max(em, 0.5) / PRINT_PT_MM)
  return pt >= PRINT_LIVE_MIN_PT ? { x: box.x + box.w / 2, y: from + room * PRINT_LIVE_AT, pt } : null
}

// 이름 꼴 option({lines, pt})이 y 가운데에 설 때 그 아래 판정 글 자리(`printLiveSpot`) — 상자 box(칸), 테가 상자 안으로 들어온 몫
// rim(mm), 판정 글 폭 em. 이름 글 높이의 절반은 줄 사이(`lineGap`)와 끝 줄 글자 몸(0.55 배)이다.
function printLiveUnder(box, rim, y, option, em, mpu) {
  const size = (option.pt * PRINT_PT_MM) / mpu
  const half = ((option.lines.length - 1) / 2) * size * PRINT_SETTINGS.lineGap + size * 0.55
  return printLiveSpot({ ...box, h: box.h - rim / mpu }, { y, half }, em, mpu, option.pt)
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

// 제목 칸 자리 — 그 방향 쪽 sheet 의 여백 안 폭에 칸을 늘어놓은 높이(글 위아래 `bandLift`, 최소 `bandMin`). 여러 장(many)이면
// 오른쪽 끝 작은 지도 몫을 뺀 폭에 늘어놓는다 — 쪽마다 그리는 칸(`printBandPage`)과 같은 폭이라 띠가 모자라 글이 잘리지 않는다.
// {height, text(글 폭), mini {w, h} | null}(mm).
function printBandRoom(cells, sheet, view, many, em) {
  const width = printRoomW(sheet)
  const mini = many ? printMini(view, width) : null
  const text = Math.max(width - (mini ? mini.w + PRINT_SETTINGS.bandGap : 0), 1)
  const lift = PRINT_SETTINGS.bandLift
  const height = Math.max(PRINT_SETTINGS.bandMin, printBand(cells, text, em).height + 2 * lift, mini ? mini.h + 2 * lift : 0)
  return { height, text, mini }
}

// 쪽 하나의 제목 칸 배치(mm, 띠 왼쪽 위가 0) — 칸 글은 짜기가 정한 글 폭(`plan.band.text`)에, 여러 장이면 오른쪽 끝에 작은 지도와
// 그 안의 이 쪽 자리(frame). 지도는 테(`miniLine` · `miniFrameLine` 가운데 굵은 것) 굵기의 절반만큼 띠 오른쪽 끝 안으로 들여 끝 열
// 쪽의 이 쪽 자리 테까지 띠 안에 든다. {items: printBand 칸(y 는 `bandLift` 만큼 내림), mini {x, y, w, h, frame {x, y, w, h}} | null}.
function printBandPage(plan, cells, page, em) {
  const lift = PRINT_SETTINGS.bandLift
  const items = printBand(cells, plan.band.text, em).items.map((item) => ({ ...item, y: item.y + lift }))
  const box = plan.band.mini
  if (!box || plan.pages.length < 2) return { items, mini: null }
  const view = plan.view
  const left = printRoomW(plan.sheet) - box.w - Math.max(PRINT_SETTINGS.miniLine, PRINT_SETTINGS.miniFrameLine) / 2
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
//   units: [{id, name, x, top, w, h, group, flag, offline, looks}]   그 날 보이는 호기(group = Main 설비명, 모듈이 아니면 null ·
//                                              looks = 상자의 상태 class 가운데 `PRINT_BUNDLE_LOOKS` 것, 없으면 [])
//   columns: [{id, label, x, top, w, h}]       이름 있는 기둥
//   zones: [{id, label, x, top, w, h, align}]  영역(이름표 글)
//   settings: printChoice(…)
//   title: {words, entries, values}            제목 칸 재료(`printTitleCells` — values 는 asOf · today · assumption). 띠 높이는
//                                              값이 정해지기 전에 재므로 1칸 · 쪽 · 앞글자 자리는 가장 넓은 값(`PRINT_WIDEST`
//                                              · 끝 쪽 · 이 층의 공통 앞글자)으로 잰다
//   band: [{text, pt, weight, swatch?, row}]   (title 이 없을 때) 잴 제목 칸 칸 그대로
//   em(text, weight)
//   live(unit)                                 (없어도 된다) 종이에 그릴 설비(`printObjects` 의 것)의 판정 글 {text, rim(테가 상자
//                                              안으로 들어온 mm)} | null — 새 색 기준(설비 상태 · 효율 차이)만 준다
//   improve: {pins: [{no, x, y, state, cat}], cats: [{id, letter, color, name}]}
//                                              (없어도 된다 — 개선 지도 섬만 준다) 도면 안 개선 핀(위가 0 인 칸)과 분류. 주면
//                                              돌려주는 값에 pins(`printPinSpots` 의 것 — 범위 안 핀만)가 더해지고, 안 주면 pins
//                                              열쇠가 없다(나머지 값은 주든 안 주든 같다)
// }
// 돌려줌: {sheet(`printSheets` 의 것 — 여백 left · right · foot 까지), view, margin(위 여백), minPt(이 짜기가 지킨 설비명의 가장
// 작은 글자 문턱 — 알림), markMinPt(기둥 이름 · 요소 이름표가 지킬 최소 글자), leastPt(종이에 선 설비명의 가장 작은 글자 | null), mpu, cols, rows,
// pages [{index, col, row, window, map}], band {height, top, text, mini} (`printBandRoom` — 쪽마다 `printBandPage` 가 놓는다), units
// [{id, lines, pt, x, y, live?}](live 는 판정 글 자리 `printLiveSpot` — 판정 글이 서는 설비만), hidden [id](빠진 설비명 — 알림),
// missing(제목 칸 「이름 빠짐」 칸 재료 `printMissing` | null),
// cut [id](「고른 곳」 범위 끝에 걸려 범위 안 몫에 이름이 안 드는 곁 호기 가운데 온전한 상자면 들었을 것 — 고른 범위가 자른 것이라
// 알리지 않는다. 온전해도 안 들 것과, 층 전체에서 캔버스 끝에 걸린 호기는 hidden), prefix, merged [{name, lead, ids, look, x, top,
// w, h}](Main 설비 한 객체로 그리는 모듈 — 설비명 · 표지는 lead 이름으로 units · badges · hidden 에, look 은 상자 꼴
// `printBundleLook`), zones [{id, label, pt, x, y, w, h, spot, overlap}](x · y 는 왼쪽 위), columns [{id, label, pt, x, y, w, h, spot,
// overlap, outside}], badges {id: printBadge}, pins?(input.improve 를 줄 때만 — `printPinSpots` 의 것)}.
//
// 빠진 설비명이 있으면 제목 칸에 「이름 빠짐 n — 이름 …」 칸을 단다(장수는 고른 그대로). 먼저 짠 띠 높이 안에 드는 가장 많은
// 이름(`missingMax` 까지, 적어도 하나)을 적고, 하나도 안 들면 그 칸을 넣어 띠를 다시 재 한 번 더 짠다.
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
        ...(title.values || {}), mm: PRINT_WIDEST.mm, page: layout.pages.length, pages: layout.pages.length,
        prefix: layout.bandPrefix, missing,
      }, title.entries)
      const room = printBandRoom(cells, layout.sheet, layout.view, layout.pages.length > 1, input.em)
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
// 모듈로 나뉜 설비는 맨 앞에서 Main 설비 한 객체로 모은다(`printObjects`) — 그 뒤 이름 꼴 · 글자 크기는 배율 · 범위와 상관없이 보통
// 설비와 같은 셈이다.
function printLayout(input, missing) {
  const set = printChoice(input.settings)
  const em = input.em
  const liveOf = typeof input.live === 'function' ? input.live : () => null
  const view = input.view
  const paper = printPaper(set.paper)
  const margin = set.margin
  const floors = printFloors(set.minPt)
  const minPt = floors[floors.length - 1]
  const markMinPt = Math.min(Math.max(minPt, PRINT_SETTINGS.markMinPt[0]), PRINT_SETTINGS.markMinPt[1])
  const inView = (box) => box.x < view.x + view.w && view.x < box.x + box.w && box.top < view.top + view.h && view.top < box.top + box.h
  // 범위 안에 온전히 든 상자(「고른 곳」 범위 끝에 걸린 곁 호기가 아닌 것).
  const whole = (box) => box.x >= view.x - 1e-9 && box.x + box.w <= view.x + view.w + 1e-9
    && box.top >= view.top - 1e-9 && box.top + box.h <= view.top + view.h + 1e-9
  const units = printObjects(input.units || []).filter(inView)
  // 이름을 쓸 것 — 덩어리로 나뉜 모듈 설비의 이름 없는 상자(`printObjects` 의 bare)는 뺀다.
  const named = units.filter((unit) => !unit.bare)
  const prefix = printCommonPrefix(named.map((unit) => unit.name))
  const tries = new Map(named.map((unit) => [unit.id, printLabelTries(unit.name, prefix, em)]))
  // 범위 안 몫(칸) — 범위 끝에 걸린 호기는 그 몫에 이름을 쓴다.
  const insideOf = (box) => {
    const x0 = Math.max(box.x, view.x)
    const t0 = Math.max(box.top, view.top)
    const w = Math.max(Math.min(box.x + box.w, view.x + view.w) - x0, 0)
    return { x: x0, top: t0, w, h: Math.max(Math.min(box.top + box.h, view.top + view.h) - t0, 0) }
  }
  // 제목 칸 높이는 1칸을 정하기 전에 방향마다 잰다(그 방향 용지 폭에 늘어놓은 줄 수 — 여러 장이면 작은 지도 몫을 뺀 폭). 방향 · 나눔은
  // 고른 장수가 정하고, 이름은 이웃 쪽이 겹칠 폭만 정한다.
  const title = input.title
  const bandCells = title
    ? printTitleCells(title.words, {
      ...(title.values || {}), mm: PRINT_WIDEST.mm, page: set.pages, pages: set.pages, prefix, missing,
    }, title.entries)
    : input.band || []
  const { sheet, band: bandRoom, split } = printOrient(view, paper, margin, set.pages,
    (sheetOf) => printBandRoom(bandCells, sheetOf, view, set.pages > 1, em),
    printSeam(named.map((unit) => ({ ...insideOf(unit), em: em(unit.name, 600) })), printMaxPt(floors)))
  const band = bandRoom.height
  const mpu = split.mpu
  const pages = printWindows(view, split, sheet, margin, band)
  const unitPt = (pt) => (pt * PRINT_PT_MM) / mpu
  // 설비명.
  const placed = []
  const hidden = []
  const hiddenNames = []
  const cut = []
  const badges = {}
  // 덩어리로 나뉜 모듈 설비 — 이름이 들지 않은 덩어리. 다른 덩어리에 이름이 섰으면 빠진 것이 아니다.
  const missed = new Map()
  let prefixUsed = false
  for (const unit of units) {
    const badge = printBadge(unit, mpu)
    if (badge) badges[unit.id] = badge
    if (unit.bare) continue
    const reserve = badge ? badge.reserve : 0
    // 이름 자리 — 상자 안 표지 몫 아래. 범위 끝에 걸린 곁 호기는 그 가운데 범위 안 몫이다(범위 밖은 자른다 — 이름이 잘리지 않게).
    const room = { x: unit.x, top: unit.top + reserve, w: unit.w, h: Math.max(unit.h - reserve, 0) }
    const cutBy = !whole(unit)
    const spot = cutBy ? insideOf(room) : room
    const pickIn = (box) => printLabelPick({ w: box.w, h: box.h }, tries.get(unit.id), floors, mpu, em)
    let chosen = pickIn(spot)
    // 고른 범위가 자른 이름은 온전한 상자면 들었을 것뿐이다 — 온전해도 안 들면 글자가 커서 빠진 것이라 빠진 설비명으로 알린다. 층 전체
    // 범위는 캔버스 그대로라 거기 걸린 호기(받은 좌표가 캔버스 밖까지)도 빠진 설비명이다.
    if (!chosen) {
      if (cutBy && set.scope === 'pick' && pickIn(room)) cut.push(unit.id)
      else if (unit.split) { if (!missed.has(unit.name)) missed.set(unit.name, unit.id) }
      else { hidden.push(unit.id); hiddenNames.push(String(unit.name)) }
      continue
    }
    const cx = spot.x + spot.w / 2
    const cy = spot.top + spot.h / 2
    // 판정 글(상태 · 차이 — `input.live`) — 이름 아래 남은 자리에 선다(상자는 그 설비 상자 전체에서 테 몫을 뺀 것). 글자가 가장 큰 꼴이
    // 그 자리를 남기지 않으면 판정 글이 드는 꼴만 모아 같은 셈(`printLabelPick` — 최소 글자까지)으로 다시 고른다: 두 줄 이름이 상자를
    // 다 써 판정 글이 빠지는 대신 한 줄 이름 아래 판정 글이 선다. 다시 고를 때 이름 자리 폭은 좌우 테 안쪽이다(`fillW` 몫도 그 안에서
    // 잰다) — 두 줄보다 넓은 한 줄이 좁은 상자의 반출/이설 예정 테에 올라타지 않게. 드는 꼴이 없으면 처음 고른 꼴 그대로이고 판정 글은 없다.
    const said = liveOf(unit)
    let live = null
    let liveBox = null
    if (said && said.text) {
      const words = em(String(said.text), 700)
      const rim = Number(said.rim) || 0
      const under = (option) => printLiveUnder({ x: unit.x, top: unit.top, w: unit.w, h: unit.h }, rim, cy, option, words, mpu)
      live = under(chosen)
      if (!live) {
        const narrow = { w: Math.max(spot.w - (2 * rim) / mpu, 0), h: spot.h }
        const roomy = tries.get(unit.id)
          .filter((option) => under({ ...option, pt: printLabelPt(narrow, option.lines, mpu, em, printMaxPt(floors)) }))
        const other = printLabelPick(narrow, roomy, floors, mpu, em)
        const again = other && under(other)
        if (again) {
          chosen = other
          live = again
        }
      }
      if (live) {
        const size = unitPt(live.pt)
        const tall = size * PRINT_SETTINGS.lineGap
        liveBox = { x: live.x - (words * size) / 2, y: live.y - tall / 2, w: words * size, h: tall }
      }
    }
    if (chosen.kind === 'prefix') prefixUsed = true
    const size = unitPt(chosen.pt)
    const wide = Math.max(...chosen.lines.map((line) => em(line, 600))) * size
    const tall = chosen.lines.length * size * PRINT_SETTINGS.lineGap
    placed.push({
      id: unit.id, name: unit.name, lines: chosen.lines, pt: chosen.pt, x: cx, y: cy, box: { x: cx - wide / 2, y: cy - tall / 2, w: wide, h: tall },
      ...(live ? { live, liveBox } : {}),
    })
  }
  // 영역 꼬리표 · 기둥 이름이 덮지 않을 글 — 설비명 상자와(판정 글이 선 설비는) 그 아래 판정 글 상자.
  const wordBoxes = placed.flatMap((label) => (label.liveBox ? [label.box, label.liveBox] : [label.box]))
  const written = new Set(placed.map((label) => label.name))
  for (const [name, id] of missed) if (!written.has(name)) { hidden.push(id); hiddenNames.push(name) }
  // 영역 꼬리표가 덮지 않을 「!」 · 운영 비가동 표지(상자 위 변에 반쯤 걸쳐 줄 사이 틈으로 나온다).
  const badgeBoxes = []
  for (const badge of Object.values(badges)) {
    for (const mark of [badge.flag, badge.offline]) {
      if (mark) badgeBoxes.push({ x: mark.cx - badge.r, y: mark.cy - badge.r, w: badge.r * 2, h: badge.r * 2 })
    }
  }
  // 기둥 이름 글자 · 이름표 크기 — 아래 영역 꼬리표가 피할 기둥 자리와 기둥 이름 놓기가 함께 쓴다.
  const columnPt = Math.max(PRINT_SETTINGS.columnPt, markMinPt)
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
  // 판정 글 · 표지를 덮지 않는 곳, 그다음 기둥 몸통 · 기둥 이름 자리를 덮지 않는 곳(`printZoneSpot` — 고른 정렬의 위 변 안쪽 → 위 변 바로
  // 바깥 → 다른 모서리).
  const zonePt = PRINT_SETTINGS.zonePt
  const unitBoxes = units.map((unit) => ({ x: unit.x, y: unit.top, w: unit.w, h: unit.h }))
  const zones = []
  for (const zone of input.zones || []) {
    if (!zone.label || !inView(zone)) continue
    const size = unitPt(zonePt)
    const w = em(zone.label, 700) * size + size * 0.9
    const h = size * 1.6
    const taken = [...wordBoxes, ...badgeBoxes, ...zones.map((z) => ({ x: z.x, y: z.y, w: z.w, h: z.h }))]
    const spot = printZoneSpot(zone, { w, h }, taken, unitBoxes, view, columnSpots)
    zones.push({ id: zone.id, label: zone.label, pt: zonePt, x: spot.x, y: spot.y, w, h, spot: spot.spot, overlap: spot.overlap })
  }
  // 기둥 이름 — 위 이름표들(설비명 · 판정 글 · 영역 꼬리표)을 피해 놓는다.
  const blockers = [
    ...wordBoxes,
    ...zones.map((z) => ({ x: z.x, y: z.y, w: z.w, h: z.h })),
  ]
  const columns = printColumnSpots(columnsIn.filter((column) => column.label), blockers, columnSize, view)
    .map((spot) => ({ ...spot, pt: columnPt }))
  // 개선 핀 겹(개선 섬만) — 1칸이 정해진 뒤 종이 mm 로 묶고, 머리는 설비명 · 판정 글 · 표지 · 영역 꼬리표 · 기둥 이름을 비킨다.
  const improve = printPinInput(input.improve)
  const pinBlockers = improve
    ? [...wordBoxes, ...badgeBoxes, ...zones.map((z) => ({ x: z.x, y: z.y, w: z.w, h: z.h })),
      ...columns.map((c) => ({ x: c.x - c.w / 2, y: c.y - c.h / 2, w: c.w, h: c.h }))]
      .map((box) => ({ x: box.x * mpu, y: box.y * mpu, w: box.w * mpu, h: box.h * mpu }))
    : []
  const pins = improve
    ? printPinSpots(printPinGroups(printPinShown(improve.pins, view), mpu), pinBlockers,
      { x: view.x * mpu, y: view.top * mpu, w: view.w * mpu, h: view.h * mpu })
    : null
  return {
    sheet,
    view,
    margin,
    minPt,
    markMinPt,
    leastPt: placed.length ? Math.min(...placed.map((label) => label.pt)) : null,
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
    units: placed.map(({ box, liveBox, name, ...rest }) => rest),
    hidden,
    cut,
    prefix: prefixUsed ? prefix : '',
    merged: units.filter((unit) => unit.ids).map((unit) => ({
      name: unit.name, lead: unit.id, ids: unit.ids, look: unit.look, x: unit.x, top: unit.top, w: unit.w, h: unit.h,
    })),
    zones,
    columns,
    badges,
    bandPrefix: prefix,
    hiddenNames,
    ...(pins ? { pins } : {}),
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

// ---------------------------------------------------------------- 개선 핀 겹(개선 지도 섬의 「레이아웃 인쇄」 — data `improve` 가 있을 때만)
// 개선 지도 섬이 레이아웃 인쇄에 얹는 핀 겹의 셈이다. 머리는 화면 핀과 같은 뜻(진행 중 빈 머리 · 완료 찬 머리, 분류 색 + 글자)이고,
// 종이에서 가까운 핀은 숫자 원 하나로 묶는다 — 묶는 거리는 화면 px 가 아니라 종이 mm 라 1칸 mm 가 커지면(장수를 늘리면) 묶음이
// 갈라진다(C2 「핀 · 묶음 수까지 같은 길로」). 머리는 설비명 · 판정 글 · 표지 · 영역 꼬리표 · 기둥 이름을 덮지 않는 자리로 비키고, 비킨
// 머리는 핀 자리(닻 점)와 끌줄로 잇는다. 보기 종류(핀 · 밀도 · 구역)와 상관없이 핀 겹이고, 도면 밖 카드 · 넣는 중 점선 핀 · 연 핀 테는
// 싣지 않는다(종이에 자리가 없거나 화면 상태다).
// 좌표: 받는 핀은 다른 재료처럼 도면 단위(칸)이고 위가 0 이다(편집기가 `H() - y` 로 뒤집어 넘긴다). 돌려주는 자리는 그 좌표를 1칸
// mpu mm 로 늘인 종이 mm 다(원점은 칸 원점 — 쪽마다 viewBox 만 바뀌므로 한 벌로 모든 쪽에 쓴다). 분류 색은 편집기가 밝은 색으로 풀어
// 넘긴다 — 이 파일은 `improve_pins.js` 를 부르지 않는다(node 시험이 이 파일만 돈다).

// 핀 겹 기본값(mm · pt). 값을 바꾸면 이 표 한 곳을 고친다.
// - headMm: 핀 머리 지름 · countMm: 숫자 원 지름.
// - clusterMm: 두 핀의 종이 거리가 이 안이면(경계 포함) 한 숫자 원이다 — 숫자 원 지름보다 넓어 따로 선 머리끼리 덮지 않는다.
// - leaderMinMm: 비킨 머리에서 닻 점까지 끌줄이 머리 밖으로 보일 가장 짧은 길이.
// - fontPt: 분류 글자 · 수(머리에 안 들면 그 안으로 줄인다 — 그리기).
// - lineMm: 머리 테 · 끌줄 굵기 · anchorMm: 닻 점 지름 · rings: 비킬 자리를 찾는 둘레 수(둘레마다 머리 반지름 한 걸음 멀어진다).
const PRINT_PIN_SETTINGS = Object.freeze({
  headMm: 3.4,
  countMm: 4.2,
  clusterMm: 4.6,
  leaderMinMm: 1.6,
  fontPt: 5.5,
  lineMm: 0.25,
  anchorMm: 0.9,
  rings: 8,
})

// 범례 견본 모양(`printTitleCells` 의 swatch look) — 빈 머리 · 찬 머리 · 숫자 원 · 분류 견본(분류 색 + 글자).
const PRINT_PIN_LOOKS = Object.freeze(['imp-doing', 'imp-done', 'imp-cluster', 'imp-cat'])

// 비킬 쪽 — 위부터 시계 방향(덮는 넓이가 같으면 이 차례).
const PRINT_PIN_TURNS = Object.freeze([[0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1]])

// 받은 개선 재료 → 믿을 꼴 {pins, cats}. 객체가 아니면 null(개선 섬이 아님). 핀은 번호(1 이상 정수 — 거듭되면 앞 줄)와 수 자리가
// 있는 줄만이고 상태는 done 이 아니면 doing, 분류는 1 이상 정수가 아니면 null 이다. 분류는 id 가 맞는 줄만(거듭되면 앞 줄)이고
// 글자 · 색 · 이름은 글이 아니면 빈 글이다.
function printPinInput(raw) {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return null
  const list = (value) => (Array.isArray(value) ? value : [])
  const whole = (value) => (Number.isInteger(value) && value > 0 ? value : null)
  const real = (value) => typeof value === 'number' && Number.isFinite(value)
  const text = (value) => (typeof value === 'string' ? value : '')
  const pins = []
  const nos = new Set()
  for (const pin of list(raw.pins)) {
    const no = pin && typeof pin === 'object' ? whole(pin.no) : null
    if (no === null || nos.has(no) || !real(pin.x) || !real(pin.y)) continue
    nos.add(no)
    pins.push({ no, x: pin.x, y: pin.y, state: pin.state === 'done' ? 'done' : 'doing', cat: whole(pin.cat) })
  }
  const cats = []
  const ids = new Set()
  for (const cat of list(raw.cats)) {
    const id = cat && typeof cat === 'object' ? whole(cat.id) : null
    if (id === null || ids.has(id)) continue
    ids.add(id)
    cats.push({ id, letter: text(cat.letter), color: text(cat.color), name: text(cat.name) })
  }
  return { pins, cats }
}

// 찍을 범위 view {x, top, w, h}(칸) 안의 핀(경계 위 포함).
function printPinShown(pins, view) {
  return pins.filter((pin) => pin.x >= view.x - 1e-9 && pin.x <= view.x + view.w + 1e-9
    && pin.y >= view.top - 1e-9 && pin.y <= view.top + view.h + 1e-9)
}

// 핀 [{no, x, y, state, cat}](칸, 위가 0) → 묶음 [{x, y, count, nos, state, cat}](x · y 는 종이 mm — 칸 × 1칸 mpu mm). 번호 오름
// 차례로 핀을 보며 앞선 묶음의 첫 핀(가장 작은 번호)에서 종이 거리 clusterMm 안이면 그 묶음에 넣고, 들 묶음이 없으면 새 묶음을 연다 —
// 입력 차례와 상관없이 같은 묶음이고, 첫 핀에서 재므로 넣을수록 묶음이 번지지 않는다(화면 `improveCluster` 와 같은 규칙에 거리만 종이
// mm). x · y 는 묶인 핀 자리의 평균, nos 는 번호 오름이다. 하나면 count 1 · 그 핀의 state · cat, 묶음이면 state · cat 은 null.
function printPinGroups(pins, mpu, settings = PRINT_PIN_SETTINGS) {
  const reach = settings.clusterMm * settings.clusterMm
  const groups = []
  const sorted = [...pins].sort((a, b) => a.no - b.no || a.x - b.x || a.y - b.y)
  for (const pin of sorted) {
    const at = { x: pin.x * mpu, y: pin.y * mpu }
    const near = groups.find(({ seed }) => (seed.x - at.x) ** 2 + (seed.y - at.y) ** 2 <= reach + 1e-9)
    if (near) near.members.push({ pin, at })
    else groups.push({ seed: at, members: [{ pin, at }] })
  }
  return groups.map(({ members }) => {
    const count = members.length
    const one = count === 1 ? members[0].pin : null
    return {
      x: members.reduce((sum, member) => sum + member.at.x, 0) / count,
      y: members.reduce((sum, member) => sum + member.at.y, 0) / count,
      count,
      nos: members.map((member) => member.pin.no),
      state: one ? one.state : null,
      cat: one ? (one.cat ?? null) : null,
    }
  })
}

// 머리 반지름(mm) — 핀 하나는 headMm, 숫자 원은 countMm 의 절반.
function printPinRadius(group, settings = PRINT_PIN_SETTINGS) {
  return (group.count > 1 ? settings.countMm : settings.headMm) / 2
}

// 머리 자리 — 묶음 groups(`printPinGroups` 의 것)마다 머리 가운데 {hx, hy}(종이 mm)를 정한다. 머리(지름 네모로 잰다)는 blockers
// [{x, y, w, h}](종이 mm — 설비명 · 판정 글 · 표지 · 영역 꼬리표 · 기둥 이름)와 앞서 놓은 머리 · 다른 묶음의 닻 점을 덮지 않고, sheet
// {x, y, w, h}(종이 mm — 찍을 범위를 1칸 mm 로 늘인 것, 없으면 끝 없음)를 넘지 않는다. 먼저 제자리(닻 위)에 깨끗이 서는 머리를 받은
// 차례로 세운다. 남은 머리의 후보는 닻 둘레(첫 둘레는 끌줄이 머리 밖으로 leaderMinMm 보이는 거리, 그다음 둘레마다 반지름 한 걸음 —
// rings 둘레까지, 둘레마다 위부터 시계 방향 `PRINT_PIN_TURNS`)와 그 둘레 안 막는 상자의 네 변 바로 바깥(닻 쪽으로 맞댄 자리 — 이름 줄
// 사이 좁은 틈을 둘레 걸음이 건너뛰지 않게)이다. 첫 둘레보다 가까운 후보는 그 거리로 밀고 가장 먼 둘레 밖 후보는 버린다. 후보 가운데
// 범위 밖으로 나가는 몫이 가장 적고, 그다음 덮는 넓이가 가장 적고, 그다음 닻에서 가장 가까운 자리(같으면 앞 차례 — 제자리가 맨
// 앞)에 세운다. 머리가 닻을 덮지 못할 만큼 비켰으면 moved 다(그리기가 닻 점과 끌줄을 단다). [{…group, hx, hy, ax, ay, moved}](ax ·
// ay = 묶음 자리, 받은 차례).
function printPinSpots(groups, blockers, sheet, settings = PRINT_PIN_SETTINGS) {
  const room = sheet ? { x: sheet.x, y: sheet.y, w: sheet.w, h: sheet.h } : null
  const square = (x, y, r) => ({ x: x - r, y: y - r, w: r * 2, h: r * 2 })
  // 가운데 value 를 [low, low + span] 안으로 — 반지름 r 머리가 다 들게(범위가 머리보다 좁으면 가운데).
  const hold = (value, low, span, r) => (span >= r * 2 ? Math.min(Math.max(value, low + r), low + span - r) : low + span / 2)
  const fit = (at, r) => (room ? { x: hold(at.x, room.x, room.w, r), y: hold(at.y, room.y, room.h, r) } : at)
  const anchors = groups.map((group) => square(group.x, group.y, settings.anchorMm / 2))
  const placed = []
  const spots = groups.map(() => null)
  const score = (at, r, walls) => {
    const rect = square(at.x, at.y, r)
    const outside = room ? Math.max(rect.w * rect.h - printOverlap(rect, room), 0) : 0
    return [outside, printOverlapSum(rect, walls) + printOverlapSum(rect, placed)]
  }
  const clean = (value) => value[0] <= 1e-9 && value[1] <= 1e-9
  groups.forEach((group, index) => {
    const r = printPinRadius(group, settings)
    const at = fit({ x: group.x, y: group.y }, r)
    if (!clean(score(at, r, blockers))) return
    spots[index] = at
    placed.push(square(at.x, at.y, r))
  })
  // 앞 값부터 견준다(1e-9 안이면 같음).
  const less = (a, b) => {
    for (let k = 0; k < a.length; k += 1) if (Math.abs(a[k] - b[k]) > 1e-9) return a[k] < b[k]
    return false
  }
  groups.forEach((group, index) => {
    if (spots[index]) return
    const r = printPinRadius(group, settings)
    const first = r + settings.leaderMinMm
    const far = first + (settings.rings - 1) * r
    // 가장 먼 둘레의 머리에 닿지 않는 막는 상자는 어느 후보와도 겹치지 않는다.
    const reach = far + r
    const near = (box) => box.x < group.x + reach && group.x - reach < box.x + box.w && box.y < group.y + reach && group.y - reach < box.y + box.h
    const walls = [...blockers.filter(near), ...anchors.filter((box, at) => at !== index && near(box))]
    const raw = []
    for (let ring = 0; ring < settings.rings; ring += 1) {
      const step = first + ring * r
      for (const [dx, dy] of PRINT_PIN_TURNS) {
        const unit = Math.hypot(dx, dy)
        raw.push({ x: group.x + (dx / unit) * step, y: group.y + (dy / unit) * step })
      }
    }
    const along = (value, low, span) => Math.min(Math.max(value, low), low + span)
    const touch = r + 1e-6
    for (const box of [...walls, ...placed.filter(near)]) {
      raw.push(
        { x: along(group.x, box.x, box.w), y: box.y - touch },
        { x: along(group.x, box.x, box.w), y: box.y + box.h + touch },
        { x: box.x - touch, y: along(group.y, box.y, box.h) },
        { x: box.x + box.w + touch, y: along(group.y, box.y, box.h) },
      )
    }
    let best = null
    const look = (at) => {
      const spot = fit(at, r)
      const key = [...score(spot, r, walls), Math.hypot(spot.x - group.x, spot.y - group.y)]
      if (!best || less(key, best.key)) best = { at: spot, key }
    }
    look({ x: group.x, y: group.y })
    for (const at of raw) {
      const gap = Math.hypot(at.x - group.x, at.y - group.y)
      if (gap <= 1e-9 || gap > far + 1e-9) continue
      look(gap < first ? { x: group.x + ((at.x - group.x) / gap) * first, y: group.y + ((at.y - group.y) / gap) * first } : at)
    }
    spots[index] = best.at
    placed.push(square(best.at.x, best.at.y, r))
  })
  return groups.map((group, index) => {
    const at = spots[index]
    const moved = Math.hypot(at.x - group.x, at.y - group.y) > printPinRadius(group, settings) + 1e-9
    return { ...group, hx: at.x, hy: at.y, ax: group.x, ay: group.y, moved }
  })
}

// 범례 칸(`printTitleCells` 의 entries 꼴 — 편집기가 Space 범례 뒤에 붙인다) — 빈 머리(진행 중) · 찬 머리(완료) · 숫자 원(묶음)과, 핀이
// 쓴 분류마다 분류 견본(분류 색 + 글자, 받은 분류 차례) · 분류 없음(분류가 없거나 모르는 분류의 핀이 있을 때만 — 회색, 글자 없음).
// 핀이 없으면 [](종이에 핀 겹이 없다). 낱말 words 는 섬 낱말(doing · done · cluster · none)이고 look 은 `PRINT_PIN_LOOKS` 넷이다.
function printPinLegend(raw, words) {
  const data = printPinInput(raw)
  if (!data || !data.pins.length) return []
  const said = words || {}
  const [doing, done, cluster, cat] = PRINT_PIN_LOOKS
  const used = new Set(data.pins.map((pin) => pin.cat))
  const entries = [
    { look: doing, label: String(said.doing || '') },
    { look: done, label: String(said.done || '') },
    { look: cluster, label: String(said.cluster || '') },
  ]
  for (const one of data.cats) if (used.has(one.id)) entries.push({ look: cat, label: one.name, fill: one.color, letter: one.letter })
  const known = new Set(data.cats.map((one) => one.id))
  if (data.pins.some((pin) => pin.cat === null || !known.has(pin.cat))) entries.push({ look: cat, label: String(said.none || ''), fill: '' })
  return entries
}
