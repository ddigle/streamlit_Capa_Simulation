// 개선 지도(층 도면 위 개선 카드 핀)의 순수 셈 — 배율에 따른 핀 뭉치기(숫자 원 묶음) · 묶음을 누르면 갈 배율 · 받은 수로 진하기 단계
// 고르기 · 밀도 칸 · 구역 상자 · 도면 밖 핀의 가장자리 표지 자리를 평범한 자료로 돌려준다. DOM 을 모른다.
//
// `editor.js` 앞에 이어 붙어 한 ES 모듈이 되도록 지은 파일이다 — 맨 위 이름은 모두 `improve` · `IMPROVE_` 로 시작하고 `import` ·
// `export` 를 쓰지 않는다(`print_fit.js` 와 같은 규칙).
// 수(층 · 칸 · 구역 · 분류)는 세지 않는다 — 서버가 센 수를 받아 칠할 단계만 고른다. 뭉치기 · 배율은 브라우저 안에서 끝나는 보기 상태라
// 서버로 보내지 않는다(UI-PRF-04).
// 좌표: 핀은 편집기 칸(원점 왼쪽 아래 — 서버 답의 `x` · `y`)이고 그림은 px(원점 왼쪽 위)다. `scale` 은 1칸이 그림에서 몇 px 인가이고,
// `improveZoomTo` 만 편집기 배율(`S.view.z` — 1 = 전체 보기)을 받는다.
// `tests/test_improve_pins_js.py` 가 이 파일 전체를 node 로 돌린다.

// 기본값. 값을 바꾸면 이 표 한 곳을 고친다.
// - clusterPx: 두 핀의 그림 거리(px)가 이 안이면(경계 위 포함) 한 묶음(숫자 원)이다.
// - splitZoom · maxZoom: 묶음을 누르면 지금 배율의 splitZoom 배로 확대하되 maxZoom(편집기 최대 배율 `MAX_ZOOM` 과 같은 값)을 넘지 않는다.
// - shadeSteps: 받은 수로 칠하는 진하기 단계 수(0 단계는 칠하지 않음).
// - edgeInsetPx: 도면 밖 핀의 가장자리 표지를 도면 테 안쪽으로 들이는 거리(px).
// - edgeGapPx: 가장자리 표지 둘의 중심이 이보다 가까우면 뒤 표지를 변을 따라 비킨다(표지 테 지름 — `IMPROVE_PIN_LOOK.ring` 의 두 배).
const IMPROVE_PIN_SETTINGS = Object.freeze({ clusterPx: 24, splitZoom: 1.6, maxZoom: 8, shadeSteps: 5, edgeInsetPx: 10, edgeGapPx: 24 })

// 도면 밖 핀이 두 변을 똑같이 넘었을 때 고르는 차례.
const IMPROVE_EDGE_SIDES = Object.freeze(['left', 'right', 'top', 'bottom'])
// 가장자리 표지 안 화살 — 핀이 넘어간 변 쪽을 가리킨다(색만으로 나르지 않는 꼴 — UI-ACC-03).
const IMPROVE_EDGE_ARROWS = Object.freeze({ left: '←', right: '→', top: '↑', bottom: '↓' })

// 칸 점(원점 왼쪽 아래) → 그림 px(원점 왼쪽 위). frameH 는 도면 높이(칸), scale 은 1칸의 px 다.
function improveProject(point, frameH, scale) {
  return { px: point.x * scale, py: (frameH - point.y) * scale }
}

// 핀 차례 — 번호 오름(수로 견줌). 같은 번호가 둘 오면 x · y 차례로 갈라 입력 차례와 상관없게 한다. 받은 목록은 건드리지 않는다.
function improveByNo(pins) {
  return [...pins].sort((a, b) => a.no - b.no || a.x - b.x || a.y - b.y)
}

// 값이 모두 같으면 그 값, 하나라도 다르면 'mixed'.
function improveSame(values) {
  return values.every((value) => value === values[0]) ? values[0] : 'mixed'
}

