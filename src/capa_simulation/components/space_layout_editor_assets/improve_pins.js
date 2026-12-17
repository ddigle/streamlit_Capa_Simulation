// 개선 지도(층 도면 위 개선 카드 핀)의 순수 셈 — 배율에 따른 핀 뭉치기(숫자 원 묶음) · 묶음을 누르면 갈 배율 · 받은 수로 진하기 단계
// 고르기 · 도면 밖 핀의 가장자리 표지 자리를 평범한 자료로 돌려준다. DOM 을 모른다.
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
const IMPROVE_PIN_SETTINGS = Object.freeze({ clusterPx: 24, splitZoom: 1.6, maxZoom: 8, shadeSteps: 5, edgeInsetPx: 10 })

// 도면 밖 핀이 두 변을 똑같이 넘었을 때 고르는 차례.
const IMPROVE_EDGE_SIDES = Object.freeze(['left', 'right', 'top', 'bottom'])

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
// 핀은 확대로는 갈라지지 않는다.
function improveZoomTo(scale) {
  return Math.min(scale * IMPROVE_PIN_SETTINGS.splitZoom, IMPROVE_PIN_SETTINGS.maxZoom)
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
// 그보다 좁으면 가운데).
function improveEdgeSpots(offPins, frame, scale) {
  const inset = IMPROVE_PIN_SETTINGS.edgeInsetPx
  const width = frame.w * scale
  const height = frame.h * scale
  const hold = (value, size) => (size >= inset * 2 ? Math.min(Math.max(value, inset), size - inset) : size / 2)
  return improveByNo(offPins).map((pin) => {
    const room = { left: pin.x, right: frame.w - pin.x, top: frame.h - pin.y, bottom: pin.y }
    const side = IMPROVE_EDGE_SIDES.reduce((best, name) => (room[name] < room[best] ? name : best))
    const at = improveProject(pin, frame.h, scale)
    const spot = { left: [0, at.py], right: [width, at.py], top: [at.px, 0], bottom: [at.px, height] }[side]
    return { no: pin.no, px: hold(spot[0], width), py: hold(spot[1], height), side }
  })
}