// 핀 [{no, x, y, state: 'doing'|'done', cat: number|null}] → 묶음 [{key, nos, count, x, y, px, py, state, cat}](열쇠의 번호 오름 차례).
// 번호 오름 차례로 핀을 보며, 앞선 묶음부터 그 묶음의 첫 핀(가장 작은 번호)에서 그림 거리 clusterPx 안이면 넣고, 들 묶음이 없으면 그 핀이
// 새 묶음을 연다 — 같은 핀이면 입력 차례와 상관없이 같은 묶음이다. 거리는 가운데가 아니라 첫 핀에서 재므로 넣을수록 묶음이 번지지 않는다.
// key 는 `c<가장 작은 번호>`, nos 는 번호 오름, count 가 숫자 원에 적을 수다(1 이면 핀 하나 그대로). x · y 는 묶음 핀 자리의 평균(칸),
// px · py 는 그 평균 자리의 그림 px 다. state · cat 은 모두 같으면 그 값, 다르면 'mixed'(분류 없음 null 끼리는 같다).
// scale 은 1칸의 px 라 배율이 오르면 같은 핀의 묶음이 갈라진다.
function improveCluster(pins, frameH, scale, clusterPx = IMPROVE_PIN_SETTINGS.clusterPx) {
  const reach = clusterPx * clusterPx
  const groups = []
  for (const pin of improveByNo(pins)) {
    const at = improveProject(pin, frameH, scale)
    const near = groups.find(({ seed }) => (seed.px - at.px) ** 2 + (seed.py - at.py) ** 2 <= reach)
    if (near) near.members.push(pin)
    else groups.push({ seed: at, members: [pin] })
  }
  return groups.map(({ members }) => {
    const count = members.length
    const x = members.reduce((sum, pin) => sum + pin.x, 0) / count
    const y = members.reduce((sum, pin) => sum + pin.y, 0) / count
    const { px, py } = improveProject({ x, y }, frameH, scale)
    return {
      key: `c${members[0].no}`,
      nos: members.map((pin) => pin.no),
      count,
      x,
      y,
      px,
      py,
      state: improveSame(members.map((pin) => pin.state)),
      cat: improveSame(members.map((pin) => pin.cat ?? null)),
    }
  })
}

// 묶음을 누르면 갈 편집기 배율 — 지금 배율 scale(1 = 전체 보기)의 splitZoom 배, maxZoom 까지. 이미 maxZoom 이면 그대로라 한 자리에 겹친
// 핀은 확대로는 갈라지지 않는다. settings 는 섬 data 가 덮은 묶음 설정(`improveData` — 주지 않으면 기본값)이다.
function improveZoomTo(scale, settings = IMPROVE_PIN_SETTINGS) {
  return Math.min(scale * settings.splitZoom, settings.maxZoom)
}

// 서버가 센 수 [{key, count}] → [{key, count, level}](받은 차례 그대로). 가장 큰 수가 steps 단계, 0 은 0 단계(칠하지 않음)이고, 그 사이는
// 수에 비례해 올림한다 — 1건이라도 있으면 1 단계 이상이다. 수가 아닌 값 · 음수는 0 으로 본다. 세지 않고 받은 수로 단계만 고른다.
function improveShade(counts, steps = IMPROVE_PIN_SETTINGS.shadeSteps) {
  const sane = (value) => (Number.isFinite(value) && value > 0 ? value : 0)
  const top = counts.reduce((most, item) => Math.max(most, sane(item.count)), 0)
  return counts.map(({ key, count }) => {
    const have = sane(count)
    // 곱한 뒤 나눠 딱 나눠떨어지는 수가 소수 오차로 한 단계 올라가지 않게 한다.
    const level = have > 0 ? Math.min(steps, Math.max(1, Math.ceil((have * steps) / top))) : 0
    return { key, count, level }
  })
}

// 도면 밖 핀 [{no, x, y}](서버가 「도면 밖」 으로 가른 것 — 여기서 다시 가르지 않고 받은 핀마다 하나씩 돌려준다) → 가장자리 표지 자리
// [{no, px, py, side: 'left'|'right'|'top'|'bottom'}](번호 오름). frame 은 도면 크기 {w, h}(칸), scale 은 1칸의 px 다.
// 변은 변마다 도면 안쪽으로 잰 핀 거리가 가장 작은 변이다 — 한 변만 넘었으면 그 변, 두 변을 넘었으면(모서리 밖) 더 멀리 넘은 변, 같으면
// `IMPROVE_EDGE_SIDES` 차례. 표지는 그 변 안쪽 edgeInsetPx 에 서고, 변을 따라서는 핀 자리를 도면 테 안쪽 edgeInsetPx 까지로 죈다(도면이
// 그보다 좁으면 가운데). 표지가 포개지지 않게 번호 차례로 놓으며, 앞서 놓은 표지와 중심 거리가 edgeGapPx 보다 가까우면 그 변을 따라
// edgeGapPx 씩 바란 자리에서 가까운 차례(뒤 · 앞 번갈아)로 빈 자리를 찾는다 — 테 안쪽에 빈 자리가 없으면 바란 자리에 그대로 선다.
function improveEdgeSpots(offPins, frame, scale) {
  const { edgeInsetPx: inset, edgeGapPx: gap } = IMPROVE_PIN_SETTINGS
  const width = frame.w * scale
  const height = frame.h * scale
  const fits = (size) => size >= inset * 2
  const hold = (value, size) => (fits(size) ? Math.min(Math.max(value, inset), size - inset) : size / 2)
  const placed = []
  const free = (px, py) => placed.every((other) => Math.hypot(other.px - px, other.py - py) >= gap - 1e-9)
  return improveByNo(offPins).map((pin) => {
    const room = { left: pin.x, right: frame.w - pin.x, top: frame.h - pin.y, bottom: pin.y }
    const side = IMPROVE_EDGE_SIDES.reduce((best, name) => (room[name] < room[best] ? name : best))
    const at = improveProject(pin, frame.h, scale)
    const spot = { left: [0, at.py], right: [width, at.py], top: [at.px, 0], bottom: [at.px, height] }[side]
    let px = hold(spot[0], width)
    let py = hold(spot[1], height)
    const along = side === 'left' || side === 'right' ? 'py' : 'px'
    const size = along === 'py' ? height : width
    if (!free(px, py) && fits(size)) {
      const wanted = along === 'py' ? py : px
      for (let step = 1; ; step += 1) {
        const tries = [wanted + step * gap, wanted - step * gap].filter((value) => value >= inset && value <= size - inset)
        if (!tries.length) break
        const found = tries.find((value) => (along === 'py' ? free(px, value) : free(value, py)))
        if (found !== undefined) {
          if (along === 'py') py = found
          else px = found
          break
        }
      }
    }
    placed.push({ px, py })
    return { no: pin.no, px, py, side }
  })
}

// 밀도 칸 [{col, row, count}](서버가 도면 안 핀만으로 센 것) → 칠할 네모 [{key, x, y, w, h, count, level}](받은 차례). 칸 (col, row) 은
// [col·size, (col+1)·size) × [row·size, (row+1)·size)(칸 단위 · 원점 왼쪽 아래)이고, canvas {w, h} 를 주면 도면 밖으로 걸친 몫을 잘라
// 내며 도면 밖에 통째로 놓인 칸은 뺀다. level 은 받은 수로 고른 진하기 단계(`improveShade`)다. size 가 양수가 아니면 빈 목록이다.
function improveDensityBoxes(cells, size, canvas, steps = IMPROVE_PIN_SETTINGS.shadeSteps) {
  if (!(size > 0)) return []
  const levels = improveShade(cells.map((cell) => ({ key: `${cell.col}:${cell.row}`, count: cell.count })), steps)
  const boxes = []
  cells.forEach((cell, at) => {
    const x = cell.col * size
    const y = cell.row * size
    const w = canvas ? Math.min(size, canvas.w - x) : size
    const h = canvas ? Math.min(size, canvas.h - y) : size
    if (w <= 0 || h <= 0 || x < 0 || y < 0) return
    boxes.push({ key: levels[at].key, x, y, w, h, count: cell.count, level: levels[at].level })
  })
  return boxes
}

// 구역 수 [{name, count, x, y, w, h}](그날 공식 영역 — 도면 차례) → 칠할 상자 [{key, name, x, y, w, h, count, level}](받은 차례 —
// key 는 `z<차례>`, 이름이 겹쳐도 갈린다). level 은 받은 수로 고른 진하기 단계다(0 건 영역은 0 단계 — 칠하지 않음).
function improveZoneBoxes(zones, steps = IMPROVE_PIN_SETTINGS.shadeSteps) {
  const levels = improveShade(zones.map((zone, at) => ({ key: `z${at}`, count: zone.count })), steps)
  return zones.map((zone, at) => ({ key: levels[at].key, name: zone.name, x: zone.x, y: zone.y, w: zone.w, h: zone.h, count: zone.count, level: levels[at].level }))
}

// 진하기 단계별 수 폭 — 칠한 것([{count, level}])에서 1 단계 이상인 단계마다 { level, min, max }(단계 오름). 범례 줄이 이것을 쓴다.
function improveShadeSpans(shaded) {
  const spans = new Map()
  for (const { count, level } of shaded) {
    if (!(level > 0)) continue
    const span = spans.get(level)
    if (span) {
      span.min = Math.min(span.min, count)
      span.max = Math.max(span.max, count)
    } else spans.set(level, { level, min: count, max: count })
  }
  return [...spans.values()].sort((a, b) => a.level - b.level)
}

// ---------------------------------------------------------------- 섬 갈고리 몫(개선 지도 섬 — `editor.js` 의 `IMPROVE` 갈래가 부른다)
// 섬 data `improve` 는 화면(React 개선 지도)이 Space 보기 data 위에 얹는 칸이다. 섬은 이 파일의 `improveData` 가 다듬은 값만 읽고,
// 누름 · 키 · 맞춤 · 범례 줄을 아래 순수 함수로 정한 뒤 DOM 과 사건(`setTriggerValue`)만 `editor.js` 가 맡는다.

// 핀 · 숫자 원의 화면 크기(px — 도면 배율을 따르지 않는다). 값을 바꾸면 이 표 한 곳을 고친다.
// - pin: 핀 반지름 · cluster: 숫자 원 반지름 · ring: 연 핀 · 초점 테 반지름 · font: 숫자 원 수 · 표지 화살 · 칸 수 글자 크기(핀에는
//   글자가 없다 — 분류는 색만, UI-ACC-03 예외).
// - countRoom: 밀도 칸 · 구역 상자의 짧은 변이 화면에서 이 px 이상일 때만 수 글자를 단다(좁으면 범례의 단계 폭이 수를 나른다).
const IMPROVE_PIN_LOOK = Object.freeze({ pin: 8, cluster: 11, ring: 12, font: 10, countRoom: 22 })

// 핀 상태 — 진행 중(빈 핀) · 완료(찬 핀).
const IMPROVE_STATES = Object.freeze(['doing', 'done'])
// 섬이 그리는 낱말 칸(범례 · 핀 · 가장자리 표지 읽기 이름) — 화면이 넘긴다. outside 는 구역 범례 끝 「구역 밖 n」, off 는 도면 밖
// 가장자리 표지(읽기 이름 머리 · 범례 줄)다.
const IMPROVE_WORDS = Object.freeze(['doing', 'done', 'cluster', 'none', 'legend', 'outside', 'off'])
// 보기 종류 — 핀 · 밀도(칸 진하기) · 구역(영역 진하기).
const IMPROVE_MODES = Object.freeze(['pin', 'density', 'zone'])
const IMPROVE_DAY = /^\d{4}-\d{2}-\d{2}$/
// 묶음 설정 가운데 data 로 덮을 수 있는 칸.
const IMPROVE_TUNABLE = Object.freeze(['clusterPx', 'splitZoom', 'maxZoom'])
// 분류 색 — #RRGGBB 이거나 색 키(도면 요소 색 키 `blue` · `rose` … — 섬이 `markColors` 로 푼다).
const IMPROVE_HEX = /^#[0-9A-Fa-f]{6}$/
const IMPROVE_COLOR_KEY = /^[a-z][a-z-]{0,31}$/

// 그림 px(원점 왼쪽 위) → 칸 점(원점 왼쪽 아래, 소수 1자리) — improveProject 의 거꾸로. 섬은 누른 자리의 SVG 좌표(칸, 위가 0)를
// scale 1 로 넘긴다.
function improveCanvasPoint(px, py, frameH, scale) {
  const tenth = (value) => Math.round(value * 10) / 10 + 0
  return { x: tenth(px / scale), y: tenth(frameH - py / scale) }
}

// 칸 점이 캔버스 { w, h } 안인가(경계 포함). 수가 아닌 자리는 밖이다.
function improveInside(point, canvas) {
  if (!point || !Number.isFinite(point.x) || !Number.isFinite(point.y)) return false
  return point.x >= 0 && point.x <= canvas.w && point.y >= 0 && point.y <= canvas.h
}

// 맞춤 계획 — focus {no, token} · 이미 쓴 토큰(Set 또는 배열) · 이번 묶음 → { token, no, key: 묶음 열쇠 | null }(그 핀이 숫자 원
// 안이면 그 묶음 열쇠, 혼자면 null) 또는 null(맞춤 없음 · 이미 쓴 토큰 · 이번 그림에 그 핀이 없음 — 핀이 없으면 토큰을 쓰지 않고 다음
// 그림에서 다시 본다).
function improveFocusPlan(focus, seen, clusters) {
  if (!focus || !Number.isInteger(focus.no) || typeof focus.token !== 'string' || !focus.token) return null
  const used = seen && typeof seen.has === 'function' ? seen.has(focus.token) : Array.isArray(seen) && seen.includes(focus.token)
  if (used) return null
  const group = (Array.isArray(clusters) ? clusters : []).find((one) => Array.isArray(one.nos) && one.nos.includes(focus.no))
  if (!group) return null
  return { token: focus.token, no: focus.no, key: group.count > 1 ? group.key : null }
}

// 섬 data `improve` → 믿을 꼴. 틀린 칸은 빈 값으로 읽는다 — 핀 · 분류는 꼴이 맞는 줄만(번호 · id 가 거듭되면 앞 줄이 이긴다), 넣는 중
// 점선 · 연 카드 · 맞춤은 꼴이 틀리면 null, 낱말은 글이 아니면 빈 글, 묶음 설정은 쓸 수 있는 양수만 기본값(`IMPROVE_PIN_SETTINGS`)에
// 덮는다. 번호 · 분류 id 는 1 이상 정수다. 분류 색은 #RRGGBB 또는 색 키이고 아니면 빈 글(분류 없음 꼴로 그린다). 분류 글자(letter)는
// 화면 핀 · 범례가 그리지 않지만(색만 — UI-ACC-03 예외) 종이 몫이 쓰도록 칸은 그대로 읽는다.
// 보기 종류(mode)는 모르면 'pin', 밀도 칸(cells)은 0 이상 정수 칸 · 1 이상 수만(같은 칸이 거듭되면 앞 줄), 칸 크기(cellSize)는 양수가
// 아니면 0(밀도 겹을 그리지 않음), 구역(zones)은 꼴이 아니면 null 이고 줄은 이름 글 · 0 이상 정수 수 · 수 자리 · 양수 크기만(구역 밖은
// 0 이상 정수가 아니면 0), 가장자리(edges)는 번호 · 자리가 맞는 줄만(번호가 거듭되면 앞 줄), 범위(range)는 YYYY-MM-DD 둘이
// from ≤ to 일 때만이고 아니면 null 이다.
function improveData(raw) {
  const record = (value) => value !== null && typeof value === 'object' && !Array.isArray(value)
  const list = (value) => (Array.isArray(value) ? value : [])
  const text = (value) => (typeof value === 'string' ? value : '')
  const whole = (value) => (Number.isInteger(value) && value > 0 ? value : null)
  const real = (value) => typeof value === 'number' && Number.isFinite(value)
  const box = record(raw) ? raw : {}
  const pins = []
  const nos = new Set()
  for (const pin of list(box.pins)) {
    if (!record(pin)) continue
    const no = whole(pin.no)
    if (no === null || nos.has(no) || !real(pin.x) || !real(pin.y) || !IMPROVE_STATES.includes(pin.state)) continue
    nos.add(no)
    pins.push({ no, x: pin.x, y: pin.y, state: pin.state, cat: whole(pin.cat), title: text(pin.title) })
  }
  const cats = []
  const ids = new Set()
  for (const cat of list(box.cats)) {
    if (!record(cat)) continue
    const id = whole(cat.id)
    if (id === null || ids.has(id)) continue
    ids.add(id)
    const color = text(cat.color)
    const usable = IMPROVE_HEX.test(color) || IMPROVE_COLOR_KEY.test(color)
    cats.push({ id, letter: text(cat.letter), name: text(cat.name), color: usable ? color : '', retired: cat.retired === true })
  }
  const draft = record(box.draft) && real(box.draft.x) && real(box.draft.y) ? { x: box.draft.x, y: box.draft.y } : null
  const focus = record(box.focus) && whole(box.focus.no) !== null && text(box.focus.token)
    ? { no: box.focus.no, token: box.focus.token }
    : null
  const given = record(box.words) ? box.words : {}
  const words = Object.fromEntries(IMPROVE_WORDS.map((name) => [name, text(given[name])]))
  const tune = record(box.settings) ? box.settings : {}
  const settings = { ...IMPROVE_PIN_SETTINGS }
  const floor = { clusterPx: 0, splitZoom: 1, maxZoom: 1 }
  for (const name of IMPROVE_TUNABLE) {
    const value = tune[name]
    if (real(value) && (name === 'maxZoom' ? value >= floor[name] : value > floor[name])) settings[name] = value
  }
  const count = (value) => (Number.isInteger(value) && value >= 0 ? value : null)
  const cells = []
  const spots = new Set()
  for (const cell of list(box.cells)) {
    if (!record(cell) || count(cell.col) === null || count(cell.row) === null || whole(cell.count) === null) continue
    const spot = `${cell.col}:${cell.row}`
    if (spots.has(spot)) continue
    spots.add(spot)
    cells.push({ col: cell.col, row: cell.row, count: cell.count })
  }
  let zones = null
  if (record(box.zones)) {
    const rows = []
    for (const zone of list(box.zones.zones)) {
      if (!record(zone) || typeof zone.name !== 'string' || count(zone.count) === null) continue
      if (!real(zone.x) || !real(zone.y) || !real(zone.w) || !real(zone.h) || zone.w <= 0 || zone.h <= 0) continue
      rows.push({ name: zone.name, count: zone.count, x: zone.x, y: zone.y, w: zone.w, h: zone.h })
    }
    zones = { zones: rows, outside: count(box.zones.outside) ?? 0 }
  }
  const edges = []
  const offs = new Set()
  for (const edge of list(box.edges)) {
    if (!record(edge)) continue
    const no = whole(edge.no)
    if (no === null || offs.has(no) || !real(edge.x) || !real(edge.y)) continue
    offs.add(no)
    edges.push({ no, x: edge.x, y: edge.y, title: text(edge.title) })
  }
  const span = record(box.range) ? box.range : {}
  const dated = IMPROVE_DAY.test(text(span.from)) && IMPROVE_DAY.test(text(span.to)) && span.from <= span.to
  return {
    pins,
    cats,
    placing: box.placing === true,
    draft,
    open: whole(box.open),
    focus,
    words,
    settings,
    mode: IMPROVE_MODES.includes(box.mode) ? box.mode : 'pin',
    cells,
    cellSize: real(box.cellSize) && box.cellSize > 0 ? box.cellSize : 0,
    zones,
    edges,
    range: dated ? { from: span.from, to: span.to } : null,
  }
}

// 맞춤 배율 — 핀 no 가 숫자 원에서 혼자 설 때까지 start 배율에서 `improveZoomTo` 를 거듭한다(maxZoom 에서 멈춘다 — 한 자리에 겹친 핀은
// 확대로 갈라지지 않는다). unitPx 는 편집기 배율 1(전체 보기)의 1칸 px 다. 그 핀이 없으면 start 그대로.
function improveSplitZoom(pins, no, frameH, unitPx, start, settings = IMPROVE_PIN_SETTINGS) {
  let zoom = start
  for (let step = 0; step < 64; step += 1) {
    const group = improveCluster(pins, frameH, unitPx * zoom, settings.clusterPx).find((one) => one.nos.includes(no))
    if (!group || group.count === 1 || zoom >= settings.maxZoom) return zoom
    zoom = improveZoomTo(zoom, settings)
  }
  return zoom
}

// 보기에서 끌지 않은 누름 하나 → 할 일. target 은 누른 핀({pin: 번호}) · 숫자 원({cluster: 열쇠}) · 가장자리 표지({edge: 번호}) · 그
// 밖(null), point 는 누른 칸 점, canvas 는 캔버스 {w, h} 다. 넣는 중(placing)이면 핀 · 표지 위를 눌러도 자리다 — 캔버스 안이면
// { act: 'point', x, y }, 밖이면 { act: 'none' }(누름을 먹고 아무것도 하지 않음). 아니면 핀 { act: 'pin', no } · 숫자 원
// { act: 'cluster', key } · 가장자리 표지 { act: 'off', no } · 그 밖 null(지금 보기 누름 — 섬이 가른다).
function improvePressPlan(target, placing, point, canvas) {
  if (placing) return improveInside(point, canvas) ? { act: 'point', x: point.x, y: point.y } : { act: 'none' }
  if (target && Number.isInteger(target.pin)) return { act: 'pin', no: target.pin }
  if (target && Number.isInteger(target.edge)) return { act: 'off', no: target.edge }
  if (target && typeof target.cluster === 'string' && target.cluster) return { act: 'cluster', key: target.cluster }
  return null
}

// 키 하나 → 할 일. 넣는 중 Esc 는 { act: 'cancel' }, 핀 · 숫자 원 · 가장자리 표지에 초점이 있을 때 꾸밈 키 없는 Enter · Space 는
// 누름과 같다(`improvePressPlan` 의 핀 · 숫자 원 · 표지). 그 밖 null(지금 보기 키).
function improveKeyPlan(key, modified, target, placing) {
  if (key === 'Escape') return placing && !modified ? { act: 'cancel' } : null
  if ((key !== 'Enter' && key !== ' ') || modified || !target) return null
  return improvePressPlan(target, false, null, null)
}

// 분류 색 → 칠할 색. #RRGGBB 는 그대로, 색 키는 named(섬 `markColors` — 키 → 지금 테마 색)에서 푼다. 없으면 빈 글(분류 없음 꼴).
function improveColor(color, named) {
  if (typeof color !== 'string' || !color) return ''
  if (IMPROVE_HEX.test(color)) return color
  const found = named && typeof named === 'object' ? named[color] : ''
  return typeof found === 'string' ? found : ''
}

// 분류 이름 — 분류 id → 받은 분류(cats)의 이름. 분류 없음(null) · 모르는 id · 이름이 빈 분류는 빈 글.
function improveCatName(cat, cats) {
  const found = Array.isArray(cats) ? cats.find((one) => one.id === cat) : null
  return found && cat !== null && typeof found.name === 'string' ? found.name : ''
}

// 핀 읽기 이름 — 「<번호> <제목> · <상태> · <분류 이름>」(제목이 비면 번호 · 상태, 분류가 없거나 모르는 분류면 분류 칸을 뺀다).
function improvePinLabel(pin, words, cats = []) {
  const head = [String(pin.no), pin.title].filter(Boolean).join(' ')
  const name = improveCatName(pin.cat, cats)
  return `${head} · ${pin.state === 'done' ? words.done : words.doing}${name ? ` · ${name}` : ''}`
}

// 가장자리 표지 읽기 이름 — 「<도면 밖 낱말> <번호> <제목>」(제목이 비면 번호까지).
function improveEdgeLabel(edge, words) {
  return [words.off, String(edge.no), edge.title].filter(Boolean).join(' ')
}

// 숫자 원 읽기 이름 — 「<묶음 낱말> <수>」 뒤에 묶인 핀(group.nos)의 분류 이름을 받은 분류 차례로 거듭 없이 잇는다(분류가 섞인 묶음은
// 이름이 여럿, 분류 없음 · 모르는 분류 핀은 이름을 보태지 않는다).
function improveClusterLabel(group, words, pins = [], cats = []) {
  const head = [words.cluster, String(group.count)].filter(Boolean).join(' ')
  const nos = Array.isArray(group.nos) ? group.nos : []
  const held = new Set((Array.isArray(pins) ? pins : []).filter((pin) => nos.includes(pin.no)).map((pin) => pin.cat))
  const names = (Array.isArray(cats) ? cats : []).filter((cat) => held.has(cat.id)).map((cat) => improveCatName(cat.id, cats))
  return [head, ...names.filter(Boolean)].join(' · ')
}

// 범례 끝에 붙일 개선 묶음 줄 — 보기 종류마다 다르다.
// - 핀: 머리(legend) · 빈 핀(doing) · 찬 핀(done) · 숫자 원(cluster) · 분류마다 { kind: 'cat', text, color }(받은 차례 — 숨김
//   분류는 이 층 핀이 쓸 때만 · 견본은 핀처럼 색 점만, 글자 없음) · 분류 없음(none — 이 층에 분류 없는 핀이나 모르는 분류 핀이
//   있을 때만) · 도면 밖(edge — 가장자리 표지가 있을 때만).
// - 밀도 · 구역: 머리 · 칠한 진하기 단계마다 { kind: 'shade', level, text: 「<묶음 낱말> <최소>~<최대>」(같으면 수 하나) } · 구역은 끝에
//   구역 밖(outside — 1 이상일 때만 「<구역 밖 낱말> <수>」).
function improveLegendRows(data) {
  const head = { kind: 'head', text: data.words.legend }
  if (data.mode === 'density' || data.mode === 'zone') {
    const shaded = data.mode === 'density'
      ? improveDensityBoxes(data.cells, data.cellSize, null, data.settings.shadeSteps)
      : improveZoneBoxes(data.zones ? data.zones.zones : [], data.settings.shadeSteps)
    const rows = [head]
    for (const span of improveShadeSpans(shaded)) {
      const reach = span.min === span.max ? `${span.min}` : `${span.min}~${span.max}`
      rows.push({ kind: 'shade', level: span.level, text: [data.words.cluster, reach].filter(Boolean).join(' ') })
    }
    const outside = data.mode === 'zone' && data.zones ? data.zones.outside : 0
    if (outside > 0) rows.push({ kind: 'outside', text: [data.words.outside, String(outside)].filter(Boolean).join(' ') })
    return rows
  }
  const known = new Set(data.cats.map((cat) => cat.id))
  const used = new Set(data.pins.map((pin) => pin.cat))
  const rows = [
    head,
    { kind: 'doing', text: data.words.doing },
    { kind: 'done', text: data.words.done },
    { kind: 'cluster', text: data.words.cluster },
  ]
  for (const cat of data.cats) {
    if (cat.retired && !used.has(cat.id)) continue
    rows.push({ kind: 'cat', text: cat.name, color: cat.color })
  }
  if (data.pins.some((pin) => pin.cat === null || !known.has(pin.cat))) rows.push({ kind: 'none', text: data.words.none })
  if (data.edges.length) rows.push({ kind: 'edge', text: data.words.off })
  return rows
}
