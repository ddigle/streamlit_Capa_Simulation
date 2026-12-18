export default function (component) {
  const { data, parentElement, setStateValue, setTriggerValue } = component
  const host = parentElement.querySelector('.sle')
  if (!host || !data) return
  const NS = 'http://www.w3.org/2000/svg'
  const S = host.__sle || (host.__sle = {
    epoch: null, items: new Map(), ghosts: new Map(), original: new Map(), originalMarkIds: new Set(), originalUnitIds: new Set(),
    originalRaised: new Set(), groups: new Map(), undo: [],
    selected: null, selection: new Set(), step: 0.5, drag: null, overlapPairs: 0, blocked: 0,
    canvas: null, originalCanvas: null, note: '', view: { z: 1, x: 0, top: 0 }, spaceDown: false, seq: 0,
    passthrough: [],
    // 기준일. asOf = 지금 칠한 날, dataAsOf = 파이썬이 쥔 날(상태 이름·범례·요약의 날), sent = 보냈는데 아직 회차로
    // 돌아오지 않은 날들. 페이더를 끄는 동안(faderBusy)과 키 입력이 멈추기를 기다리는 동안(commitTimer)은 회차가
    // 와도 브라우저가 쥔 날을 지킨다.
    asOf: '', dataAsOf: '', sent: new Set(), lastSent: '', faderTarget: '', faderFrame: 0, faderBusy: false,
    commitTimer: 0, faderKey: '',
    // 서랍에서 놓은 호기 id(놓은 차례) — 크기 없는 호기가 같은 앞 3자리 설비의 크기를 빌릴 때 본다(`recentSizes`).
    // 서랍 Shift 범위의 기준 칩(`trayAnchor`), 도면 요소 붙여넣기의 비켜 놓기 차례(`pasteSerial`), 상태 줄 한 줄 알림(`flash`).
    placedLog: [], trayAnchor: null, pasteSerial: 0, flash: '', hover: null, guideTimer: 0,
    // Main 설비 모듈 묶음 이름표 위치(묶음 열쇠 `groupKeyOf` → 'center'·'top'·'bottom', 없으면 그 모양의 처음 위치)와 처음 값.
    groupLabels: new Map(), originalGroupLabels: new Map(),
    // 층 상세 보기: 겹쳐 숨긴 반입 예정 호기(id → 설비지분, `paintUnit`)와 필요 단축 칸에 고른 호기 — 파이썬이 쥔 값
    // (`data.picked`, 받은 그대로 `pickData`)과 브라우저가 보낸 값(`pickSent`).
    covered: new Map(), pickData: undefined, pickSent: null,
    // 두 옆 칸의 폭·접힘(보기 상태 — 범위·모드별, `capa.space.panels.v1` 에서 처음 읽음)과 좁은 화면 겹침 서랍의 열린 칸
    // (`narrowOpen` — 'left'|'right'|null, 기억하지 않는다), 마지막에 폭을 끈 칸. 스크롤 고정(`lock` — 마운트에만 둔다).
    panels: null, narrowOpen: null, panelLast: null, lock: false, lockH: null,
    // 서식 복사·붙여넣기 — 든 붓(`paint` = {clip, sticky}), 담은 서식(`formatClip` — 회차마다 저장소에서 다시 읽음), 붙일 것 체크.
    paint: null, formatClip: null, formatParts: null,
    // 「설비 찾기」 맞춤을 마친 토큰(`applyFocus` — 이 마운트에서 토큰마다 한 번).
    focusSeen: new Set(),
    // 개선 지도 맞춤을 마친 토큰(`applyImproveFocus`)과 지금 그린 핀 그림 열쇠 · 묶음(`drawImprove`), 마지막 개선 누름 때(`improveAct`).
    improveSeen: new Set(), improveKey: '', improveClusters: [], improveActAt: 0,
  })
  // 보기 전용(Space 층 상세 뷰어). 같은 도면을 그리되 편집 도구를 숨기고, 끌기는 화면 이동,
  // 누르기는 그 호기의 정보 한 줄이다.
  const VIEW = data.mode === 'view'
  host.classList.toggle('is-view', VIEW)
  // 범위(층·FAB). 브라우저가 기억하는 뷰어 높이를 범위마다 따로 둔다.
  const SCOPE = data.scope === 'fab' ? 'fab' : 'floor'
  // FAB 전체 도면. 층 블록(kind 'block')은 이 범위에만 있고, 보기 전용에서 누르면 연결된 층이 열린다.
  const FAB = SCOPE === 'fab'
  host.classList.toggle('is-fab', FAB)
  // React 판 주인이 넘기는 켬 깃발(`data.reactFlags` — 개편 1차 views-35 · 36 · 38, 창구 `api/space_editor.py` `ISLAND_FLAGS`).
  // 지금 앱(Streamlit 부품)은 넘기지 않아 모두 꺼지고 아래 깃발 갈래는 하나도 서지 않는다(지금 꼴 그대로). 켠 판만 — 끄는 호기가
  // 이웃 둘 사이와 같은 간격에 붙고 간격 수치를 보임(편집), 층 편집 왼쪽 칸 「선택 창」, Alt 누른 동안 · 「↔ 거리」 단추로 두 호기
  // 사이 거리(층 보기 · 편집). 저장 줄 깃발(`saveRow`)은 「적용」 · 「처음 상태로」 를 화면 저장 줄이
  // 쥐게 한다 — 편집은 두 단추를 숨기고 적용 전 변경 수 · 잠긴 까닭을 `edits` 로 알리고 줄의 누름을 사건(`HOST_COMMAND`)으로
  // 받으며, 보기는 첫 줄(층 기준일 줄 · FAB 도구 줄) 왼쪽 끝에 화면이 꽂는 칸(`<slot name="lead">` — 「배치 편집」 켜기)을 둔다.
  // 고정 깃발(`hostLock`)은 「화면 고정」 이 Streamlit 본문 칸 대신 섬 칸(그림자 뿌리 주인)을 품은 스크롤 칸을 굴리고 막게 한다.
  // 낱말 깃발(`words`)은 한 걸음 거꾸로의 이름 「실행 취소」 를 「되돌리기」 로 쓴다(낱말 표 N-1 — 2026-12-13 보드 D0-WHEN W-WORDS 나).
  const REACT_FLAGS = data.reactFlags && typeof data.reactFlags === 'object' ? data.reactFlags : {}
  // 개선 지도 섬 — 화면(React 개선 지도)이 보기 data 에 `improve` 칸을 얹은 때만 선다(지금 앱 · Space 현황은 이 칸이 없어 지금 꼴
  // 그대로다). 핀 겹(보기 종류 — 핀 · 밀도 · 구역, 도면 밖 가장자리 표지) · 넣기 누름 · 키 · 맞춤 · 범례 묶음과 첫 줄 lead 칸이 이
  // 갈래이고, 순수 셈은 `improve_pins.js` 다.
  const IMPROVE = VIEW && data.improve !== null && typeof data.improve === 'object'
  const IMP = IMPROVE ? improveData(data.improve) : null
  const EVEN_GAP = REACT_FLAGS.evenGap === true && !VIEW
  const SELECT_PANE = REACT_FLAGS.selectPane === true && !VIEW && !FAB
  const DISTANCE = REACT_FLAGS.distance === true && !FAB && !IMPROVE
  const SAVE_ROW = REACT_FLAGS.saveRow === true
  const HOST_LOCK = REACT_FLAGS.hostLock === true
  const WORDS = REACT_FLAGS.words === true
  // 한 걸음 거꾸로의 이름 — 도구 줄 단추 · 단축키 판 줄 · 보내기 칩 풍선(지금 앱 「실행 취소」).
  const UNDO_NAME = WORDS ? '되돌리기' : '실행 취소'
  host.classList.toggle('is-host-save', SAVE_ROW && !VIEW)
  // 개선 섬은 「설비 찾기」 칸 · 목록을 숨기고(`is-imp`), 넣는 동안 도면 커서가 십자다(`is-imp-placing` — FAB 에는 넣기가 없다).
  host.classList.toggle('is-imp', IMPROVE)
  host.classList.toggle('is-imp-placing', IMPROVE && !FAB && IMP.placing)
  // 블록 글자(배치·미배치 대수, 점유율). epoch 밖이라 같은 epoch 회차에도 새 값으로 다시 쓴다.
  const LINK_STATS = data.linkStats || {}
  // 층을 열기 전 확인 창 글(`{target}` 자리 — 「C1 3F」). 버려질 층 사용 편집이 있을 때만 오고 epoch 밖이다.
  const OPEN_CONFIRM = typeof data.openConfirm === 'string' ? data.openConfirm : ''
  // 층 보기에도 「설비 찾기」 칸을 세우는가 — 저장 줄이 있는 React 판 주인이 층 보기 data 에 `find` 를 얹은 때만이다(후보를 아직 받지
  // 못했으면 null 을 얹고 칸은 잠긴 채 선다). 지금 앱은 층 data 에 이 칸이 없어 서지 않는다. 층 배치 편집에는 없다.
  const FLOOR_FIND = SAVE_ROW && VIEW && !FAB && data.find !== undefined
  // 도구 줄 「설비 찾기」 후보 — 설비명(받은 차례 — 자연 정렬)과 그 층 이름(확인 창 `{target}`). epoch 밖이다.
  const FIND = findUnits(FAB || FLOOR_FIND ? data.find : null)
  const palette = data.palette || {}
  // 팔레트(테마)는 바뀐 회차에만 다시 단다 — 같은 값을 다시 달아도 도면 전체의 스타일 계산이 다시 돌 수 있다.
  const paletteKey = JSON.stringify(palette)
  if (S.paletteKey !== paletteKey) {
    S.paletteKey = paletteKey
    for (const [name, value] of Object.entries(palette)) host.style.setProperty('--sle-' + name, String(value))
  }
  const DECIMALS = Number.isInteger(data.decimals) ? data.decimals : 1
  const SCALE = 10 ** DECIMALS
  const MIN_EXTENT = Number(data.canvasLimits?.min) || 10
  const MAX_EXTENT = Number(data.canvasLimits?.max) || 400
  // 편집기에 안 나오지만 이 층에 좌표가 있는 호기가 차지한 범위. 영역은 이보다 줄지 않는다.
  const RESERVED = { right: Number(data.canvasLimits?.reservedW) || 0, top: Number(data.canvasLimits?.reservedH) || 0 }
  // 다른 가정 설비 시나리오의 이 층 배치 차이(호기 · 도면 요소)가 차지한 범위 — 시나리오마다 {name, right, top}. 공식 층 캔버스를
  // 이보다 줄이면 그 시나리오의 다음 저장이 막히므로 영역은 이보다도 줄지 않는다. 캔버스를 고치는 회차에만 실린다.
  const OVERLAY_LIMITS = (Array.isArray(data.canvasLimits?.overlay) ? data.canvasLimits.overlay : [])
    .map((o) => ({ name: String(o?.name ?? ''), right: Number(o?.right) || 0, top: Number(o?.top) || 0 }))
  const FLOOR = String(data.floor || '')
  const OTHER_FLOORS = (Array.isArray(data.floors) ? data.floors : []).map(String).filter((f) => f !== FLOOR)
  // FAB 편집에서 층 블록이 가리킬 수 있는 층(「C1 1F」, 30개). 층 범위에는 없다.
  const LINK_TARGETS = (Array.isArray(data.linkTargets) ? data.linkTargets : []).map(String)
  const markColors = data.markColors || {}
  // 기준일(T, `YYYY-MM-DD`). 호기마다 받은 경계 날짜와 **글자로** 견주어 실물·반출/이설 예정·정지 중·지연·운영
  // 비가동을 정한다 — 파이썬 `services/space_unit_state.unit_states_at` 과 같은 판정이다(시험이 같은 식으로 대조한다).
  // 날짜는 epoch 에 넣지 않는다 — data 의 `asOf` 는 새 epoch 에서 쓰고, 같은 epoch 회차에는 `adoptAsOf` 가 가른다.
  const AS_OF = typeof data.asOf === 'string' ? data.asOf : ''
  const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/
  const HEX_COLOR = /^#[0-9A-Fa-f]{6}$/
  const dayOr = (value) => (typeof value === 'string' && ISO_DAY.test(value) ? value : null)
  const hexOr = (value) => (typeof value === 'string' && HEX_COLOR.test(value) ? value : '')
  const spansOf = (value) => (Array.isArray(value) ? value : [])
    .filter((span) => Array.isArray(span) && dayOr(span[0]))
    .map((span) => [span[0], dayOr(span[1])])
  // 기준일 페이더(층 상세 보기, 도면 상자 맨 위 줄)의 오늘·범위(양 끝 포함). 범위는 파이썬
  // `space_unit_state.as_of_range`(오늘 ±12개월)가 정해 보낸다. 배치 편집(층) 중에는 이 줄이 걷히고 도구 줄 칩
  // 「YYYY-MM-DD 고정」 이 기준일을 말한다(결정 D12). FAB 전체에는 페이더가 없고 도구 줄에 기준일·「오늘로」가 선다.
  const TODAY = dayOr(data.today) || ''
  const RANGE = { min: dayOr(data.asOfMin) || '', max: dayOr(data.asOfMax) || '' }
  // 색 기준 「필요 단축」 을 켠 층 보기 — 파이썬이 `asOfPinned`(고정 줄 풍선 글)를 실을 때만이다. 기준일은 오늘로
  // 고정이라 페이더 자리에 배치 편집과 같은 꼴의 고정 줄이 서고, 표시된 호기(`layer`)는 겹쳐 숨기지 않으며, 모든 호기의
  // 지연·보관 면을 칠하지 않는다(결정 D12 — 풍선 글로만). 배지(`shortBadges`)도 이때만 그린다. 끈 동안 data 에 두 칸이
  // 없다. 같은 epoch 안에서 고정 ↔ 페이더가 오가도 `adoptAsOf` 가 받은 날을 따른다(고정 동안 FADER 가 거짓).
  const ASOF_PINNED = VIEW && !FAB && typeof data.asOfPinned === 'string' && data.asOfPinned !== ''
  host.classList.toggle('is-pinned', ASOF_PINNED)
  const SHORT_BADGES = ASOF_PINNED && Array.isArray(data.shortBadges) ? data.shortBadges : []
  const SHORT_LAYERS = new Set(['s', 'm', 'l', 'x'])
  // 색 기준 「설비 상태」 · 「효율 차이」 의 호기 판정(`items[].live` — 파이썬 `_clean_live`) — 면 · 글자색은 `fill` · `ink` 로 온다. 모르는
  // 부호는 버린다. `layer` 와 따로 둔다 — 겹친 반입 예정 숨김(`coveredBy`)의 예외가 아니다.
  const LIVE_CODES = new Set(['run', 'idle', 'down', 'pm', 'unknown', 'low2', 'low1', 'mid', 'high1', 'high2', 'none'])
  const liveOf = (raw) => {
    if (!raw || typeof raw !== 'object' || !LIVE_CODES.has(raw.code)) return null
    return {
      code: raw.code, name: String(raw.name || ''), text: typeof raw.text === 'string' ? raw.text : '', hatch: raw.hatch === true,
      watch: raw.watch === 'low' || raw.watch === 'high' ? raw.watch : '',
      lines: (Array.isArray(raw.lines) ? raw.lines : []).filter((line) => Array.isArray(line) && line.length === 2).map(([name, value]) => [String(name), String(value)]),
    }
  }
  // 도면 전체의 판정 머리(`data.live`) — 표지 글(「가상 데이터」, 실제 원천이면 빈 글)과 짧은 줄들. 무대 오른쪽 아래 표지(층 · FAB) ·
  // 범례 첫 줄 · 풍선 · 인쇄 제목 칸이 이 값 하나를 읽는다.
  const LIVE = VIEW && data.live && typeof data.live === 'object' ? data.live : null
  const LIVE_MARK = LIVE && typeof LIVE.mark === 'string' ? LIVE.mark : ''
  const LIVE_NOTES = LIVE && Array.isArray(LIVE.notes) ? LIVE.notes.filter((note) => typeof note === 'string' && note) : []
  for (const node of host.querySelectorAll('.sle-stage > .sle-virtual')) {
    node.hidden = !LIVE_MARK
    node.textContent = LIVE_MARK
  }
  // 새 색 기준을 끈 회차 — 글자색 정지 빗금 무늬(`stopHatch`)를 걷는다. 이 회차에 모든 호기의 면이 바뀌어 기본 무늬로 다시 칠한다.
  if (!LIVE) for (const node of host.querySelectorAll('pattern[id^="sle-unit-hatch-"]')) node.remove()
  const FADER = VIEW && !FAB && !ASOF_PINNED && Boolean(TODAY && RANGE.min && RANGE.max && RANGE.min <= TODAY && TODAY <= RANGE.max)
  const PINNED = (!VIEW && !FAB) || ASOF_PINNED
  // 키로 옮긴 기준일은 멈춘 뒤 이만큼 지나 한 번 보낸다(누를 때마다 회차를 돌리지 않게).
  const KEY_COMMIT_MS = 400
  // 페이더 손잡이 지름(px, CSS `.sle-fader-input` 의 thumb 와 같다). 눈금 자리를 손잡이 가운데와 맞춘다.
  const THUMB_PX = 14
  // 날은 UTC 자정의 날 번호(1970-01-01 = 0)로 센다. 글자 `YYYY-MM-DD` 와 서로 바꾼다.
  const DAY_MS = 864e5
  const dayNumber = (iso) => Date.UTC(Number(iso.slice(0, 4)), Number(iso.slice(5, 7)) - 1, Number(iso.slice(8, 10))) / DAY_MS
  const isoOf = (n) => new Date(n * DAY_MS).toISOString().slice(0, 10)
  // 달력 달 더하기 — 그 날이 없는 달이면 그달 말일(파이썬 `pd.DateOffset(months=…)` 과 같다).
  function addMonths(n, k) {
    const d = new Date(n * DAY_MS)
    const year = d.getUTCFullYear()
    const month = d.getUTCMonth() + k
    const last = new Date(Date.UTC(year, month + 1, 0)).getUTCDate()
    return Date.UTC(year, month, Math.min(d.getUTCDate(), last)) / DAY_MS
  }
  const defaultSize = data.defaultSize || { w: 12, h: 7 }
  const NEW_UNIT = data.newUnit || {}
  const EXISTING_IDS = new Set((NEW_UNIT.existingIds || []).map(String))
  // 앞 3자리 → 편집본에서 설비명 자연 정렬이 가장 뒤인 같은 앞 3자리 설비의 크기({unit|module: {앞 3자리: {name, w, h}}},
  // 파이썬 `prefix_sizes`). 서랍에서 크기 없는 호기를 놓을 때 빌린다(`borrowedSize`).
  const PREFIX_SIZES = NEW_UNIT.prefixSizes && typeof NEW_UNIT.prefixSizes === 'object' ? NEW_UNIT.prefixSizes : {}
  // 모듈 묶음의 Main 설비(편집본 전체에서 행이 둘 이상, 파이썬 `module_parents`) — 크기 불러오기의 종류(`sizeKind`).
  const MODULE_PARENTS = new Set((Array.isArray(NEW_UNIT.moduleParents) ? NEW_UNIT.moduleParents : []).map(String))
  const MAX_ZOOM = 8
  // 「호기 정보」 목록 줄을 누르면 그 호기로 옮기며 이 배율까지만 확대한다 — 둘레 호기·영역과 함께 보이게(2026-11-04 Space 결정
  // 보드 답 「300%」). 「고른 곳 보기」 는 그대로 최대(MAX_ZOOM)다.
  const LIST_ROW_ZOOM = 3
  const ZOOM_STEP = 1.25
  const DRAG_THRESHOLD_PX = 3
  const HANDLE_PX = 9
  // 까닭 풍선과 단추 사이(화면 px).
  const TIP_GAP_PX = 6
  // 마우스로 올린 칸의 풍선 지연을 껍데기 스타일에서 못 읽을 때의 값(앱 전체 풍선 지연 1초 — `components/tip_delay.py`).
  const TIP_DELAY_MS = 1000
  // 보기 화면 덧표시(화면 px) — 선택 후광의 띄움, 「!」·운영 비가동 표식의 반지름, 겹침 꼭지 삼각의 변.
  const HALO_GAP_PX = 3
  // 키보드 초점 테(호기·편집의 도면 요소)의 띄움(화면 px). 보기의 선택 후광(HALO_GAP_PX)보다 밖이라 둘이 겹쳐도 따로 보인다.
  // CSS outline 은 SVG 안에서 도면 배율로 커져(확대하면 수십 px) 쓰지 않는다.
  const FOCUS_GAP_PX = 5
  const BADGE_PX = 7
  const CORNER_PX = 11
  const GROUP_PAD = 0.6
  // 좁은 화면 겹침 서랍이 무대 가장자리에서 들어앉은 거리(CSS `.sle.is-narrow .sle-side` 의 8px). 놓은 호기를 서랍 왼쪽으로
  // 이만큼 더 꺼낸다.
  const DRAWER_INSET_PX = 8
  // 캔버스 둘레의 여백(캔버스 긴 변의 비율). 전체 보기는 캔버스+여백이 다 보이는 크기다.
  const VIEW_MARGIN = 0.03
  // 무대 높이(px). 기본은 화면에 맞추고(MIN_DEFAULT_H 이상), 손잡이로는 MIN_DRAG_H ~ 화면 높이의 MAX_H_RATIO 배.
  const MIN_DEFAULT_H = 320
  const MIN_DRAG_H = 280
  const MAX_H_RATIO = 1.5
  // 무대 위·아래에 서는 것(앱 머리·화면 탭 줄·페이지 제목·알림 칸·도구 줄, 아래 손잡이·상태 줄·여유)의 몫. 무대의 실제
  // 위치로 재지 않는다 — 위 알림 칸(저장 안 한 배치 등)이 서고 사라질 때마다 도면 높이가 바뀌면 안 된다. 레이아웃 위 경로
  // 줄·머리 줄·테두리 상자를 사이드바로 옮겨(2026-11-03 사용자 요청) 그 몫을 줄였다. 층 보기는 맨 위에 기준일 페이더 줄
  // (DATE_ROW_PX)과 그 아래 틈(8px, `.sle` gap)이 더 서고, 층 편집은 그 줄이 도구 줄 칩이라 없다. FAB 에도 없다.
  const VIEW_CHROME_PX = 215
  const DATE_ROW_PX = 36
  // 편집 화면은 무대 아래에 상태 줄(한 줄 + 틈)이 더 선다.
  const STATUS_ROW_PX = 26
  const CHROME_PX = VIEW_CHROME_PX + (FAB || !VIEW ? 0 : DATE_ROW_PX + 8) + (VIEW ? 0 : STATUS_ROW_PX)
  const HEIGHT_KEY_STEP = 20
  const HEIGHT_STORE_KEY = `capa.space.viewerHeight.${SCOPE}`
  // 크기 손잡이 여덟 개. 글자는 움직이는 변 — e 오른쪽, w 왼쪽, n 위(데이터의 Y+Ysize), s 아래(데이터의 Y).
  const HANDLE_DIRS = ['nw', 'n', 'ne', 'e', 'se', 's', 'sw', 'w']
  const HANDLE_CURSORS = { nw: 'nwse-resize', se: 'nwse-resize', ne: 'nesw-resize', sw: 'nesw-resize', n: 'ns-resize', s: 'ns-resize', e: 'ew-resize', w: 'ew-resize' }
  // 설비가 아닌 도면 요소. 반입구·문·기둥·설비 금지 영역은 호기가 덮으면 경고한다(겹침처럼 저장은 막지 않는다).
  const MARK_KINDS = {
    zone: { name: '영역', size: [20, 12], label: '영역', rotatable: false },
    shutter: { name: '반입구', size: [12, 5], label: '반입구', rotatable: true },
    door: { name: '문', size: [4, 4], label: '', rotatable: true },
    column: { name: '기둥', size: [1.5, 1.5], label: '', rotatable: false },
    text: { name: '글자', size: [14, 3], label: '메모', rotatable: true },
    arrow: { name: '동선', size: [16, 3], label: '', rotatable: true },
    // 발자국(2026-11-12 Space 시안 보드 6-1 ~ 6-6) — 선 꼴 요소. 넣는 크기는 길이 16 × 띠 3(`// <foot-geometry>` — 띠는 고정, 끝 손잡이로
    // 길이만 바꾼다). 층 · FAB 둘 다이고 동선처럼 호기 위 층에 그린다.
    footprints: { name: '발자국', size: [16, 3], label: '', rotatable: true },
    // 베이 화살표(U자 — 2026-11-03 사용자 요청). 0° 는 여는 쪽이 왼쪽인 ⊃ 꼴이고 머리는 아래 팔 끝에서 왼쪽을 향한다. 가운데 글은
    // 「B<번호>」 — 이름표 칸에는 번호만 둔다(`bayNumber`). 층 도면에만 있다(FAB 에는 넣지 않는다 — 사양 D7).
    bay: { name: '베이', size: [10, 4], label: '', rotatable: true },
    // 도형(2026-11-03 사용자 요청 — 엑셀 도형처럼). 프리셋 아홉은 look.shape(`SHAPE_PRESETS` — 넣는 크기도 프리셋마다)이고 층·FAB
    // 둘 다다. 꾸밈이라 막는 요소가 아니고 호기 아래 층에 그린다. 돌리기는 비대칭 꼴(ㄴ·ㄷ·삼각·블록 화살표)에만 켜진다.
    shape: { name: '도형', size: [8, 6], label: '', rotatable: true },
    // FAB 층 블록. 연결(link, 「C1 1F」)이 필수다. 색은 사용자가 고르는 자리 구분 색이고 빈 값은 Space 기본 면이다.
    block: { name: '층 블록', size: [16, 6], label: '', rotatable: false },
  }
  // 이 범위에서 그리는 종류. 층 블록은 FAB 에만, 베이는 층에만 있다 — 다른 범위에 오면 그리지 않고 그대로 돌려보낸다.
  const drawable = (kind) => Boolean(MARK_KINDS[kind]) && (kind !== 'block' || FAB) && (kind !== 'bay' || !FAB)
  const ZONE_COLOR_NAMES = { blue: '파랑', green: '초록', violet: '보라', sky: '하늘', rose: '분홍', gray: '회색' }
  // 요소 이름표의 글자 기준 크기·색. 크기 null 은 「자동」(글자 요소는 상자에 맞추고 나머지는 LABEL_PX), 색 '' 은 기본
  // 글자색(--sle-mark-ink)이다. 색 키는 영역 색과 같고 실제 색은 팔레트의 mark-text-<키> 다. 기준 크기는 도면 1칸이 화면
  // TEXT_REF_PPU px 일 때의 화면 px 이고 배율을 따라 커지고 작아진다(`// <text-scale>`).
  const FONT_SIZES = (Array.isArray(data.fontSizes) ? data.fontSizes : [9, 11, 13, 16, 20, 24]).map(Number)
  const LABEL_PX = 11
  const fontSizeOf = (raw) => (raw === null || raw === undefined || raw === '' || !FONT_SIZES.includes(Number(raw)) ? null : Number(raw))
  // 영역 테두리 모양·이름표 정렬(2026-10-23 사용자 요청). 첫 값이 처음 값 — 지금 모습(점선, 왼쪽 위 꼬리표)이다. 파이썬
  // `floor_layout_mark.ZONE_BORDER_STYLES`·`ZONE_LABEL_ALIGNS` 와 같다.
  const BORDER_STYLES = ['dashed', 'solid']
  const LABEL_ALIGNS = ['left', 'center', 'right']
  const pickOr = (value, allowed) => (allowed.includes(value) ? value : allowed[0])
  // Main 설비 모듈 묶음 이름표 위치 — 범위 정가운데·범위 바깥 바로 위·아래(파이썬 `GROUP_LABEL_POSITIONS`). 고른 적이 없는
  // 묶음은 모양에 따라 가운데(두 줄 이상) 또는 위(한 줄 — 모듈 2·3)다(`groupLabelDefault`).
  const GROUP_LABEL_POSITIONS = ['center', 'top', 'bottom']
  // Main 설비명 글자의 가장 큰 크기(화면 px). 범위에 맞춰 줄고 UNIT_LABEL_MIN_PX 아래면 숨긴다(모듈 이름표와 같은 규칙 —
  // 다만 모듈 칸 이름표가 하나도 서 있지 않은 묶음의 가운데 이름은 그 크기로라도 선다, `groupNameSize`).
  const GROUP_NAME_PX = 12
  // 「필요 단축」 배지(층 보기)의 화면 px — 윗줄·아랫줄 글자, 안 여백, 상자와의 틈(`badgeSpot`).
  const BADGE_MAIN_PX = 11
  const BADGE_SUB_PX = 9.5
  const BADGE_PAD_PX = 5
  const BADGE_GAP_PX = 3
  // 들여다볼 설비 테의 굵기(화면 px) — 상자 짧은 변의 0.15 배, 2 ~ 4px(좁은 창에서 면을 다 덮지 않게).
  const WATCH_PX = [2, 4]
  // 판정 빗금의 선 사이(칸).
  const LIVE_HATCH_STEP = 1.2
  // 종이에서 들여다볼 테의 굵기 — 이름이 상자를 거의 채우므로 화면보다 가늘다.
  const PRINT_WATCH_PX = 2
  // 호기 이름표의 가장 작은 크기(화면 px) — 이보다 작으면 숨긴다(밀집 층, 확대하면 다시 보인다).
  const UNIT_LABEL_MIN_PX = 7
  const fontInk = (item) => (item.fontColor && markColors[item.fontColor] ? `var(--sle-mark-text-${item.fontColor})` : '')
  // 동선·베이의 선 색(look.line) → CSS 색. accent 는 강조색, ink 는 도면 글자색, 영역 색 키는 글자 색과 같은 mark-text-<키>(밝게·
  // 어둡게 모두 테마 토큰).
  const lineInk = (key) => (key === 'accent' ? 'var(--sle-accent)' : key === 'ink' ? 'var(--sle-mark-ink)'
    : markColors[key] ? `var(--sle-mark-text-${key})` : '')
  // 도형 채우기 색(요소 color) → CSS 색. 영역 색 키는 영역과 같은 범주 팔레트, ink 는 도면 글자색, surface 는 바탕 면(밝게 흰색)이다
  // — 모두 테마 토큰이라 어둡게를 따른다.
  const shapeFillInk = (key) => (key === 'ink' ? 'var(--sle-mark-ink)' : key === 'surface' ? 'var(--sle-surface)'
    : markColors[key] || markColors.blue || 'gray')
  // 도형 선 색(look.line) → CSS 색('' 은 선 없음). auto 는 채우기 색을 따른다 — 영역 색 키는 글자 색과 같은 진한 쪽(mark-text-<키>),
  // ink 는 도면 글자색, 바탕(surface)은 흰 면에 묻히지 않게 상자 테 색(frame)이다.
  const shapeLineInk = (key, fill) => {
    if (key === 'none') return ''
    const base = key === 'auto' ? fill : key
    if (key === 'auto' && base === 'surface') return 'var(--sle-frame)'
    if (base === 'ink') return 'var(--sle-mark-ink)'
    return markColors[base] ? `var(--sle-mark-text-${base})` : 'var(--sle-mark-ink)'
  }
  // 베이 가운데 글 — 늘 「B」 를 앞에 붙인다(번호가 비면 「B」 만).
  const bayCaption = (item) => `B${item.label || ''}`
  // 문 · 반입구의 연결 층(look.link — 없으면 '').
  const linkOf = (item) => (item.kind === 'door' || item.kind === 'shutter' ? lookValue(item.look, item.kind, 'link') || '' : '')
  // 문 · 반입구 · 동선 · 발자국의 바깥 이름표 — 문 · 반입구는 이름표 뒤에 연결 층 「→ C1 2F」 를 잇는다(이름표가 없으면 연결 층만).
  const sideCaption = (item) => {
    const link = linkOf(item)
    return link ? `${item.label ? `${item.label} ` : ''}→ ${link}` : (item.label || '')
  }
  // 요소의 풍선·선택 칸 이름 — 「종류 · 이름표」(베이는 「베이 · B80」, 도형은 「도형(ㄴ자 박스) · 창고」).
  const markKindName = (item) => (item.kind === 'shape' ? `도형(${SHAPE_PRESETS[shapeOf(item.look)].name})` : MARK_KINDS[item.kind].name)
  const markTitle = (item) => {
    const shown = item.kind === 'bay' ? bayCaption(item) : item.label
    // 발자국은 값만 하나 더 — 발 개수(「발자국 · 발 4개」).
    const feet = item.kind === 'footprints'
      ? ` · 발 ${footCount(footLength(item.rot, item.w, item.h), lookValue(item.look, 'footprints', 'gap'))}개` : ''
    const link = linkOf(item)
    return `${markKindName(item)}${shown ? ` · ${shown}` : ''}${feet}${link ? ` · → ${link}` : ''}`
  }
  // 두 옆 칸(2026-11-03 사용자 요청 — 왼쪽 도구 칸 · 오른쪽 미배치 칸, 폭 끌기·접기·기억). 칸 폭 한계는 `panelBounds`(아래
  // 순수 구획), 기억은 `capa.space.panels.v1`(범위·모드별 {left, right: {w, min}}). 편집기 폭이 NARROW_PX 아래면 두 칸이
  // 무대 위 겹침 서랍이 된다. 무대는 STAGE_MIN_PX 아래로 줄지 않는다.
  const PANELS_STORE_KEY = 'capa.space.panels.v1'
  const SECTIONS_STORE_KEY = 'capa.space.sections.v1'
  const PANEL_SPLIT_PX = 6
  const STAGE_MIN_PX = 360
  const NARROW_PX = 900
  // 칸 폭 꼴 — 기본 = clamp(defLo, 편집기 폭 × defShare, defHi), 최소 lo, 최대 min(hi, 편집기 폭 × hiShare).
  const PANEL_SPECS = {
    edit: { lo: 200, defLo: 220, defShare: 0.18, defHi: 300, hi: 480, hiShare: 0.4 },
    view: { lo: 160, defLo: 200, defShare: 0, defHi: 200, hi: 360, hiShare: 0.3 },
  }
  const PANEL_MODE = `${SCOPE}.${VIEW ? 'view' : 'edit'}`
  // 왼쪽 칸은 FAB 보기에만 없다(범례가 없다). 오른쪽 미배치 칸은 층 편집에만 있다.
  const HAS_LEFT = !(VIEW && FAB)
  const HAS_RIGHT = !VIEW && !FAB
  // 스크롤 고정이 `<html>` 에 다는 속성(그 속성을 읽는 규칙은 페이지 서식 — 파이썬 `space_lock_style`). 고정 깃발 판은 막은
  // 스크롤 칸에도 같은 속성을 단다(그 칸을 막는 규칙은 React 판 `space/island.css`).
  const LOCK_ATTR = 'data-space-lock'
  // 저장 줄 깃발 — 화면 저장 줄이 「적용」 · 「처음 상태로」 누름을 보내는 그림자 뿌리 사건 이름(React 판 `space/bridge.ts` 와 같은 글).
  const HOST_COMMAND = 'capa-island-command'

  const q = (selector) => host.querySelector(selector)
  // 글자·속성은 바뀐 때만 쓴다 — 같은 값을 다시 써도 그 줄의 배치·칠이 다시 돈다(회차·페이더 프레임마다 부른다).
  const setText = (node, text) => { if (node.textContent !== text) node.textContent = text }
  const setAttr = (node, name, value) => { if (node.getAttribute(name) !== value) node.setAttribute(name, value) }
  const svg = q('.sle-canvas')
  const bg = svg.querySelector('.sle-bg')
  const grid = svg.querySelector('.sle-grid')
  const zonesLayer = svg.querySelector('.sle-zones')
  const layer = svg.querySelector('.sle-items')
  const marksLayer = svg.querySelector('.sle-marks')
  // 호기에 덮여 위로 올린 영역 이름표(`syncZoneTag`) — 호기·위 겹 요소 위, Main 설비명 아래.
  const zoneTagsLayer = svg.querySelector('.sle-zone-tags')
  const namesLayer = svg.querySelector('.sle-group-names')
  const compareLayer = svg.querySelector('.sle-compare')
  const badgesLayer = svg.querySelector('.sle-short-badges')
  const overlay = svg.querySelector('.sle-overlay')
  const impLayer = svg.querySelector('.sle-imp')
  const guidesLayer = svg.querySelector('.sle-guides')
  // 개편 1차 켬 깃발 갈래의 자리(켠 판만 — 꺼지면 아무것도 세우지 않아 지금 꼴 그대로다). 층 편집 왼쪽 칸 맨 아래 접는 구획
  // 「선택 창」(views-36), 도구 줄 「고른 곳 보기」 곁 「↔ 거리」 단추와 도면 맨 위 거리 층(views-38)을 한 번만 세운다(같은 칸에
  // 다시 불리면 그대로 쓴다). 접힘은 다른 구획처럼 `applySections` 가 단다. 꼴은 `adoptReformCss` 의 서식표다.
  if (SELECT_PANE && !q('.sle-sec[data-sec="select-pane"]')) {
    const section = document.createElement('section')
    section.className = 'sle-sec sle-edit-only'
    section.dataset.sec = 'select-pane'
    const head = document.createElement('button')
    head.type = 'button'
    head.className = 'sle-sec-head'
    head.setAttribute('aria-expanded', 'true')
    head.textContent = '선택 창'
    const body = document.createElement('div')
    body.className = 'sle-sec-body sle-selpane'
    const note = document.createElement('div')
    note.className = 'sle-selpane-note'
    note.textContent = '겹친 차례 · 위 → 아래'
    const list = document.createElement('div')
    list.className = 'sle-selpane-list'
    list.setAttribute('role', 'listbox')
    list.setAttribute('aria-label', '선택 창 — 도면 위 것을 겹친 차례(위 → 아래)로. 줄을 누르거나 ↑ · ↓ 로 옮겨 Enter 로 고릅니다')
    body.append(note, list)
    section.append(head, body)
    q('.sle-side-scroll').append(section)
  }
  if (DISTANCE && !q('.sle-distance-toggle')) {
    const button = document.createElement('button')
    button.type = 'button'
    button.className = 'sle-distance-toggle'
    button.setAttribute('aria-pressed', 'false')
    button.title = '두 호기 사이 거리 — 켠 동안(Alt 를 누른 동안도) 고른 호기에서 마우스 아래 호기까지 가로 · 세로 거리를 칸으로 보입니다'
    button.textContent = '↔ 거리'
    q('.sle-zoom').after(button)
  }
  if (DISTANCE && !svg.querySelector('.sle-distance')) {
    const measure = document.createElementNS(NS, 'g')
    measure.setAttribute('class', 'sle-distance')
    measure.setAttribute('aria-hidden', 'true')
    svg.append(measure)
  }
  // 저장 줄 깃발(보기) — 첫 줄(층은 기준일 줄, FAB 은 도구 줄) 왼쪽 끝에 화면이 꽂는 칸 하나. 저장 줄이 서지 않은 동안 「배치 편집」
  // 켜기가 여기 선다(본문 위에 켜기 혼자 한 줄을 세우지 않게 — UI-LAY-13). 꽂힌 것이 바뀌면 줄 폭이 바뀌어 다시 잰다. 개선 섬도 같은
  // 칸에 화면 것(「카드 넣기」)을 꽂는다.
  if ((SAVE_ROW || IMPROVE) && VIEW && !q('slot[name="lead"]')) {
    const lead = document.createElement('slot')
    lead.name = 'lead'
    lead.className = 'sle-lead'
    const first = FAB ? q('.sle-toolbar') : q('.sle-daterow')
    first.prepend(lead)
  }
  const leadSlot = (SAVE_ROW || IMPROVE) && VIEW ? q('slot[name="lead"]') : null
  if (leadSlot) leadSlot.onslotchange = () => { if (S.onResize) S.onResize() }
  const selectPaneList = SELECT_PANE ? q('.sle-selpane-list') : null
  const distanceButton = DISTANCE ? q('.sle-distance-toggle') : null
  const distanceLayer = DISTANCE ? svg.querySelector('.sle-distance') : null
  if (distanceButton) {
    distanceButton.setAttribute('aria-pressed', String(Boolean(S.distanceButton)))
    distanceButton.onclick = () => {
      S.distanceButton = !S.distanceButton
      distanceButton.setAttribute('aria-pressed', String(S.distanceButton))
      showDistance()
    }
  }
  if (DISTANCE) {
    // Alt 를 누른 동안(끌지 않을 때)과 마우스 아래 호기 — 듣는 쪽은 칸마다 한 번 달고(편집기 칸이 내려가면 함께 사라진다) 실행마다
    // 판단 함수만 새로 건다. 마우스 움직임의 Alt 도 본다(초점이 도면 밖이어도 누른 채 움직이면 선다).
    S.distanceEvent = (event) => {
      if (event.type === 'keydown' || event.type === 'keyup') {
        if (event.key !== 'Alt') return
        S.distanceAlt = event.type === 'keydown'
        // Alt 를 떼어도 브라우저 메뉴로 초점이 가지 않게(편집기 안에서만 — 장부 views-38).
        if (event.type === 'keyup') event.preventDefault()
      } else if (event.type === 'pointerleave') {
        S.distanceHover = null
      } else {
        S.distanceAlt = event.altKey
        const node = event.target && event.target.closest ? event.target.closest('.sle-item') : null
        S.distanceHover = node && svg.contains(node) ? node.dataset.id : null
      }
      showDistance()
    }
    // 키는 도면(svg — 누르면 초점이 가는 자리)의 on 속성(회차마다 다시 달아도 덧쌓이지 않는다 — 도면 키 처리 `host.onkeydown` 은
    // 그대로 위로 받는다), 마우스는 지금 `svg.onpointermove` 곁 듣기 하나(칸마다 한 번).
    svg.onkeydown = svg.onkeyup = (event) => S.distanceEvent(event)
    if (!S.distanceBound) {
      S.distanceBound = true
      const relay = (event) => S.distanceEvent(event)
      svg.addEventListener('pointermove', relay)
      svg.addEventListener('pointerleave', relay)
    }
  }
  if (selectPaneList) {
    // 선택 창 줄을 누르거나 ↑ · ↓(Home · End)로 옮겨 Enter · Space 로 고른다 — 도면 누름과 같은 고름(`select`)이라 겹친 순서 ·
    // 「적용」 표지는 바뀌지 않는다. 다룬 키는 도면 키 처리(`host.onkeydown` — 방향키는 고른 것 옮기기)로 올려 보내지 않는다.
    const rowOf = (node) => (node && node.closest ? node.closest('.sle-selpane-row') : null)
    selectPaneList.onclick = (event) => {
      const row = rowOf(event.target)
      if (!row || !S.items.has(row.dataset.id)) return
      S.paneFocus = row.dataset.id
      select(row.dataset.id)
      row.focus({ preventScroll: true })
    }
    selectPaneList.onkeydown = (event) => {
      const rows = [...selectPaneList.children]
      const at = rows.indexOf(rowOf(event.target))
      if (event.key === 'Enter' || event.key === ' ') {
        if (at < 0) return
        event.preventDefault()
        event.stopPropagation()
        S.paneFocus = rows[at].dataset.id
        if (S.items.has(rows[at].dataset.id)) select(rows[at].dataset.id)
        return
      }
      const next = paneStep(event.key, at, rows.length)
      if (next === null) return
      event.preventDefault()
      event.stopPropagation()
      S.paneFocus = rows[next].dataset.id
      for (const node of rows) node.tabIndex = node === rows[next] ? 0 : -1
      rows[next].focus({ preventScroll: true })
    }
  }
  const stage = q('.sle-stage')
  const resizeHandle = q('.sle-resize')
  const bodyBox = q('.sle-body')
  const leftSide = q('.sle-side.is-left')
  const leftSplit = q('.sle-split.is-left')
  const rightSplit = q('.sle-split.is-right')
  const legendSection = q('.sle-sec[data-sec="legend"]')
  const legendBox = q('.sle-legend')
  const lockButton = q('.sle-lock')
  const lockDot = q('.sle-lock-dot')
  // 단추 풍선은 HTML 이 처음 값이다 — 고정 중 저장 안 한 배치 표지가 앞에 한 마디를 더한다(`showLockMark`).
  if (S.lockTip === undefined) S.lockTip = lockButton.title
  const pinChipDate = q('.sle-pinchip-date')
  // 오른쪽 미배치 칸(이름 `drawer*` 는 이 칸을 가리킨다). 접힌 단추가 `drawerTab`, 칸 상자가 `trayBox`, 그 안 굴리는 칸이 `trayScroll`.
  const drawer = q('.sle-side.is-right')
  const drawerTab = q('.sle-drawer-tab')
  const drawerCount = q('.sle-drawer-count')
  const trayBox = q('.sle-tray')
  const trayScroll = q('.sle-tray-scroll')
  const trayList = q('.sle-tray-list')
  const trayCount = q('.sle-tray-count')
  const traySearch = q('.sle-tray-search')
  const trayEmpty = q('.sle-tray-empty')
  const leavingBox = q('.sle-leaving')
  const leavingList = q('.sle-leaving-list')
  const statusBox = q('.sle-status')
  const applyButton = q('.sle-apply')
  const resetButton = q('.sle-reset')
  const undoButton = q('.sle-undo')
  if (WORDS) setText(undoButton, UNDO_NAME)
  const unplaceButton = q('.sle-unplace')
  const areaW = q('.sle-area-w')
  const areaH = q('.sle-area-h')
  const areaNote = q('.sle-area-note')
  const inspector = q('.sle-inspector')
  const inspectorName = q('.sle-inspector-name')
  const fieldInputs = [...host.querySelectorAll('.sle-fields input')]
  const sendBox = q('.sle-sendto')
  const unitLabel = q('.sle-unit-label')
  const moveSelect = q('.sle-move-floor')
  const moveButton = q('.sle-move')
  const moduleTile = q('.sle-module-tile')
  const groupNameBox = q('.sle-group-name')
  const groupNamePos = q('.sle-group-label-pos')
  const markProps = q('.sle-markprops')
  const markLabel = q('.sle-mark-label')
  const markFontSize = q('.sle-mark-font-size')
  const markFontColor = q('.sle-mark-font-color')
  const markColor = q('.sle-mark-color')
  const markBorder = q('.sle-mark-border')
  const markAlign = q('.sle-mark-align')
  const markHatch = q('.sle-mark-hatch')
  const markKeepOut = q('.sle-mark-keepout')
  // 돌리기·뒤집기 한 줄(이름표 칸 밑) — 90° 돌리기는 요소 하나, 뒤집기는 고른 것 가운데 베이·비대칭 도형 모두.
  const turnsRow = q('.sle-turns')
  const markRotate = q('.sle-mark-rotate')
  const flipButtons = [...host.querySelectorAll('.sle-flip')]
  // 선택 칸 「순서」 줄 — 맨 앞으로 · 앞으로 · 뒤로 · 맨 뒤로(`data-order` front · fwd · bwd · back).
  const orderRow = q('.sle-order')
  const orderButtons = [...host.querySelectorAll('.sle-order-step')]
  // FAB 편집기의 순서 단추 풍선 — 겹이 둘(영역·도형 아래, 층 블록 · 그 밖의 요소 위)이고 서로 넘지 않는다.
  const FAB_ORDER_TITLES = {
    front: '맨 앞으로 (Ctrl+Shift+]) — 같은 겹의 맨 위로. 영역·도형은 아래 겹, 층 블록과 그 밖의 요소는 위 겹이고 서로 넘지 않습니다',
    fwd: '앞으로 (Ctrl+]) — 위에 겹친 요소 하나 너머로(같은 겹 안)',
    bwd: '뒤로 (Ctrl+[) — 아래에 겹친 요소 하나 너머로(같은 겹 안)',
    back: '맨 뒤로 (Ctrl+Shift+[) — 같은 겹의 맨 아래로',
  }
  const markNameWord = q('.sle-mark-name-word')
  const bayPrefix = q('.sle-bay-prefix')
  // 동선·베이의 선·머리(여럿 골라도 — 고른 것 가운데 동선·베이 모두에 건다).
  const lineProps = q('.sle-lineprops')
  const headToggle = q('.sle-head-toggle')
  const headNow = q('.sle-head-now')
  const headWord = q('.sle-head-word')
  const headGallery = q('.sle-head-gallery')
  const lineColor = q('.sle-line-color')
  const lineWidth = q('.sle-line-width')
  const lineStyle = q('.sle-line-style')
  // 머리 크기 · 굵기 · 선 모양 칸은 동선 · 베이만 갖는다 — 발자국만 고르면 선 색만 남는다.
  const headField = headToggle.closest('.sle-head-field')
  const lineWidthField = lineWidth.closest('.sle-field')
  const lineStyleField = lineStyle.closest('.sle-field')
  // 문 · 반입구의 연결 층(층 편집 — 여럿 골라도 고른 문 · 반입구 모두에 건다).
  const linkProps = q('.sle-linkprops')
  const markLink = q('.sle-mark-link')
  // 발자국 서식(여럿 골라도 — 고른 것 가운데 발자국 모두에 건다) — 발 모양 그림 판 · 간격.
  const footProps = q('.sle-footprops')
  const footToggle = q('.sle-foot-toggle')
  const footNow = q('.sle-foot-now')
  const footWord = q('.sle-foot-word')
  const footGallery = q('.sle-foot-gallery')
  const footGap = q('.sle-foot-gap')
  // 도형 서식(여럿 골라도 — 고른 것 가운데 도형 모두에 건다)과 도면 요소 칸의 도형 넣기 갤러리.
  const shapeProps = q('.sle-shapeprops')
  const shapeSwap = q('.sle-shape-swap')
  const shapeNow = q('.sle-shape-now')
  const shapeWord = q('.sle-shape-word')
  const shapeGallery = q('.sle-shape-gallery')
  const shapeAdjRows = [...host.querySelectorAll('.sle-shape-adj-row')]
  const shapeAdjInputs = [...host.querySelectorAll('.sle-shape-adj')]
  const shapeFill = q('.sle-shape-fill')
  const shapeClear = q('.sle-shape-clear')
  const shapeLine = q('.sle-shape-line')
  const shapeWidth = q('.sle-shape-width')
  const shapeStyle = q('.sle-shape-style')
  const shapeHatch = q('.sle-shape-hatch')
  const shapeToggle = q('.sle-shape-toggle')
  const shapePalette = q('.sle-shape-palette')
  const zoneOnly = [...host.querySelectorAll('.sle-zone-only')]
  // 왼쪽 칸 「서식」(서식 붓·붙이기·붙일 것 체크·담은 서식 한 줄).
  const paintButton = q('.sle-paint')
  const paintPaste = q('.sle-paint-paste')
  const paintParts = [...host.querySelectorAll('.sle-paint-part')]
  const paintNow = q('.sle-paint-now')
  const blockProps = q('.sle-block-props')
  const blockLink = q('.sle-block-link')
  const blockColor = q('.sle-block-color')
  const blockOpen = q('.sle-block-open')
  // 꺼진 단추의 까닭 풍선(설계 규칙 UI-INP-07) — 감싼 칸이 마우스 · 키보드를 받고, 풍선은 편집기 뿌리의 판 하나다(도구 줄이
  // 넘침을 자른다). 글은 칸의 `data-tip` 이고 비면 칸은 탭 자리에서 빠진다(`lockWith`).
  const tipBox = q('.sle-tip')
  // 풍선은 칸을 따라가고, 칸이 왼쪽 칸 굴림 밖으로 나가면 숨는다 — `S.tipFor` 는 남아 초점이 머문 채 돌아오면 다시 뜬다.
  function placeTip(spot) {
    const box = spot.getBoundingClientRect()
    const port = spot.closest('.sle-side-scroll')?.getBoundingClientRect()
    tipBox.hidden = Boolean(port) && (box.bottom <= port.top || box.top >= port.bottom)
    if (tipBox.hidden) return
    const frame = host.getBoundingClientRect()
    const below = box.bottom - frame.top + TIP_GAP_PX
    const above = box.top - frame.top - TIP_GAP_PX - tipBox.offsetHeight
    const roomLeft = Math.max(frame.width - tipBox.offsetWidth, 0)
    tipBox.style.left = `${Math.round(Math.min(Math.max(box.left - frame.left, 0), roomLeft))}px`
    tipBox.style.top = `${Math.round(below + tipBox.offsetHeight > frame.height && above >= 0 ? above : below)}px`
  }
  // 마우스로 올린 칸은 앱 전체 풍선 지연(껍데기 스타일 `--capa-tip-delay` — 그림자 뿌리도 물려받는다, 못 읽으면 1초) 뒤에 띄운다
  // (`hoverTip` — 설계 규칙 UI-NAV-04). 키보드 초점 · 잠긴 칸 열기 · 떠 있는 풍선 고쳐 쓰기는 곧바로다(`showTip`).
  function tipDelayMs() {
    const raw = typeof getComputedStyle === 'function' ? getComputedStyle(host).getPropertyValue('--capa-tip-delay') : ''
    const match = /^\s*(\d+(?:\.\d+)?)(ms|s)\s*$/.exec(raw || '')
    return match ? Math.round(parseFloat(match[1]) * (match[2] === 's' ? 1000 : 1)) : TIP_DELAY_MS
  }
  function cancelTipWait() {
    if (S.tipWait) clearTimeout(S.tipWait)
    S.tipWait = 0
    S.tipWaitFor = null
  }
  function hideTip() {
    cancelTipWait()
    S.tipFor = null
    tipBox.hidden = true
  }
  function hoverTip(spot) {
    if (S.tipFor === spot || S.tipWaitFor === spot) return
    hideTip()
    if (!spot.dataset.tip) return
    S.tipWaitFor = spot
    S.tipWait = setTimeout(() => {
      S.tipWait = 0
      S.tipWaitFor = null
      if (spot.isConnected) showTip(spot)
    }, tipDelayMs())
  }
  function showTip(spot) {
    cancelTipWait()
    const text = spot.dataset.tip || ''
    if (!text) { hideTip(); return }
    S.tipFor = spot
    setText(tipBox, text)
    placeTip(spot)
  }
  function setTip(spot, reason) {
    setAttr(spot, 'data-tip', reason)
    if (reason) setAttr(spot, 'tabindex', '0')
    else spot.removeAttribute('tabindex')
    if (S.tipFor === spot) showTip(spot)
  }
  // 초점이 단추나 칸에 있으면 잠기고 풀리는 쪽을 따라간다 — 잠긴 단추와 탭 자리에서 빠진 칸은 초점을 잃어 키보드가 끊긴다.
  function lockWith(button, reason) {
    const spot = button.parentElement
    const held = isFocused(button) || isFocused(spot)
    button.disabled = Boolean(reason)
    setTip(spot, reason)
    if (held) (reason ? spot : button).focus({ preventScroll: true })
  }
  // 마우스는 올려 둔 동안(지연 뒤), 키보드는 초점이 머무는 동안이다. 누른 초점(`:focus-visible` 아님)에는 뜨지 않는다. 칸은 눌리지 않으므로
  // 칸 자신이 받은 Space 는 페이지를 굴리지 않게 막는다(칸 안의 켜진 단추 · 입력 칸이 받은 키는 그대로 간다).
  function bindTip(spot) {
    spot.onpointerenter = () => hoverTip(spot)
    spot.onpointerleave = () => { if (!spot.matches(':focus-visible')) hideTip() }
    spot.onfocus = () => { if (spot.matches(':focus-visible')) showTip(spot) }
    spot.onblur = hideTip
    spot.onkeydown = (event) => { if (event.key === ' ' && event.target === spot) event.preventDefault() }
  }
  for (const spot of host.querySelectorAll('.sle-tiphost')) bindTip(spot)
  bindTip(q('.sle-area'))
  q('.sle-side-scroll').onscroll = () => { if (S.tipFor) placeTip(S.tipFor) }
  // 회차 사이에 칸이 사라졌으면(보기 ↔ 편집) 풍선도 걷는다 — 칸을 떠나는 사건이 오지 않는다.
  if (S.tipFor && !S.tipFor.offsetParent) hideTip()
  const zoomOut = q('.sle-zoom-out')
  const zoomIn = q('.sle-zoom-in')
  const zoomLabel = q('.sle-zoom-label')
  const zoomFit = q('.sle-zoom-fit')
  const zoomSel = q('.sle-zoom-sel')
  // FAB 도구 줄 「설비 찾기」 칸과 몸 안 후보 판(아래 「설비 찾기」 칸 구획) — 편집 상태 줄(`updateStatus`)이 잠금을 맞춘다.
  const findInput = q('.sle-find-input')
  const findList = q('.sle-find-list')
  const addToggle = q('.sle-addunit-toggle')
  const addForm = q('.sle-addunit-form')
  const newId = q('.sle-new-id')
  const newProcess = q('.sle-new-process')
  const newLine = q('.sle-new-line')
  const newUse = q('.sle-new-use')
  const newW = q('.sle-new-w')
  const newH = q('.sle-new-h')
  const newError = q('.sle-new-error')
  const newKind = q('.sle-new-kind')
  const newDates = q('.sle-new-dates')
  // 일정 칸은 앱의 날짜 칸 + 기간 판이다(`date_panel` 조각 — 값은 이 편집기 안에 머문다, 설계 규칙 UI-INP-03).
  const newDays = S.newDates || (S.newDates = { arrival: '', qual: '' })
  const newArrival = { get value() { return newDays.arrival } }
  const newQual = { get value() { return newDays.qual } }
  const newConfirm = q('.sle-new-confirm')
  const newConfirmRow = newConfirm.closest('.sle-form-row')
  setText(q('.sle-title'), data.title || '')
  const pickBox = q('.sle-pick')
  // 비어 있는 선택 줄(층 보기·FAB 보기 도구 줄의 남는 폭)의 풍선 — 누르기·키보드·확대 안내는 자리에 늘 세우지 않는다
  // (설계 규칙 UI-TXT-01 — 같은 말은 Guide 「층 열기」·「확대」·「호기 정보」 에 있다).
  const pickTip = FAB
    ? '층 블록을 누르면 그 층이 열립니다 · Tab 으로 블록을 고르고 Enter · Ctrl+휠 확대 · 확대 뒤 끌어서 화면 옮기기'
    : '호기를 누르면 정보가 여기 뜨고 「호기 정보」 창에 그 설비 칸이 보입니다(호기를 두 번 누르면 창이 열림) · Tab 으로 호기를 고르고 Enter · Ctrl+휠 확대 · 끌어서 이동 · 빈 곳을 두 번 누르면 확대/전체 보기'
  // 「호기 정보」 창(층 보기·편집 — 2026-11-03 사용자 요청: 고른 호기의 칸을 도면 위 창에, 거꾸로 칸 필터 → 맞는 호기
  // 목록 → 도면 강조). 표 재료는 data `sheet`(epoch 밖 — 파이썬 `services/space_unit_sheet`), 거르기는 `// <unit-sheet>` 구획이다.
  // 창 자리·크기·접힘은 localStorage(`SHEET_WIN_KEY`), 열림·탭·필터·강조는 sessionStorage(`SHEET_STATE_KEY` — 탭 안 기억, 층·편집을
  // 오가도 남는다)이고 파이썬으로 보내지 않는다. FAB 에는 없다.
  const SHEET = !FAB && data.sheet && Array.isArray(data.sheet.columns) && Array.isArray(data.sheet.rows) ? data.sheet : null
  // 배치 편집의 창 칸 고치기 재료(data `sheetEdit` — epoch 밖, `// <sheet-edit>`). 보기 · FAB 에는 없다.
  const SHEET_EDIT = !VIEW && SHEET && data.sheetEdit && Array.isArray(data.sheetEdit.cols) ? data.sheetEdit : null
  const SHEET_WIN_KEY = 'capa.space.sheet.win.v1'
  const SHEET_STATE_KEY = 'capa.space.sheet.state.v1'
  // 창 최소 크기·처음 크기(px)와 접힌 창 높이. 창은 편집기 몸(`.sle-body`) 안에 묶인다.
  const SHEET_MIN_W = 360
  const SHEET_MIN_H = 200
  const SHEET_DEF_W = 720
  const SHEET_DEF_H = 320
  const SHEET_HEAD_PX = 34
  // 「도면」 칸 이름과 그 값(파이썬 `space_unit_sheet.PLACE_*` 와 같은 글).
  const SHEET_PLACE = '도면'
  // 필터에 맞는 호기 테의 띄움(화면 px) — 선택 후광(HALO_GAP_PX ± 1)보다 바깥이다.
  const FILTER_GAP_PX = 5
  // 창이 바꾼 강조에 거는 시선 끌기(`attractTo`)의 시간 · 곡선 — 파이썬 `alerts.attention_payload`(알림 칸 `limits` 와 같은 사전).
  // 없으면 걸지 않는다. 셈의 끝은 이 층 도면에 보이는 대상 5대(묶음 1대 — 2026-11-12 Space 시안 보드 답 5-2 「5대 이하」).
  const ATTENTION = data.attention && typeof data.attention === 'object' ? data.attention : null
  const ATTRACT_MOST = 5
  const attractLayer = q('.sle-attract')
  const sheetBox = q('.sle-sheet')
  const sheetToggle = q('.sle-sheet-toggle')
  const sheetHead = q('.sle-sheet-head')
  const sheetTabs = [...host.querySelectorAll('.sle-sheet-tab')]
  const sheetMin = q('.sle-sheet-min')
  // 「CSV」 단추와 두 줄 펼침(도면에 선 호기 · 보이는 줄 — 2026-11-04 Space 결정 보드 답, 옛 도면 아래 내려받기를 창 안으로).
  const sheetCsvButton = q('.sle-sheet-csv')
  const sheetCsvMenu = q('.sle-sheet-csvmenu')
  const sheetCsvAll = q('.sle-sheet-csv-all')
  const sheetCsvShown = q('.sle-sheet-csv-shown')
  // 설비 화면 내려받기 등급 밖(`sheetCsvHidden`)이면 「CSV」 단추를 세우지 않는다(「보이는 줄」 도 내려받기다). 마운트는 회차마다
  // 같은 판에서 다시 돌므로 양쪽으로 적는다(「이 등급으로 보기」 를 끝내면 다시 선다). 펼침이 열린 채 등급이 내려가면 닫는다.
  if (sheetCsvButton) {
    sheetCsvButton.hidden = sheetCsvHidden(SHEET)
    if (sheetCsvButton.hidden && sheetCsvMenu) sheetCsvMenu.hidden = true
  }
  const sheetClose = q('.sle-sheet-close')
  const sheetChips = q('.sle-sheet-chips')
  const sheetClear = q('.sle-sheet-clear')
  const sheetHl = q('.sle-sheet-hl-box')
  const sheetCount = q('.sle-sheet-count')
  const sheetScroll = q('.sle-sheet-scroll')
  const sheetHeadRow = q('.sle-sheet-table thead')
  const sheetBodyRows = q('.sle-sheet-table tbody')
  const sheetEmpty = q('.sle-sheet-empty')
  const sheetCut = q('.sle-sheet-cut')
  const sheetNote = q('.sle-sheet-note')
  const sheetMenu = q('.sle-sheet-menu')
  const sheetMenuName = q('.sle-sheet-menu-name')
  const sheetMenuFind = q('.sle-sheet-menu-find')
  const sheetMenuList = q('.sle-sheet-menu-list')
  const sheetMenuRange = q('.sle-sheet-menu-range')
  const sheetMenuFrom = q('.sle-sheet-menu-from')
  const sheetMenuTo = q('.sle-sheet-menu-to')
  const sheetGrip = q('.sle-sheet-grip')
  // 창 칸 확인 보내기(`// <sheet-send>`)의 바깥 몫. 묶음 쉼은 파이썬 상수(data `sheetSendMs` — `SHEET_SEND_MS`, 개발 · 측정
  // 사본만 실행 줄 `CAPA_DEV_BATCH_MS`)이고 없으면 곧바로 보낸다. 판정을 기다리는 시간, 회차가 도는 동안 다시 볼 간격, 다시 보내기
  // 전 조용한 틈(화면 탭 줄 `LOST_QUIET_MS` 와 같은 값 — 회차 끝 GC 한 번 몫을 넘는다)은 여기 둔다. 회차마다 새로 짓고(`data` ·
  // `setTriggerValue` 가 회차마다 새로 온다) 타이머 · 떠나기 신호는 늘 마지막 것(`S.sheetEnv`)을 쓴다. 회차 표지가 바뀐 때는
  // 마운트에 하나인 감시(`S.sheetRunWatch` — 폴 간격 사이의 짧은 회차도 놓치지 않게)와 다시 볼 때 읽은 값으로 적는다
  // (`S.sheetRun`). 마운트 id(`S.sheetMount`)는 확인 요청 · 판정에 실려 다시 선 편집기(seq 가 처음부터 다시 오른다)의 요청을
  // 서버가 옛 seq 로 거르지 않게 한다. `tests/test_space_sheet_send_js.py` 가 아래 두 표시 줄 사이(와 정리 함수의
  // `<sheet-send-unbind>`)를 떼어 대역으로 50번 불러 처리기가 한 벌인지 본다(AGENTS 9장 「구역 회차 규칙」 R7).
  // <sheet-send-bind>
  const SHEET_SEND_MS = Number.isInteger(data.sheetSendMs) && data.sheetSendMs > 0 ? data.sheetSendMs : 0
  const SHEET_RETRY_MS = 1500
  const SHEET_POLL_MS = 250
  const SHEET_QUIET_MS = 600
  const sheetRunRoot = document.querySelector('[data-testid="stApp"]')
  const readSheetRun = () => {
    const root = document.querySelector('[data-testid="stApp"]')
    const state = root ? root.getAttribute('data-test-script-state') : null
    return state === 'running' || state === 'rerunRequested'
  }
  if (!S.sheetSend) S.sheetSend = createSheetSend()
  if (!S.sheetRun) S.sheetRun = createSheetRun(readSheetRun(), Date.now())
  if (!S.sheetMount) S.sheetMount = 'sm-' + Math.random().toString(36).slice(2, 8) + Date.now().toString(36).slice(-4)
  if (SHEET_EDIT && sheetRunRoot && S.sheetRunRoot !== sheetRunRoot && typeof MutationObserver === 'function') {
    if (S.sheetRunWatch) S.sheetRunWatch.disconnect()
    S.sheetRunWatch = new MutationObserver(() => markSheetRun(S.sheetRun, readSheetRun(), Date.now()))
    S.sheetRunWatch.observe(sheetRunRoot, { attributes: true, attributeFilter: ['data-test-script-state'] })
    S.sheetRunRoot = sheetRunRoot
  }
  S.sheetEnv = {
    sendMs: SHEET_SEND_MS,
    retryMs: SHEET_RETRY_MS,
    pollMs: SHEET_POLL_MS,
    quietMs: SHEET_QUIET_MS,
    setTimeout: (fn, ms) => window.setTimeout(fn, ms),
    clearTimeout: (id) => window.clearTimeout(id),
    current: () => S.sheetEnv,
    seq: () => S.sheetSeq || 0,
    body: () => {
      const cells = SHEET_EDIT ? sheetEditCells() : null
      if (!cells || !cells.size) return null
      return { mount: S.sheetMount, epoch: S.epoch, seq: S.sheetSeq || 0, base: S.sheetBase || 0, cells: sheetEditPayload(cells) }
    },
    send: (body) => setTriggerValue('sheetCheck', body),
    quiet: () => {
      const now = Date.now()
      markSheetRun(S.sheetRun, readSheetRun(), now)
      return sheetRunQuiet(S.sheetRun, now)
    },
    settled: () => settleLeaving(S.sheetLeave, sheetSendBusy(S.sheetSend)),
  }
  // 떠나기 신호(AGENTS 9장 「구역 회차 규칙」 R8 — 화면을 떠나는 누름)와 창 숨김에 묶어 두던 칸 확인을 곧바로 보낸다. 마운트에 한
  // 번만 단다(앞 호출의 정리 함수는 불리지 않는다 — R7). 내릴 때 정리 함수가 걷는다.
  if (SHEET_EDIT && !S.sheetLeave) {
    S.sheetLeave = joinLeaving(window, {
      busy: () => sheetSendBusy(S.sheetSend),
      flush: () => sheetSendFlush(S.sheetSend, S.sheetEnv),
    }, host)
  }
  if (SHEET_EDIT && !S.onSheetHidden) {
    S.onSheetHidden = () => {
      if (document.visibilityState === 'hidden') sheetSendFlush(S.sheetSend, S.sheetEnv)
    }
    document.addEventListener('visibilitychange', S.onSheetHidden)
  }
  // </sheet-send-bind>
  const trayHits = q('.sle-tray-hits')
  setAttr(svg, 'aria-label', !VIEW ? '층 배치 도면 편집기' : FAB ? 'S.PKG FAB 전체 배치도' : '층 배치 도면')

  const num = (v) => (v === null || v === undefined || v === '' ? NaN : Number(v))
  const roundTo = (v) => Math.round(v * SCALE) / SCALE
  // 상한은 바깥으로 넘지 않게 내린다 — 반올림이 캔버스 밖으로 0.05 를 밀어내면 저장 검사가 마스터 전체를 막는다.
  const floorTo = (v) => Math.floor(v * SCALE + 1e-9) / SCALE
  const ceilTo = (v) => Math.ceil(v * SCALE - 1e-9) / SCALE
  const snapDelta = (d) => Math.round(d / S.step) * S.step
  const clamp = (v, lo, hi) => Math.min(Math.max(v, lo), Math.max(lo, hi))
  // 가장 작은 크기는 저장 정밀도 한 칸이다. 격자 간격에 묶으면 격자 2 에서 1.5 기둥이 건드리기만 해도 커진다.
  const minSize = () => 1 / SCALE

  // ---------------------------------------------------------------- 값 뒤 조사(순수 함수)
  // 파이썬 `services/korean_particle.py` 와 같은 표다 — 한글 음절은 종성, 숫자는 한국어로 읽은 끝 글자, `%` 는
  // 받침 없음, 고정 어휘의 영문 끝(층 이름의 F·DB·size·Capa·Kea·Shift)은 읽기 표, 그 밖의 영문 끝이 한 글자이거나 대문자
  // 두세 글자면 알파벳 이름(엘·엠·엔·알만 받침), 감싼 따옴표·괄호·굵게·백슬래시는 건너뛰고, 읽지 못하는 끝(그 밖의
  // 영문 낱말)은 `을(를)` 꼴이다.
  // `tests/test_particle_sites.py` 가 아래 두 표시 줄 사이를 떼어 node 로 돌려 파이썬과 대조한다. 한쪽을 고치면 다른 쪽도 고친다.
  // <josa>
  const JOSA_KNOWN_FINAL = { 0: 21, 1: 8, 2: 0, 3: 16, 4: 0, 5: 0, 6: 1, 7: 8, 8: 8, 9: 0, '%': 0 }
  const JOSA_LATIN_TAIL_FINAL = [['F', 0], ['DB', 0], ['size', 0], ['Capa', 0], ['Kea', 0], ['Shift', 0]]
  // 알파벳 이름의 종성(엘·엠·엔·알만 받침이 있다)과 대문자 끝을 글자로 읽는 가장 긴 길이.
  const JOSA_LETTER_NAME_FINAL = { L: 8, M: 16, N: 4, R: 8 }
  const JOSA_SPELLED_CAPITALS = 3
  const JOSA_SKIPPED_TAIL = '"\'`)]」』*\\'
  // 조사 종류 → [받침 있을 때, 없을 때, 읽지 못할 때].
  const JOSA_FORMS = {
    을: ['을', '를', '을(를)'],
    은: ['은', '는', '은(는)'],
    이: ['이', '가', '이(가)'],
    으로: ['으로', '로', '(으)로'],
  }
  function josaFinal(word) {
    const chars = Array.from(String(word).trim())
    let end = chars.length
    while (end && (/\s/u.test(chars[end - 1]) || JOSA_SKIPPED_TAIL.includes(chars[end - 1]))) end -= 1
    if (!end) return null
    const char = chars[end - 1]
    const code = char.codePointAt(0)
    if (code >= 0xac00 && code <= 0xd7a3) return (code - 0xac00) % 28
    if (Object.prototype.hasOwnProperty.call(JOSA_KNOWN_FINAL, char)) return JOSA_KNOWN_FINAL[char]
    const head = chars.slice(0, end).join('')
    const known = JOSA_LATIN_TAIL_FINAL.find(([tail]) => head.endsWith(tail))
    if (known) return known[1]
    const letters = (head.match(/[A-Za-z]+$/) || [''])[0]
    if (!letters) return null
    if (letters.length === 1 || (letters.length <= JOSA_SPELLED_CAPITALS && letters === letters.toUpperCase())) {
      return JOSA_LETTER_NAME_FINAL[letters.slice(-1).toUpperCase()] || 0
    }
    return null
  }
  // `word` 와 그 끝소리에 맞는 `kind`(을·은·이·으로) 조사를 붙여 돌려준다. `으로` 는 받침이 없거나 ㄹ 이면 `로` 다.
  function withJosa(word, kind) {
    const text = String(word)
    const final = josaFinal(text)
    const [closed, open, unknown] = JOSA_FORMS[kind]
    if (final === null) return text + unknown
    if (kind === '으로') return text + (final === 0 || final === 8 ? open : closed)
    return text + (final ? closed : open)
  }
  // </josa>
  // 조사만 — 괄호처럼 낱말과 조사 사이에 다른 글이 설 때(「샘플1 (14×8)이」 — 괄호 뒤 조사는 괄호 앞 낱말에
  // 붙는다, 파이썬 `subject_particle` 꼴).
  const josaOf = (word, kind) => withJosa(word, kind).slice(String(word).length)

  // ---------------------------------------------------------------- 모듈 묶음 바둑판(순수 함수)
  // 파이썬 `services/space_layout_edit` 의 `module_grid`·`natural_name_key`·`module_cells`·`tile_module_group`·
  // `assign_module_cells`·`module_tile_deviation`·`default_group_label` 과 같은 규칙이다 — `tests/test_space_module_group.py` 가 아래 두 표시 줄
  // 사이를 떼어 node 로 돌려 파이썬과 대조하고 칸 배정·다시 놓기 판단을 시험한다. 그래서 바깥 이름을 쓰지 않는다(정밀도
  // `scale` 도 인자다). 한쪽을 고치면 다른 쪽도 고친다.
  // <module-tiling>
  // 모듈 수 → [열, 행]. 셋까지는 가로 한 줄(열 n·행 1 — 둘이면 2×1, 셋이면 3×1), 넷부터는 거의 정사각 격자(열 = ⌈√n⌉,
  // 행 = ⌈n ÷ 열⌉ — 넷이면 2×2, 다섯이면 3×2).
  function moduleGrid(count) {
    if (count <= 3) return [Math.max(1, count), 1]
    const cols = Math.ceil(Math.sqrt(count))
    return [cols, Math.ceil(count / cols)]
  }
  // Main 설비명 위치를 고른 적이 없는 모듈 묶음의 위치 — 한 줄 묶음(행 1, 모듈 2·3)은 범위 바깥 위(가운데는 가운데 모듈
  // 이름표와 겹친다), 두 줄 이상은 범위 정가운데.
  const groupLabelDefault = (count) => (moduleGrid(count)[1] === 1 ? 'top' : 'center')
  // 글자를 코드 포인트로 견준다 — 파이썬 글자 비교와 같다(UTF-16 단위로 견주면 BMP 밖 글자에서 갈린다).
  function codeCompare(a, b) {
    const pa = Array.from(a)
    const pb = Array.from(b)
    for (let i = 0; i < Math.min(pa.length, pb.length); i += 1) {
      if (pa[i] !== pb[i]) return pa[i].codePointAt(0) - pb[i].codePointAt(0)
    }
    return pa.length - pb.length
  }
  // 설비명 자연 정렬(…12A, 12B, 12C, 12D). 숫자 덩이(0-9)는 수로, 나머지 덩이는 소문자로 견주고, 덩이가 같으면 짧은 쪽이
  // 앞, 그래도 같으면 글자 그대로 견준다.
  function naturalCompare(a, b) {
    const ta = a.match(/[0-9]+|[^0-9]+/g) || []
    const tb = b.match(/[0-9]+|[^0-9]+/g) || []
    for (let i = 0; i < Math.min(ta.length, tb.length); i += 1) {
      const da = ta[i][0] >= '0' && ta[i][0] <= '9'
      const db = tb[i][0] >= '0' && tb[i][0] <= '9'
      if (da !== db) return da ? -1 : 1
      if (da) {
        const na = ta[i].replace(/^0+/, '')
        const nb = tb[i].replace(/^0+/, '')
        if (na.length !== nb.length) return na.length - nb.length
        if (na !== nb) return na < nb ? -1 : 1
        continue
      }
      const la = ta[i].toLowerCase()
      const lb = tb[i].toLowerCase()
      if (la !== lb) return codeCompare(la, lb)
    }
    if (ta.length !== tb.length) return ta.length - tb.length
    return codeCompare(a, b)
  }
  // 저장 정밀도 눈금(정수). 반올림은 파이썬과 같은 ⌊v × scale + 0.5⌋ 다(`Math.round` 와 끝이 다를 수 있어 쓰지 않는다).
  const tickOf = (v, scale) => Math.floor(v * scale + 0.5)
  const boxTicks = (box, scale) => [tickOf(box.x, scale), tickOf(box.y, scale), tickOf(box.w, scale), tickOf(box.h, scale)]
  const tickBox = (t, scale) => ({ x: t[0] / scale, y: t[1] / scale, w: t[2] / scale, h: t[3] / scale })
  // 눈금 상자들의 바깥 상자 [왼쪽, 바닥, 폭, 높이].
  function outerTicks(list) {
    const left = Math.min(...list.map((t) => t[0]))
    const bottom = Math.min(...list.map((t) => t[1]))
    return [left, bottom, Math.max(...list.map((t) => t[0] + t[2])) - left, Math.max(...list.map((t) => t[1] + t[3])) - bottom]
  }
  // 눈금 범위를 count 칸 바둑판(열×행)으로 똑같이 나눈 칸 — 칸 번호 차례(왼→오, 위→아래)의 눈금 상자. 칸은 범위 ÷ 열(행)의
  // 내림이고 마지막 열(오른쪽)·마지막 행(맨 아래)이 나머지를 받아 틈·겹침이 없다. 범위가 칸마다 한 눈금보다 작으면 오른쪽·위로
  // 넓힌다. 칸 수는 열×행이라 count 보다 많을 수 있다(남는 칸은 빈다).
  function cellTicks(box, count) {
    const [cols, rows] = moduleGrid(count)
    const left = box[0]
    const bottom = box[1]
    const width = Math.max(box[2], cols)
    const height = Math.max(box[3], rows)
    const cellW = (width - (width % cols)) / cols
    const cellH = (height - (height % rows)) / rows
    const lastW = width - cellW * (cols - 1)
    const lastH = height - cellH * (rows - 1)
    const cells = []
    for (let row = 0; row < rows; row += 1) {
      const y = row === rows - 1 ? bottom : bottom + lastH + (rows - 2 - row) * cellH
      const h = row === rows - 1 ? lastH : cellH
      for (let col = 0; col < cols; col += 1) cells.push([left + col * cellW, y, col === cols - 1 ? lastW : cellW, h])
    }
    return cells
  }
  // 범위 box {x, y, w, h} 를 count 칸으로 나눈 칸 [{x, y, w, h}](칸 번호 차례).
  function moduleCells(box, count, scale) {
    return cellTicks(boxTicks(box, scale), count).map((t) => tickBox(t, scale))
  }
  // 묶음을 **새로** 놓을 때(서랍)의 자리 — 범위 box 의 칸에 자연 정렬 차례로 하나씩([{name, x, y, w, h}], 첫 모듈 왼쪽 위).
  function tileModuleGroup(box, names, scale) {
    if (!names.length) return []
    const cells = moduleCells(box, names.length, scale)
    return [...names].sort(naturalCompare).map((name, index) => ({ name, ...cells[index] }))
  }
  // 자연 정렬 칸 배정 Map(이름 → 칸 번호) — 새로 놓을 때.
  const naturalSlots = (names) => new Map([...names].sort(naturalCompare).map((name, index) => [name, index]))
  // 묶음 모듈의 칸 배정 Map(이름 → 칸 번호) — **지금 자리를 지킨다**. mods 는 [{name, x, y, w, h, placed}]. 상자가 있는
  // 모듈(placed)의 바깥 상자를 모듈 수 바둑판으로 나눠, 상자 중심과 칸 중심의 거리(눈금 제곱)가 가까운 짝부터 묶는다 — 같으면
  // 자연 정렬 앞 모듈·앞 칸이 먼저다. 이미 바둑판이면 모듈마다 제 칸이다(차례가 이름순이 아니어도). 상자 없는 모듈은 남은 칸을
  // 자연 정렬 차례로 받는다.
  function assignModuleCells(mods, scale) {
    const order = [...mods].sort((a, b) => naturalCompare(a.name, b.name))
    const boxed = order.filter((m) => m.placed)
    const used = new Set()
    const slots = new Map()
    if (boxed.length) {
      const boxes = boxed.map((m) => boxTicks(m, scale))
      const cells = cellTicks(outerTicks(boxes), order.length)
      const pairs = []
      boxes.forEach(([x, y, w, h], index) => {
        cells.forEach(([cx, cy, cw, ch], number) => {
          const dx = 2 * x + w - (2 * cx + cw)
          const dy = 2 * y + h - (2 * cy + ch)
          pairs.push([dx * dx + dy * dy, index, number])
        })
      })
      pairs.sort((p, q) => p[0] - q[0] || p[1] - q[1] || p[2] - q[2])
      for (const [, index, number] of pairs) {
        if (slots.has(boxed[index].name) || used.has(number)) continue
        slots.set(boxed[index].name, number)
        used.add(number)
      }
    }
    let free = 0
    for (const m of order) {
      if (slots.has(m.name)) continue
      while (used.has(free)) free += 1
      slots.set(m.name, free)
      used.add(free)
    }
    return slots
  }
  // 묶음이 바둑판에서 얼마나 벗어났나(눈금) — 모두 상자가 있을 때 바깥 상자를 모듈 수 바둑판으로 나눈 칸(지금 자리 배정)과의
  // 가장 큰 차. 0 이면 바둑판 그대로, 상자 없는 모듈이 있으면 Infinity(파이썬은 None).
  function tileDeviation(mods, scale) {
    if (!mods.length || mods.some((m) => !m.placed)) return Infinity
    const boxes = mods.map((m) => boxTicks(m, scale))
    const cells = cellTicks(outerTicks(boxes), mods.length)
    const slots = assignModuleCells(mods, scale)
    let worst = 0
    mods.forEach((m, index) => {
      const cell = cells[slots.get(m.name)]
      for (let k = 0; k < 4; k += 1) worst = Math.max(worst, Math.abs(boxes[index][k] - cell[k]))
    })
    return worst
  }
  // 두 범위가 눈금까지 같은가.
  function sameTicks(a, b, scale) {
    const p = boxTicks(a, scale)
    const q = boxTicks(b, scale)
    return p.every((v, k) => v === q[k])
  }
  // 범위 box 의 칸에 배정 slots 대로 선 자리 [{name, x, y, w, h}].
  function layModuleGroup(box, names, slots, scale) {
    const cells = moduleCells(box, names.length, scale)
    return names.map((name) => ({ name, ...cells[slots.get(name)] }))
  }
  // 묶음 범위를 from 에서 to 로 바꾼 자리. 범위가 눈금까지 그대로면 null — 다시 놓지 않는다(벽에 막힌 방향키·제자리에서 뗀
  // 끌기·같은 숫자처럼 옮기거나 키우지 않은 조작이 바둑판이 아닌 옛 묶음을 바꾸지 않게. 다시 놓기만 하는 길은 「범위에 맞춰
  // n등분」 하나다).
  function relaidGroup(names, slots, from, to, scale) {
    return sameTicks(from, to, scale) ? null : layModuleGroup(to, names, slots, scale)
  }
  // 서랍에서 놓는 모듈 묶음의 범위 크기 {w, h} — 열 × 가장 큰 모듈 폭, 행 × 가장 큰 모듈 높이(칸이 모듈 크기의 최댓값).
  function trayModuleRange(sizes, scale) {
    const [cols, rows] = moduleGrid(sizes.length)
    const cellW = Math.max(...sizes.map((size) => tickOf(size.w, scale)))
    const cellH = Math.max(...sizes.map((size) => tickOf(size.h, scale)))
    return { w: (cols * cellW) / scale, h: (rows * cellH) / scale }
  }
  // </module-tiling>

  // ---------------------------------------------------------------- 편집 도구 판정(순수 함수)
  // 정렬선 붙임·앞 3자리 크기 불러오기·서랍 Shift 범위·도면 요소 붙여넣기 자리(2026-10-23 사용자 요청)의 판정이다.
  // `tests/test_space_editor_tools.py` 가 아래 두 표시 줄 사이를 떼어 node 로 돌려 시험한다(앞 3자리는 파이썬
  // `space_layout_edit.name_prefix` 와 대조). 그래서 바깥 이름을 쓰지 않는다(정밀도 `scale` 도 인자다).
  // <edit-tools>
  // 상자 {x, y, w, h} 의 세로 정렬선(왼·가운데·오른 x)과 가로 정렬선(아래·가운데·위 y — 데이터 Y 는 위로 간다).
  function linesX(b) {
    return [b.x, b.x + b.w / 2, b.x + b.w]
  }
  function linesY(b) {
    return [b.y, b.y + b.h / 2, b.y + b.h]
  }
  // 움직이는 선들(moving) 가운데 하나를 목표 선(targets)의 하나에 붙이는 이동량 — 거리가 tol 이하인 짝 가운데 가장 가까운
  // 것(같으면 먼저 본 짝). 없으면 null.
  function nearestSnap(moving, targets, tol) {
    let best = null
    for (const m of moving) {
      for (const t of targets) {
        const d = t - m
        if (Math.abs(d) <= tol && (best === null || Math.abs(d) < Math.abs(best))) best = d
      }
    }
    return best
  }
  // 그릴 정렬선 — 상자 box 의 선(useX·useY 는 쓸 선 번호: 0 왼·아래, 1 가운데, 2 오른·위) 가운데 다른 상자(others)의 어느
  // 선과 eps 안에서 같은 것. 세로선은 {axis: 'x', at, from, to}(from·to 는 데이터 Y), 가로선은 {axis: 'y', at, from, to}(X)이고
  // 길이는 box 와 그 선을 함께 쓰는 상자들을 모두 잇는다.
  function guideSegments(box, others, eps, useX = [0, 1, 2], useY = [0, 1, 2]) {
    const out = []
    const scan = (axis, at, lines, span, own) => {
      let from = own[0]
      let to = own[1]
      let hit = false
      for (const o of others) {
        if (!lines(o).some((v) => Math.abs(v - at) <= eps)) continue
        const [lo, hi] = span(o)
        from = Math.min(from, lo)
        to = Math.max(to, hi)
        hit = true
      }
      if (hit) out.push({ axis, at, from, to })
    }
    const xs = linesX(box)
    const ys = linesY(box)
    for (const k of useX) scan('x', xs[k], linesX, (o) => [o.y, o.y + o.h], [box.y, box.y + box.h])
    for (const k of useY) scan('y', ys[k], linesY, (o) => [o.x, o.x + o.w], [box.x, box.x + box.w])
    return out
  }
  // 설비명 앞 3자리 — 앞뒤 공백을 걷은 첫 세 글자(대소문자 그대로, 글자는 코드 포인트). 세 글자보다 짧으면 ''(빌리지 않는다).
  // 공백은 파이썬 `str.strip` 의 것(`str.isspace`)이다 — JS `trim` 은 BOM(U+FEFF)을 걷고 U+001C~U+001F·U+0085 를 남겨
  // 파이썬 `prefix_sizes` 의 열쇠와 어긋난다.
  function namePrefix(name) {
    const space = '[\\t\\n\\v\\f\\r\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000]'
    const chars = Array.from(String(name ?? '').replace(new RegExp(`^${space}+|${space}+$`, 'g'), ''))
    return chars.length >= 3 ? chars.slice(0, 3).join('') : ''
  }
  // 크기 없는 호기(name, 종류 kind: 'unit' 호기 · 'module' Main 설비 모듈)가 빌릴 크기 {from, w, h}. 같은 앞 3자리·같은 종류
  // 가운데 이번 편집에서 마지막으로 놓은 것(recent [{name, kind, w, h}] — 뒤가 나중), 없으면 편집본(저장본 + 저장 안 한 편집)에서
  // 설비명 자연 정렬이 가장 뒤인 것(saved[kind][앞 3자리] = {name, w, h}, 파이썬 `prefix_sizes`). 둘 다 없으면 null — 지금
  // 규칙(이 층 가운데 크기)으로 놓는다.
  function borrowedSize(name, kind, recent, saved) {
    const prefix = namePrefix(name)
    if (!prefix) return null
    const usable = (w, h) => Number.isFinite(w) && w > 0 && Number.isFinite(h) && h > 0
    for (let k = recent.length - 1; k >= 0; k -= 1) {
      const r = recent[k]
      if (r.kind === kind && namePrefix(r.name) === prefix && usable(r.w, r.h)) return { from: String(r.name), w: r.w, h: r.h }
    }
    const table = saved && Object.prototype.hasOwnProperty.call(saved, kind) ? saved[kind] : null
    const s = table && Object.prototype.hasOwnProperty.call(table, prefix) ? table[prefix] : null
    if (s && usable(Number(s.w), Number(s.h))) return { from: String(s.name), w: Number(s.w), h: Number(s.h) }
    return null
  }
  // 서랍 Shift 범위 — 칩 차례 order([{id, visible, ids}], 서랍 그대로)에서 기준 칩 anchor 부터 누른 칩 target 까지(양 끝 포함)
  // 지금 보이는 칩의 호기 id(묶음 칩은 한 칸 — 그 모듈 id 모두). 기준 칩이나 누른 칩이 목록에 없으면 null.
  function trayRangeIds(order, anchor, target) {
    const a = order.findIndex((chip) => chip.id === anchor)
    const b = order.findIndex((chip) => chip.id === target)
    if (a < 0 || b < 0) return null
    const [lo, hi] = a < b ? [a, b] : [b, a]
    return order.slice(lo, hi + 1).filter((chip) => chip.visible || chip.id === target).flatMap((chip) => chip.ids)
  }
  // 붙여넣기 이동량 {dx, dy} — 복사한 도면 요소들(원본 자리 [{x, y, w, h}])을 모양 그대로 옮긴다. at({x, y}, 데이터 좌표)이
  // 있으면 그 자리가 묶음의 왼쪽 아래(마우스 자리 — 부르는 쪽이 격자·정렬선을 맞춘 자리), 없으면 원본에서 offset 만큼 오른쪽·
  // 아래로 비킨다. 영역 canvas {w, h} 안으로 밀고 눈금(scale)에 맞춘다. 비켜 붙일 때 영역 끝에 막혀 한 축의 이동량이 0 이 되면
  // 그 축은 반대쪽(왼쪽·위)으로 같은 거리만큼 비킨다 — 영역 끝에 닿은 요소의 사본이 원본 자리에 그대로 쌓이지 않게. 두 축 모두
  // 움직일 수 없으면(영역을 가득 채운 묶음) {dx: 0, dy: 0} 이다. 묶음이 영역보다 크면 null.
  function pasteShift(marks, canvas, at, offset, scale) {
    if (!marks.length) return null
    const left = Math.min(...marks.map((m) => m.x))
    const bottom = Math.min(...marks.map((m) => m.y))
    const right = Math.max(...marks.map((m) => m.x + m.w))
    const top = Math.max(...marks.map((m) => m.y + m.h))
    if (right - left > canvas.w + 1e-9 || top - bottom > canvas.h + 1e-9) return null
    const tick = (v) => Math.round(v * scale) / scale + 0
    const fit = (v, lo, hi) => tick(Math.min(Math.max(v, lo), hi))
    if (at) return { dx: fit(at.x - left, -left, canvas.w - right), dy: fit(at.y - bottom, -bottom, canvas.h - top) }
    const away = (want, lo, hi) => {
      const v = fit(want, lo, hi)
      return v !== 0 ? v : fit(-want, lo, hi)
    }
    return { dx: away(offset, -left, canvas.w - right), dy: away(-offset, -bottom, canvas.h - top) }
  }
  // 새 층 블록 count 개의 연결 — 새 요소 넣기처럼 아직 블록이 가리키지 않는 층(taken 밖의 targets)을 차례로, 다 찼으면 첫 층.
  function freeLinks(count, taken, targets) {
    const used = new Set(taken)
    const out = []
    for (let k = 0; k < count; k += 1) {
      const link = targets.find((target) => !used.has(target)) || targets[0] || ''
      used.add(link)
      out.push(link)
    }
    return out
  }
  // </edit-tools>

  // 개편 1차 켬 깃발 갈래의 판정(순수 함수) — 같은 간격 붙임(views-35) · 두 호기 사이 거리(views-38) · 선택 창 줄(views-36). 켬
  // 깃발(`REACT_FLAGS`)이 꺼진 지금 앱 판에서는 부르지 않는다. `tests/test_space_editor_reform_js.py` 가 아래 두 표시 줄 사이를
  // 떼어 node 로 돌린다 — 바깥 이름을 쓰지 않는다.
  // <reform-tools>
  // 두 상자({x, y, w, h})가 axis 축과 다른 축에서 넓이로 겹치는가 — 가로(x) 간격이면 같은 줄(y 범위가 겹침), 세로(y)면 같은 칸.
  function sameLane(a, b, axis) {
    const e = 1e-6
    return axis === 'x' ? a.y < b.y + b.h - e && b.y < a.y + a.h - e : a.x < b.x + b.w - e && b.x < a.x + a.w - e
  }
  // 같은 간격 붙임 — 움직이는 상자 raw 를 axis 축(x 가로 · y 세로 — 데이터 Y 는 위로 간다)에서 옮겨 이웃 둘 사이와 같은 간격에
  // 서게 하는 이동량. 이웃은 같은 줄에 선 상자(boxes — 끄는 상자와 겹친 것은 뺌)이고, 짝(앞 p · 뒤 q)은 사이에 다른 상자가 끼지
  // 않은 것만 본다(이웃을 품은 영역은 낀 것이 아니다). 꼴 셋 —
  // 뒤로 이음(q 다음에 p·q 간격), 앞으로 이음(p 앞에 같은 간격), 사이(p 와 q 사이 한가운데 — 두 간격이 같게). 이은 자리와 이웃
  // 사이에도 다른 상자가 끼지 않아야 한다. tol 안에서 가장 가까운 것(같으면 먼저 본 것), 없으면 null. 결과 {d, gap, spans} —
  // d 는 이동량, gap 은 간격, spans 는 그 축 좌표의 두 간격 [{from, to, at}](앞 → 뒤, at 은 다른 축의 가운데 — 수치 자리).
  function evenGapSnap(raw, boxes, tol, axis) {
    const e = 1e-6
    const lo = (b) => (axis === 'x' ? b.x : b.y)
    const len = (b) => (axis === 'x' ? b.w : b.h)
    const hi = (b) => lo(b) + len(b)
    const cross = (a, b) => (axis === 'x'
      ? (Math.max(a.y, b.y) + Math.min(a.y + a.h, b.y + b.h)) / 2
      : (Math.max(a.x, b.x) + Math.min(a.x + a.w, b.x + b.w)) / 2)
    const meet = (a, b) => a.x < b.x + b.w - e && b.x < a.x + a.w - e && a.y < b.y + b.h - e && b.y < a.y + a.h - e
    // 끄는 상자와 넓이로 겹친 상자(그것을 품은 영역 등)는 이웃이 아니다.
    const lane = boxes.filter((b) => sameLane(raw, b, axis) && !meet(raw, b)).sort((a, b) => lo(a) - lo(b) || hi(a) - hi(b))
    // from ~ to 사이에 skip 밖의 상자가 걸치는가 — skip 과 넓이로 겹친 상자(이웃을 품은 영역 등)는 사이에 낀 것으로 치지 않는다.
    const clear = (from, to, skip) => !lane.some((o) => !skip.includes(o) && !skip.some((k) => meet(k, o))
      && lo(o) < to - e && hi(o) > from + e)
    const size = len(raw)
    let best = null
    const offer = (start, gap, spans) => {
      const d = start - lo(raw)
      if (!(gap > e) || Math.abs(d) > tol + e) return
      if (best === null || Math.abs(d) < Math.abs(best.d) - e) best = { d, gap, spans }
    }
    for (const p of lane) {
      for (const q of lane) {
        if (p === q || lo(q) < hi(p) - e || !clear(hi(p), lo(q), [p, q])) continue
        const gap = lo(q) - hi(p)
        const at = (start) => ({ ...raw, x: axis === 'x' ? start : raw.x, y: axis === 'x' ? raw.y : start })
        const after = hi(q) + gap
        if (clear(hi(q), after, [q])) {
          offer(after, gap, [{ from: hi(p), to: lo(q), at: cross(p, q) }, { from: hi(q), to: after, at: cross(q, at(after)) }])
        }
        const before = lo(p) - gap - size
        if (clear(before + size, lo(p), [p])) {
          offer(before, gap, [{ from: before + size, to: lo(p), at: cross(at(before), p) }, { from: hi(p), to: lo(q), at: cross(p, q) }])
        }
        const middle = (gap - size) / 2
        if (middle > e) {
          const start = hi(p) + middle
          offer(start, middle, [
            { from: hi(p), to: start, at: cross(p, at(start)) },
            { from: start + size, to: lo(q), at: cross(at(start), q) },
          ])
        }
      }
    }
    return best
  }
  // 두 호기 사이 거리(R18 칸 3 — 변 → 변): 고른 상자 a 에서 b 까지 가로(마주 보는 세로 변 사이)와 세로(마주 보는 가로 변 사이).
  // 그 축에서 둘이 겹치면(같은 열 · 같은 줄) 그 축은 뺀다 — 한 줄로 늘어선 둘이면 수 하나, 포개지면 빈 목록. [{axis, from, to,
  // at, value, ext}] — axis 'x' 는 가로 거리(from · to 는 x, 선은 a 의 가운데 y = at), 'y' 는 세로 거리(y, 선은 a 의 가운데
  // x). ext 는 b 쪽 변을 따라 선 끝까지 잇는 보조선 {pos, from, to}(pos 는 b 의 그 변, from · to 는 다른 축 — at 이 b 의 범위 안이면
  // null).
  function edgeGaps(a, b) {
    const out = []
    const ax = a.x + a.w / 2
    const ay = a.y + a.h / 2
    const near = (v, lo, hi) => Math.min(hi, Math.max(lo, v))
    if (b.x >= a.x + a.w || a.x >= b.x + b.w) {
      const right = b.x >= a.x + a.w
      const from = right ? a.x + a.w : b.x + b.w
      const to = right ? b.x : a.x
      const pos = right ? b.x : b.x + b.w
      const edge = near(ay, b.y, b.y + b.h)
      out.push({ axis: 'x', from, to, at: ay, value: to - from, ext: edge === ay ? null : { pos, from: ay, to: edge } })
    }
    if (b.y >= a.y + a.h || a.y >= b.y + b.h) {
      const up = b.y >= a.y + a.h
      const from = up ? a.y + a.h : b.y + b.h
      const to = up ? b.y : a.y
      const pos = up ? b.y : b.y + b.h
      const edge = near(ax, b.x, b.x + b.w)
      out.push({ axis: 'y', from, to, at: ax, value: to - from, ext: edge === ax ? null : { pos, from: ax, to: edge } })
    }
    return out
  }
  // 도면 단위 수 글 — 선택 칸 X · Y 와 같은 「칸」(소수 decimals 자리까지, 끝 0 은 뺌).
  function unitsText(value, decimals) {
    const scale = 10 ** decimals
    return String(Math.round(value * scale) / scale)
  }
  // 선택 창 줄 — 도면 위 것(items — 겹 tier 'below' · 'unit' · 'above', 겹 안은 그리는 차례 = 받은 차례)을 겹친 차례 위 → 아래로.
  // 위에 그린 것과 넓이로 겹치면 「가려짐」(covered). 이름은 호기 이름, 도면 요소는 종류 이름 + 이름(빈 이름이면 종류만).
  // [{id, text, covered}].
  function paneRows(items, kindNames) {
    const e = 1e-6
    const rank = { above: 2, unit: 1, below: 0 }
    const meet = (p, q) => p.x < q.x + q.w - e && q.x < p.x + p.w - e && p.y < q.y + q.h - e && q.y < p.y + p.h - e
    const order = items.map((item, k) => ({ item, k })).sort((a, b) => (rank[b.item.tier] ?? 0) - (rank[a.item.tier] ?? 0) || b.k - a.k)
    return order.map(({ item }, i) => {
      const label = String(item.label ?? '').trim()
      const text = item.tier === 'unit' ? label : [kindNames[item.kind] || item.kind, label].filter(Boolean).join(' ')
      return { id: item.id, text, covered: order.slice(0, i).some((above) => meet(above.item, item)) }
    })
  }
  // 선택 창 키 — 줄 수 count 에서 지금 줄 at(-1 = 없음)의 다음 자리. ↑ · ↓ 한 줄(끝에서 멈춤), Home · End 끝, 그 밖은 null.
  function paneStep(key, at, count) {
    if (!count) return null
    if (key === 'ArrowDown') return Math.min(count - 1, at + 1)
    if (key === 'ArrowUp') return Math.max(0, at < 0 ? 0 : at - 1)
    if (key === 'Home') return 0
    if (key === 'End') return count - 1
    return null
  }
  // </reform-tools>

  // ---------------------------------------------------------------- 영역 이름표·Main 설비명 자리(순수 함수)
  // 영역 이름표 정렬과 Main 설비 모듈 묶음 이름표 위치(2026-10-23 사용자 요청)의 자리 계산이다. `tests/test_space_editor_tools.py`
  // 가 아래 두 표시 줄 사이를 떼어 node 로 돌린다 — 바깥 이름을 쓰지 않는다.
  // <layout-look>
  // 영역 이름표 꼬리표의 왼쪽 x(영역 안 좌표) — 위 변의 왼쪽(처음 값)·가운데·오른쪽. 영역 폭 lw, 꼬리표 폭 tagW(영역보다
  // 넓으면 영역 폭으로 줄여 부른다).
  function zoneTagX(lw, tagW, align) {
    if (align === 'center') return (lw - tagW) / 2
    if (align === 'right') return lw - tagW
    return 0
  }
  // 호기에 덮인 영역 이름표를 세울 세로 비킴(도면 좌표 — 0 이 도면 위 끝, 아래가 +). 덮이지 않았으면 null(제자리 · 영역 겹이다).
  // 덮였으면 호기 위 겹에 세운다 — 위 변 위에 이름표 높이(box.h)만큼 자리가 있으면 -box.h(위 변 바로 바깥), 도면 위 끝이라
  // 자리가 없으면 0(제자리). box 는 {top, h}.
  function zoneTagLift(box, covered) {
    if (!box || !covered) return null
    return box.top - box.h >= -1e-9 ? -box.h : 0
  }
  // Main 설비명 글자 가운데 {x, y}(데이터 좌표, Y 는 위로) — 범위 r {x, y, w, h}, 위치 position, 글자 크기 fs·바깥 틈 gap(데이터
  // 단위), 영역 높이 canvasH. 가운데는 범위 정가운데(넷이면 모듈 꼭짓점이 만나는 자리), 위·아래는 범위 바깥에 테두리를
  // 띄워 붙인다 — 알약 바탕(높이 fs × 1.6)의 반만큼 더 비킨다. 바깥 알약이 영역 위·아래 끝을 넘으면(범위가 영역 끝에 닿은
  // 묶음 — 좁은 화면에서는 화면 밖으로 잘린다) 범위 안쪽 위·아래 띠로 뒤집는다. extra 는 바깥으로 더 자라는 알약 높이(반입 일정
  // 둘째 줄 — `arrivalPill` 의 fd × 1.25)다 — 두 줄 알약은 그 높이까지 영역 안에 들 때만 바깥에 선다.
  function groupNameSpot(r, position, fs, gap, canvasH, extra = 0) {
    const x = r.x + r.w / 2
    const half = fs * 0.8
    if (position === 'top') {
      const outside = r.y + r.h + gap + half
      return { x, y: outside + half + extra <= canvasH + 1e-9 ? outside : r.y + r.h - gap - half }
    }
    if (position === 'bottom') {
      const outside = r.y - gap - half
      return { x, y: outside - half - extra >= -1e-9 ? outside : r.y + gap + half }
    }
    return { x, y: r.y + r.h / 2 }
  }
  // Main 설비명 글자 크기(데이터 단위) — 화면 최대 maxSize px 에서 범위 폭(알약 여백 포함)에 맞춰 줄이고, 가운데면 범위 높이의
  // 0.16 배를 넘지 않게 한다(알약이 모듈 칸 이름표에 닿지 않게). em 은 글자 폭(em), upp 는 화면 px 당 데이터 단위. 화면
  // minSize px 아래로 줄면 그리지 않는다(null). 다만 가운데이고 모듈 칸 이름표가 하나도 서 있지 않은(bare) 묶음은 minSize 의
  // 알약이 범위 안에 들면 minSize 로 그린다 — 가릴 이름표가 없고, 묶음을 알아볼 글자가 하나는 남는다. tall 은 알약 높이 배수다
  // (반입 일정 둘째 줄 — 가운데 상한을 그만큼 낮춘다).
  function groupNameSize(r, position, em, maxSize, upp, minSize, bare, tall = 1) {
    const room = (r.w * 0.92) / (Math.max(em, 1) + 0.9)
    let fs = Math.min(maxSize * upp, room)
    if (position === 'center') fs = Math.min(fs, (r.h * 0.16) / tall)
    if (fs / upp >= minSize) return fs
    const least = minSize * upp
    if (position === 'center' && bare && least <= room && least * 1.6 * tall <= r.h) return least
    return null
  }
  // 보기 화면에서 Main 설비명을 세울 범위 — 기준일에 보이는 모듈 상자들(shown [{x, y, w, h}])의 바깥 상자. 일부 모듈만 보이는
  // 묶음(겹쳐 숨거나 빠진 모듈)은 이름이 숨은 모듈 자리 — 그 자리를 덮은 다른 설비 위 — 에 서지 않게 보이는 쪽으로 좁힌다.
  // 하나도 없으면 null.
  function shownRange(shown) {
    if (!shown.length) return null
    const x = Math.min(...shown.map((b) => b.x))
    const y = Math.min(...shown.map((b) => b.y))
    return { x, y, w: Math.max(...shown.map((b) => b.x + b.w)) - x, h: Math.max(...shown.map((b) => b.y + b.h)) - y }
  }
  // </layout-look>

  // ---------------------------------------------------------------- 겹친 순서(순수 함수)
  // 그리는 차례(2026-11-12 Space 요청 7 — 보드 7-2 ~ 7-5). 겹은 셋이다 — 호기 아래(영역·도형), 호기, 호기 위(글자·동선·발자국·베이·
  // 반입구·문·기둥, FAB 층 블록, 호기 위로 올린 영역·도형 `raised`). 겹 안 차례는 S.items 차례이고 그것이 곧 요소 저장 차례다(호기
  // 차례 · 올림은 설비 `0034` 층 순서 표). 선택 칸 「순서」 단추 넷 · 단축키 넷이 고른 것을 움직인다 — 호기는 호기 겹 안에서
  // 묶음째(설계 A (가)), 영역·도형은 호기 겹을 넘나들고(설계 C (가)), 그 밖의 위 겹 종류는 호기 아래로 내리지 않는다. FAB 에는 호기
  // 겹이 없어 겹 안만 돈다(설계 F (가) — `raisable` 이 없다). `tests/test_space_stack_order_js.py` 가 아래 두 표시 줄 사이를 떼어
  // node 로 돌린다 — 바깥 이름을 쓰지 않는다.
  // <stack-order>
  // 종류 → 겹(한 곳). 종류를 더하면 여기에도 더한다 — 없는 종류는 순서 밖이라 「순서」 줄이 서지 않는다. 아래 겹은 그리는 층
  // `onZoneLayer` 와 같다(시험이 맞댄다).
  const STACK_TIERS = {
    zone: 'below', shape: 'below',
    shutter: 'above', door: 'above', column: 'above', text: 'above', arrow: 'above', footprints: 'above', bay: 'above',
    block: 'above',
  }
  // 호기 겹을 넘어 호기 위로 올릴 수 있는 종류(파이썬 `floor_layout_stack.RAISABLE_KINDS`).
  const RAISABLE_KINDS = new Set(['zone', 'shape'])
  // 위 겹 맨 아래에서 더 내리지 못하는 까닭(밑에 호기 · 호기 아래 요소가 겹칠 때).
  const KEEP_ABOVE_REASON = '글자 · 동선 · 발자국 · 베이 · 반입구 · 문 · 기둥은 호기 아래로 내리지 않습니다'
  function tierOf(item) {
    if (item.kind === 'unit') return 'unit'
    const tier = STACK_TIERS[item.kind] || ''
    return tier === 'below' && item.raised ? 'above' : tier
  }
  // 두 상자({x, y, w, h}) — 또는 상자 묶음(`parts` — 모듈 묶음 · 호기 겹) — 가 넓이로 겹치나. 맞닿기만 하면 아니다.
  function stackMeet(a, b) {
    const e = 1e-6
    const meet = (p, q) => p.x < q.x + q.w - e && q.x < p.x + p.w - e && p.y < q.y + q.h - e && q.y < p.y + p.h - e
    return (a.parts || [a]).some((p) => (b.parts || [b]).some((q) => meet(p, q)))
  }
  // 한 겹(peers — 아래 → 위)에서 고른 것(chosen — id 모음)을 how 쪽으로 움직인 새 차례. 앞(front · fwd)은 위, 뒤(back · bwd)는
  // 아래다. 맨 앞 · 맨 뒤는 고른 것을 그 끝으로 모으되(고른 것끼리 차례는 그대로) 그 쪽에서 고른 것과 겹친 다른 것이 하나도
  // 없으면(이미 맨 앞 · 뒤로 보인다) 움직이지 않는다. 한 걸음은 그 쪽 끝의 고른 것부터, 그 쪽에서 겹친 다른 것 가운데 가장
  // 가까운 하나 너머로 간다(보드 7-3 — 목록 한 칸은 대개 화면에 아무 변화가 없다). 다른 고른 것은 넘지 않는다.
  function stackTier(peers, chosen, how) {
    const up = how === 'front' || how === 'fwd'
    const line = up ? peers.slice() : peers.slice().reverse()
    if (how === 'front' || how === 'back') {
      const covered = line.some((e, k) => chosen.has(e.id)
        && line.slice(k + 1).some((o) => !chosen.has(o.id) && stackMeet(e, o)))
      if (!covered) return peers
      const moved = [...line.filter((e) => !chosen.has(e.id)), ...line.filter((e) => chosen.has(e.id))]
      return up ? moved : moved.reverse()
    }
    for (let k = line.length - 1; k >= 0; k -= 1) {
      if (!chosen.has(line[k].id)) continue
      let j = k + 1
      while (j < line.length && !chosen.has(line[j].id) && !stackMeet(line[k], line[j])) j += 1
      if (j >= line.length || chosen.has(line[j].id)) continue
      const [item] = line.splice(k, 1)
      line.splice(j, 0, item)
    }
    return up ? line : line.reverse()
  }
  // 호기 겹(units — 아래 → 위)의 새 id 차례, 움직이지 않으면 null. 모듈 묶음(`group`)은 한 덩이로 움직이고(덩이 자리는 가장 아래
  // 모듈의 자리) 모듈 하나라도 고르면 그 덩이를 고른 것이다.
  function stackUnits(units, chosen, how) {
    const blocks = []
    const byKey = new Map()
    for (const unit of units) {
      const key = unit.group ? `g:${unit.group}` : `u:${unit.id}`
      let block = byKey.get(key)
      if (!block) {
        block = { id: key, parts: [], members: [] }
        byKey.set(key, block)
        blocks.push(block)
      }
      block.parts.push(unit)
      block.members.push(unit.id)
    }
    const picked = new Set(blocks.filter((b) => b.members.some((id) => chosen.has(id))).map((b) => b.id))
    const moved = stackTier(blocks, picked, how)
    if (moved.every((block, k) => block === blocks[k])) return null
    return moved.flatMap((block) => block.members)
  }
  // 도면 요소 겹 — 호기 아래(below) · 호기 겹 하나(호기 상자들) · 호기 위(above)를 한 줄로 본 새 {below, above}, 움직이지 않으면
  // null. 영역·도형(`raisable`)은 호기 겹을 넘나든다 — 아래 겹 맨 위에서 「앞으로」 면 호기 위 맨 아래(호기와 겹쳤을 때 — 겹치지
  // 않으면 다음 겹친 것 너머), 「맨 앞으로」 면 위 겹 맨 위, 「맨 뒤로」 면 아래 겹 맨 아래. 그 밖의 것은 제 겹 안에서만 돈다.
  // 올린 영역·도형은 그 쪽에 겹친 것이 없어도 「뒤로 · 맨 뒤로」 로 올림이 풀린다(`stuck`).
  function stackDeck(below, units, above, chosen, how, unitsMoved = false) {
    const bar = { id: '', bar: true, parts: units }
    const line = [...below, bar, ...above]
    const up = how === 'front' || how === 'fwd'
    const free = (e) => Boolean(e.raisable)
    const picked = (e) => !e.bar && chosen.has(e.id)
    const barAt = below.length
    // e 가 그 쪽으로 닿을 수 있는 것(가까운 차례) — 넘지 못하는 호기 겹에서 멈춘다.
    const reach = (e, k, toward) => {
      const side = toward ? line.slice(k + 1) : line.slice(0, k).reverse()
      const stop = free(e) ? -1 : side.indexOf(bar)
      return stop < 0 ? side : side.slice(0, stop)
    }
    const deal = (order) => {
      const at = order.indexOf(bar)
      return { below: order.slice(0, at), above: order.slice(at + 1) }
    }
    // 막혀 움직이지 않을 때 — 고른 것에 호기 위로 올린 영역·도형이 있으면 「뒤로 · 맨 뒤로」 가 올림을 푼다. 올림은 그림에 보이지
    // 않는 저장 상태라 그대로 두면 나중에 밑으로 온 호기를 덮는다(2026-11-13 확인 보드 1 (가) — 보드 7-3 「겹친 것이 없으면
    // 움직이지 않는다」 의 이 경우 하나만 예외). 「뒤로」 는 고른 올린 것만 호기 아래 겹 맨 위로, 「맨 뒤로」 는 고른 영역·도형을
    // 아래 겹 맨 아래로 모은다(고른 것끼리 차례 그대로). 그 밖의 고른 것(위 겹 요소)은 제자리다. 함께 고른 호기가 한 걸음 간
    // 「뒤로」 누름은 계획이 막힌 것이 아니라 올림을 남기고 다음 누름에 푼다(「맨 뒤로」 는 늘 함께 내린다).
    const stuck = () => {
      const lifted = line.filter((e, k) => picked(e) && free(e) && k > barAt)
      if (up || !lifted.length || (how === 'bwd' && unitsMoved)) return null
      const go = how === 'back' ? line.filter((e) => picked(e) && free(e)) : lifted
      const rest = line.filter((e) => !go.includes(e))
      const cut = how === 'back' ? 0 : rest.indexOf(bar)
      return deal([...rest.slice(0, cut), ...go, ...rest.slice(cut)])
    }
    let next
    if (how === 'front' || how === 'back') {
      const covered = line.some((e, k) => picked(e) && reach(e, k, up).some((o) => !picked(o) && stackMeet(e, o)))
      if (!covered) return stuck()
      const low = (e) => line.indexOf(e) < barAt
      const keep = line.filter((e) => !picked(e))
      const cut = keep.indexOf(bar)
      const go = line.filter(picked)
      if (up) {
        const top = go.filter((e) => free(e) || !low(e))
        next = [...keep.slice(0, cut), ...go.filter((e) => !free(e) && low(e)), bar, ...keep.slice(cut + 1), ...top]
      } else {
        const bottom = go.filter((e) => free(e) || low(e))
        next = [...bottom, ...keep.slice(0, cut), bar, ...go.filter((e) => !free(e) && !low(e)), ...keep.slice(cut + 1)]
      }
    } else {
      const seq = up ? line.slice() : line.slice().reverse()
      for (let k = seq.length - 1; k >= 0; k -= 1) {
        const e = seq[k]
        if (!picked(e)) continue
        const wall = (o) => picked(o) || (o.bar && !free(e))
        let j = k + 1
        while (j < seq.length && !wall(seq[j]) && !stackMeet(e, seq[j])) j += 1
        if (j >= seq.length || wall(seq[j])) continue
        seq.splice(k, 1)
        seq.splice(j, 0, e)
      }
      next = up ? seq : seq.reverse()
    }
    if (next.every((e, k) => e === line[k])) return stuck()
    return deal(next)
  }
  // entries — 지금 그리는 차례(아래 → 위, S.items 차례)의 [{id, tier, x, y, w, h, group?, raisable?}](tier '' 는 순서 밖). 고른 것을
  // 움직인 새 {ids(S.items 차례), raised(호기 위 겹의 영역·도형 id)} — 호기는 호기 자리끼리, 도면 요소는 요소 자리끼리 바꾸어 다른
  // 자리는 그대로다(겹을 넘은 것이 없으면 겹마다 제 자리끼리). 바뀐 것이 없으면 null(그 쪽 끝에 닿았다).
  function stackPlan(entries, chosen, how) {
    const ids = entries.map((e) => e.id)
    let changed = false
    const slotsOf = (test) => entries.flatMap((e, k) => (test(e) ? [k] : []))
    const put = (slots, list) => list.forEach((item, n) => {
      const id = typeof item === 'string' ? item : item.id
      if (ids[slots[n]] !== id) { ids[slots[n]] = id; changed = true }
    })
    const units = entries.filter((e) => e.tier === 'unit')
    let unitsMoved = false
    if (units.some((e) => chosen.has(e.id))) {
      const next = stackUnits(units, chosen, how)
      if (next) {
        put(slotsOf((e) => e.tier === 'unit'), next)
        unitsMoved = true
      }
    }
    const raised = entries.filter((e) => e.tier === 'above' && e.raisable).map((e) => e.id)
    let lifted = raised
    const below = entries.filter((e) => e.tier === 'below')
    const above = entries.filter((e) => e.tier === 'above')
    if ([...below, ...above].some((e) => chosen.has(e.id))) {
      const deck = stackDeck(below, units, above, chosen, how, unitsMoved)
      if (deck) {
        if (deck.below.length === below.length) {
          put(slotsOf((e) => e.tier === 'below'), deck.below)
          put(slotsOf((e) => e.tier === 'above'), deck.above)
        } else put(slotsOf((e) => e.tier === 'below' || e.tier === 'above'), [...deck.below, ...deck.above])
        lifted = deck.above.filter((e) => e.raisable).map((e) => e.id)
        if (lifted.length !== raised.length || lifted.some((id) => !raised.includes(id))) changed = true
      }
    }
    return changed ? { ids, raised: lifted } : null
  }
  // 고른 위 겹 요소(올릴 수 없는 종류) 밑에 호기나 호기 아래 영역·도형이 겹쳐 있나 — 「뒤로 · 맨 뒤로」 를 잠근 까닭이 「이미 맨
  // 뒤」 가 아니라 「호기 아래로 내리지 않음」 이다(설계 order.md ② 3).
  function stackPinned(entries, chosen) {
    const under = entries.filter((e) => e.tier === 'unit' || (e.tier === 'below' && e.raisable))
    return entries.some((e) => e.tier === 'above' && !e.raisable && chosen.has(e.id) && under.some((o) => stackMeet(e, o)))
  }
  // 순서 키(파워포인트 관례) — Ctrl+Shift+] 맨 앞으로 · Ctrl+] 앞으로 · Ctrl+[ 뒤로 · Ctrl+Shift+[ 맨 뒤로. 글쇠 자리 code
  // (BracketRight · BracketLeft)로 읽어 자판과 상관없고 Ctrl 만 본다(macOS ⌘[ · ⌘] 는 브라우저 앞 · 뒤). Alt 와 함께거나 IME 조합
  // 중이면 아니다. 순서 키면 'front' · 'fwd' · 'bwd' · 'back', 아니면 null.
  function orderKeyOf(event) {
    if (event.isComposing || !event.ctrlKey || event.altKey) return null
    if (event.code === 'BracketRight') return event.shiftKey ? 'front' : 'fwd'
    if (event.code === 'BracketLeft') return event.shiftKey ? 'back' : 'bwd'
    return null
  }
  // </stack-order>

  // ---------------------------------------------------------------- 배율에 따른 글자 크기(순수 함수)
  // 도면에 붙은 글자(요소 이름표·글자 요소·층 블록 글·호기 이름표 상한·Main 설비명·베이 글)는 배율을 따라 커지고 작아진다
  // (2026-11-03 사용자 요청 — 전체 보기에서 글자가 도면보다 커 보였다). 화면 글자 px = 기준 크기 × s, s = 도면 1칸당 화면 px
  // (ppu)을 TEXT_REF_PPU 로 나눈 값이고 위는 TEXT_SCALE_MAX 배까지다. TEXT_MIN_PX 아래면 숨긴다(지금 글자 요소 자동의 6px) — 호기
  // 이름표·Main 설비명은 UNIT_LABEL_MIN_PX(7px) 아래에서 숨는다.
  // 표지(필요 단축 배지·견주기 꼬리표)는 s 를 CALLOUT_SCALE 범위로 묶고 크기로는 숨기지 않는다. 손잡이·초점 테·「!」 같은 UI
  // 표지와 선 굵기는 화면 px 그대로다. `tests/test_space_mark_look_js.py` 가 아래 두 표시 줄 사이를 떼어 node 로 돌린다.
  // <text-scale>
  const TEXT_REF_PPU = 8
  const TEXT_SCALE_MAX = 2
  const TEXT_MIN_PX = 6
  const CALLOUT_SCALE = [0.75, 1.25]
  // ppu(화면 px / 도면 1칸)에서 글자 배율 s. 재지 못한 값(0·숫자 아님)이면 1 이다.
  function textScale(ppu) {
    if (!(ppu > 0) || !Number.isFinite(ppu)) return 1
    return Math.min(ppu / TEXT_REF_PPU, TEXT_SCALE_MAX)
  }
  // 표지 배율 — s 를 CALLOUT_SCALE 안으로.
  function calloutScale(s) {
    return Math.min(Math.max(s, CALLOUT_SCALE[0]), CALLOUT_SCALE[1])
  }
  // 기준 크기 base(화면 px)의 글자가 배율 s 에서 서는가 — {px, shown}.
  function scaledText(base, s) {
    const px = base * s
    return { px, shown: px >= TEXT_MIN_PX }
  }
  // </text-scale>

  // ---------------------------------------------------------------- 동선·베이 화살표·도형 모양 값(순수 함수)
  // 요소 모양 값(look — 2026-11-03 사용자 요청)의 받는 키·처음 값은 파이썬 `services/floor_layout_mark.LOOK_KEYS`·
  // `LOOK_DEFAULTS` 와 같다(처음 값인 키는 빼고, 정규 글은 키 차례 JSON — node 시험이 파이썬과 대조한다). 머리 크기는 엑셀의
  // 3×3(「너비·길이」 두 글자, 각 S·M·L)이고 동선의 MM 이 지금 그림이다. 도형(shape)은 프리셋 키 look.shape 하나로 아홉 꼴을
  // 가르고 모양 조절 값 look.adj 의 처음 값은 프리셋마다 다르다(`SHAPE_PRESETS` — 파이썬 `SHAPE_ADJUST`). 그리기는 돌리기 전
  // 제자리 좌표(lw×lh, y 아래로)다. 발자국(footprints)은 발 모양 look.foot · 걸음 간격 look.gap · 선 색 · 뒤집기를 갖는다(파이썬
  // `FOOT_SHAPES`·`FOOT_GAPS` — 그리기는 아래 발자국 경로 구획). `tests/test_space_mark_look_js.py`·`tests/test_space_shape_js.py` 가
  // 아래 두 표시 줄 사이를 떼어 node 로 돌린다 — 바깥 이름을 쓰지 않는다.
  // <mark-look>
  const LOOK_KEYS = {
    arrow: ['head', 'line', 'lineWidth', 'lineStyle'],
    footprints: ['foot', 'gap', 'line', 'flip'],
    bay: ['head', 'line', 'lineWidth', 'lineStyle', 'flip'],
    shape: ['shape', 'adj', 'fillAlpha', 'line', 'lineWidth', 'lineStyle', 'flip'],
    shutter: ['link'],
    door: ['link'],
  }
  const LOOK_DEFAULTS = {
    arrow: { head: 'MM', line: 'accent', lineStyle: 'dashed' },
    footprints: { foot: 'sole', gap: 'normal', line: 'accent', flip: false },
    bay: { head: 'MM', line: 'ink', lineWidth: 2, lineStyle: 'solid', flip: false },
    shape: { shape: 'rect', fillAlpha: 20, line: 'auto', lineWidth: 1.5, lineStyle: 'solid', flip: false },
    shutter: { link: '' },
    door: { link: '' },
  }
  const HEAD_SIZES = ['S', 'M', 'L']
  const ARROW_HEADS = HEAD_SIZES.flatMap((w) => HEAD_SIZES.map((l) => w + l))
  const LINE_COLORS = ['accent', 'ink', 'blue', 'rose', 'green', 'violet', 'sky', 'gray']
  const LINE_WIDTHS = [0.75, 1, 1.5, 2, 3, 4.5, 6]
  const LINE_STYLES = ['solid', 'dashed', 'dotted']
  // 발자국 발 모양 여섯(처음 밑창)과 걸음 간격 셋(처음 보통) — 파이썬 `FOOT_SHAPES`·`FOOT_GAPS`.
  const FOOT_SHAPE_KEYS = ['sole', 'toes', 'dots', 'cat', 'bird', 'heel']
  const FOOT_GAP_KEYS = ['narrow', 'normal', 'wide']
  // 도형 프리셋 아홉(2026-11-03 사용자 요청 — 엑셀 도형처럼). adj 는 모양 조절 값마다 [하한, 상한, 처음 값](0.01 단위 비율 —
  // 파이썬 `SHAPE_ADJUST`), base 는 그 값이 무엇의 비율인가(파이썬 `SHAPE_ADJUST_BASE`), words 는 그 값의 이름(선택 칸·손잡이
  // 풍선), size 는 넣을 때의 크기, turn 은 돌리기·뒤집기에 뜻이 있는 꼴인가(대칭 꼴은 그 단추가 숨는다). 두께·둥글기·머리 길이는
  // 엑셀처럼 **짧은 변**(min(폭, 높이)) 기준이다(2026-11-04 Space 결정 보드 답 — 한쪽 팔만 늘이기) — base 'min' 은 상한이 그대로,
  // 'min-w'·'min-h' 는 상한이 그 축(폭·높이) 길이까지다(엑셀처럼 — 넓은 ㄴ자의 굵은 세로 팔 · 긴 블록 화살표의 긴 머리. 저장 상한은
  // 상한 × `SHAPE_STRETCH_MAX`, 그릴 때 상자의 상한으로 묶는다 — `fitAdj`). 손잡이·칸으로 비율 없이 크기를 바꾸면 그린 두께를 지킨다
  // (`resizedAdj` — 짧은 쪽 팔을 늘여도 두 팔 두께 그대로). 'w' 는 폭(삼각형 꼭짓점 자리), 'h' 는 높이(블록 화살표 몸통 — 머리
  // 너비에 대한 두께) 기준이다.
  const SHAPE_PRESETS = {
    rect: { name: '사각형', size: [8, 6], adj: [[0, 1, 0]], base: ['min'], words: ['모서리 둥글기'], turn: false },
    ellipse: { name: '원', size: [6, 6], adj: [], base: [], words: [], turn: false },
    lbox: { name: 'ㄴ자 박스', size: [8, 8], adj: [[0.05, 0.95, 0.35], [0.05, 0.95, 0.35]], base: ['min-w', 'min-h'], words: ['세로 팔 두께', '가로 팔 두께'], turn: true },
    cbox: { name: 'ㄷ자 박스', size: [8, 8], adj: [[0.05, 0.95, 0.3], [0.05, 0.49, 0.3]], base: ['min-w', 'min-h'], words: ['등 두께', '팔 두께'], turn: true },
    frame: { name: '테', size: [10, 8], adj: [[0.02, 0.49, 0.12]], base: ['min'], words: ['테 두께'], turn: false },
    triangle: { name: '삼각형', size: [8, 7], adj: [[0, 1, 0.5]], base: ['w'], words: ['꼭짓점 자리'], turn: true },
    diamond: { name: '마름모', size: [8, 8], adj: [], base: [], words: [], turn: false },
    cross: { name: '십자', size: [8, 8], adj: [[0.05, 0.95, 0.34]], base: ['min'], words: ['팔 두께'], turn: false },
    arrowblock: { name: '블록 화살표', size: [10, 5], adj: [[0.05, 1, 0.5], [0.05, 0.95, 0.7]], base: ['h', 'min-w'], words: ['몸통 두께', '머리 길이'], turn: true },
  }
  const SHAPE_KEYS = Object.keys(SHAPE_PRESETS)
  // 'min-w'·'min-h' 모양 조절 값의 저장 상한 배수 — 상한 × 100(긴 변이 짧은 변의 100배인 상자의 축 길이)까지 받는다(파이썬
  // `SHAPE_STRETCH_MAX`). 그릴 때는 그 상자의 상한(`adjCap`)으로 묶는다.
  const SHAPE_STRETCH_MAX = 100
  // 프리셋 preset 의 모양 조절 값 k 가 상한이 축 길이까지 느는 값('min-w'·'min-h')인가.
  function adjStretches(preset, k) {
    const base = (SHAPE_PRESETS[presetOf(preset)].base || [])[k]
    return base === 'min-w' || base === 'min-h'
  }
  // 도형 채우기 색(요소 color — 영역 색 여섯 + ink 진하게 + surface 바탕)과 선 색(auto 채우기 색을 따름 · none 선 없음 · ink · 영역 색
  // 여섯). 파이썬 `SHAPE_FILL_KEYS`·`SHAPE_LINE_KEYS`.
  const SHAPE_FILLS = ['blue', 'rose', 'green', 'violet', 'sky', 'gray', 'ink', 'surface']
  const SHAPE_LINES = ['auto', 'none', 'ink', 'blue', 'rose', 'green', 'violet', 'sky', 'gray']
  const FILL_ALPHA_STEP = 5
  // 머리 너비·길이(동선 × 상자 높이 lh · 베이 × 팔 사이 lh/2)와 동선 머리 길이의 상한(× 상자 폭 lw).
  const HEAD_W = { S: 0.45, M: 0.7, L: 1.0 }
  const HEAD_L = { S: 0.7, M: 1.1, L: 1.6 }
  const HEAD_CAP = { S: 0.25, M: 0.35, L: 0.45 }
  const BAY_NUMBER_MAX = 10
  // 문 · 반입구의 연결 층(look.link — 3D 보기에서 들어서면 옮겨 가는 층, 파이썬 `link_name`) — 앞뒤 공백을 떼고 「-」 · 빈칸 거듭을 빈칸
  // 하나로 맞춘 「<동> <층>」 꼴(LINK_NAME_MAX 자까지)이고, 아니면 ''(연결 없음). 층 목록과 견주지 않는다.
  const LINK_NAME_MAX = 24
  function linkName(value) {
    if (typeof value !== 'string') return ''
    const text = value.replace(/[\s-]+/g, ' ').trim()
    return text.length <= LINK_NAME_MAX && /^[0-9A-Za-z가-힣]+ [0-9A-Za-z가-힣]+$/.test(text) ? text : ''
  }
  // 모양 값 하나가 그 종류(kind)의 그 키의 값인가. 도형의 선 색은 auto·none 이 있고 강조색이 없다.
  function lookAllowed(key, value, kind) {
    if (key === 'head') return ARROW_HEADS.includes(value)
    if (key === 'line') return (kind === 'shape' ? SHAPE_LINES : LINE_COLORS).includes(value)
    if (key === 'lineWidth') return typeof value === 'number' && LINE_WIDTHS.includes(value)
    if (key === 'lineStyle') return LINE_STYLES.includes(value)
    if (key === 'flip') return typeof value === 'boolean'
    if (key === 'shape') return SHAPE_KEYS.includes(value)
    if (key === 'foot') return FOOT_SHAPE_KEYS.includes(value)
    if (key === 'gap') return FOOT_GAP_KEYS.includes(value)
    if (key === 'fillAlpha') return Number.isInteger(value) && value >= 0 && value <= 100 && value % FILL_ALPHA_STEP === 0
    if (key === 'link') return typeof value === 'string' && value !== '' && linkName(value) === value
    return false
  }
  // 도형 프리셋 키 — 모르는 값이면 사각형.
  function presetOf(value) {
    return SHAPE_KEYS.includes(value) ? value : 'rect'
  }
  // 도형 모양 조절 값 — 프리셋 preset 의 개수·저장 범위(하한 ~ 상한, 'min-w'·'min-h' 는 상한 × `SHAPE_STRETCH_MAX`) 안의 숫자
  // 목록이면 0.01 단위로 맞춘 것, 아니면 null.
  function adjOf(raw, preset) {
    const spec = SHAPE_PRESETS[presetOf(preset)].adj
    if (!Array.isArray(raw) || raw.length !== spec.length) return null
    const out = []
    for (let k = 0; k < spec.length; k += 1) {
      const value = raw[k]
      if (typeof value !== 'number' || !Number.isFinite(value)) return null
      const rounded = Math.round(value * 100) / 100
      const top = spec[k][1] * (adjStretches(preset, k) ? SHAPE_STRETCH_MAX : 1)
      if (rounded < spec[k][0] - 1e-9 || rounded > top + 1e-9) return null
      out.push(rounded)
    }
    return out
  }
  // 받은 모양 값을 그 종류의 정규 꼴로 — 받는 키의 맞는 값 가운데 처음 값이 아닌 것만 남긴다(모르는 키·틀린 값은 뺀다 —
  // 파이썬은 거부하지만 편집기는 그릴 수 있는 것만 쥔다). 모양 값이 없는 종류는 빈 값이다. 도형의 모양 조절 값은 프리셋(없으면
  // 사각형)의 개수·범위에 맞을 때만, 그 프리셋의 처음 값과 모두 같으면 뺀다.
  function cleanLook(raw, kind) {
    const keys = LOOK_KEYS[kind]
    const out = {}
    if (!keys || !raw || typeof raw !== 'object' || Array.isArray(raw)) return out
    const defaults = LOOK_DEFAULTS[kind]
    const preset = presetOf(raw.shape)
    for (const key of keys) {
      // 연결 층은 층 이름 꼴로 맞춘 뒤 본다(「C1-2F」 → 「C1 2F」 — 파이썬과 같은 정규 글).
      const value = key === 'link' && typeof raw[key] === 'string' ? linkName(raw[key]) : raw[key]
      if (value === undefined || value === null) continue
      if (key === 'adj') {
        const adj = adjOf(value, preset)
        if (adj && adj.some((v, k) => Math.abs(v - SHAPE_PRESETS[preset].adj[k][2]) > 1e-9)) out.adj = adj
        continue
      }
      if (!lookAllowed(key, value, kind)) continue
      if (key in defaults && defaults[key] === value) continue
      out[key] = value
    }
    return out
  }
  // 모양 값 고치기 — patch 의 null 은 그 키를 처음 값으로(뺌), 나머지는 덮어쓴다. 결과는 `cleanLook` 을 거친 새 객체다
  // (도형 바꾸기 `{ shape, adj: null }` 는 프리셋만 바꾸고 모양 조절은 새 프리셋의 처음 값 — 채우기·선·뒤집기는 그대로).
  function patchLook(look, patch, kind) {
    const merged = { ...(look || {}) }
    for (const [key, value] of Object.entries(patch || {})) {
      if (value === null) delete merged[key]
      else merged[key] = value
    }
    return cleanLook(merged, kind)
  }
  // 그릴 도형 프리셋과 모양 조절 값(고른 값, 없으면 그 프리셋의 처음 값).
  function shapeOf(look) {
    return presetOf(look ? look.shape : undefined)
  }
  function shapeAdj(look) {
    const preset = shapeOf(look)
    return adjOf(look ? look.adj : undefined, preset) || SHAPE_PRESETS[preset].adj.map((spec) => spec[2])
  }
  // 도형 채우기 색 키 — 모르는 값이면 파랑(파이썬 `shape_fill` 의 처음 값).
  function shapeFillOf(color) {
    return SHAPE_FILLS.includes(color) ? color : 'blue'
  }
  // 정규 글(키 차례 JSON) — 바뀜 판정·견주기에 쓴다. 파이썬 `json.dumps(sort_keys=True, separators=(",", ":"))` 와 같다.
  function lookText(look) {
    const keys = Object.keys(look || {}).sort()
    return keys.length ? JSON.stringify(Object.fromEntries(keys.map((key) => [key, look[key]]))) : ''
  }
  // 그릴 값 — 고른 값, 없으면 처음 값(처음 값이 없는 키는 undefined).
  function lookValue(look, kind, key) {
    const value = look ? look[key] : undefined
    if (value !== undefined) return value
    return (LOOK_DEFAULTS[kind] || {})[key]
  }
  // 머리 크기 두 글자 → {w, l}. 틀린 값은 MM.
  function headParts(head) {
    const text = ARROW_HEADS.includes(head) ? head : 'MM'
    return { w: text[0], l: text[1] }
  }
  // 동선(곧은 화살표, 0° 는 왼쪽 → 오른쪽) — 몸통 선 {x1, y1, x2, y2}, 머리 세 점, 머리 길이 hl. MM 이 지금 그림이다(머리 길이
  // min(lh × 1.1, lw × 0.35), 머리 y = lh × 0.15 … lh × 0.85, 몸통 끝 = lw − 머리 길이 × 0.9).
  function arrowShape(lw, lh, head) {
    const { w, l } = headParts(head)
    const hw = HEAD_W[w] * lh
    const hl = Math.min(HEAD_L[l] * lh, HEAD_CAP[l] * lw)
    return {
      shaft: { x1: lh * 0.3, y1: lh / 2, x2: lw - hl * 0.9, y2: lh / 2 },
      head: [[lw - hl, lh / 2 - hw / 2], [lw, lh / 2], [lw - hl, lh / 2 + hw / 2]],
      hl,
    }
  }
  // 베이(U자, 0° = ⊃ — 굽은 곳 오른쪽, 두 팔이 왼쪽으로 열림). 팔은 y = lh/4 · 3lh/4, 굽은 곳 반지름 rx = min(lh/4, lw/2)·ry = lh/4,
  // 머리는 아래 팔 왼쪽 끝에서 왼쪽을 향한다 — 너비 HEAD_W × lh/2, 길이 min(HEAD_L × lh/2, (lw − rx) × 0.45). 선 경로 d, 머리 세 점,
  // 가운데 글 자리(두 팔 사이 — 머리를 비킨 틈의 가운데)와 틈의 폭·높이(gapW·gapH)를 낸다.
  function bayShape(lw, lh, head) {
    const { w, l } = headParts(head)
    const rx = Math.min(lh / 4, lw / 2)
    const ry = lh / 4
    const top = lh / 4
    const bottom = (3 * lh) / 4
    const bend = lw - rx
    const hw = HEAD_W[w] * (lh / 2)
    const hl = Math.max(0, Math.min(HEAD_L[l] * (lh / 2), bend * 0.45))
    return {
      d: `M 0 ${top} H ${bend} A ${rx} ${ry} 0 0 1 ${bend} ${bottom} H ${hl}`,
      head: [[hl, bottom - hw / 2], [0, bottom], [hl, bottom + hw / 2]],
      text: { x: (hl + bend) / 2, y: lh / 2 },
      gapW: Math.max(0, bend - hl),
      gapH: lh / 2,
      hl,
    }
  }
  // 제자리 좌표의 점 (x, y) 가 화면(SVG — y 아래로)에서 상자 가운데로부터 어디인가 — 좌우 뒤집기(flip, 가운데 축)를 먼저, 그다음
  // 가운데를 축으로 rot° 돌림. 그리는 쪽의 `translate(c) rotate(rot) scale(flip) translate(−l/2)` 과 같다.
  function placeLocal(x, y, lw, lh, rot, flip) {
    let dx = x - lw / 2
    const dy = y - lh / 2
    if (flip) dx = -dx
    const r = (((rot || 0) % 360) + 360) % 360
    if (r === 90) return { x: -dy, y: dx }
    if (r === 180) return { x: -dx, y: -dy }
    if (r === 270) return { x: dy, y: -dx }
    return { x: dx, y: dy }
  }
  // 베이 가운데 글 자동 크기(도면 단위) — 틈에 맞춘다. 0°·180° 는 틈이 화면에서 가로, 90°·270° 는 세로로 선다(글자는 늘 가로).
  function bayAutoSize(shape, rot, em) {
    const width = Math.max(em, 1)
    if ((rot || 0) % 180) return Math.min(shape.gapW * 0.75, (shape.gapH * 0.9) / width)
    return Math.min(shape.gapH * 0.75, (shape.gapW * 0.9) / width)
  }
  // 베이 번호 — 앞의 B·b 와 그 뒤 빈칸을 모두 떼고(「BB80」 도 「80」 — 다시 거쳐도 같은 값) BAY_NUMBER_MAX 자까지(파이썬
  // `bay_label` 과 같다 — 넘으면 파이썬은 거부, 편집기는 자른다).
  function bayNumber(text) {
    return String(text ?? '').trim().replace(/^(?:[Bb]\s*)+/, '').slice(0, BAY_NUMBER_MAX)
  }
  // 선 모양 → 점선 무늬(화면 px 굵기 w 기준). 실선은 빈 글.
  function lineDash(style, w) {
    if (style === 'dashed') return `${w * 3} ${w * 2}`
    if (style === 'dotted') return `0.01 ${w * 2}`
    return ''
  }
  // </mark-look>

  // ---------------------------------------------------------------- 도형 경로·모양 조절 손잡이(순수 함수)
  // 도형 아홉 프리셋의 그리기 경로(돌리기 전 제자리 lw×lh, y 아래로)와 노란 모양 조절 손잡이(엑셀처럼 — 2026-11-03 사용자 요청)의
  // 자리·값 되돌림, Shift 모서리 끌기의 가로세로 비율 유지다. 손잡이 자리 → 값(`handleValue`)은 자리(`shapeHandles`)의 거꾸로라
  // 손잡이를 놓은 자리에서 같은 값이 나온다(돌림·뒤집기는 `placeLocal`·`unplaceLocal` 로 오간다). `tests/test_space_shape_js.py`
  // 가 `// <mark-look>` 과 함께 아래 두 표시 줄 사이를 떼어 node 로 돌린다 — 바깥 이름을 쓰지 않는다.
  // <shape-geometry>
  const shapeNum = (v) => Math.round(v * 1e4) / 1e4 + 0
  const polyPath = (pts) => `M ${pts.map(([x, y]) => `${shapeNum(x)} ${shapeNum(y)}`).join(' L ')} Z`
  // 프리셋 key 의 모양 조절 값 k 가 이 상자(lw×lh)에서 가질 수 있는 상한 — 'min-w'·'min-h' 는 그 축 길이까지(상한 × 축 ÷ 짧은 변,
  // 저장 상한 안 — ㄴ자 세로 팔은 폭의 0.95 까지), 나머지는 프리셋 상한이다. 늘 프리셋 상한 이상이다.
  function adjCap(key, k, lw, lh) {
    const preset = SHAPE_PRESETS[key]
    const spec = preset ? preset.adj[k] : null
    if (!spec) return 0
    const base = (preset.base || [])[k]
    const least = Math.min(lw, lh)
    if ((base !== 'min-w' && base !== 'min-h') || !(least > 0)) return spec[1]
    return Math.min((spec[1] * (base === 'min-w' ? lw : lh)) / least, spec[1] * SHAPE_STRETCH_MAX)
  }
  // `adjCap` 을 0.01 단위로 내림(손잡이·칸이 쓰는 값이 상한을 넘지 않게).
  const adjTop = (key, k, lw, lh) => Math.floor(adjCap(key, k, lw, lh) * 100 + 1e-9) / 100
  // 그릴 모양 조절 값 — 값마다 하한 ~ 이 상자의 상한으로 묶는다(엑셀처럼 저장 값은 그대로 두고 그릴 때만 — 칸으로 상자를 좁혀
  // 상한이 줄어도 늘 상자 안이다). 빠지거나 틀린 값은 처음 값이다.
  function fitAdj(key, adj, lw, lh) {
    const spec = (SHAPE_PRESETS[key] || {}).adj || []
    const raw = Array.isArray(adj) ? adj : []
    return spec.map((s, k) => {
      const value = typeof raw[k] === 'number' && Number.isFinite(raw[k]) ? raw[k] : s[2]
      return Math.min(Math.max(value, s[0]), adjCap(key, k, lw, lh))
    })
  }
  // 프리셋 key 의 경로 {d, rule, pts} — rule 은 채우기 규칙(테만 evenodd — 가운데가 빈다), pts 는 꼭짓점·호 끝점(시험이 상자 안인지
  // 본다). 두께·자리는 모양 조절 값 adj(`fitAdj` 로 묶은 것)에서 낸다(min = min(lw, lh) — 짧은 변) — 사각형 모서리 반지름
  // r = a·min/2, ㄴ자 세로 팔 a1·min·가로 팔 a2·min, ㄷ자 등 a1·min·위아래 팔 a2·min, 테 a·min, 삼각형 꼭짓점 x = a·lw, 십자 팔
  // a·min, 블록 화살표 몸통 a1·lh·머리 길이 a2·min. 상한(`adjCap` — 짧은 변 또는 그 축의 0.95 · 0.49)으로 묶어 늘 상자 안이다.
  function shapePath(key, lw, lh, adj) {
    const a = fitAdj(key, adj, lw, lh)
    const least = Math.min(lw, lh)
    if (key === 'ellipse') {
      const rx = lw / 2
      const ry = lh / 2
      return {
        d: `M 0 ${shapeNum(ry)} A ${shapeNum(rx)} ${shapeNum(ry)} 0 1 0 ${shapeNum(lw)} ${shapeNum(ry)} A ${shapeNum(rx)} ${shapeNum(ry)} 0 1 0 0 ${shapeNum(ry)} Z`,
        rule: 'nonzero',
        pts: [[0, ry], [lw, ry], [rx, 0], [rx, lh]],
      }
    }
    if (key === 'lbox') {
      const t1 = a[0] * least
      const t2 = a[1] * least
      const pts = [[0, 0], [t1, 0], [t1, lh - t2], [lw, lh - t2], [lw, lh], [0, lh]]
      return { d: polyPath(pts), rule: 'nonzero', pts }
    }
    if (key === 'cbox') {
      const t1 = a[0] * least
      const t2 = a[1] * least
      const pts = [[0, 0], [lw, 0], [lw, t2], [t1, t2], [t1, lh - t2], [lw, lh - t2], [lw, lh], [0, lh]]
      return { d: polyPath(pts), rule: 'nonzero', pts }
    }
    if (key === 'frame') {
      const t = a[0] * least
      const outer = [[0, 0], [lw, 0], [lw, lh], [0, lh]]
      const inner = [[t, t], [t, lh - t], [lw - t, lh - t], [lw - t, t]]
      return { d: `${polyPath(outer)} ${polyPath(inner)}`, rule: 'evenodd', pts: [...outer, ...inner] }
    }
    if (key === 'triangle') {
      const pts = [[a[0] * lw, 0], [lw, lh], [0, lh]]
      return { d: polyPath(pts), rule: 'nonzero', pts }
    }
    if (key === 'diamond') {
      const pts = [[lw / 2, 0], [lw, lh / 2], [lw / 2, lh], [0, lh / 2]]
      return { d: polyPath(pts), rule: 'nonzero', pts }
    }
    if (key === 'cross') {
      const t = a[0] * least
      const x0 = (lw - t) / 2
      const x1 = (lw + t) / 2
      const y0 = (lh - t) / 2
      const y1 = (lh + t) / 2
      const pts = [[x0, 0], [x1, 0], [x1, y0], [lw, y0], [lw, y1], [x1, y1], [x1, lh], [x0, lh], [x0, y1], [0, y1], [0, y0], [x0, y0]]
      return { d: polyPath(pts), rule: 'nonzero', pts }
    }
    if (key === 'arrowblock') {
      const body = a[0] * lh
      const hl = a[1] * least
      const pts = [[0, (lh - body) / 2], [lw - hl, (lh - body) / 2], [lw - hl, 0], [lw, lh / 2], [lw - hl, lh], [lw - hl, (lh + body) / 2], [0, (lh + body) / 2]]
      return { d: polyPath(pts), rule: 'nonzero', pts }
    }
    // 사각형(처음 값·모르는 키) — 둥글기가 있으면 네 귀를 반지름 r 의 호로.
    const r = Math.max(0, Math.min((a[0] || 0) * least / 2, least / 2))
    if (r <= 1e-9) {
      const pts = [[0, 0], [lw, 0], [lw, lh], [0, lh]]
      return { d: polyPath(pts), rule: 'nonzero', pts }
    }
    const n = shapeNum
    const arc = (x, y) => `A ${n(r)} ${n(r)} 0 0 1 ${n(x)} ${n(y)}`
    return {
      d: `M ${n(r)} 0 H ${n(lw - r)} ${arc(lw, r)} V ${n(lh - r)} ${arc(lw - r, lh)} H ${n(r)} ${arc(0, lh - r)} V ${n(r)} ${arc(r, 0)} Z`,
      rule: 'nonzero',
      pts: [[r, 0], [lw - r, 0], [lw, r], [lw, lh - r], [lw - r, lh], [r, lh], [0, lh - r], [0, r]],
      r,
    }
  }
  // 프리셋 key 의 노란 손잡이 [{x, y, axis, index}](제자리 좌표). axis 는 손잡이가 값을 읽는 축('x' 가로 · 'y' 세로).
  function shapeHandles(key, lw, lh, adj) {
    const a = fitAdj(key, adj, lw, lh)
    const least = Math.min(lw, lh)
    if (key === 'rect') return [{ x: (a[0] || 0) * least / 2, y: 0, axis: 'x', index: 0 }]
    if (key === 'lbox') return [{ x: a[0] * least, y: 0, axis: 'x', index: 0 }, { x: lw, y: lh - a[1] * least, axis: 'y', index: 1 }]
    if (key === 'cbox') return [{ x: a[0] * least, y: lh / 2, axis: 'x', index: 0 }, { x: lw, y: a[1] * least, axis: 'y', index: 1 }]
    if (key === 'frame') return [{ x: a[0] * least, y: a[0] * least, axis: 'y', index: 0 }]
    if (key === 'triangle') return [{ x: a[0] * lw, y: 0, axis: 'x', index: 0 }]
    if (key === 'cross') {
      const t = a[0] * least
      return [{ x: (lw + t) / 2, y: (lh - t) / 4, axis: 'x', index: 0 }]
    }
    if (key === 'arrowblock') {
      const body = a[0] * lh
      const hl = a[1] * least
      return [{ x: (lw - hl) / 2, y: (lh - body) / 2, axis: 'y', index: 0 }, { x: lw - hl, y: 0, axis: 'x', index: 1 }]
    }
    return []
  }
  // 손잡이 index 를 제자리 점 (x, y) 에 놓았을 때의 모양 조절 값 — 그 축만 읽어 하한 ~ 이 상자의 상한(`adjTop`)으로 묶고 0.01
  // 단위로 맞춘다. 손잡이가 없는 프리셋·번호면 null.
  function handleValue(key, index, x, y, lw, lh) {
    const spec = (SHAPE_PRESETS[key] || {}).adj || []
    if (!spec[index]) return null
    const least = Math.min(lw, lh)
    const ratio = (num, den) => (den > 0 ? num / den : spec[index][2])
    let v = spec[index][2]
    if (key === 'rect') v = ratio(x, least / 2)
    else if (key === 'lbox') v = index === 0 ? ratio(x, least) : ratio(lh - y, least)
    else if (key === 'cbox') v = index === 0 ? ratio(x, least) : ratio(y, least)
    else if (key === 'frame') v = ratio(y, least)
    else if (key === 'triangle') v = ratio(x, lw)
    else if (key === 'cross') v = ratio(2 * x - lw, least)
    else if (key === 'arrowblock') v = index === 0 ? ratio(lh - 2 * y, lh) : ratio(lw - x, least)
    if (!Number.isFinite(v)) v = spec[index][2]
    return Math.min(Math.max(Math.round(v * 100) / 100, spec[index][0]), adjTop(key, index, lw, lh))
  }
  // 비율 없이 크기를 바꾼 도형(제자리 lw0×lh0 → lw1×lh1)의 모양 조절 값 — 짧은 변 기준 값('min'·'min-w'·'min-h')은 그린 두께
  // (옛 상자에서 묶은 값 × 옛 짧은 변)를 새 짧은 변으로 다시 나눠 지킨다(하한 ~ 새 상자 상한, 0.01 단위). 그래서 짧은 쪽 팔을
  // 늘여도 두 팔 두께 · 둥글기 · 머리 길이가 그대로다(2026-11-04 Space 결정 보드 답 — 그 팔 길이만 늘이기). 짧은 변이 그대로면
  // 받은 값 그대로(같은 배열)이고, 폭·높이 기준 값('w'·'h')은 비율이라 그대로다.
  function resizedAdj(key, adj, lw0, lh0, lw1, lh1) {
    const preset = SHAPE_PRESETS[key]
    const before = Math.min(lw0, lh0)
    const after = Math.min(lw1, lh1)
    if (!preset || !Array.isArray(adj) || !(before > 0) || !(after > 0) || Math.abs(before - after) < 1e-9) return adj
    const drawn = fitAdj(key, adj, lw0, lh0)
    return adj.map((value, k) => {
      const base = (preset.base || [])[k]
      if (base !== 'min' && base !== 'min-w' && base !== 'min-h') return value
      const kept = Math.round(((drawn[k] * before) / after) * 100) / 100
      return Math.min(Math.max(kept, preset.adj[k][0]), adjTop(key, k, lw1, lh1))
    })
  }
  // 화면(SVG — y 아래로)에서 상자 가운데로부터의 자리 (px, py) 를 제자리 좌표로 — `placeLocal` 의 거꾸로(돌림을 풀고 좌우 뒤집기를
  // 푼다).
  function unplaceLocal(px, py, lw, lh, rot, flip) {
    const r = (((rot || 0) % 360) + 360) % 360
    let dx = px
    let dy = py
    if (r === 90) { dx = py; dy = -px }
    else if (r === 180) { dx = -px; dy = -py }
    else if (r === 270) { dx = -py; dy = px }
    if (flip) dx = -dx
    return { x: dx + lw / 2, y: dy + lh / 2 }
  }
  // Shift 를 누른 채 모서리 손잡이로 키운 상자 — 처음 상자 b(데이터 좌표 {x, y, w, h}, Y 위로)의 가로세로 비율을 지키고 끈
  // 모서리의 맞은편 귀를 붙박는다. 배율은 손이 더 많이 움직인 축(1 에서 더 먼 쪽)을 따르고, 영역(maxW×maxH)을 넘지 않게·가장 짧은
  // 변이 minS 아래로 줄지 않게 묶은 뒤 눈금(scale)에 맞춘다. r 은 비율 없이 끈 상자(`resizedBox`), dir 은 모서리(nw·ne·sw·se).
  function keepAspect(b, r, dir, maxW, maxH, minS, scale) {
    const east = dir.includes('e')
    const north = dir.includes('n')
    const ax = east ? b.x : b.x + b.w
    const ay = north ? b.y : b.y + b.h
    const kw = r.w / b.w
    const kh = r.h / b.h
    let k = Math.abs(kw - 1) >= Math.abs(kh - 1) ? kw : kh
    k = Math.min(k, (east ? maxW - ax : ax) / b.w, (north ? maxH - ay : ay) / b.h)
    k = Math.max(k, minS / Math.min(b.w, b.h))
    const tick = (v) => Math.round(v * scale) / scale + 0
    const w = tick(b.w * k)
    const h = tick(b.h * k)
    return { x: tick(east ? ax : ax - w), y: tick(north ? ay : ay - h), w, h }
  }
  // 노란 손잡이 그릴 자리 — 크기 손잡이(centers [{x, y}])와 gap 보다 가까우면 값을 읽는 축(axis 'x'·'y')을 따라 gap 만큼 비킨다. 두
  // 쪽 가운데 크기 손잡이에서 더 먼 쪽(같으면 상자 가운데 center 쪽)이다. 가깝지 않으면 그 자리 그대로. 끌 때는 잡은 자리에서 손이
  // 움직인 만큼으로 값을 읽어(`drag.grab`) 비켜 그려도 값이 튀지 않는다 — 둥글기 0 인 사각형의 손잡이가 모서리 손잡이를 덮지 않게.
  function nudgeHandle(pt, axis, centers, gap, center) {
    const far = (q) => Math.min(...centers.map((c) => Math.hypot(c.x - q.x, c.y - q.y)))
    if (!centers.length || far(pt) >= gap) return pt
    const step = (sign) => (axis === 'x' ? { x: pt.x + sign * gap, y: pt.y } : { x: pt.x, y: pt.y + sign * gap })
    const inward = (axis === 'x' ? center.x - pt.x : center.y - pt.y) >= 0 ? 1 : -1
    const near = step(inward)
    const away = step(-inward)
    return far(away) > far(near) + 1e-9 ? away : near
  }
  // </shape-geometry>

  // ---------------------------------------------------------------- 발자국 경로·선 꼴(순수 함수)
  // 발자국(footprints — 2026-11-12 Space 시안 보드 6-1 ~ 6-6)은 길을 따라 놓은 발 모양 줄이다. 선 꼴 요소라 상자의 한 축이 길이(늘이면
  // 발이 는다), 다른 축이 띠(FOOT_BAND 칸 고정 — 발 크기는 상자를 따르지 않는다)다. 파이썬 `floor_layout_mark.FOOT_BAND`·
  // `FOOT_MIN_LENGTH`·`FOOT_SHAPES` 와 같다. 그리기는 돌리기 전 제자리(lw × 띠, y 아래로 — 0° 는 오른쪽으로 걷기)이고 발 크기는
  // 도면 단위 고정값이다(사람 발 2.2 × 1.0칸 — 동물 · 새 발은 띠 안에서 제 비율). 걸음은 모양과 상관없이 간격마다 같은 바탕이라 모양을
  // 바꿔도 개수가 그대로다 — 개수 = max(1, ⌊길이 ÷ 걸음⌋). 첫 발은 시작 끝에서 반 걸음 뒤에 서고 남는 길이는 끝 쪽에 둔다(끝 손잡이를
  // 끌면 있던 발은 그대로이고 새 발이 끝에 는다). 한 발이고 길이가 걸음보다 짧으면 가운데다. 왼발이 위 줄(띠의 0.3)에서 먼저 나오고
  // 오른발은 아래 줄(0.7)이다. 모든 모양 × 간격 × 길이에서 발이 띠 [0, 3] · 길이 [0, lw] 안에 든다(곡선 조절점까지 — 시험이 본다).
  // `tests/test_space_footprints_js.py` 가 아래 두 표시 줄 사이를 떼어 node 로 돌린다 — 바깥 이름을 쓰지 않는다.
  // <foot-geometry>
  const FOOT_BAND = 3
  const FOOT_MIN_LENGTH = 3
  const FOOT_STRIDE = { narrow: 2.6, normal: 3.5, wide: 4.8 }
  const FOOT_ROWS = [0.9, 2.1]
  // 새 발자국의 세 갈래 선 굵기(도면 단위 — 확대를 따라 굵어진다).
  const FOOT_BIRD_STROKE = 0.17
  // 발 모양 여섯 — 이름(선택 칸 그림 판), 발 길이 · 너비(도면 단위). 윤곽점은 (u, v) — u 는 뒤꿈치 −0.5 → 앞 0.5, v 는 안쪽 − →
  // 바깥 +(왼발은 바깥이 위). 손으로 적은 점 자료다.
  const FOOT_SHAPES = {
    sole: { name: '밑창', length: 2.2, width: 1.0 },
    toes: { name: '발가락', length: 2.2, width: 1.0 },
    dots: { name: '점', length: 2.2, width: 1.0 },
    cat: { name: '고양이', length: 1.51, width: 1.76 },
    bird: { name: '새', length: 2.2, width: 1.7 },
    heel: { name: '구두', length: 2.2, width: 1.0 },
  }
  const FOOT_SOLE = [[-0.5, 0], [-0.45, 0.33], [-0.28, 0.4], [-0.08, 0.35], [0.14, 0.42], [0.32, 0.48], [0.46, 0.32], [0.5, 0.04],
    [0.46, -0.28], [0.32, -0.47], [0.12, -0.4], [-0.06, -0.26], [-0.26, -0.33], [-0.44, -0.32]]
  const FOOT_PAD = [[-0.5, 0.02], [-0.45, 0.32], [-0.25, 0.36], [-0.05, 0.3], [0.12, 0.42], [0.22, 0.4], [0.27, 0.05], [0.22, -0.42],
    [0.08, -0.4], [-0.06, -0.16], [-0.25, -0.24], [-0.44, -0.28]]
  // 발가락 — (u, v, 반지름 × 너비).
  const FOOT_TOES = [[0.4, -0.3, 0.19], [0.44, -0.02, 0.13], [0.41, 0.18, 0.12], [0.37, 0.34, 0.1], [0.31, 0.47, 0.09]]
  // 고양이 — 발바닥 젤리(메인 패드 하나 + 발가락 콩 넷). 메인 패드는 크고 둥근 삼각 꼴이고 발가락은 작은 원이다.
  const FOOT_CAT_PAD = [[0.128, 0], [0.082, 0.13], [-0.029, 0.245], [-0.181, 0.32], [-0.315, 0.34], [-0.425, 0.3],
    [-0.484, 0.19], [-0.501, 0], [-0.484, -0.19], [-0.425, -0.3], [-0.315, -0.34], [-0.181, -0.32], [-0.029, -0.245],
    [0.082, -0.13]]
  // 고양이 발가락 콩 — (u, v, 반지름 × 길이, 반지름 × 너비). 가운데 둘이 더 앞이고 젤리 사이에 틈을 둔다.
  const FOOT_CAT_TOES = [[0.152, -0.39, 0.117, 0.1], [0.385, -0.15, 0.117, 0.1], [0.385, 0.15, 0.117, 0.1],
    [0.152, 0.39, 0.117, 0.1]]
  // 구두 — 앞창과 굽 두 조각.
  const FOOT_FORE = [[-0.08, 0.05], [-0.04, 0.36], [0.14, 0.44], [0.32, 0.48], [0.46, 0.32], [0.5, 0.04], [0.46, -0.28], [0.32, -0.47],
    [0.12, -0.42], [-0.04, -0.3]]
  const FOOT_HEEL = [[-0.22, 0.3], [-0.34, 0.34], [-0.47, 0.28], [-0.5, 0], [-0.47, -0.28], [-0.34, -0.32], [-0.22, -0.28], [-0.2, 0]]
  // 새 발자국 — 가운데(u −0.12)에서 앞 셋 · 뒤 하나로 뻗는 선.
  const FOOT_BIRD_TIPS = [[0.5, 0], [0.3, 0.42], [0.3, -0.42], [-0.5, 0]]
  const footNum = (v) => Math.round(v * 1000) / 1000 + 0
  // 닫힌 Catmull-Rom 곡선 → 3차 베지어(점을 모두 지난다).
  function footCurve(points) {
    const n = points.length
    let d = `M ${footNum(points[0][0])} ${footNum(points[0][1])}`
    for (let i = 0; i < n; i += 1) {
      const p0 = points[(i - 1 + n) % n]
      const p1 = points[i]
      const p2 = points[(i + 1) % n]
      const p3 = points[(i + 2) % n]
      const c1 = [p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6]
      const c2 = [p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6]
      d += ` C ${footNum(c1[0])} ${footNum(c1[1])} ${footNum(c2[0])} ${footNum(c2[1])} ${footNum(p2[0])} ${footNum(p2[1])}`
    }
    return `${d} Z`
  }
  // 타원(원은 rx = ry) — 절대 좌표 반원 호 둘.
  function footEllipse(x, y, rx, ry) {
    const a = `${footNum(rx)} ${footNum(ry)} 0 1 0`
    return `M ${footNum(x - rx)} ${footNum(y)} A ${a} ${footNum(x + rx)} ${footNum(y)} A ${a} ${footNum(x - rx)} ${footNum(y)} Z`
  }
  // 발 하나 — 가운데 (cx, cy), 왼발이면 바깥이 위. {fill: 채우는 경로들, stroke: 긋는 경로들(새 발자국)}.
  function footParts(foot, cx, cy, left) {
    const spec = FOOT_SHAPES[foot] || FOOT_SHAPES.sole
    const at = ([u, v]) => [cx + u * spec.length, cy + (left ? -v : v) * spec.width]
    const fill = []
    const stroke = []
    if (foot === 'toes') {
      fill.push(footCurve(FOOT_PAD.map(at)))
      for (const [u, v, r] of FOOT_TOES) {
        const [x, y] = at([u, v])
        fill.push(footEllipse(x, y, r * spec.width, r * spec.width))
      }
    } else if (foot === 'dots') {
      const r = Math.min(spec.width * 0.55, spec.length * 0.4)
      fill.push(footEllipse(cx, cy, r, r))
    } else if (foot === 'cat') {
      fill.push(footCurve(FOOT_CAT_PAD.map(at)))
      for (const [u, v, ru, rv] of FOOT_CAT_TOES) {
        const [x, y] = at([u, v])
        fill.push(footEllipse(x, y, ru * spec.length, rv * spec.width))
      }
    } else if (foot === 'bird') {
      const [hx, hy] = at([-0.12, 0])
      for (const tip of FOOT_BIRD_TIPS) {
        const [x, y] = at(tip)
        stroke.push(`M ${footNum(hx)} ${footNum(hy)} L ${footNum(x)} ${footNum(y)}`)
      }
    } else if (foot === 'heel') {
      fill.push(footCurve(FOOT_FORE.map(at)), footCurve(FOOT_HEEL.map(at)))
    } else {
      fill.push(footCurve(FOOT_SOLE.map(at)))
    }
    return { fill, stroke }
  }
  // 길이 length 에 간격 gap 으로 놓이는 발 개수.
  function footCount(length, gap) {
    const stride = FOOT_STRIDE[gap] || FOOT_STRIDE.normal
    return Math.max(1, Math.floor(length / stride + 1e-9))
  }
  // 제자리(길이 lw × 띠) 발자국 — {fill: 채우는 경로(한 줄), stroke: 긋는 경로(새 발자국 — 없으면 빈 글), count}. 모르는 모양 · 간격은
  // 밑창 · 보통이다.
  function footprintsShape(lw, foot, gap) {
    const shape = FOOT_SHAPES[foot] ? foot : 'sole'
    const stride = FOOT_STRIDE[gap] || FOOT_STRIDE.normal
    const count = footCount(lw, gap)
    const fill = []
    const stroke = []
    for (let k = 0; k < count; k += 1) {
      const cx = count * stride <= lw + 1e-9 ? stride * (k + 0.5) : lw / 2
      const left = k % 2 === 0
      const part = footParts(shape, cx, FOOT_ROWS[left ? 0 : 1], left)
      fill.push(...part.fill)
      stroke.push(...part.stroke)
    }
    return { fill: fill.join(' '), stroke: stroke.join(' '), count }
  }
  // 선 꼴 편집에서 보일 끝 손잡이 둘(손잡이 글자는 움직이는 변) — 0·180° 는 오른쪽 · 왼쪽, 90·270° 는 위 · 아래.
  function footLineEnds(rot) {
    return (((Number(rot) || 0) % 180) + 180) % 180 ? ['n', 's'] : ['e', 'w']
  }
  // 걷는 축의 길이 — 0·180° 는 폭, 90·270° 는 높이.
  function footLength(rot, w, h) {
    return (((Number(rot) || 0) % 180) + 180) % 180 ? h : w
  }
  // 상자 크기 {w, h} 를 선 꼴에 맞춘다 — 띠 쪽은 FOOT_BAND, 길이 쪽은 FOOT_MIN_LENGTH 이상. 숫자 칸 · Ctrl+방향키 · 서식 크기 ·
  // 붙여넣기 · 넣기 · 돌리기가 모두 이 한 곳을 지난다(`fit`).
  function footFitted(rot, w, h) {
    const turned = Boolean((((Number(rot) || 0) % 180) + 180) % 180)
    const length = Math.max(Number(turned ? h : w) || 0, FOOT_MIN_LENGTH)
    return turned ? { w: FOOT_BAND, h: length } : { w: length, h: FOOT_BAND }
  }
  // </foot-geometry>

  // ---------------------------------------------------------------- 서식 복사·붙여넣기(순수 함수)
  // 엑셀 서식 붓처럼 고른 것 하나의 서식을 담아 다른 것에 붙인다(2026-11-03 사용자 요청). 서식은 세 묶음(「붙일 것」 체크)이다 —
  // 크기(같은 종류끼리만: 요소는 같은 kind, 호기는 낱 호기끼리·Main 설비 모듈 묶음끼리 — 묶음은 범위 크기. 크기는 상자 자기 방향의
  // 길이·두께라 돌린 요소에는 돌린 대로 붙는다), 색·선(면 색은 영역·도형·층 블록 사이 — 받는 쪽에 없는 값은 그 칸만 건너뛴다,
  // 채우기 투명도는 도형끼리, 선 색·굵기·모양은 도형·동선·베이 사이, 영역 테두리 모양 ↔ 선 모양, 머리 크기는 동선·베이 사이,
  // 빗금은 영역·도형 사이, 발자국은 선 색만 그 셋과 오가고 간격은 발자국끼리), 글자(크기·색은 모든 도면 요소, 이름표 정렬은 영역끼리). 자리·이름표 글·회전·뒤집기·도형 꼴·모양 조절
  // 값·설비 금지·연결 층은 넣지 않는다(엑셀 붓도 꼴·회전은 옮기지 않는다). 호기의 면 색은 계산 값이라 호기에는 크기만 붙는다.
  // 담는 값은 그 종류가 지금 그리는 값(처음 값 포함)이다. `tests/test_space_format_paint_js.py` 가 `// <mark-look>` 과 함께
  // 아래 두 표시 줄 사이를 떼어 node 로 돌린다 — 바깥 이름을 쓰지 않는다.
  // <format-paint>
  const FORMAT_PARTS = ['size', 'paint', 'text']
  // 영역 색 키(파이썬 `MARK_COLOR_KEYS` — 글자 색 키도 같다), 영역 테두리 모양·이름표 정렬(`ZONE_BORDER_STYLES`·`ZONE_LABEL_ALIGNS`).
  const FORMAT_COLORS = ['blue', 'rose', 'green', 'violet', 'sky', 'gray']
  const FORMAT_BORDERS = ['dashed', 'solid']
  const FORMAT_ALIGNS = ['left', 'center', 'right']
  const FORMAT_LINED = ['arrow', 'bay', 'shape']
  const FORMAT_HEADED = ['arrow', 'bay']
  const FORMAT_HATCHED = ['zone', 'shape']
  // 그 종류가 면 색으로 받는 값 — 영역은 색 여섯, 도형은 채우기 여덟(진하게·바탕 포함), 층 블록은 빈 값(Space 기본 면) + 여섯. 그 밖의
  // 종류는 면 색이 없다(null).
  function formatColors(kind) {
    if (kind === 'zone') return FORMAT_COLORS
    if (kind === 'shape') return SHAPE_FILLS
    if (kind === 'block') return ['', ...FORMAT_COLORS]
    return null
  }
  // 90°·270° 로 돌린 상자인가(폭·높이가 자기 방향의 두께·길이와 바뀐다).
  function formatTurned(rot) {
    return Boolean(((((Number(rot) || 0) % 180) + 180) % 180))
  }
  // 서식 — item 은 {kind, module(호기만 — Main 설비 모듈 묶음인가), w, h(묶음은 범위), rot, color, hatch, fontSize, fontColor,
  // borderStyle, labelAlign, look}. {kind, module, size: {w, h}(자기 방향, 크기가 없으면 null), paint: {color?, fillAlpha?, line?,
  // lineWidth?(동선 자동은 null), lineStyle?(영역은 테두리 모양), head?, hatch?} | null, text: {fontSize, fontColor, labelAlign?} | null}.
  // 호기는 paint·text 가 null 이다.
  function formatOf(item) {
    const kind = String(item.kind)
    const unit = kind === 'unit'
    const sized = Number.isFinite(item.w) && item.w > 0 && Number.isFinite(item.h) && item.h > 0
    const turned = !unit && formatTurned(item.rot)
    const fmt = {
      kind,
      module: unit && Boolean(item.module),
      size: sized ? { w: turned ? item.h : item.w, h: turned ? item.w : item.h } : null,
      paint: null,
      text: null,
    }
    if (unit) return fmt
    const paint = {}
    if (formatColors(kind)) paint.color = String(item.color || '')
    if (kind === 'shape') paint.fillAlpha = lookValue(item.look, kind, 'fillAlpha')
    if (FORMAT_LINED.includes(kind)) {
      paint.line = lookValue(item.look, kind, 'line')
      const width = lookValue(item.look, kind, 'lineWidth')
      paint.lineWidth = width === undefined ? null : width
      paint.lineStyle = lookValue(item.look, kind, 'lineStyle')
    }
    if (kind === 'zone') paint.lineStyle = FORMAT_BORDERS.includes(item.borderStyle) ? item.borderStyle : FORMAT_BORDERS[0]
    if (FORMAT_HEADED.includes(kind)) paint.head = lookValue(item.look, kind, 'head')
    if (FORMAT_HATCHED.includes(kind)) paint.hatch = Boolean(item.hatch)
    // 발자국은 선 색 · 간격만 담는다(굵기 · 선 모양이 없다 — 동선 쪽 「자동 굵기」 를 건드리지 않게). 발 모양 · 뒤집기는 꼴이라 담지 않는다.
    if (kind === 'footprints') {
      paint.line = lookValue(item.look, kind, 'line')
      paint.gap = lookValue(item.look, kind, 'gap')
    }
    fmt.paint = paint
    fmt.text = { fontSize: item.fontSize ?? null, fontColor: String(item.fontColor || '') }
    if (kind === 'zone') fmt.text.labelAlign = FORMAT_ALIGNS.includes(item.labelAlign) ? item.labelAlign : FORMAT_ALIGNS[0]
    return fmt
  }
  // 받는 쪽 target(formatOf 와 같은 꼴)에 서식 fmt 의 켠 묶음(parts {size, paint, text} — 없거나 거짓이 아니면 켬)을 붙일 값 —
  // {size: {w, h}(받는 쪽 방향) | null, fields: {요소 칸}, look: {모양 값 — null 은 처음 값으로}}. 받는 쪽이 갖지 않는 칸·값은
  // 빠진다. 붙일 것이 하나도 없으면 null.
  function formatPatch(target, fmt, parts) {
    const kind = String(target.kind)
    const on = (part) => !parts || parts[part] !== false
    const out = { size: null, fields: {}, look: {} }
    const sameKind = fmt.kind === kind && (kind !== 'unit' || Boolean(fmt.module) === Boolean(target.module))
    if (on('size') && fmt.size && sameKind) {
      const turned = kind !== 'unit' && formatTurned(target.rot)
      out.size = { w: turned ? fmt.size.h : fmt.size.w, h: turned ? fmt.size.w : fmt.size.h }
    }
    const p = fmt.paint
    if (kind !== 'unit' && p && on('paint')) {
      const colors = formatColors(kind)
      if (colors && typeof p.color === 'string' && colors.includes(p.color)) out.fields.color = p.color
      if (kind === 'shape' && lookAllowed('fillAlpha', p.fillAlpha, kind)) out.look.fillAlpha = p.fillAlpha
      if (FORMAT_LINED.includes(kind)) {
        if (lookAllowed('line', p.line, kind)) out.look.line = p.line
        // 동선의 자동 굵기(상자 높이를 따름)는 동선에만 있다 — 도형·베이는 그 칸을 건너뛴다.
        if (p.lineWidth === null && kind === 'arrow') out.look.lineWidth = null
        else if (lookAllowed('lineWidth', p.lineWidth, kind)) out.look.lineWidth = p.lineWidth
        if (lookAllowed('lineStyle', p.lineStyle, kind)) out.look.lineStyle = p.lineStyle
      }
      if (kind === 'zone' && FORMAT_BORDERS.includes(p.lineStyle)) out.fields.borderStyle = p.lineStyle
      if (FORMAT_HEADED.includes(kind) && lookAllowed('head', p.head, kind)) out.look.head = p.head
      if (FORMAT_HATCHED.includes(kind) && typeof p.hatch === 'boolean') out.fields.hatch = p.hatch
      if (kind === 'footprints') {
        if (lookAllowed('line', p.line, kind)) out.look.line = p.line
        if (lookAllowed('gap', p.gap, kind)) out.look.gap = p.gap
      }
    }
    const t = fmt.text
    if (kind !== 'unit' && t && on('text')) {
      if (t.fontSize === null || (Number.isInteger(t.fontSize) && t.fontSize > 0)) out.fields.fontSize = t.fontSize
      if (t.fontColor === '' || FORMAT_COLORS.includes(t.fontColor)) out.fields.fontColor = t.fontColor
      if (kind === 'zone' && FORMAT_ALIGNS.includes(t.labelAlign)) out.fields.labelAlign = t.labelAlign
    }
    const empty = !out.size && !Object.keys(out.fields).length && !Object.keys(out.look).length
    return empty ? null : out
  }
  // 모양 값 look 에 patch(값 null 은 처음 값으로)를 얹은 그 종류의 정규 꼴.
  function patchedLook(look, patch, kind) {
    const merged = { ...(look || {}) }
    for (const [key, value] of Object.entries(patch || {})) {
      if (value === null) delete merged[key]
      else merged[key] = value
    }
    return cleanLook(merged, kind)
  }
  // 저장소에서 읽은 서식 — 꼴이 맞으면 그 서식(모르는 칸은 버림), 아니면 null. 크기는 양수만, 글자 크기는 고를 수 있는 것
  // (sizes)만 남긴다.
  function formatFrom(raw, sizes) {
    if (!raw || typeof raw !== 'object' || typeof raw.kind !== 'string' || !raw.kind) return null
    const size = raw.size && typeof raw.size === 'object' ? { w: Number(raw.size.w), h: Number(raw.size.h) } : null
    const fmt = {
      kind: raw.kind,
      module: raw.kind === 'unit' && raw.module === true,
      size: size && [size.w, size.h].every((v) => Number.isFinite(v) && v > 0) ? size : null,
      paint: null,
      text: null,
    }
    if (raw.kind === 'unit') return fmt
    if (raw.paint && typeof raw.paint === 'object') {
      const keep = ['color', 'fillAlpha', 'line', 'lineWidth', 'lineStyle', 'head', 'hatch', 'gap']
      fmt.paint = Object.fromEntries(keep.filter((key) => key in raw.paint).map((key) => [key, raw.paint[key]]))
    }
    if (raw.text && typeof raw.text === 'object') {
      const fs = raw.text.fontSize
      fmt.text = {
        fontSize: fs === null || sizes.includes(fs) ? fs : undefined,
        fontColor: raw.text.fontColor === '' || FORMAT_COLORS.includes(raw.text.fontColor) ? raw.text.fontColor : undefined,
      }
      if (FORMAT_ALIGNS.includes(raw.text.labelAlign)) fmt.text.labelAlign = raw.text.labelAlign
    }
    return fmt
  }
  // </format-paint>

  // ---------------------------------------------------------------- 서식 복사·붙여넣기 키(순수 함수)
  // 기본 키는 Alt+Shift+C/V(macOS ⌥+⇧)다 — Ctrl(⌘)+Shift+C 는 실제 Chrome·Firefox 에서 개발자 도구 「검사」 가 먼저 가져갈 수
  // 있다(사양 D3 — 2026-11-04 사용자 「권장대로」). Ctrl(⌘)+Shift+C/V 도 브라우저가 페이지에 넘겨주면 그대로 받는다(둘 다). Alt 조합의
  // `key` 는 자판·OS 따라 다른 글자(macOS ⌥+⇧+C 는 「Ç」)라 글쇠 자리 `code`(KeyC·KeyV)로 보고, 다른 글쇠 자리일 때만 `key` 를 본다
  // (요소 복사 Ctrl+C/V 와 같은 꼴 — 한글 자판의 「ㅊ」 도 자리로 잡힌다). Shift 가 없는 것, Ctrl(⌘)과 Alt 를 함께 누른 것(Windows
  // AltGr 포함), IME 조합 중(`isComposing`)인 것은 서식 키가 아니다. `tests/test_space_format_paint_js.py` 가 아래 두 표시 줄
  // 사이를 떼어 node 로 돌린다 — 바깥 이름을 쓰지 않는다.
  // <format-key>
  // 키보드 이벤트({key, code, ctrlKey, metaKey, altKey, shiftKey, isComposing})가 서식 키면 'c'(담기)·'v'(붙이기), 아니면 null.
  function formatKeyOf(event) {
    if (event.isComposing || !event.shiftKey) return null
    if (Boolean(event.ctrlKey || event.metaKey) === Boolean(event.altKey)) return null
    const letter = event.code === 'KeyC' ? 'c' : event.code === 'KeyV' ? 'v' : String(event.key || '').toLowerCase()
    return letter === 'c' || letter === 'v' ? letter : null
  }
  // </format-key>

  // ---------------------------------------------------------------- 뒤집기 키(순수 함수)
  // Shift+H 좌우 · Shift+V 상하 뒤집기(2026-11-04 Space 결정 보드 답 — 고른 베이·비대칭 도형 모두, 되돌리기 한 번). Ctrl(⌘)·Alt 가
  // 함께면 아니다(Alt+Shift+V · Ctrl+Shift+V 는 서식 붙여넣기 — `formatKeyOf` 와 겹치지 않는다). 글쇠 자리 `code`(KeyH·KeyV)로 보고
  // 다른 자리일 때만 `key` 를 본다(한글 자판의 「ㅗ」·「ㅍ」 도 자리로 잡힌다). IME 조합 중은 비킨다. `tests/test_space_flip_js.py`
  // 가 아래 두 표시 줄 사이를 떼어 node 로 돌린다 — 바깥 이름을 쓰지 않는다.
  // <flip-key>
  // 키보드 이벤트({key, code, ctrlKey, metaKey, altKey, shiftKey, isComposing})가 뒤집기 키면 'h'(좌우)·'v'(상하), 아니면 null.
  function flipKeyOf(event) {
    if (event.isComposing || !event.shiftKey || event.ctrlKey || event.metaKey || event.altKey) return null
    const letter = event.code === 'KeyH' ? 'h' : event.code === 'KeyV' ? 'v' : String(event.key || '').toLowerCase()
    return letter === 'h' || letter === 'v' ? letter : null
  }
  // </flip-key>

  // ---------------------------------------------------------------- 「필요 단축」 배지 자리(순수 함수)
  // `tests/test_space_short_badges_js.py` 가 아래 두 표시 줄 사이를 떼어 node 로 돌린다 — 바깥 이름은 화면 px 상수 넷만 쓴다.
  // <short-badge>
  // 배지 상자 {x(가운데), y(가운데, 데이터 좌표 — Y 위로), w, h, mainSize, subSize, mainY, subY}. rects 는 그 호기의 보이는 모듈
  // 상자들([{x, y, w, h}]), upp 는 화면 px 당 데이터 단위, labelAbove 면 Main 설비 이름표(위)만큼 더 비킨다. em 은 두 줄 글자
  // 폭(em), canvasH 는 영역 높이 — 위 끝을 넘으면 묶음 안쪽 위 띠로 뒤집는다. 크기는 화면 px 에 표지 배율 k(배율을 따라
  // 0.75~1.25 배 — `calloutScale`)를 곱한 것이고, nameK 는 Main 설비명 글자 배율(이름표 위로 비킬 높이)이다.
  function badgeSpot(rects, upp, labelAbove, em, canvasH, k = 1, nameK = 1) {
    const x0 = Math.min(...rects.map((r) => r.x))
    const x1 = Math.max(...rects.map((r) => r.x + r.w))
    const y1 = Math.max(...rects.map((r) => r.y + r.h))
    const mainSize = BADGE_MAIN_PX * k * upp
    const subSize = BADGE_SUB_PX * k * upp
    const pad = BADGE_PAD_PX * k * upp
    const gap = BADGE_GAP_PX * k * upp
    const w = Math.max((em.main || 1) * mainSize, (em.sub || 1) * subSize) + pad * 2
    const h = mainSize * 1.2 + subSize * 1.2 + pad
    const lift = gap + (labelAbove ? (GROUP_NAME_PX * nameK * 1.6 + 2) * upp : 0)
    let y = y1 + lift + h / 2
    if (y + h / 2 > canvasH) y = y1 - gap - h / 2
    return {
      x: (x0 + x1) / 2, y, w, h, mainSize, subSize,
      mainY: pad / 2 + mainSize * 0.6, subY: pad / 2 + mainSize * 1.2 + subSize * 0.6,
    }
  }
  // 배지끼리 겹치지 않게 자리를 고른다 — 배지는 화면 px 고정이라 좁은 화면의 맞춤 배율에서 이웃 배지를 덮는다(390px 리뷰).
  // spots 는 목록 차례(기한 지남 → 남은 날 짧은 순)라 앞 배지가 먼저 자리를 잡는다. 후보는 제자리 → 한 칸 위(배지 높이 + 틈)
  // 이고 영역 위 끝을 넘는 후보는 버린다. 둘 다 겹치면 null — 그 배지는 이 배율에서 숨고(확대하면 다시 선다) 상자 구간 색과
  // 「이 층에서 단축할 호기」 표가 남는다.
  function settleBadges(spots, upp, canvasH, k = 1) {
    const placed = []
    const hits = (a, b) => Math.abs(a.x - b.x) < (a.w + b.w) / 2 && Math.abs(a.y - b.y) < (a.h + b.h) / 2
    return spots.map((spot) => {
      for (const dy of [0, spot.h + BADGE_GAP_PX * k * upp]) {
        const at = { ...spot, y: spot.y + dy }
        if (dy && at.y + at.h / 2 > canvasH) continue
        if (!placed.some((other) => hits(other, at))) {
          placed.push(at)
          return at
        }
      }
      return null
    })
  }
  // </short-badge>

  // ---------------------------------------------------------------- FAB 층 블록 글자 줄(순수 함수)
  // `tests/test_space_block_text_js.py` 가 아래 두 표시 줄 사이를 떼어 node 로 돌린다 — 바깥 이름을 쓰지 않는다(글자 폭은 인자).
  // <block-text>
  // 층 블록 가운데 글자 줄 — [{text, size, role}] 를 위에서 아래 차례로 돌려준다(role 'head'·'sub'·'short'). main 은 이름 줄과
  // 그 아래 줄(배치·미배치 대수, 비활성 층은 사유), short 는 색 기준 「필요 단축」 의 단축 줄(없으면 빈 글), lw·lh 는 블록 크기
  // (데이터 단위), upp 는 화면 px 당 데이터 단위, em 은 글자 폭(em) 함수다. 크기는 블록에 맞추되 화면 maxPx(처음 13 — 그리는
  // 쪽이 배율 글자 배율을 곱해 넘긴다, `// <text-scale>`)를 넘지 않는다.
  // - 단축 줄은 다른 줄의 크기를 끌어내리지 않는다 — 긴 단축 줄(「단축 5대 · 최대 −197일 · 추가 28」)에 맞추느라 이름까지 반으로
  //   줄어 강조하려는 층 이름이 6~7px 이 됐다(E2E r1). 위 줄은 제 폭으로 맞추고(높이는 단축 줄 몫도 나눈다), 단축 줄만 제 폭에
  //   맞춰 더 작아진다. 한 줄로 많이 줄면(위 줄의 0.75 배 아래) 「 · 」 경계에서 두 줄로 나눠 본다 — 나눈 줄이 1.15 배 넘게
  //   커지고 위 줄이 0.9 배 밑으로 줄지 않을 때만 나눈다(낮은 블록에서는 줄을 늘리면 이름이 작아진다).
  // - 위 줄이 둘 이상인데 화면 7px 아래면 단축 줄부터 뺀다 — 단축 줄 없이 위 줄이 7px 이상이면 이름·대수 두 줄을 남기고
  //   (단축 줄 몫을 나눈 크기로 판정해 대수 줄까지 빼던 것 — 2026-11-02 E2E), 그래도 7px 아래면 이름 줄만 남긴다(풍선에
  //   남는다). 비활성 층(`off`)이면 이름 앞에 「⊘」 를 달아 사유 줄이 빠진 좁은 화면에서도 사용 층과 가른다(390px — E2E r1).
  // - 단축 줄이 화면 6px 아래면 그 줄만 숨긴다. 이름 줄이 6px 아래면 부르는 쪽이 숨긴다.
  // - short 가 설비 상태 · 효율 차이의 판정 줄이면(`judged`) 그 줄보다 「미배치 n대」(main 셋째 줄)를 먼저 뺀다 — 판정 줄이 없는 블록은
  //   판정이 없는 층이라는 뜻이라, 좁아서 빠지면 고장이 없는 층으로 읽힌다.
  function blockTextLayout(main, short, off, lw, lh, upp, em, maxPx = 13, judged = false) {
    const fit = (rows, count) => Math.min((lh * 0.8) / (count * 1.3), (lw * 0.9) / Math.max(...rows.map(em), 1), maxPx * upp)
    const widthFit = (rows) => (lw * 0.9) / Math.max(...rows.map(em), 1)
    const splitTwo = (text) => {
      const parts = text.split(' · ')
      if (parts.length < 2) return null
      let best = null
      for (let k = 1; k < parts.length; k += 1) {
        const rows = [parts.slice(0, k).join(' · '), parts.slice(k).join(' · ')]
        const widest = Math.max(...rows.map(em))
        if (!best || widest < best.widest) best = { rows, widest }
      }
      return best.rows
    }
    const lay = (head, shortRows) => {
      const size = fit(head, head.length + shortRows.length)
      const shortSize = shortRows.length ? Math.min(size, widthFit(shortRows)) : 0
      return { head, shortRows, size, shortSize }
    }
    const layShort = (head) => {
      const one = lay(head, [short])
      const two = splitTwo(short)
      const split = two ? lay(head, two) : null
      const better = split && split.shortSize > one.shortSize * 1.15 && split.size >= one.size * 0.9 && split.size / upp >= 7
      return better && one.shortSize < one.size * 0.75 ? split : one
    }
    let pick = short ? layShort(main) : lay(main, [])
    if (short && judged && main.length > 2 && pick.size / upp < 7) {
      const less = layShort(main.slice(0, 2))
      if (less.size / upp >= 7) pick = less
    }
    if (main.length > 1 && pick.size / upp < 7 && pick.shortRows.length) {
      const bare = lay(main, [])
      if (bare.size / upp >= 7) pick = bare
    }
    if (main.length > 1 && pick.size / upp < 7) {
      const head = off ? `⊘ ${main[0]}` : main[0]
      return [{ text: head, size: fit([head], 1), role: 'head' }]
    }
    if (pick.shortRows.length && pick.shortSize / upp < 6) pick = lay(pick.head, [])
    return [
      ...pick.head.map((text, k) => ({ text, size: pick.size, role: k === 0 ? 'head' : 'sub' })),
      ...pick.shortRows.map((text) => ({ text, size: pick.shortSize, role: 'short' })),
    ]
  }
  // </block-text>

  const isUnit = (m) => m.kind === 'unit'
  const isMark = (m) => m.kind !== 'unit'
  const blocks = (m) => (m.kind === 'zone' && m.keepOut) || m.kind === 'shutter' || m.kind === 'door' || m.kind === 'column'
  // 호기의 기준일 판정. 날짜는 모두 `YYYY-MM-DD` 글자라 글자 비교가 곧 날짜 비교다. 실물시작일 「처음부터」는
  // `0000-01-01` 로 온다(어느 날짜보다 앞선다). 기준일이 없으면(받지 못한 회차) 아무 표시도 하지 않는다.
  function unitState(item, T) {
    const exitOn = item.exitOn ?? null
    const storage = Boolean(item.storage)
    const flag = Boolean(item.flag)
    if (!T) return { visible: true, real: true, exitPlan: false, stopped: false, delay: false, offline: false, storage, flag }
    const realFrom = item.realFrom ?? null
    const stopOn = item.stopOn ?? null
    return {
      visible: exitOn === null || T < exitOn,
      real: realFrom !== null && realFrom <= T,
      exitPlan: exitOn !== null && T < exitOn,
      stopped: stopOn !== null && exitOn !== null && stopOn <= T && T < exitOn,
      delay: (item.delays || []).some(([from, until]) => from <= T && (until === null || T < until)),
      offline: (item.offline || []).some(([from, until]) => from <= T && (until === null || T <= until)),
      storage,
      flag,
    }
  }
  // ---------------------------------------------------------------- 겹친 반입 예정 숨기기(보기, 순수 함수)
  // 층 상세 보기에서 기준일에 반입 전(실물 없음)인 호기가 그날 보이는 다른 호기 — 반입됐고 아직 도면에서 빠지지 않은, 실선으로
  // 그리는 호기 — 와 넓이가 0 보다 크게 겹치면 그리지 않는다(2026-10-23 사용자 요청 8 · 결정). 기존 설비가 빠진 자리에 들어올
  // 설비는 기존 설비가 빠지는 날부터 반입 예정(점선)으로 보인다. 반입 전끼리만 겹치면 둘 다 보이고, 같은 Main 설비 묶음의
  // 모듈끼리의 겹침은 셈하지 않는다. 모듈은 Main 설비 묶음째 판정한다 — 반입 전 모듈 하나라도 덮이면 그 묶음의 반입 전 모듈을
  // 모두 숨기고 이미 반입한 모듈은 남긴다(2026-11-12 사용자 요청 4). 배치 편집기는 숨기지 않는다. `tests/test_space_viewer_pick.py` 가
  // 아래 두 표시 줄 사이를 떼어 node 로 돌린다 — 바깥 이름을 쓰지 않는다.
  // <view-cover>
  // item 의 판정 st(`unitState`)와 넓이가 겹치는 이웃 호기들 neighbours, 이웃의 판정을 내는 stateOf 로 그 상자 하나가 덮였는지 정한다.
  function coveredBy(item, st, neighbours, stateOf) {
    // 색 기준 「필요 단축」 에 표시된 호기는 숨기지 않는다 — 단축 후보는 대개 기존 설비 자리에 들어올 반입 전 신규 호기다.
    if (item.layer) return false
    if (st.real || !st.visible) return false
    for (const other of neighbours) {
      if (item.group && other.group === item.group) continue
      const seen = stateOf(other)
      if (seen.visible && seen.real) return true
    }
    return false
  }
  // 숨길지 — 묶음이 아닌 호기는 그 상자(`coveredBy`), 모듈은 묶음째다. mates 는 이 층에 그린 같은 묶음 모듈 전부(item 포함),
  // alone(m) 은 모듈 m 상자 하나의 `coveredBy` 판정이다. 덮는 쪽은 늘 반입한 호기라 숨김이 묶음을 건너 번지지 않는다. 묶음에
  // 「필요 단축」 표시 모듈이 있으면 묶음을 숨기지 않는다.
  function coveredWithMates(item, st, mates, alone) {
    if (item.layer) return false
    if (st.real || !st.visible) return false
    if (!item.group) return alone(item)
    if (mates.some((m) => m.layer)) return false
    return mates.some((m) => alone(m))
  }
  // 대수 글자 — 파이썬 `equipment_units.format_unit_count` 처럼 소수 둘째 자리까지, 끝의 0 은 뗀다(1, 0.25, 1.5).
  function unitCountText(n) {
    const rounded = Math.round(n * 100) / 100 + 0
    return rounded.toLocaleString('ko-KR', { maximumFractionDigits: 2 })
  }
  // </view-cover>

  // ---------------------------------------------------------------- 반입 일정 글(층 상세 보기, 순수 함수)
  // 사이드바 「반입 일정」 을 켠 층 보기(`data.arrivalDates`)는 그날 반입 전(점선 테)인 호기에 반입 일정을 쓴다(2026-11-12 Space 보드
  // 답 1-1 ~ 1-6). 글은 `27.05.09`(실적이 있으면 실적일 — 점선 테가 실선이 되는 날), 반입상태 지연이면 뒤에 굵은 「지연」, 날짜가
  // 없으면 「미정」 이다. 낱 호기는 상자 안 이름 아래, 모듈 묶음(모듈 둘 이상)은 그날 보이는 반입 전 모듈의 글이 모두 같으면 Main
  // 설비명 알약 안 둘째 줄에 한 번, 다르면 모듈마다 상자 안 아래다(1-1 · 1-3 메모). 작으면 숨는다. `tests/test_space_arrival_js.py`
  // 가 아래 두 표시 줄 사이를 떼어 node 로 돌린다 — 바깥 이름을 쓰지 않는다.
  // <view-arrival>
  // 날짜 글자(파이썬 `YYYY-MM-DD` | null)와 지연 → {day, late}. day 는 `27.05.09` 또는 「미정」.
  function arrivalWords(plan, delayed) {
    const day = typeof plan === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(plan)
      ? `${plan.slice(2, 4)}.${plan.slice(5, 7)}.${plan.slice(8, 10)}`
      : '미정'
    return { day, late: Boolean(delayed) }
  }
  const arrivalText = (words) => (words.late ? `${words.day} 지연` : words.day)
  // 풍선 글 — 「반입 일정 2027-05-09」 · 「반입 일정 미정」, 지연이면 「(지연)」 을 붙인다(토글과 상관없이 반입 전 호기 풍선에).
  function arrivalTipWords(plan, delayed) {
    const day = typeof plan === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(plan) ? plan : '미정'
    return `반입 일정 ${day}${delayed ? '(지연)' : ''}`
  }
  // 모듈 묶음의 날짜 자리 — mates 는 이 층에 선 묶음 모듈, shown(m) 은 그날 도면에 보이는 반입 전 모듈인가다(반입한 · 겹쳐 숨긴 ·
  // 기준일에 빠진 모듈은 뺀다). 글(날짜 + 지연)이 모두 같으면 'once'(Main 설비명 아래 한 번), 하나라도 다르면 'each'(모듈마다), 그런
  // 모듈이 없으면 'none'.
  function groupArrivalMode(mates, shown) {
    const seen = mates.filter(shown)
    if (!seen.length) return { mode: 'none', words: null }
    const first = arrivalWords(seen[0].arrivalPlan, seen[0].arrivalDelayed)
    const same = seen.every((m) => arrivalText(arrivalWords(m.arrivalPlan, m.arrivalDelayed)) === arrivalText(first))
    return same ? { mode: 'once', words: first } : { mode: 'each', words: null }
  }
  // 날짜 글자는 이름 글자의 이 배수다(상자 폭에 넘치면 더 줄고, 화면 최소 px 아래면 숨는다).
  const ARRIVAL_FONT_K = 0.82
  // 상자 안 두 줄 — 이름(글자 fs)은 위로 올리고 날짜(fd)는 그 아래. cy 는 상자 가운데(SVG y, 아래로).
  function arrivalBoxLines(cy, fs, fd) {
    const nameY = cy - (fs * 1.15 + fd) / 2 + fs / 2
    return { nameY, dayY: nameY + fs * 0.65 + fd / 2 }
  }
  // Main 설비명 알약 두 줄(1-3 (가) — 이름 밑 둘째 줄이 날짜). cy 는 한 줄 알약의 가운데(SVG y), grow 는 자라는 쪽 — 'up'(범위
  // 위 바깥 — 아래 끝을 지킨다) · 'down'(범위 아래 바깥 — 위 끝을 지킨다) · 'mid'(가운데). 높이는 한 줄(fs × 1.6)에 날짜 줄
  // (fd × 1.25)을 더한다.
  function arrivalPill(cy, fs, fd, grow) {
    const h = fs * 1.6 + fd * 1.25
    const top = grow === 'up' ? cy + fs * 0.8 - h : grow === 'down' ? cy - fs * 0.8 : cy - h / 2
    return { top, h, nameY: top + fs * 0.8, dayY: top + fs * 1.6 + fd * 0.6 }
  }
  // 두 줄 알약 높이 ÷ 한 줄 알약 높이 — 가운데 이름 글자 크기 상한과 「필요 단축」 배지가 비킬 높이를 이만큼 키운다.
  const ARRIVAL_PILL_TALL = (1.6 + ARRIVAL_FONT_K * 1.25) / 1.6
  // </view-arrival>

  // 「반입 일정」 을 그리는 회차인가(보기 · 층 도면 · 토글 켬 — epoch 밖).
  const ARRIVAL_ON = VIEW && !FAB && data.arrivalDates === true
  // 그날 도면에 보이는 반입 전 모듈(묶음 날짜 판정의 재료) — 칠한 판정(`paintUnit` 의 class · `__visible`)을 읽는다.
  const arrivalShown = (m) => {
    const group = !m.ghost ? S.groups.get(m.id) : null
    return Boolean(group && group.__visible !== false && group.classList.contains('is-pre'))
  }
  // 한 상자의 날짜 줄과 이름 자리를 맞춘다. 낱 호기와 모듈마다 쓰는 묶음('each')만 상자 안에 쓰고, 그 밖은 이름을 가운데로
  // 돌린다. 이름이 7px 아래면(밀집 층) 날짜도 쓰지 않는다 — 날짜만 따로 7px 아래면 날짜만 숨긴다. 이 상자의 칠(반입 전 · 보임)은
  // 받은 group 에서 읽는다 — 처음 그리는 회차에는 `S.groups` 에 아직 없다(`buildGroup` 이 끝에 넣는다).
  function syncArrival(group, item) {
    const node = group.__parts && group.__parts.arrival
    if (!node) return
    const label = group.querySelector('.sle-label')
    const cy = svgTop(item) + item.h / 2
    const mode = ARRIVAL_ON && item.group && S.arrivalModes ? S.arrivalModes.get(groupKeyOf(item)) : undefined
    const on = ARRIVAL_ON && group.__visible !== false && group.classList.contains('is-pre')
      && (!mode || mode.mode === 'each')
    const hide = () => {
      if (node.style.display !== 'none') node.style.display = 'none'
      label.setAttribute('y', cy)
    }
    if (!on) return hide()
    const upp = unitsPerPx()
    const fs = unitLabelSize(item, upp)
    const words = arrivalWords(item.arrivalPlan, item.arrivalDelayed)
    const fd = Math.min(fs * ARRIVAL_FONT_K, (item.w * 0.94) / Math.max(labelEm(arrivalText(words)), 1))
    if (fs / upp < UNIT_LABEL_MIN_PX || fd / upp < UNIT_LABEL_MIN_PX) return hide()
    writeArrival(node, words)
    const lines = arrivalBoxLines(cy, fs, fd)
    label.setAttribute('y', lines.nameY)
    node.setAttribute('x', item.x + item.w / 2)
    node.setAttribute('y', lines.dayY)
    node.setAttribute('font-size', fd)
    node.style.fill = label.style.fill
    node.style.display = ''
  }
  // 날짜 글 — 「지연」 은 굵은 tspan 이다. 같은 글이면 다시 쓰지 않는다.
  function writeArrival(node, words) {
    const key = arrivalText(words)
    if (node.__arrival === key) return
    node.__arrival = key
    node.replaceChildren(document.createTextNode(words.day))
    if (words.late) {
      const late = el('tspan', { class: 'sle-arrival-late' })
      late.textContent = ' 지연'
      node.append(late)
    }
  }

  // <live-text>
  // 상태 · 차이 글자의 자리(화면 px — 상자 왼쪽 위가 0). 이름표가 서 있으면(name > 0) 이름은 그 자리 그대로이고 글자는 이름 아래
  // 띠에, 이름이 숨은 배율에서는 상자 가운데다. 가운데 글자가 위 모서리 표식(「!」 오른쪽 · 비가동 왼쪽)에 닿으면 옆으로 비킨 자리와
  // 표식 아래 띠 가운데 글자가 더 커지는 쪽을 쓴다. 겹친 호기는 오른쪽 위에 변 corner 의 삼각이 서고 「!」 가 그만큼 왼쪽으로 온다
  // (`positionUnitMarks`) — 그때는 삼각의 빗변에도 닿지 않는 자리만 쓴다. 7px 아래면 null(면 · 범례 · 풍선이 말한다).
  const LIVE_MIN_PX = 7
  const LIVE_MAX_PX = 12
  function liveSpot({ w, h, em, name, flag, offline, corner, rim, cap }) {
    const r = Math.min(7, w * 0.3, h * 0.3)
    const mark = r < 3 ? 0 : r * 2 + 1.5
    const left = offline ? mark : 0
    const right = flag ? mark + corner : 0
    const fit = (x0, x1, y0, y1) => ({
      px: Math.min((x1 - x0 - 3) / Math.max(em, 0.5), (y1 - y0) * 0.86, h * 0.46, cap, LIVE_MAX_PX), x: (x0 + x1) / 2, y: (y0 + y1) / 2,
    })
    // 글자의 오른쪽 위 끝이 삼각 밖인가(빗변은 왼쪽 위 → 오른쪽 아래, 1 은 삼각의 테).
    const clear = (s) => !corner || s.x + (s.px * em) / 2 + 1 - (w - corner) <= s.y - s.px * 0.39
    const spots = name > 0
      ? [fit(rim, w - rim, h / 2 + name * 0.6, h - rim)]
      : [
        fit(rim + left, w - rim - right, rim, h - rim),
        ...(corner && !flag ? [fit(rim + left, w - rim - corner, rim, h - rim)] : []),
        ...(left || right || corner ? [fit(rim, w - rim, Math.max(left || flag ? mark : 0, corner, rim), h - rim)] : []),
      ]
    const best = spots.filter(clear).reduce((a, b) => (!a || b.px > a.px + 0.25 ? b : a), null)
    return best && best.px >= LIVE_MIN_PX ? best : null
  }
  // 값을 다 믿을 수 없는 상자(상태 모름 · 판정 안 함 · 모델 섞어 견줌)의 빗금 길 — 상자 안에서 자른 선들의 `d`(칸 단위). 정지 중
  // 빗금(`#sle-unit-hatch`)과 반대로 왼쪽 위에서 오른쪽 아래로 기운다. 가운데 선은 비워 글자(「?」)가 선 위에 서지 않는다.
  function liveHatch(x0, top0, w0, h0, step) {
    // 선 굵기만큼 안으로 들인다 — 크게 키웠을 때 선 끝이 상자 밖으로 나오지 않는다.
    const inset = step * 0.1
    const [x, top, w, h] = [x0 + inset, top0 + inset, w0 - inset * 2, h0 - inset * 2]
    const gap = step * Math.SQRT2
    const mid = x + w / 2 - (top + h / 2)
    const half = Math.floor((w + h) / 2 / gap + 0.5)
    const out = []
    for (let k = -half; k < half; k += 1) {
      const c = mid + (k + 0.5) * gap
      const a = Math.max(x, top + c)
      const b = Math.min(x + w, top + h + c)
      if (b - a > 0.05) out.push(`M${a.toFixed(3)} ${(a - c).toFixed(3)}L${b.toFixed(3)} ${(b - c).toFixed(3)}`)
    }
    return out.join('')
  }
  // </live-text>

  // 정지 빗금 무늬 — 새 색 기준의 면 위에서는 그 상자 글자색 선이다(기본 선 색은 짙은 면에 묻힌다). 글자색이 검정 · 흰색뿐이라
  // 무늬도 둘까지이고 처음 쓸 때 짓는다. root 는 무늬를 둘 도면(인쇄는 떠 낸 사본)이다.
  function stopHatch(ink, root = svg) {
    const id = `sle-unit-hatch-${ink.slice(1).toLowerCase()}`
    if (!root.querySelector(`#${id}`)) {
      const pattern = root.querySelector('#sle-unit-hatch').cloneNode(true)
      pattern.id = id
      pattern.firstElementChild.style.stroke = ink
      root.querySelector('defs').append(pattern)
    }
    return `url(#${id})`
  }
  // 들여다볼 테의 위 겹 — 붙어 선 이웃은 나중에 그린 상자가 바깥 테를 덮어 두 변만 남는다. 테만 호기 겹 바로 위에 한 벌 더 두어
  // 네 변이 다 선다(호기의 차례는 Tab · 겹친 호기의 누름이 기대어 있어 옮기지 않는다). 겹도 테도 있을 때만 DOM 에 있다. 필터로
  // 흐린 호기는 위 겹의 테를 숨기고 제 상자의 흐린 테만 남긴다(CSS).
  function raiseWatch(group, on, ring, around) {
    const held = group.__watchRing
    if (!on) {
      if (!held) return
      const box = held.parentNode
      held.remove()
      group.__watchRing = null
      if (box && !box.childElementCount) box.remove()
      return
    }
    const rings = held || el('g', { class: 'sle-watch' })
    if (!held) {
      group.__watchRing = rings
      rings.append(el('rect', { class: 'sle-watch-out', rx: 0.4 }), el('rect', { class: 'sle-watch-in', rx: 0.4 }))
      // 겹은 늘 호기 겹 바로 뒤다 — 테마다 도면 전체를 뒤지지 않는다.
      let box = layer.nextElementSibling
      if (!box || !box.classList.contains('sle-watches')) {
        box = el('g', { class: 'sle-watches', 'aria-hidden': 'true' })
        layer.after(box)
      }
      box.append(rings)
    }
    rings.style.setProperty('--watch-w', `${ring.toFixed(2)}px`)
    rings.classList.toggle('is-filter-out', group.classList.contains('is-filter-out'))
    for (const node of rings.children) around(node)
  }
  // 판정(`item.live`)의 글자 · 빗금 · 들여다볼 테 굵기를 이 상자에 맞춘다. 부품은 빗금 · 글 · 들여다볼 테가 있는 호기에만 그때 만들고
  // 그 판정이 걷히면 부품째 걷는다 — 다른 색 기준의 도면은 DOM 이 그대로다. 글자 · 빗금 색은 면의 글자색이고, 빗금 위 글자는 면 색
  // 테를 둘러 선과 떼어 놓는다. 배율은 부르는 쪽이 재어 준다(`measure`) — 호기마다 다시 재면 그때마다 화면 배치를 새로 셈하게 된다.
  function syncLive(group, item, measure) {
    const parts = group.__parts
    const live = item.live
    const marked = Boolean(live && (live.hatch || live.text || live.watch))
    if (!parts || (!marked && !parts.liveText)) return
    const upp = measure()
    if (!parts.liveText) {
      parts.liveHatch = el('path', { class: 'sle-live-hatch' })
      parts.liveText = el('text', { class: 'sle-live-text' })
      parts.hatch.before(parts.liveHatch)
      parts.arrival.after(parts.liveText)
    }
    const top = svgTop(item)
    const hatch = Boolean(live && live.hatch)
    parts.liveHatch.style.display = hatch ? '' : 'none'
    group.classList.toggle('is-hatched', hatch)
    if (hatch) {
      group.style.setProperty('--live-fill', item.fill)
      parts.liveHatch.setAttribute('d', liveHatch(item.x, top, item.w, item.h, LIVE_HATCH_STEP))
      parts.liveHatch.style.stroke = item.ink
    }
    const watch = group.classList.contains('is-watch')
    const ring = Math.min(WATCH_PX[1], Math.max(WATCH_PX[0], (Math.min(item.w, item.h) / upp) * 0.15))
    if (watch) group.style.setProperty('--watch-w', `${ring.toFixed(2)}px`)
    else group.style.removeProperty('--watch-w')
    const exit = group.classList.contains('is-exitplan')
    // 테는 상자 바깥에 두른다 — 이름이 상자 폭을 거의 채워 안쪽에 두르면 첫 글자 · 끝 글자가 가린다. 노랑 테와 겹치면 가장자리 그대로.
    const grow = watch && !exit ? (ring / 2) * upp : 0
    const around = (node, gap) => setBox(node, item.x - gap, top - gap, item.w + gap * 2, item.h + gap * 2)
    for (const node of [parts.ringOut, parts.ring]) around(node, grow)
    raiseWatch(group, watch && !exit && group.__visible !== false, ring, (node) => around(node, grow))
    // 고른 호기 후광 · 초점 테 · 필터 테는 굵은 테 밖으로 그만큼 더 띄운다(노랑 테를 감싼 꼴은 가장자리 밖이 그 굵기의 절반이다).
    group.__watchOut = watch ? (exit ? ring / 2 + 2.25 : ring) * upp : 0
    around(parts.halo, HALO_GAP_PX * upp + group.__watchOut)
    const focusRing = group.querySelector('.sle-focus-ring')
    if (focusRing) around(focusRing, FOCUS_GAP_PX * upp + group.__watchOut)
    const filterRing = group.querySelector('.sle-filter-ring')
    if (filterRing) around(filterRing, FILTER_GAP_PX * upp + group.__watchOut)
    if (!marked) {
      // 빗금 · 글 · 테가 모두 걷힌 호기 — 테 · 후광 틈을 되돌린 뒤 부품을 치운다.
      parts.liveHatch.remove()
      parts.liveText.remove()
      delete parts.liveHatch
      delete parts.liveText
      group.style.removeProperty('--live-fill')
      return
    }
    const label = group.querySelector('.sle-label')
    const spot = live && live.text ? liveSpot({
      w: item.w / upp, h: item.h / upp, em: labelEm(live.text) * 1.06,
      name: label.style.display === 'none' ? 0 : Number(label.getAttribute('font-size')) / upp,
      flag: group.classList.contains('has-flag'), offline: group.classList.contains('is-offline'),
      corner: group.classList.contains('is-overlap') ? Math.min(CORNER_PX, (item.w / upp) * 0.4, (item.h / upp) * 0.4) : 0,
      rim: exit ? (watch ? ring / 2 + 2.25 : 2.5) : watch ? 1.25 : 0, cap: 14 * textScale(1 / upp),
    }) : null
    parts.liveText.style.display = spot ? '' : 'none'
    if (!spot) return
    if (parts.liveText.textContent !== live.text) parts.liveText.textContent = live.text
    parts.liveText.setAttribute('x', item.x + spot.x * upp)
    parts.liveText.setAttribute('y', top + spot.y * upp)
    parts.liveText.setAttribute('font-size', spot.px * upp)
    parts.liveText.style.fill = item.ink
  }

  // ---------------------------------------------------------------- 공식과 견주기(층 상세 보기, 순수 함수)
  // 파이썬 `services/layout_overlay.layout_compare` 가 낸 재료(`data.compare` — epoch 밖)를 그릴 꼴로 바꾼다(설계 8-3). 점선 상자
  // (`ghosts` — 기준 쪽 자리)는 꼬리표가 없으면 지금 상자(boxOf)와 가운데끼리 가는 선으로 잇고, 꼬리표가 있으면 상자 왼쪽 위에
  // 꼬리표를 단다. 들어온 호기(`arrivals`)는 지금 상자 왼쪽 위에 꼬리표다. 좌표는 데이터(왼쪽 아래 원점) → SVG(위 원점, canvasH)로
  // 뒤집고, 꼬리표 글자 크기 fs 는 화면 px 를 데이터 단위로 바꾼 값이다. `tests/test_space_layout_compare.py` 가 아래 두 표시 줄
  // 사이를 떼어 node 로 돌린다 — 바깥 이름을 쓰지 않는다.
  // <view-compare>
  function compareShapes(compare, boxOf, canvasH, fs) {
    const shapes = []
    // 빈 값(null·빈 글)은 0 이 아니라 숫자 아님이다.
    const n = (v) => (v === null || v === undefined || v === '' ? NaN : Number(v))
    const finite = (b) => Boolean(b) && [b.x, b.y, b.w, b.h].every((v) => typeof v === 'number' && Number.isFinite(v))
    const tagAt = (b, text) => ({ kind: 'tag', x: b.x, y: canvasH - (b.y + b.h) - fs * 0.35, text: String(text) })
    for (const ghost of (compare && compare.ghosts) || []) {
      const box = { x: n(ghost.x), y: n(ghost.y), w: n(ghost.w), h: n(ghost.h) }
      if (!finite(box)) continue
      shapes.push({ kind: 'box', x: box.x, y: canvasH - (box.y + box.h), w: box.w, h: box.h })
      if (ghost.tag) {
        shapes.push(tagAt(box, ghost.tag))
        continue
      }
      const now = boxOf(String(ghost.id))
      if (!finite(now)) continue
      shapes.push({
        kind: 'line',
        x1: box.x + box.w / 2, y1: canvasH - (box.y + box.h / 2),
        x2: now.x + now.w / 2, y2: canvasH - (now.y + now.h / 2),
      })
    }
    for (const arrival of (compare && compare.arrivals) || []) {
      const now = boxOf(String(arrival.id))
      if (finite(now) && arrival.tag) shapes.push(tagAt(now, arrival.tag))
    }
    // 이웃한 차이 호기의 꼬리표가 서로 덮지 않게, 앞 꼬리표와 겹치는 꼬리표는 한 줄씩 위로(캔버스 위로 넘치면 아래로) 옮긴다 —
    // 가까운 줄부터 위·아래 차례로 비는 줄을 찾는다(글자 폭은 어림 — 한글·화살표 1em, 그 밖 0.62em). 못 찾으면 제자리다.
    const wide = (code) => code >= 0x2190 || (code >= 0x1100 && code <= 0x11ff)
    const tagWidth = (text) => [...text].reduce((sum, ch) => sum + (wide(ch.codePointAt(0)) ? 1 : 0.62), 0) * fs
    const lineH = fs * 1.25
    const placed = []
    const span = (shape, y) => ({ x0: shape.x, x1: shape.x + tagWidth(shape.text), y0: y - fs, y1: y + fs * 0.25 })
    const hits = (a) => placed.some((b) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1)
    for (const shape of shapes) {
      if (shape.kind !== 'tag') continue
      let y = shape.y
      if (hits(span(shape, y))) {
        const tries = []
        for (let k = 1; k <= 8; k += 1) tries.push(shape.y - k * lineH, shape.y + k * lineH)
        const free = tries.find((candidate) => candidate - fs >= 0 && candidate <= canvasH && !hits(span(shape, candidate)))
        if (free !== undefined) y = free
      }
      shape.y = y
      placed.push(span(shape, y))
    }
    return shapes
  }
  // </view-compare>

  // 단축키 표(한 곳) — 도구 줄 「단축키」 판이 지금 화면의 줄만 「키조합 : 기능」 으로 그린다. 화면 넷: vf 층 보기 · vb FAB 보기 ·
  // ef 층 편집 · eb FAB 편집. 키를 더하거나 고치면 이 표도 고친다. `tests/test_space_editor_shortcuts_js.py` 가 아래 두 표시 줄 사이를
  // 떼어 node 로 돌린다 — 바깥 이름을 쓰지 않는다.
  // <shortcuts>
  const SHORTCUTS = [
    ['Ctrl+휠', '확대 · 축소', 'vf vb ef eb'],
    ['+ · −', '확대 · 축소', 'vf vb ef eb'],
    ['0', '전체 보기', 'vf vb ef eb'],
    ['화면 고정 중 휠', '도면 옮기기', 'vf vb ef eb'],
    ['화면 고정 중 Shift+휠', '도면 가로로 옮기기', 'vf vb ef eb'],
    ['방향키', '화면 옮기기', 'vf vb'],
    ['Tab', '다음 호기로', 'vf'],
    ['Tab', '다음 층 블록으로', 'vb'],
    ['Enter · Space', '초점 둔 호기 고르기', 'vf'],
    ['Enter · Space', '초점 둔 층 열기', 'vb'],
    ['Esc', '고르기 풀기', 'vf'],
    ['호기 두 번 클릭', '호기 정보 창 열기', 'vf ef'],
    ['← · →', '페이더에서 기준일 하루', 'vf'],
    ['PageUp · PageDown', '페이더에서 기준일 한 달', 'vf'],
    ['Home · End', '페이더에서 기준일 범위 끝', 'vf'],
    ['Ctrl+Z', '실행 취소', 'ef eb'],
    ['Ctrl+A', '전체 고르기', 'ef eb'],
    ['Ctrl · Shift+클릭', '고르기에 더하기 · 빼기', 'vf ef eb'],
    ['빈 곳 끌기', '사각형으로 여러 개 고르기', 'ef eb'],
    ['Tab · Enter', '초점 옮겨 고르기', 'ef eb'],
    ['Ctrl+Enter', '고르기에 더하기 · 빼기', 'vf ef eb'],
    ['Esc', '붓 내리기 · 고르기 풀기', 'ef eb'],
    ['방향키', '고른 것 옮기기', 'ef eb'],
    ['Shift+방향키', '고른 것 다섯 칸 옮기기', 'ef eb'],
    ['Ctrl+방향키', '고른 것 크기 바꾸기', 'ef eb'],
    ['Delete', '빼기 · 지우기', 'ef eb'],
    ['Ctrl+C · Ctrl+V', '도면 요소 복사 · 붙여넣기', 'ef eb'],
    ['Alt+Shift+C', '서식 복사(Ctrl+Shift+C 도)', 'ef eb'],
    ['Alt+Shift+V', '서식 붙여넣기(Ctrl+Shift+V 도)', 'ef eb'],
    ['Shift+H', '좌우 뒤집기', 'ef eb'],
    ['Shift+V', '상하 뒤집기', 'ef eb'],
    ['Ctrl+Shift+]', '고른 것 맨 앞으로', 'ef eb'],
    ['Ctrl+]', '고른 것 앞으로', 'ef eb'],
    ['Ctrl+[', '고른 것 뒤로', 'ef eb'],
    ['Ctrl+Shift+[', '고른 것 맨 뒤로', 'ef eb'],
    ['Shift+모서리 끌기', '도형 비율 유지', 'ef eb'],
    ['Alt 누른 채 끌기', '정렬선에 붙이지 않기', 'ef eb'],
    ['Space+끌기', '화면 옮기기', 'ef eb'],
    ['칩 Ctrl+클릭', '미배치 칩 더하기 · 빼기', 'ef'],
    ['칩 Shift+클릭', '미배치 칩 범위 고르기', 'ef'],
    ['칩 Ctrl+Shift+클릭', '미배치 칩 범위 더하기', 'ef'],
    ['칩 Enter', '미배치 칩을 도면 가운데에 놓기', 'ef'],
    ['칩 Space', '미배치 칩 고르기(Ctrl · Shift 도)', 'ef'],
    ['창 칸 두 번 클릭 · F2', '호기 정보 칸 열기(글자를 치면 바로)', 'ef'],
    ['창 칸 Enter · Tab', '칸 확정하고 다음 칸으로', 'ef'],
    ['창 칸 Esc', '칸 고치기 취소', 'ef'],
    ['창 칸 Delete', '칸 비우기', 'ef'],
  ]
  // 그 화면(`vf`·`vb`·`ef`·`eb`)에서 쓸 수 있는 줄 — [키조합, 기능].
  function shortcutRows(screen) {
    return SHORTCUTS.filter((row) => row[2].split(' ').includes(screen)).map((row) => [row[0], row[1]])
  }
  // 같은 호기를 움직이지 않고 이 시간 안에 두 번 눌렀는가. `last` 는 지난 누름 { id, at }.
  const DOUBLE_PRESS_MS = 400
  function isDoublePress(last, id, now) {
    return Boolean(last) && last.id === id && now - last.at <= DOUBLE_PRESS_MS
  }
  // React 판 켬 깃발 판의 줄(개편 1차 views-35 · 38) — evenGap 이면 「Alt 누른 채 끌기」 줄 글이 정렬선과 같은 간격 붙임을 함께
  // 끈다고 적고, distance 면 층 화면(vf · ef)에 거리 줄 하나를 더한다(편집은 Alt 줄 다음, 보기는 끝). words 면 「실행 취소」 줄 글을
  // 「되돌리기」 로 쓴다(낱말 표 N-1). 깃발이 없으면 `shortcutRows` 그대로다(지금 앱 판).
  const FLAGGED_ALT_TEXT = '정렬선 · 같은 간격에 붙이지 않기'
  const DISTANCE_ROW = ['Alt 누른 채(끌지 않을 때)', '두 호기 사이 거리', 'vf ef']
  function flaggedShortcutRows(screen, flags) {
    const on = flags || {}
    const named = (does) => (on.words && does === '실행 취소' ? '되돌리기' : does)
    const rows = shortcutRows(screen).map(([combo, does]) => [combo, on.evenGap && combo === 'Alt 누른 채 끌기' ? FLAGGED_ALT_TEXT : named(does)])
    if (on.distance && DISTANCE_ROW[2].split(' ').includes(screen)) {
      const at = rows.findIndex((row) => row[0] === 'Alt 누른 채 끌기')
      rows.splice(at < 0 ? rows.length : at + 1, 0, [DISTANCE_ROW[0], DISTANCE_ROW[1]])
    }
    return rows
  }
  // </shortcuts>

  // 두 옆 칸·스크롤 고정의 판정(순수 함수). `tests/test_space_editor_panels_js.py` 가 아래 두 표시 줄 사이를 떼어 node 로
  // 돌린다 — 바깥 이름을 쓰지 않는다.
  // <side-panels>
  // 칸 폭 한계 — 최소 lo, 최대 min(hi, 편집기 폭 × hiShare)(최소보다 작지 않게), 기본 clamp(defLo, 편집기 폭 × defShare,
  // defHi)(한계 안으로).
  function panelBounds(editorW, spec) {
    const width = Math.max(0, Number(editorW) || 0)
    const hi = Math.max(spec.lo, Math.min(spec.hi, width * spec.hiShare))
    const def = Math.max(spec.defLo, Math.min(spec.defHi, width * spec.defShare))
    return { lo: spec.lo, hi, def: Math.max(spec.lo, Math.min(hi, def)) }
  }
  // 칸 폭을 한계 안으로(정수 px). 값이 없거나(null) 수가 아니면 기본 폭 — 끄는 동안 0 아래로 간 값은 최소다.
  function clampPanel(px, bounds) {
    const n = Number(px)
    const value = px !== null && px !== undefined && px !== '' && Number.isFinite(n) ? n : bounds.def
    return Math.round(Math.max(bounds.lo, Math.min(bounds.hi, value)))
  }
  // 저장값 읽기 — {'<범위>.<모드>': {left|right: {w, min}}}. 꼴이 다른 칸은 버린다(폭은 0 초과 4000 이하의 수, 접힘은 참일 때만).
  function storedPanels(raw) {
    let value = null
    try {
      value = JSON.parse(raw || 'null')
    } catch {
      value = null
    }
    const out = {}
    if (!value || typeof value !== 'object' || Array.isArray(value)) return out
    for (const [mode, sides] of Object.entries(value)) {
      if (!/^(floor|fab)\.(edit|view)$/.test(mode) || !sides || typeof sides !== 'object') continue
      const kept = {}
      for (const side of ['left', 'right']) {
        const state = sides[side]
        if (!state || typeof state !== 'object') continue
        const w = typeof state.w === 'number' && Number.isFinite(state.w) && state.w > 0 && state.w <= 4000 ? Math.round(state.w) : null
        kept[side] = { w, min: state.min === true }
      }
      out[mode] = kept
    }
    return out
  }
  // 칸막이 키 — 왼쪽 칸은 → 가, 오른쪽 칸은 ← 가 넓힌다(한 걸음 16px, Shift 64px). Home 최대 · End 최소 · Enter 접기. 그 밖의
  // 키는 null(놓아 둔다).
  function splitKey(key, shift, side, now, bounds) {
    const step = shift ? 64 : 16
    const grow = side === 'left' ? 'ArrowRight' : 'ArrowLeft'
    const shrink = side === 'left' ? 'ArrowLeft' : 'ArrowRight'
    if (key === grow) return { width: now + step }
    if (key === shrink) return { width: now - step }
    if (key === 'Home') return { width: bounds.hi }
    if (key === 'End') return { width: bounds.lo }
    if (key === 'Enter') return { fold: true }
    return null
  }
  // 두 칸을 다 넓혀 무대가 stageMin 아래로 가면 마지막에 끈 칸(last)부터, 그래도 모자라면 다른 칸을 줄인다(칸마다 그 최소
  // `lo` 까지 — 접힌 칸은 폭 · lo 가 0 이다). 칸막이는 펼친 칸에만 있다(split).
  function fitPanels(editorW, left, right, last, stageMin, split) {
    let l = left.w
    let r = right.w
    const room = () => editorW - l - r - (left.open ? split : 0) - (right.open ? split : 0)
    let over = stageMin - room()
    for (const side of last === 'left' ? ['left', 'right'] : ['right', 'left']) {
      if (over <= 0) break
      if (side === 'left') {
        const cut = Math.min(over, Math.max(0, l - left.lo))
        l -= cut
        over -= cut
      } else {
        const cut = Math.min(over, Math.max(0, r - right.lo))
        r -= cut
        over -= cut
      }
    }
    return { left: Math.round(l), right: Math.round(r) }
  }
  // 끄는 칸의 최대 폭 — 다른 칸과 칸막이 둘을 빼고 무대 stageMin 을 남긴 만큼(그 칸 최소보다 작지 않게).
  function dragLimit(editorW, otherW, splits, stageMin, lo) {
    return Math.max(lo, Math.floor(editorW - otherW - splits - stageMin))
  }
  // 스크롤 고정 무대 높이 — 창 높이에서 무대 위 끝과 아래 몫(상태 줄 높이 + 12px)을 뺀 만큼, 최소 minH.
  function lockHeight(viewportH, stageTop, statusH, minH) {
    const below = Math.max(0, Number(statusH) || 0) + 12
    return Math.max(minH, Math.floor(Number(viewportH) - Number(stageTop) - below))
  }
  // 스크롤 고정 때 편집기 맨 위가 설 자리(창 위에서 px) — 가림 끝(화면 탭 줄 아래 끝, 없으면 머리 띠 72) + 8.
  function lockTop(coverBottom) {
    return Math.round(Math.max(72, Number(coverBottom) || 0)) + 8
  }
  // 점(x, y)이 상자 안인가(경계 포함, 넓이 없는 상자는 아님) — 도면의 호기를 오른쪽 칸에 끌어 놓으면 미배치로.
  function insideRect(rect, x, y) {
    return Boolean(rect) && rect.width > 0 && rect.height > 0
      && x >= rect.left && x <= rect.right && y >= rect.top && y <= rect.bottom
  }
  // </side-panels>
  // 「호기 정보」 창의 표 판정(순수 함수, 2026-11-03 사용자 요청 — 고른 호기의 칸과, 칸마다 엑셀 자동 필터 꼴로 거른 호기
  // 목록·도면 강조). 표 재료는 파이썬 `services/space_unit_sheet.unit_sheet`(칸 [{name, type}], 줄 [{id, group, cells}])다.
  // `tests/test_space_unit_sheet_js.py` 가 아래 두 표시 줄 사이를 `// <module-tiling>` 구획(자연 정렬 `naturalCompare`)과 함께
  // 떼어 node 로 돌린다 — 그 밖의 바깥 이름을 쓰지 않는다. 필터 꼴: {칸 이름: {values?: [열쇠], from?, to?}} — values 가 있으면
  // 그 값 가운데 하나(칸 안 OR), from·to 는 날짜·숫자 칸의 범위(양 끝 포함, 빈 끝은 열림)이고 칸끼리는 AND 다.
  // <unit-sheet>
  // 칸 값의 비교 열쇠 — 빈 값(null·빈 글)은 ''(「(빈칸)」 한 항목), 글은 앞뒤 공백을 걷고 소문자(엑셀 자동 필터처럼 대소문자를
  // 가리지 않는다), 수는 수 글이다.
  function sheetKey(value) {
    if (value === null || value === undefined) return ''
    if (typeof value === 'number') return Number.isFinite(value) ? String(value) : ''
    return String(value).trim().toLowerCase()
  }
  // 칸 값의 보이는 글 — 수는 소수 둘째 자리까지, 빈 값은 ''.
  function sheetText(value) {
    if (value === null || value === undefined) return ''
    if (typeof value === 'number') return Number.isFinite(value) ? String(Math.round(value * 100) / 100) : ''
    return String(value).trim()
  }
  const rangeEnd = (value) => (value === null || value === undefined ? '' : String(value).trim())
  // 범위가 걸렸는가(한 끝이라도 있으면).
  function sheetRangeOn(rule) {
    return Boolean(rule) && (rangeEnd(rule.from) !== '' || rangeEnd(rule.to) !== '')
  }
  // 값이 범위 안인가 — 날짜는 「YYYY-MM-DD」 글로, 숫자는 수로 견준다. 범위가 없으면 늘 참, 있으면 빈 값·꼴이 다른 값은 거짓.
  function inRange(value, rule, type) {
    if (!sheetRangeOn(rule)) return true
    const from = rangeEnd(rule.from)
    const to = rangeEnd(rule.to)
    if (type === 'number') {
      if (typeof value !== 'number' || !Number.isFinite(value)) return false
      const lo = from === '' ? -Infinity : Number(from)
      const hi = to === '' ? Infinity : Number(to)
      if (Number.isNaN(lo) || Number.isNaN(hi)) return false
      return value >= lo && value <= hi
    }
    if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false
    return (from === '' || value >= from) && (to === '' || value <= to)
  }
  // 칸 하나의 필터가 걸렸는가 — 값 고르기(빈 목록이어도 — 아무것도 고르지 않음)나 범위.
  const sheetRuleOn = (rule) => Boolean(rule) && (Array.isArray(rule.values) || sheetRangeOn(rule))
  // 걸린 칸 이름(이 표에 있는 칸만, 칸 차례).
  function sheetActive(columns, filters) {
    return (columns || []).map((column) => column.name).filter((name) => sheetRuleOn((filters || {})[name]))
  }
  // 필터에 맞는 줄(받은 차례). `skip` 칸의 필터는 보지 않는다(그 칸 값 목록은 다른 칸 필터만 지난 줄에서 — 엑셀처럼).
  function sheetMatch(rows, columns, filters, skip) {
    const rules = []
    for (const [index, column] of (columns || []).entries()) {
      const rule = (filters || {})[column.name]
      if (column.name === skip || !sheetRuleOn(rule)) continue
      rules.push({ index, type: column.type, rule, keys: Array.isArray(rule.values) ? new Set(rule.values.map(String)) : null })
    }
    if (!rules.length) return [...(rows || [])]
    return (rows || []).filter((row) => rules.every(({ index, type, rule, keys }) => {
      const value = row.cells[index]
      if (keys && !keys.has(sheetKey(value))) return false
      return inRange(value, rule, type)
    }))
  }
  // 칸 값 목록 — [{key, text, count}]. 대소문자만 다른 글은 한 항목(처음 만난 꼴로 보인다), 빈 값은 「(빈칸)」 으로 맨 뒤.
  // 차례는 숫자 칸이면 수, 그 밖은 설비명 자연 정렬(`naturalCompare` — 날짜 글은 글 차례가 날짜 차례다).
  function distinctValues(rows, index, type) {
    const seen = new Map()
    for (const row of rows || []) {
      const value = row.cells[index]
      const key = sheetKey(value)
      const found = seen.get(key)
      if (found) found.count += 1
      else seen.set(key, { key, text: key === '' ? '(빈칸)' : sheetText(value), count: 1, value })
    }
    const list = [...seen.values()]
    list.sort((a, b) => {
      if ((a.key === '') !== (b.key === '')) return a.key === '' ? 1 : -1
      const na = typeof a.value === 'number'
      const nb = typeof b.value === 'number'
      if (type === 'number' && na && nb) return a.value - b.value
      if (na !== nb) return na ? -1 : 1
      return naturalCompare(a.text, b.text)
    })
    return list.map(({ key, text, count }) => ({ key, text, count }))
  }
  // 고른 호기의 줄 — 파이썬 `space_layout.picked_unit_rows` 와 같은 규칙: 그 설비 줄, Main 설비 모듈이면 같은 Main 설비 줄
  // 전부이고 누른 것이 첫 줄, 나머지는 설비명 자연 정렬(같으면 받은 차례). 없는 설비면 빈 목록.
  function pickedRows(rows, id) {
    const list = rows || []
    const first = list.find((row) => row.id === id)
    if (!first) return []
    const parent = first.group
    return list
      .map((row, index) => [row, index])
      .filter(([row]) => row.id === id || (parent && row.group === parent))
      .sort((a, b) => (Number(a[0].id !== id) - Number(b[0].id !== id)) || naturalCompare(a[0].id, b[0].id) || a[1] - b[1])
      .map(([row]) => row)
  }
  // 창 줄 누르기가 고를 호기(차례 — 앞이 기준). 칸을 고치는 배치 편집의 「고른 호기」 탭(`keep`)은 고른 것을 그대로 두고 누른 호기를
  // 앞에 세워 기준만 바꾼다 — 고름이 좁아지면 보이는 줄이 바뀌어 표가 다시 그려지고, 같은 자리의 두 번째 누름이 다른 줄에 떨어진다.
  // 누른 호기와 같은 묶음의 고른 모듈은 고르기(`onePerGroup`)가 앞의 것 하나로 접는다. 그 밖은 누른 호기 하나다.
  function sheetRowPick(selection, id, keep) {
    return keep ? [id, ...(selection || []).filter((one) => one !== id)] : [id]
  }
  // 여럿 고른 호기(배치 편집)의 줄 — 고른 차례로 `pickedRows` 를 잇고 같은 줄은 한 번만.
  function pickedRowsMany(rows, ids) {
    const out = []
    const seen = new Set()
    for (const id of ids || []) {
      for (const row of pickedRows(rows, id)) {
        if (seen.has(row.id)) continue
        seen.add(row.id)
        out.push(row)
      }
    }
    return out
  }
  // 「고른 호기」 탭이 보일 호기 id(고른 차례 — 앞이 기준, 마지막에 누른 것). 배치 편집은 고른 것 모두, 층 보기는 앞의 하나(호기 정보
  // 줄 · 필요 단축 칸 `notePick` 과 같은 호기). 머리 「고른 호기 n개 · m줄」 의 n · 탭 수 · 줄은 모두 이 id 에서 센다.
  function sheetPickIds(ids, view) {
    return view ? (ids || []).slice(0, 1) : ids || []
  }
  // 도면에서 강조할 호기 — 필터가 하나라도 걸렸으면 맞는 줄의 id 묶음, 아니면 null(강조 없음).
  function sheetHits(rows, columns, filters) {
    if (!sheetActive(columns, filters).length) return null
    return new Set(sheetMatch(rows, columns, filters).map((row) => row.id))
  }
  // 칸 값 글 → 줄 수(「도면」 칸 — 배치·미배치·…), 처음 만난 차례.
  function countBy(rows, index) {
    const out = new Map()
    for (const row of rows || []) {
      const text = sheetText(row.cells[index])
      out.set(text, (out.get(text) || 0) + 1)
    }
    return out
  }
  // 창 자리·크기를 편집기 몸(bodyW × bodyH) 안으로 — 폭·높이는 최소(minW·minH, 몸보다 크면 몸)와 몸 사이, 자리는 창 전체가
  // 몸 안에 들게(접힌 창은 제목 줄 높이 headH 만큼). 값이 수가 아니면 기본(def)이다.
  function clampSheet(win, def, bodyW, bodyH, minW, minH, headH) {
    const pick = (value, fallback) => (typeof value === 'number' && Number.isFinite(value) ? value : fallback)
    const width = Math.max(0, Number(bodyW) || 0)
    const height = Math.max(0, Number(bodyH) || 0)
    const w = Math.round(Math.max(Math.min(minW, width), Math.min(width, pick(win && win.w, def.w))))
    const h = Math.round(Math.max(Math.min(minH, height), Math.min(height, pick(win && win.h, def.h))))
    const tall = win && win.min ? Math.min(h, headH) : h
    const x = Math.round(Math.max(0, Math.min(width - w, pick(win && win.x, def.x))))
    const y = Math.round(Math.max(0, Math.min(height - tall, pick(win && win.y, def.y))))
    return { x, y, w, h }
  }
  // 창이 무대를 덮을 때 고른 호기가 창 밑에 들면 옮길 거리(화면 px, 양수면 화면을 그쪽으로 민다) — 무대에서 창이 덮지 않은
  // 띠(위·아래·왼쪽·오른쪽) 가운데 가장 넓은 띠의 가운데로. 창이 무대와 겹치지 않거나 호기가 창과 겹치지 않으면 null. 사각형은
  // {left, top, right, bottom}.
  function clearOfSheet(stage, win, rect) {
    const meet = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom
    if (!stage || !win || !rect || !meet(stage, win) || !meet(win, rect)) return null
    const bands = [
      { left: stage.left, right: stage.right, top: stage.top, bottom: Math.max(stage.top, win.top) },
      { left: stage.left, right: stage.right, top: Math.min(stage.bottom, win.bottom), bottom: stage.bottom },
      { left: stage.left, right: Math.max(stage.left, win.left), top: stage.top, bottom: stage.bottom },
      { left: Math.min(stage.right, win.right), right: stage.right, top: stage.top, bottom: stage.bottom },
    ]
    const area = (b) => Math.max(0, b.right - b.left) * Math.max(0, b.bottom - b.top)
    const best = bands.reduce((a, b) => (area(b) > area(a) ? b : a))
    if (!area(best)) return null
    return {
      dx: (rect.left + rect.right) / 2 - (best.left + best.right) / 2,
      dy: (rect.top + rect.bottom) / 2 - (best.top + best.bottom) / 2,
    }
  }
  // 저장값 읽기 — 창 {x, y, w, h, min}(수는 유한한 것만), 상태 {open, tab, hl, filters}(필터는 글 칸 이름 → 값 열쇠 글
  // 목록·범위 글만). 꼴이 다르면 기본.
  function storedSheetWin(raw) {
    let value = null
    try {
      value = JSON.parse(raw || 'null')
    } catch {
      value = null
    }
    const num = (n) => (typeof n === 'number' && Number.isFinite(n) ? n : null)
    if (!value || typeof value !== 'object' || Array.isArray(value)) return { x: null, y: null, w: null, h: null, min: false }
    return { x: num(value.x), y: num(value.y), w: num(value.w), h: num(value.h), min: value.min === true }
  }
  function storedSheetState(raw) {
    let value = null
    try {
      value = JSON.parse(raw || 'null')
    } catch {
      value = null
    }
    const out = { open: false, tab: 'picked', hl: true, filters: {} }
    if (!value || typeof value !== 'object' || Array.isArray(value)) return out
    out.open = value.open === true
    out.tab = value.tab === 'filter' ? 'filter' : 'picked'
    out.hl = value.hl !== false
    const filters = value.filters && typeof value.filters === 'object' && !Array.isArray(value.filters) ? value.filters : {}
    for (const [name, rule] of Object.entries(filters)) {
      if (!rule || typeof rule !== 'object') continue
      const kept = {}
      if (Array.isArray(rule.values)) kept.values = rule.values.filter((key) => typeof key === 'string')
      if (typeof rule.from === 'string' && rule.from.trim()) kept.from = rule.from.trim()
      if (typeof rule.to === 'string' && rule.to.trim()) kept.to = rule.to.trim()
      if (sheetRuleOn(kept)) out.filters[name] = kept
    }
    return out
  }
  // 내려받는 CSV 글 칸의 Excel 지킴 — 수식 꼴 글(`=` · `+` · `@` 나 수가 아닌 `-` 로 시작, 앞에 `'` 가 이어져도)만 앞에 `'` 하나를
  // 붙인다. 「모든 칸」 을 짓는 파이썬 `services/excel_csv.guard_formula_text` 와 같은 규칙이다(사례 `tests/fixtures/excel_csv_cases.json`
  // 을 함께 읽는다). 수인 `-`(-5 · -1,234 · -3.2%)와 `-` 만으로 된 글은 Excel 이 수식으로 읽지 않아 그대로 둔다.
  function sheetGuardText(text) {
    const body = text.replace(/^'+/, '')
    const plain = /^-(?:(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][-+]?[0-9]+)?%?$/
    const formula = /^[=+@]/.test(body) || (body.startsWith('-') && !plain.test(body) && !/^-+$/.test(body))
    return formula ? `'${text}` : text
  }
  // 창의 칸·줄 → CSV 글(BOM 없음 — 내려받을 때 붙인다). 값은 창이 받은 그대로(날짜 「YYYY-MM-DD」 글, 수는 수 글, 빈 값은 빈칸)이고 글 값과
  // 머리만 Excel 지킴을 거친다. 쉼표·큰따옴표·줄바꿈이 든 칸은 큰따옴표로 싸고 안의 큰따옴표는 둘로 적는다(파이썬 `csv` 의
  // QUOTE_MINIMAL 과 같다). 줄 끝은 LF 이고 마지막 줄 뒤에도 붙는다(pandas `to_csv` 와 같은 꼴).
  function sheetCsv(columns, rows) {
    const cell = (value) => {
      const text = value === null || value === undefined ? '' : typeof value === 'number' ? (Number.isFinite(value) ? String(value) : '') : sheetGuardText(String(value))
      return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text
    }
    const lines = [columns.map((column) => cell(column.name)).join(',')]
    for (const row of rows) lines.push(row.cells.map(cell).join(','))
    return `${lines.join('\n')}\n`
  }
  // 「CSV」 를 감추나 — 설비 화면 내려받기 등급 밖이면 파이썬이 `csvHidden` 을 싣고 「모든 칸」 글은 싣지 않는다(2026-11-18
  // 접속 등급). 「보이는 줄」 은 창이 받은 줄로 브라우저가 짓는 내려받기라 단추 · 펼침 · 내려받기가 모두 이 판정 하나를 본다.
  function sheetCsvHidden(sheet) {
    return Boolean(sheet && sheet.csvHidden)
  }
  // </unit-sheet>
  // 「호기 정보」 창이 바꾼 도면 강조에 시선을 끌 대상(순수 함수, 2026-11-12 Space 시안 보드 답 5-2 · 5-3 — 설계 규칙 UI-NAV-02).
  // 강조 대상은 묶음 열쇠다 — Main 설비 모듈 묶음은 묶음 하나, 묶음이 아닌 호기는 자기 id(`keyOf`). before · after 는 앞뒤
  // 강조의 호기 id 묶음(Set 또는 배열, 강조가 없으면 null) — 필터는 맞은 호기, 줄 누르기는 고른 호기다. seen(id) 는 이 층 도면에
  // 보이는가(보기는 기준일 · 겹쳐 숨김까지), most 는 셈의 끝이다. 셈은 화면 밖까지 이 층 도면에 보이는 대상 전부(묶음 1대)이고,
  // 보이는 대상이 앞과 같으면(같은 묶음의 다른 모듈 줄을 누름 · 숨은 호기만 바뀐 거르기) 걸지 않는다. 돌려주는 것은 걸 묶음 열쇠
  // (처음 만난 차례), 없거나 most 를 넘으면 []. 화면 안인지는 그리는 쪽이 본다. `tests/test_space_attract_pick_js.py` 가 아래 두
  // 표시 줄 사이를 떼어 node 로 돌린다 — 바깥 이름을 쓰지 않는다.
  // <attract-pick>
  function attractKeys(ids, keyOf, seen) {
    const keys = []
    const known = new Set()
    for (const id of ids || []) {
      if (!seen(id)) continue
      const key = keyOf(id)
      if (known.has(key)) continue
      known.add(key)
      keys.push(key)
    }
    return keys
  }
  function attractPick(before, after, keyOf, seen, most) {
    const next = attractKeys(after, keyOf, seen)
    if (!next.length || next.length > most) return []
    const prev = new Set(attractKeys(before, keyOf, seen))
    if (prev.size === next.length && next.every((key) => prev.has(key))) return []
    return next
  }
  // </attract-pick>
  // 배치 편집 「호기 정보」 창 칸 고치기의 판정(순수 함수, 2026-11-12 Space 시안 보드 답 5-4 ~ 5-6). data `sheetEdit`(파이썬
  // `services/space_sheet_edit.sheet_edit_data` — 고칠 칸 `cols` · 칸 꼴 `kinds` · 창에서만 잠그는 칸 `fixed` · 잠금 갈래 → 칸 `locks` ·
  // 갈래 → 까닭 `reasons` · 줄 id → {t: 원래 글, k: 잠금 갈래, g: 모듈 묶음} `rows` · 이어지지 않는 줄 까닭 `missing` · 같이 바뀌는 칸
  // `shared` · 묶음 → 줄 수 `groups`)와 고친 칸 지도(`sheetEditKey` → {id, col, text})·판정(`sheetEditVerdict`)만 본다. 칸끼리 · 줄끼리
  // 규칙은 파이썬에만 있다(`check_sheet_cells`) — 여기는 잠금 · 고를 값까지다(설비 마스터 표 JS 와 같은 몫). `tests/test_space_unit_sheet_js.py`
  // 가 아래 두 표시 줄 사이를 떼어 node 로 돌린다 — 바깥 이름을 쓰지 않는다.
  // <sheet-edit>
  function sheetEditKey(id, col) {
    return `${id}\u0000${col}`
  }
  // 그 칸이 잠긴 까닭('' 이면 고칠 수 있다) — 창에서만 잠그는 칸, 고칠 칸 밖 · 편집본에 이어지지 않는 줄, 표와 같은 잠금 갈래 차례다.
  function sheetEditLock(edit, id, col) {
    if (!edit) return ''
    const fixed = edit.fixed || {}
    if (Object.prototype.hasOwnProperty.call(fixed, col)) return String(fixed[col] || '')
    const row = (edit.rows || {})[id]
    if (!row || !(edit.cols || []).includes(col)) return String(edit.missing || '')
    for (const kind of row.k || []) {
      if (((edit.locks || {})[kind] || []).includes(col)) return String((edit.reasons || {})[kind] || '잠긴 칸입니다')
    }
    return ''
  }
  // 그 칸의 원래 글(편집본 값 — 창 칸처럼 자르지 않는다). 없으면 ''.
  function sheetEditOriginal(edit, id, col) {
    const row = edit ? (edit.rows || {})[id] : null
    const at = edit ? (edit.cols || []).indexOf(col) : -1
    return row && at >= 0 && Array.isArray(row.t) && row.t[at] !== null && row.t[at] !== undefined ? String(row.t[at]) : ''
  }
  // 고르기 칸에 고를 수 있는 값(빈 값을 받는 칸은 앞에 '') — 그 밖의 칸은 null(글로 친다).
  function sheetEditChoices(edit, col) {
    const kind = edit ? (edit.kinds || {})[col] : null
    if (!kind || kind.kind !== 'choice') return null
    return [...(kind.blank === false ? [] : ['']), ...(kind.options || []).map(String)]
  }
  // 칸 하나를 확정한 뒤 — 원래 글과 같으면 지도에서 뺀다. { cells: 새 지도, before: 앞의 항목(없었으면 null), changed: 보이는 글이 바뀜 }.
  // 고르기 칸에 목록 밖 값이 오면 그대로 둔다(changed 거짓).
  function sheetEditPut(cells, edit, id, col, text) {
    const key = sheetEditKey(id, col)
    const before = cells.get(key) || null
    const original = sheetEditOriginal(edit, id, col)
    const choices = sheetEditChoices(edit, col)
    if (sheetEditLock(edit, id, col) || (choices && text !== original && !choices.includes(text))) return { cells, before, changed: false }
    const next = new Map(cells)
    if (text === original) next.delete(key)
    else next.set(key, { id, col, text })
    return { cells: next, before, changed: (before ? before.text : original) !== text }
  }
  // 되돌리기 — 앞의 항목으로(없었으면 뺀다).
  function sheetEditRestore(cells, key, before) {
    const next = new Map(cells)
    if (before) next.set(key, { id: before.id, col: before.col, text: before.text })
    else next.delete(key)
    return next
  }
  // 적용값 · 확인 요청의 `cells` — 고친 차례.
  function sheetEditPayload(cells) {
    return [...cells.values()].map((cell) => ({ id: cell.id, col: cell.col, text: cell.text }))
  }
  // 판정 몸(파이썬 `verdict_payload` — {blocked: [{id, col, text, rule, message}], follow: [{id, col, text}]}) → 칸 열쇠 지도 둘.
  function sheetEditVerdict(body) {
    const blocked = new Map()
    const follow = new Map()
    for (const item of (body && body.blocked) || []) {
      blocked.set(sheetEditKey(String(item.id), String(item.col)), { text: String(item.text ?? ''), message: String(item.message || '') })
    }
    for (const item of (body && body.follow) || []) follow.set(sheetEditKey(String(item.id), String(item.col)), String(item.text ?? ''))
    return { blocked, follow }
  }
  // 막힌 칸 수 — 판정이 짚은 글이 지금 고친 글과 같은 칸만(다시 고친 칸은 다음 판정을 기다린다).
  function sheetEditBlocked(cells, verdict) {
    if (!verdict) return 0
    let count = 0
    for (const [key, cell] of cells) {
      const hit = verdict.blocked.get(key)
      if (hit && hit.text === cell.text) count += 1
    }
    return count
  }
  // 칸 하나의 표지 — 보일 글(`shown` 은 받은 표의 글), 고친 칸(같이 바뀐 형제 포함) · 잠긴 칸 · 막힌 칸, 풍선 글, 「묶음」(같이 바뀌는
  // 칸이고 모듈 둘 이상인 묶음 줄이면 그 묶음 이름).
  function sheetEditMark(edit, cells, verdict, id, col, shown) {
    const key = sheetEditKey(id, col)
    const lock = sheetEditLock(edit, id, col)
    const held = cells.get(key)
    const hit = held && verdict ? verdict.blocked.get(key) : undefined
    const blocked = Boolean(hit && hit.text === held.text)
    const follow = !held && verdict ? verdict.follow.get(key) : undefined
    const row = edit ? (edit.rows || {})[id] : null
    const name = row && row.g && (edit.shared || []).includes(col) ? String(row.g) : ''
    const size = name ? Number((edit.groups || {})[name]) || 0 : 0
    const group = size > 1 ? name : ''
    return {
      text: held ? held.text : follow !== undefined ? follow : shown,
      edited: Boolean(held) || follow !== undefined,
      locked: Boolean(lock),
      blocked,
      group,
      tip: blocked ? hit.message : lock || (group ? `같은 Main 설비(${group}) 모듈 ${size}줄에 함께` : ''),
    }
  }
  // 창 안 키가 실행 취소인가 — 배치 편집(보기 아님)에서 입력 칸(input · select · textarea) 밖의 Ctrl(⌘)+Z 다(Shift 를 더해도 —
  // 편집기 몸의 실행 취소와 같은 판정). key 는 {ctrl, meta, key, tag(초점 받은 요소의 tagName)}.
  function sheetEditUndoKey(view, key) {
    if (view || !key || !(key.ctrl || key.meta)) return false
    return String(key.key || '').toLowerCase() === 'z' && !['INPUT', 'SELECT', 'TEXTAREA'].includes(String(key.tag || ''))
  }
  // 「되돌리기」 단추의 사건 하나(`event` {type, button, dropped, detail})를 받아 click 을 삼킬 표지 `swallow` 를 넘긴다 — {swallow,
  // run}, run 이 참이면 실행 취소다. 누름 시작(pointerdown)이 열린 칸의 바꾸는 글을 버렸으면(`dropped`) 그 누름의 click 은 친 글
  // 버리기 하나라 삼킨다. 표지는 pointerdown 마다 새로 정하고 click 이 쓰고 걷는다 — pointerleave · pointercancel 로 풀지 않는다
  // (터치는 손을 떼면 pointerleave 가 click 보다 먼저 오고, 마우스도 나갔다 들어와 떼면 click 이 온다). 키보드 · 코드의 click
  // (detail 0)은 누름이 아니라 삼키지 않는다 — 누르다 단추 밖에서 떼어 남은 표지가 다음 Enter 를 먹지 않게.
  function sheetUndoPress(swallow, event) {
    if (event.type === 'pointerdown') return { swallow: event.button === 0 && Boolean(event.dropped), run: false }
    if (event.type === 'click') return { swallow: false, run: !(swallow && event.detail > 0) }
    return { swallow: Boolean(swallow), run: false }
  }
  // </sheet-edit>
  // 「호기 정보」 창 칸 확인 보내기(순수 — 2026-11-20 사용자 결정 Q3 · 설계 규칙집 7-1: 잇달아 고친 칸은 잠깐 모아 보내고, 칸
  // 떠남 · 「적용」 직전 · 떠나기 신호 때는 곧바로 보낸다). 상자(`box` — `createSheetSend`)는 상태만 쥐고 바깥 몫은 `env` 다:
  // {sendMs — 묶음 쉼(0 이하면 곧바로), retryMs — 판정을 기다리는 시간, pollMs — 회차가 도는 동안 다시 볼 간격, quietMs — 다시
  // 보내기 전 회차 표지가 「돌지 않음」 이어야 할 시간, setTimeout · clearTimeout, current — 타이머가 부를 지금 env, seq — 지금 seq,
  // body — 보낼 요청(고친 칸이 없으면 null), send, quiet — 회차 표지가 「돌지 않음」 이 된 뒤 흐른 ms(도는 동안 null —
  // `sheetRunQuiet`), settled — 기다림이 걷혔을 때}. 확인은 트리거(`sheetCheck`)라 앞 회차 끝 직후 몇 ms ~ 수십 ms 안에 보낸 것은
  // 프런트가 요청 전에 지워 서버에 닿지 않을 수 있다(화면 탭 줄 `lostSelect` 와 같은 까닭). 그래서 보낸 seq 의 판정이 `retryMs`
  // 안에 오지 않으면, 회차가 끝나고 `quietMs` 동안 조용한 뒤에 같은 요청을 한 번만 다시 보낸다 — 다시 보낸 것이 회차 끝 창에 떨어져
  // 또 지워지지 않게. 서버는 같은 마운트의 같은 · 옛 seq 를 거른다(`_dispatch_sheet_check`). 보낼 것이 남았거나(`due`) 판정을
  // 기다리는(`wait`) 동안은 떠나기 명부의 busy 다(`leave.js`). `tests/test_space_sheet_send_js.py` 가 아래 두 표시 줄 사이를 떼어
  // node 로 돌린다 — 바깥 이름을 쓰지 않는다.
  // <sheet-send>
  function createSheetSend() {
    return { due: false, timer: 0, wait: null, retry: 0 }
  }
  function sheetSendBusy(box) {
    return Boolean(box && (box.due || box.wait))
  }
  // 칸 고침 하나를 싣는다 — `now` 면 곧바로, 아니면 마지막 고침 뒤 `sendMs` 조용할 때 보낸다.
  function sheetSendQueue(box, env, now) {
    box.due = true
    env.clearTimeout(box.timer)
    box.timer = 0
    if (now || !(env.sendMs > 0)) {
      sheetSendFlush(box, env)
      return
    }
    box.timer = env.setTimeout(() => {
      box.timer = 0
      sheetSendFlush(box, env.current())
    }, env.sendMs)
  }
  // 묶음을 곧바로 보낸다. 보낼 것이 없으면 보내지 않고 `settled` 만 부른다 — 기다릴 판정도 없을 때 받은 떠나기 신호가 다음
  // 고침을 묶지 않는 채로 남지 않게(판정을 기다리는 중이면 busy 라 그대로다).
  function sheetSendFlush(box, env) {
    env.clearTimeout(box.timer)
    box.timer = 0
    if (!box.due) {
      env.settled()
      return
    }
    box.due = false
    const body = env.body()
    if (body) sheetSendOut(box, env, body, false)
    else env.settled()
  }
  function sheetSendOut(box, env, body, again) {
    box.wait = { seq: body.seq, body, again }
    env.send(body)
    sheetSendArm(box, env, env.retryMs)
  }
  function sheetSendArm(box, env, ms) {
    env.clearTimeout(box.retry)
    box.retry = env.setTimeout(() => {
      box.retry = 0
      sheetSendRetry(box, env.current())
    }, ms)
  }
  // 기다리던 판정이 오지 않았다 — 그 뒤 다시 고쳤으면(seq 가 다름) 그 묶음이 새로 보내므로 걷고, 회차가 돌면 `pollMs` 마다 다시
  // 본다. 다시 보낸 것도 오지 않았으면 걷는다(「적용」 이 같은 판정을 한 번 더 한다). 아니면 회차 표지가 `quietMs` 동안 「돌지
  // 않음」 일 때까지 기다렸다가 같은 요청을 한 번 다시 보낸다 — 그 사이 다른 회차가 돌면 그 끝에서 다시 센다.
  function sheetSendRetry(box, env) {
    const wait = box.wait
    if (!wait) return
    if (wait.seq !== env.seq()) {
      box.wait = null
      env.settled()
      return
    }
    const quiet = env.quiet()
    if (quiet === null) {
      sheetSendArm(box, env, env.pollMs)
      return
    }
    if (wait.again) {
      box.wait = null
      env.settled()
      return
    }
    if (quiet < env.quietMs) {
      sheetSendArm(box, env, env.quietMs - quiet)
      return
    }
    sheetSendOut(box, env, wait.body, true)
  }
  // 「적용」 을 보냈다 — 기다리던 확인의 다시 보냄을 `retryMs` 뒤로 미룬다. 적용 판정(거부면 `sheetRefused`)이 그 칸을 먼저 판정하고,
  // 받은 거부가 기다림을 걷는다(`sheetSendHeard`) — 다시 보낸 확인이 거부 뒤에 닿아 같은 막힌 칸을 한 번 더 알리지 않게. 적용도
  // 닿지 않았으면 미룬 뒤에 그대로 다시 보낸다.
  function sheetSendDefer(box, env) {
    if (box.wait) sheetSendArm(box, env, env.retryMs)
  }
  // 회차 표지(Streamlit 뿌리의 회차 상태)가 「돈다」 · 「돌지 않음」 으로 바뀐 때(`at`)를 적는다 — 다시 보내기 전 조용한 틈을 잰다.
  function createSheetRun(running, now) {
    return { running: Boolean(running), at: now }
  }
  function markSheetRun(run, running, now) {
    if (run.running === Boolean(running)) return
    run.running = Boolean(running)
    run.at = now
  }
  // 회차 표지가 「돌지 않음」 이 된 뒤 흐른 ms — 도는 동안은 null.
  function sheetRunQuiet(run, now) {
    return run.running ? null : now - run.at
  }
  // 그 seq 까지의 판정이 왔다 — 기다림을 걷는다. 참이면 걷었다.
  function sheetSendHeard(box, env, seq) {
    if (!box.wait || !(seq >= box.wait.seq)) return false
    env.clearTimeout(box.retry)
    box.retry = 0
    box.wait = null
    return true
  }
  // 고친 칸이 0개 · 새 도면 · 마운트 내림 — 묶음과 기다림을 모두 걷는다(보내지 않는다).
  function sheetSendStop(box, env) {
    env.clearTimeout(box.timer)
    env.clearTimeout(box.retry)
    box.timer = 0
    box.retry = 0
    box.due = false
    box.wait = null
  }
  // </sheet-send>
  // 채우기·글자: 「필요 단축」 구간(표시된 호기) → 지연(빨강) → 보관(검정) → 파이썬이 색 기준·체크로 정한 면(체크한
  // 그룹색, 아니면 기본 회색). 「필요 단축」 을 켠 동안(ASOF_PINNED)은 지연·보관 면을 칠하지 않는다(결정 D12).
  function unitColors(item, st) {
    if (item.layer) return { fill: `var(--sle-short-${item.layer}-fill)`, ink: `var(--sle-short-${item.layer}-ink)` }
    if (st.delay && !ASOF_PINNED) return { fill: 'var(--sle-unit-delay-fill)', ink: 'var(--sle-unit-delay-ink)' }
    if (st.storage && !ASOF_PINNED) return { fill: 'var(--sle-unit-storage-fill)', ink: 'var(--sle-unit-storage-ink)' }
    return { fill: item.fill || 'var(--sle-unit-default-fill)', ink: item.ink || 'var(--sle-unit-default-ink)' }
  }
  const color = (item) => unitColors(item, unitState(item, S.asOf)).fill
  // 풍선·선택 줄의 상태 이름과 판정 글자. 상태 이름(`stage`)은 일정 기준이고 판정(보기 화면만)은 기준일의
  // 실물(실적) 기준이라 따로 적되, 이름이 이미 말하는 뜻은 거듭 적지 않는다 — 이름이 「반출/이설 예정」이거나
  // 정지만 적힌 「정지 예정」이면 도면 이탈 날짜를 이름에 붙이고, 「정지」·「보관 설비」·「운영 비가동」이면
  // 정지 중·보관·운영 비가동 낱말을 뺀다. 상태 이름은 파이썬이 쥔 기준일(S.dataAsOf)의 것이다 — 페이더로 다른 날을
  // 보는 동안에는 이름 뒤에 「(그날 기준)」을 달고 이름으로 낱말을 빼지 않는다(판정 낱말은 지금 칠한 날의 것).
  // 판정 한 마디 — 「고장(가상 데이터)」 · 「−14% · 들여다볼 설비(가상 데이터)」(앞의 글은 서버가 다 짓는다). 자세한 줄(`live.lines`)은 풍선에만 선다.
  const liveWords = (live) => `${live.name}${LIVE_MARK ? `(${LIVE_MARK})` : ''}`
  function unitWords(item) {
    const named = item.stage || ''
    if (!VIEW) return { stage: named, words: '' }
    const current = !S.dataAsOf || S.dataAsOf === S.asOf
    const stage = current ? named : ''
    const st = unitState(item, S.asOf)
    const exitNamed = st.exitPlan && (stage === '반출/이설 예정' || (stage === '정지 예정' && !item.stopOn))
    const words = item.live ? [liveWords(item.live)] : []
    if (!st.real) words.push('반입 전(실물 없음)', arrivalTipWords(item.arrivalPlan, item.arrivalDelayed))
    if (st.exitPlan && !exitNamed) words.push(`반출/이설 예정 ${item.exitOn}`)
    if (st.stopped && stage !== '정지') words.push('정지 중')
    if (st.delay) words.push('지연')
    if (st.storage && stage !== '보관 설비') words.push('보관')
    if (st.offline && stage !== '운영 비가동') words.push('운영 비가동')
    if (st.flag) words.push('미확인(오늘 기준)')
    const label = !current && named ? `${named}(${S.dataAsOf} 기준)` : exitNamed ? `${stage} ${item.exitOn}` : stage
    return { stage: label, words: words.join(' · ') }
  }
  const zoneColor = (m) => (m.keepOut ? 'var(--sle-danger)' : markColors[m.color] || markColors.gray || 'gray')
  const W = () => S.canvas.w
  const H = () => S.canvas.h
  const margin = () => Math.max(W(), H()) * VIEW_MARGIN
  // 전체 보기(z=1)의 viewBox: 영역+여백을 무대 px 비율로 넓힌 상자. 비율이 무대와 같아 SVG 안에 빈 띠가 없고,
  // getScreenCTM 의 배율이 가로·세로 같아 끌기·손잡이 좌표가 그대로 맞는다.
  const baseBox = () => {
    const pad = margin()
    let bw = W() + pad * 2
    let bh = H() + pad * 2
    const port = S.port
    if (port && port.w >= 1 && port.h >= 1) {
      const aspect = port.w / port.h
      if (bw / bh < aspect) bw = bh * aspect
      else bh = bw / aspect
    }
    return { w: bw, h: bh }
  }
  const viewW = () => baseBox().w / S.view.z
  const viewH = () => baseBox().h / S.view.z
  // 데이터는 왼쪽 아래가 원점(Y 위로), SVG 는 왼쪽 위가 원점이다.
  const svgTop = (item) => H() - (item.y + item.h)
  const el = (tag, attrs) => {
    const node = document.createElementNS(NS, tag)
    for (const [k, v] of Object.entries(attrs || {})) node.setAttribute(k, String(v))
    return node
  }
  const isFocused = (node) => node.getRootNode().activeElement === node
  const toUser = (event) => {
    const matrix = svg.getScreenCTM()
    if (!matrix) return null
    const point = svg.createSVGPoint()
    point.x = event.clientX
    point.y = event.clientY
    const p = point.matrixTransform(matrix.inverse())
    return { x: p.x, top: p.y }
  }
  const unitsPerPx = () => {
    const matrix = svg.getScreenCTM()
    return matrix && matrix.a ? 1 / matrix.a : 0.1
  }
  // 글자 폭 어림(em). 한글은 1, 나머지는 0.6.
  const emWidth = (text) => [...text].reduce((sum, ch) => sum + (ch.charCodeAt(0) >= 0x1100 ? 1 : 0.6), 0)
  // 호기 이름표의 글자 폭(em). 이름표와 같은 서체·굵기(600, `.sle-label`)를 캔버스로 재고 이름마다 한 번
  // 기억한다 — 글자 수 어림은 한글·굵은 대문자를 덜 쳐서 이름이 상자를 넘어 옆 상자 이름과 붙어 보였다.
  // 재지 못하면 어림이다. 서체를 아직 받는 중에 잰 값은 기억하지 않는다(받은 뒤 다시 잰다).
  const labelEm = (text) => {
    const memo = S.labelEm || (S.labelEm = new Map())
    if (memo.has(text)) return memo.get(text)
    let em = emWidth(text)
    try {
      const ctx = S.measureCtx || (S.measureCtx = document.createElement('canvas').getContext('2d'))
      if (ctx) {
        ctx.font = `600 100px ${getComputedStyle(host).fontFamily}`
        const measured = ctx.measureText(text).width / 100
        if (measured > 0) em = measured
      }
    } catch (error) {
      em = emWidth(text)
    }
    if (!document.fonts || document.fonts.status === 'loaded') memo.set(text, em)
    return em
  }
  const snapshot = (item) => ({
    x: item.x, y: item.y, w: item.w, h: item.h, placed: item.placed, moveTo: item.moveTo, sizeGuessed: item.sizeGuessed,
    sizeFrom: item.sizeFrom, rot: item.rot, label: item.label, group: item.group, color: item.color, hatch: item.hatch, keepOut: item.keepOut,
    link: item.link, fontSize: item.fontSize, fontColor: item.fontColor, borderStyle: item.borderStyle, labelAlign: item.labelAlign,
    // 모양 값은 바꿀 때마다 새 객체로 갈아 끼운다(제자리에서 고치지 않는다) — 기록이 같은 객체를 쥐어도 된다.
    look: item.look,
  })
  // 층 블록 글자: 첫 줄은 이름(없으면 연결 층), 다음 줄은 배치·미배치 대수. 풍선에는 점유율까지.
  const blockHead = (item) => item.label || item.link || '연결 없음'
  // 비활성 층을 가리키는 블록의 사유 글. 연결 층의 `linkStats.inactive` 에서 온다 — 사람이 직접 적은 글(20자까지, 옛 코드는
  // 「사용 안 함」·「생산라인 아님」)이라 늘 textContent·title 로만 싣는다(HTML 로 읽지 않는다). 회색 빗금으로 그리고 보기에서
  // 눌러도 열지 않는다(그 층은 층 목록 표 「비활성 층」에서 연다). 사용 층이면 빈 글.
  const blockOff = (item) => (item && item.kind === 'block' && item.link && LINK_STATS[item.link] && LINK_STATS[item.link].inactive) || ''
  // 블록 안 사유 줄은 BLOCK_OFF_CHARS 글자까지 — 넘으면 앞을 남기고 「…」 로 줄인다(글자 맞춤이 긴 줄 하나에 끌려 작아지지 않게).
  // 자른 끝의 빈칸은 뗀다. 풍선·선택 줄에는 다 보인다. 글자는 코드 포인트로 센다(이모지 반쪽이 남지 않게).
  const BLOCK_OFF_CHARS = 8
  const clipOff = (text) => {
    const chars = Array.from(String(text))
    return chars.length > BLOCK_OFF_CHARS ? `${chars.slice(0, BLOCK_OFF_CHARS - 1).join('').trimEnd()}…` : String(text)
  }
  // 블록 글자의 위 줄(이름·대수 — 비활성 블록은 이름·사유)과 단축 줄. 비활성 블록은 대수 줄 대신 사유다(대수는 풍선에
  // 남는다). 「필요 단축」 을 켠 동안은 대수 줄 뒤에 단축 줄(`short` — 「단축 3대 · 최대 −18일」, 비활성 층에는 오지 않는다)이
  // 붙는다 — 크기는 따로 맞춘다(`blockTextLayout`).
  const blockLines = (item) => {
    const stats = LINK_STATS[item.link] || {}
    if (blockOff(item)) return { main: [String(blockHead(item)), clipOff(blockOff(item))], short: '' }
    return { main: [blockHead(item), stats.placed, stats.unplaced].filter(Boolean).map(String), short: stats.short ? String(stats.short) : '' }
  }
  const opensFloor = (item) => Boolean(VIEW && FAB && item && item.kind === 'block' && item.link && !blockOff(item))
  const blockTip = (item) => {
    const stats = LINK_STATS[item.link] || {}
    // 「공식과 견주기」 를 켠 회차에는 공식과 자리가 다른 설비 수 한 줄(`stats.layout` — 「가정 배치 n대 다름」)이, 「필요 단축」 을
    // 켠 동안은 단축 줄(`stats.short` — 비활성 층에는 오지 않는다)이 붙는다.
    if (blockOff(item)) return [blockHead(item), '비활성', blockOff(item), stats.placed, stats.unplaced, stats.layout].filter(Boolean).join(' · ')
    const parts = [blockHead(item), stats.placed, stats.unplaced, stats.occupancy, stats.short, stats.layout].filter(Boolean)
      .map((part) => (part === stats.short && LIVE_MARK ? `${part}(${LIVE_MARK})` : part))
    return parts.join(' · ') + (opensFloor(item) ? ' · 누르면 열기' : '')
  }
  const hasSize = (item) => Number.isFinite(item.w) && item.w > 0 && Number.isFinite(item.h) && item.h > 0
  const unitTip = (item) => {
    const { stage, words } = unitWords(item)
    return `${item.label} · ${stage}${words ? ` · ${words}` : ''}${item.detail ? ` · ${item.detail}` : ''}${item.group ? ` · Main 설비 ${item.group}` : ''}${item.arrived ? ' · 다른 층에서 옴' : ''}${item.live ? item.live.lines.filter(([, value]) => value !== item.live.name).map(([name, value]) => `\n${name} ${value}`).join('') : ''}`
  }
  const sameGeometry = (a, b) => a.x === b.x && a.y === b.y && a.w === b.w && a.h === b.h
  const sameNumber = (p, q) => p === q || (Number.isNaN(p) && Number.isNaN(q))
  const sameSize = (a, b) => sameNumber(a.w, b.w) && sameNumber(a.h, b.h)
  // 이 층 도면에 서 있는가. 다른 층으로 보낸 호기는 좌표를 지닌 채 이 층에서만 빠진다.
  const onCanvas = (m) => m.placed && !m.moveTo
  // Main 설비로 묶은 모듈 행은 한 덩어리다. 묶음이 없으면 자기 하나.
  const members = (item) => (item.group ? [...S.items.values()].filter((m) => m.group === item.group) : [item])
  // 그 id 의 호기 — 편집기 호기, 아니면 숨은 모듈(`S.ghosts`). 되돌리기·끌기 취소가 둘을 함께 되돌린다.
  const itemOf = (id) => S.items.get(id) || S.ghosts.get(id)
  // 묶음 열쇠 — 처음 받은 Main 설비 이름. 묶음 이름을 바꿔도 숨은 모듈과 이어진다.
  const groupKeyOf = (m) => {
    const o = S.original.get(m.id)
    return (o && o.group) || m.group || null
  }
  // 묶음의 숨은 모듈 — 이 층에 상자가 있지만 도면 대상이 아닌 형제(레이아웃표시 N·도면 이탈 …). 그리지 않고 고르지 않지만
  // 바둑판의 제 칸을 차지하고 묶음과 함께 옮겨진다(파이썬 `EditorInputs.ghosts`).
  const ghostsOf = (item) => {
    const key = groupKeyOf(item)
    return key ? [...S.ghosts.values()].filter((g) => g.group === key) : []
  }
  const placedMembers = (item) => members(item).filter(onCanvas)
  // 고른 것들. S.selected 는 그중 기준(마지막으로 누른) 것이다.
  const selectedItems = () => [...S.selection].map((id) => S.items.get(id)).filter(Boolean)
  // 함께 움직일 것: 고른 것과 그 모듈 묶음 전체(이 층 도면에 선 것만).
  const expanded = (list) => {
    const out = new Map()
    for (const item of list) for (const m of placedMembers(item)) out.set(m.id, m)
    return [...out.values()]
  }
  const bbox = (list) => {
    const box = { minX: Infinity, minY: Infinity, maxR: -Infinity, maxT: -Infinity }
    for (const m of list) {
      box.minX = Math.min(box.minX, m.x)
      box.minY = Math.min(box.minY, m.y)
      box.maxR = Math.max(box.maxR, m.x + m.w)
      box.maxT = Math.max(box.maxT, m.y + m.h)
    }
    return box
  }
  // 좌표를 캔버스 안·정밀도 안으로 맞춘다. 크기 먼저, 그다음 위치(위치 상한이 크기에 달려 있다). 발자국은 띠 쪽을 FOOT_BAND, 길이 쪽을
  // FOOT_MIN_LENGTH 이상으로 먼저 묶는다(`footFitted` — 숫자 칸 · Ctrl+방향키 · 서식 크기 · 붙여넣기 · 넣기 · 돌리기가 모두 여기를 지난다).
  const fit = (item) => {
    if (item.kind === 'footprints') Object.assign(item, footFitted(item.rot, item.w, item.h))
    item.w = floorTo(clamp(roundTo(item.w), Math.min(minSize(), W()), W()))
    item.h = floorTo(clamp(roundTo(item.h), Math.min(minSize(), H()), H()))
    item.x = clamp(roundTo(item.x), 0, floorTo(W() - item.w))
    item.y = clamp(roundTo(item.y), 0, floorTo(H() - item.h))
  }
  // 묶음 전체가 영역 안에 남도록 이동량을 자른다. 묶음 모양은 그대로다.
  const clampShift = (box, dx, dy) => ({
    dx: clamp(dx, -box.minX, W() - box.maxR),
    dy: clamp(dy, -box.minY, H() - box.maxT),
  })
  // 자리·크기가 같은가. 미배치끼리는 크기만 견준다(좌표가 NaN 이다).
  const sameSpot = (a, b) => a.placed === b.placed && (a.placed ? sameGeometry(a, b) : sameSize(a, b))

  // Main 설비 **모듈 묶음** — 이 편집기의 모듈과 숨은 모듈을 합쳐 둘 이상인 묶음(2026-10-23 사용자 요청). 사람이 고치는 것은
  // 묶음 범위(이 층 도면에 선 모듈의 바깥 상자)뿐이고, 안의 모듈은 범위를 바둑판으로 똑같이 나눈 칸에 자동으로 선다. 칸
  // 자리는 지금 자리를 지킨다(`assignModuleCells` — 이미 바둑판이면 제 칸, 새로 놓을 때만 자연 정렬). 모듈 하나만 옮기거나
  // 키우는 길은 없다 — 고르기·끌기·방향키·숫자 칸·서랍·빼기·다른 층 보내기가 모두 묶음째다. 바둑판이 아닌 옛 묶음은 읽을 때
  // 바꾸지 않고, 처음 옮기거나 키울 때(범위가 실제로 바뀔 때) 그 범위로 다시 놓는다. 파이썬 `parse_editor_apply` 가 같은
  // 규칙으로 견준다(한 눈금 안이면 바로잡고, 더 다르면 거부한다). 돌려주는 목록에는 숨은 모듈(`ghost`)도 든다.
  const moduleMembers = (item) => {
    if (!item || !isUnit(item) || !item.group || item.ghost) return null
    const list = [...members(item), ...ghostsOf(item)]
    return list.length >= 2 ? list : null
  }
  // 묶음 열쇠 → 이 편집기의 모듈 수(숨은 모듈 포함, 한 번 훑어 센다 — 호기마다 `members` 를 부르지 않게).
  const groupCounts = () => {
    const counts = new Map()
    const add = (key) => counts.set(key, (counts.get(key) || 0) + 1)
    for (const m of S.items.values()) if (isUnit(m) && m.group) add(groupKeyOf(m))
    for (const g of S.ghosts.values()) add(g.group)
    return counts
  }
  // 보기 화면에서 이 층 도면에 그린 모듈이 둘 이상인 묶음의 모듈인가 — 고르면 모듈 후광 없이 묶음 둘레 실선 하나다(2026-11-12
  // 사용자 요청 5-1). `markSelection`(후광 빼기)과 `drawSelectionBox`(실선 상자)가 같은 판정을 쓴다. 그린 모듈이 하나뿐인 묶음은
  // 낱 호기처럼 후광이다. 편집 화면은 거짓(묶음 범위 테두리 — `groupCounts`).
  const viewBundled = (m) => VIEW && isUnit(m) && Boolean(m.group) && placedMembers(m).length >= 2
  // 범위를 정밀도·최소 크기(칸마다 최소 크기 한 칸 — 열·행 × 1 눈금)·영역 안으로 맞춘다. 크기 먼저, 그다음 위치.
  function fitRange(r, count) {
    const [cols, rows] = moduleGrid(count)
    const w = Math.min(Math.max(roundTo(r.w), cols / SCALE), floorTo(W()))
    const h = Math.min(Math.max(roundTo(r.h), rows / SCALE), floorTo(H()))
    return { x: clamp(roundTo(r.x), 0, floorTo(W() - w)), y: clamp(roundTo(r.y), 0, floorTo(H() - h)), w, h }
  }
  // 묶음 범위 — 이 층 도면에 선 모듈(숨은 모듈 포함)의 바깥 상자. 보이는 모듈이 도면에 하나도 없으면(서랍·다른 층) null.
  function groupRange(mods) {
    if (!mods.some((m) => !m.ghost && onCanvas(m))) return null
    const b = bbox(mods.filter(onCanvas))
    return fitRange({ x: b.minX, y: b.minY, w: b.maxR - b.minX, h: b.maxT - b.minY }, mods.length)
  }
  // 바둑판 순수 함수에 넘길 모양 {name, x, y, w, h, placed}.
  const slotView = (m) => ({ name: m.id, x: m.x, y: m.y, w: m.w, h: m.h, placed: onCanvas(m) })
  // 지금 자리를 지키는 칸 배정(`assignModuleCells`).
  const groupSlots = (mods) => assignModuleCells(mods.map(slotView), SCALE)
  const setSpots = (mods, spots) => {
    const at = new Map(spots.map((spot) => [spot.name, spot]))
    for (const m of mods) {
      const spot = at.get(m.id)
      m.x = spot.x
      m.y = spot.y
      m.w = spot.w
      m.h = spot.h
      m.placed = true
    }
  }
  // 범위 바둑판의 제 칸(slots — 없으면 지금 자리 배정)에 모듈을 모두 세운다(좌표 없던 형제·숨은 모듈도 이때 놓인다).
  function layModules(mods, range, slots = groupSlots(mods)) {
    setSpots(mods, layModuleGroup(range, mods.map((m) => m.id), slots, SCALE))
  }
  // 묶음 g {mods, range, slots} 를 새 범위 to 로 다시 놓는다. 범위가 눈금까지 그대로면 다시 놓지 않고 거짓이다 — befores 를
  // 주면(끌기) 처음 값으로 되돌린다(끌다 제자리로 돌아온 때).
  function relayGroup(g, to, befores) {
    const spots = relaidGroup(g.mods.map((m) => m.id), g.slots, g.range, to, SCALE)
    if (spots) { setSpots(g.mods, spots); return true }
    if (befores) for (const m of g.mods) Object.assign(m, befores.get(m.id))
    return false
  }
  // 바둑판 그대로인가 — 모듈이 모두 도면에 서 있고 바깥 상자를 나눈 칸(지금 자리 배정)과 눈금까지 같다. 이름 차례는 보지
  // 않는다(칸 모양만).
  function isTiled(mods) {
    return tileDeviation(mods.map(slotView), SCALE) === 0
  }
  // 움직일 단위. 모듈 묶음은 묶음 하나(모든 모듈과 범위), 나머지는 이 층 도면에 선 호기·요소 하나씩이다. `box` 는 모두를
  // 감싼 상자(묶음은 범위)다.
  function movePlan(list) {
    const groups = new Map()
    const loose = new Map()
    for (const item of list) {
      const mods = moduleMembers(item)
      if (!mods) {
        for (const m of placedMembers(item)) loose.set(m.id, m)
        continue
      }
      const key = groupKeyOf(item)
      if (groups.has(key)) continue
      const range = groupRange(mods)
      if (range) groups.set(key, { mods, range, slots: groupSlots(mods) })
    }
    const parts = [...groups.values()]
    const shells = [...loose.values(), ...parts.map((g) => g.range)]
    // items 에는 숨은 모듈도 든다(되돌리기·끌기 취소 기록). 그릴 것은 `redraw` 가 거른다.
    return {
      loose: [...loose.values()],
      groups: parts,
      items: [...loose.values(), ...parts.flatMap((g) => g.mods)],
      box: shells.length ? bbox(shells) : null,
    }
  }
  // 모듈 묶음은 선택에 한 대만 둔다 — 고르는 단위가 묶음이다(모듈 하나만 고르는 길이 없다). 앞에 온 것이 남는다.
  function onePerGroup(ids) {
    const seen = new Set()
    return ids.filter((id) => {
      const item = S.items.get(id)
      const key = item && isUnit(item) && item.group ? `g:${item.group}` : `i:${id}`
      if (seen.has(key)) return false
      seen.add(key)
      return true
    })
  }
  // 캔버스를 줄이지 못하게 하는 것마다 차지한 가장 먼 오른쪽·위 — 도면에 놓인 호기·요소(drawn), 도면에 안 보이는 호기(hidden —
  // 숨은 모듈은 묶음과 함께 옮겨지므로 지금 자리, 처음 자리와 편집기 밖 호기는 RESERVED), 가정 설비 시나리오 배치(OVERLAY_LIMITS).
  function extentParts() {
    const drawn = { right: 0, top: 0 }
    const hidden = { right: RESERVED.right, top: RESERVED.top }
    for (const [list, into] of [[S.items.values(), drawn], [S.ghosts.values(), hidden]]) {
      for (const item of list) {
        if (!onCanvas(item)) continue
        into.right = Math.max(into.right, item.x + item.w)
        into.top = Math.max(into.top, item.y + item.h)
      }
    }
    return { drawn, hidden, overlay: OVERLAY_LIMITS }
  }
  // 놓인 호기·요소 · 안 보이는 호기 · 가정 배치가 차지한 가장 먼 오른쪽·위. 캔버스는 이보다 작게 줄일 수 없다.
  const extents = () => {
    const parts = extentParts()
    let right = Math.max(parts.drawn.right, parts.hidden.right)
    let top = Math.max(parts.drawn.top, parts.hidden.top)
    for (const o of parts.overlay) { right = Math.max(right, o.right); top = Math.max(top, o.top) }
    return { right: ceilTo(right), top: ceilTo(top) }
  }
  // 캔버스를 한 축(axis — 'right' | 'top')의 하한 limit(ceil 맞춘 값) 아래로 줄이지 못한 까닭 — 하한에 닿은 것 모두를 「 · 」 로
  // 잇는다(「호기·요소」 · 「도면에 안 보이는 호기」 · 「가정 설비 시나리오 「이름」 배치」). 뒤 조사는 부르는 쪽이 `withJosa` 로 고른다.
  function canvasLimitWords(axis, limit, parts, ceil) {
    const reach = (value) => ceil(value) >= limit - 1e-9
    const words = []
    if (reach(parts.drawn[axis])) words.push('호기·요소')
    if (reach(parts.hidden[axis])) words.push('도면에 안 보이는 호기')
    for (const o of parts.overlay) if (reach(o[axis])) words.push(`가정 설비 시나리오 「${o.name}」 배치`)
    return words.length ? words.join(' · ') : '호기·요소'
  }

  // ---------------------------------------------------------------- Main 설비명(모듈 묶음 이름표)
  // 모듈 묶음(모듈 둘 이상)의 범위에 Main 설비명을 그린다(2026-10-23 사용자 요청). 고른 적이 없는 묶음은 그 모양의 처음
  // 위치(`groupLabelDefault` — 한 줄 묶음은 범위 바깥 위, 두 줄 이상은 범위 정가운데)이고, 묶음마다 가운데·범위 바깥 바로
  // 위·아래를 고른다(배치 편집 선택 칸). 고른 위치(저장된 행 포함)는 묶음 열쇠(`groupKeyOf` — 처음 Main 설비 이름)로
  // `S.groupLabels` 에 쥐고, 적용값 `groupLabels` 는 이 층에 남는 묶음마다 [{group: 열쇠, position}] 이다(파이썬
  // `next_group_labels` 가 이름 바꿈을 따라 층 위치 목록으로 합치고, 처음 위치는 행을 두지 않는다). 보기 화면은 기준일에
  // 묶음의 모듈이 하나도 보이지 않으면 이름도 숨긴다.
  const labelIn = (map, key, count) => (map.has(key) ? pickOr(map.get(key), GROUP_LABEL_POSITIONS) : groupLabelDefault(count))
  const groupLabelOf = (key, count = groupCounts().get(key) || 0) => labelIn(S.groupLabels, key, count)
  // 이 편집기의 모듈 묶음 — 열쇠 → 대표 호기(편집기 호기, 숨은 모듈 아님). 한 번 훑는다.
  function moduleGroups() {
    const out = new Map()
    const counts = groupCounts()
    for (const m of S.items.values()) {
      if (!isUnit(m) || !m.group) continue
      const key = groupKeyOf(m)
      if (!out.has(key) && (counts.get(key) || 0) >= 2) out.set(key, m)
    }
    return out
  }
  // 처음 값에서 바뀐 묶음 수.
  function groupLabelChangeCount() {
    const counts = groupCounts()
    let count = 0
    for (const key of moduleGroups().keys()) {
      const n = counts.get(key) || 0
      if (labelIn(S.groupLabels, key, n) !== labelIn(S.originalGroupLabels, key, n)) count += 1
    }
    return count
  }
  // 적용값 `groupLabels` — 이 층에 남는 모듈 묶음마다(다른 층으로 보낸 묶음은 빠진다 — 그 층에서는 처음 위치로 선다).
  function groupLabelsPayload() {
    const counts = groupCounts()
    const out = []
    for (const [key, lead] of moduleGroups()) {
      if (members(lead).every((m) => m.moveTo)) continue
      out.push({ group: key, position: groupLabelOf(key, counts.get(key) || 0) })
    }
    return out
  }
  // 묶음 하나의 위치를 바꾼다. 되돌리기 한 번이다.
  function setGroupLabel(key, value) {
    const before = groupLabelOf(key)
    const next = pickOr(value, GROUP_LABEL_POSITIONS)
    if (before === next) { syncInspector(); return }
    // 되돌리기는 고른 값이 없던 묶음을 다시 「고른 적 없음」(처음 위치)으로 돌린다.
    pushUndo([{ op: 'groupLabel', key, before: S.groupLabels.has(key) ? S.groupLabels.get(key) : null }])
    S.groupLabels.set(key, next)
    drawGroupNames()
    updateStatus()
  }
  // 보기 화면에서 묶음이 기준일에 보이는가 — 모듈 하나라도 보이면 보인다. 편집 화면은 늘 보인다(테·덧표시가 없다).
  const groupShown = (mods) => !VIEW || mods.some((m) => !m.ghost && S.groups.get(m.id)?.__visible !== false)
  // 도면에 서 있고 (보기 화면이면) 기준일에 보이는 모듈.
  const seenModule = (m) => onCanvas(m) && !m.ghost && (!VIEW || S.groups.get(m.id)?.__visible !== false)
  function drawGroupNames() {
    namesLayer.replaceChildren()
    if (FAB) return
    const upp = unitsPerPx()
    const ts = textScale(1 / upp)
    // 반입 일정을 쓰는 동안 묶음마다 날짜 자리(`groupArrivalMode` — 한 번 · 모듈마다 · 없음)를 정한다. 이름표가 서지 않는
    // 묶음(작음 · 묶음째 숨음)도 정한다 — 한 번 쓸 묶음은 이름표가 없으면 날짜도 없다(모듈 상자에도 쓰지 않는다).
    const hadModes = Boolean(S.arrivalModes)
    const modes = ARRIVAL_ON ? new Map() : null
    const bundled = []
    for (const [key, lead] of moduleGroups()) {
      const mods = moduleMembers(lead)
      if (modes && mods) {
        const placed = mods.filter(onCanvas)
        modes.set(key, groupArrivalMode(placed, arrivalShown))
        bundled.push(...placed)
      }
      const whole = mods ? groupRange(mods) : null
      if (!whole || !groupShown(mods)) continue
      // 보기 화면에서 일부 모듈만 보이면 보이는 모듈의 바깥 상자에 세운다(`shownRange`).
      const seen = mods.filter(seenModule)
      const range = VIEW && seen.length < mods.filter(onCanvas).length ? shownRange(seen) : whole
      if (!range) continue
      const name = String(lead.group)
      const position = groupLabelOf(key, mods.length)
      // 모듈 칸 이름표가 하나도 서 있지 않으면(밀집 층·작은 묶음) 가운데 이름은 가장 작은 크기로라도 선다.
      const bare = !seen.some((m) => unitLabelSize(m, upp) / upp >= UNIT_LABEL_MIN_PX)
      let fs = groupNameSize(range, position, labelEm(name), GROUP_NAME_PX * ts, upp, UNIT_LABEL_MIN_PX, bare)
      // 묶음 날짜를 한 번 쓰면 알약이 두 줄이다(1-3 (가)) — 가운데 이름 글자 상한을 두 줄 높이로 다시 맞춘다. 날짜 줄이 7px
      // 아래가 되면 한 줄 알약 그대로다(날짜는 숨는다).
      const once = modes && modes.get(key)?.mode === 'once' ? modes.get(key).words : null
      let fd = 0
      if (once && fs !== null) {
        const tall = groupNameSize(range, position, labelEm(name), GROUP_NAME_PX * ts, upp, UNIT_LABEL_MIN_PX, bare, ARRIVAL_PILL_TALL)
        if (tall !== null && (tall * ARRIVAL_FONT_K) / upp >= UNIT_LABEL_MIN_PX) {
          fs = tall
          fd = tall * ARRIVAL_FONT_K
        }
      }
      if (fs === null) continue
      // 두 줄 알약은 바깥으로 둘째 줄 높이만큼 더 자란다 — 그 높이로 자리를 잰다(캔버스 위 · 아래 끝을 넘지 않게).
      const spot = groupNameSpot(range, position, fs, 2 * upp, H(), fd ? fd * 1.25 : 0)
      const cy = H() - spot.y
      const pillW = Math.min(range.w, Math.max(labelEm(name) * fs, fd ? labelEm(arrivalText(once)) * fd : 0) + fs * 0.9)
      const node = el('g', { class: `sle-group-name-tag is-${position}${fd ? ' has-arrival' : ''}` })
      node.dataset.group = key
      // 두 줄 알약은 바깥(위 · 아래)이면 범위 쪽 끝을 지키고 바깥으로 자란다 — 영역 끝에 닿아 안쪽으로 뒤집힌 알약은 거꾸로.
      const inside = position === 'top' ? spot.y < range.y + range.h : position === 'bottom' ? spot.y > range.y : false
      const pill = fd
        ? arrivalPill(cy, fs, fd, position === 'center' ? 'mid' : (position === 'top') !== inside ? 'up' : 'down')
        : { top: cy - fs * 0.8, h: fs * 1.6, nameY: cy, dayY: cy }
      node.append(
        el('rect', { class: 'sle-group-name-pill', x: spot.x - pillW / 2, y: pill.top, width: pillW, height: pill.h, rx: fs * 0.8 }),
      )
      const text = el('text', { class: 'sle-group-name-text', x: spot.x, y: pill.nameY, 'font-size': fs })
      text.textContent = name
      node.append(text)
      if (fd) {
        const day = el('text', { class: 'sle-arrival sle-group-arrival', x: spot.x, y: pill.dayY, 'font-size': fd })
        writeArrival(day, once)
        node.append(day)
      }
      namesLayer.append(node)
    }
    S.arrivalModes = modes
    // 묶음 날짜 자리가 바뀌면 모듈 상자의 날짜 줄도 따라간다(한 번 쓰는 묶음은 상자에 쓰지 않는다).
    if (modes || hadModes) {
      for (const m of modes ? bundled : [...S.items.values()].filter((item) => isUnit(item) && item.group)) {
        const group = S.groups.get(m.id)
        if (group) syncArrival(group, m)
      }
    }
    // 배지는 Main 설비 이름표가 「위」면 그 위로 비킨다 — 이름표가 다시 설 때마다 배지도 다시 선다.
    drawShortBadges()
  }

  // ---------------------------------------------------------------- 「필요 단축」 배지(층 보기)
  // 단축 호기(모듈 묶음은 Main 설비 하나)마다 상자(묶음은 그 층에 그린 모듈 전체의 바깥 상자) 위 가운데에 말풍선 하나 —
  // 윗줄 「−12일」, 아랫줄 「D-5」·「오늘」·「기한 지남」. 구간 색이고 임박은 굵은 테다. 표지라 화면 px 크기에 배율을 따른
  // 0.75~1.25 배만 곱한다(`calloutScale`). 누르면 그 호기를 누른 것과 같다(`pick`). 기준일에 숨은 모듈은 바깥 상자에서 뺀다.
  function drawShortBadges() {
    if (!badgesLayer) return
    // 다시 그리면 배지 노드가 모두 새로 선다 — 초점을 가진 배지(키보드로 고른 것)는 같은 key 의 새 배지로 돌려준다.
    // 돌려주지 않으면 Enter 로 고를 때마다 초점이 문서 처음으로 빠져 처음부터 다시 Tab 해야 한다(리뷰).
    const root = svg.getRootNode()
    const focused = root && root.activeElement
    const focusKey = focused && badgesLayer.contains(focused) ? focused.dataset.key : null
    badgesLayer.replaceChildren()
    if (!ASOF_PINNED || !SHORT_BADGES.length) return
    const upp = unitsPerPx()
    // 배지는 표지라 배율을 따라 0.75~1.25 배로만 바뀐다(`calloutScale`) — Main 설비명(위)만큼 비킬 높이는 글자 배율 그대로다.
    const ts = textScale(1 / upp)
    const k = calloutScale(ts)
    const counts = groupCounts()
    const drawn = []
    for (const badge of SHORT_BADGES) {
      const ids = (Array.isArray(badge.ids) ? badge.ids : []).map(String)
      const mods = ids.map((id) => S.items.get(id)).filter((m) => m && isUnit(m) && onCanvas(m))
      const seen = mods.filter((m) => S.groups.get(m.id)?.__visible !== false)
      if (!seen.length) continue
      const lead = seen[0]
      const key = lead.group ? groupKeyOf(lead) : null
      const size = key ? counts.get(key) || 0 : 0
      const tag = key && size >= 2 && groupLabelOf(key, size) === 'top'
        ? namesLayer.querySelector(`.sle-group-name-tag.is-top[data-group="${CSS.escape(key)}"]`)
        : null
      const above = Boolean(tag)
      const main = String(badge.main || '')
      const sub = String(badge.sub || '')
      // 반입 일정 둘째 줄을 단 알약(위)은 그만큼 더 높이 비킨다.
      const nameK = tag && tag.classList.contains('has-arrival') ? ts * ARRIVAL_PILL_TALL : ts
      const spot = badgeSpot(seen.map((m) => ({ x: m.x, y: m.y, w: m.w, h: m.h })), upp, above,
        { main: labelEm(main), sub: labelEm(sub) }, H(), k, nameK)
      drawn.push({ badge, ids, main, sub, spot })
    }
    const settled = settleBadges(drawn.map((entry) => entry.spot), upp, H(), k)
    drawn.forEach((entry, index) => {
      const spot = settled[index]
      if (spot) drawBadge(entry, spot, focusKey)
    })
  }

  // 배지 하나를 고른 자리에 그린다. 초점을 쥐었던 배지(같은 key)면 새 노드에 초점을 돌려준다.
  function drawBadge({ badge, ids, main, sub }, spot, focusKey) {
    const bucket = SHORT_LAYERS.has(badge.bucket) ? badge.bucket : 's'
    const node = el('g', { class: `sle-short-badge is-${bucket}`, tabindex: 0, role: 'button' })
    node.classList.toggle('is-imminent', Boolean(badge.imminent))
    node.classList.toggle('is-dim', Boolean(badge.dim))
    node.dataset.pick = ids[0]
    node.dataset.key = String(badge.key || ids[0])
    node.setAttribute('aria-label', String(badge.aria || `${badge.key || ''} ${main} ${sub}`))
    const top = H() - (spot.y + spot.h / 2)
    node.append(el('rect', {
      class: 'sle-short-badge-pill', x: spot.x - spot.w / 2, y: top, width: spot.w, height: spot.h, rx: spot.h * 0.3,
    }))
    const mainText = el('text', { class: 'sle-short-badge-main', x: spot.x, y: top + spot.mainY, 'font-size': spot.mainSize })
    mainText.textContent = main
    const subText = el('text', { class: 'sle-short-badge-sub', x: spot.x, y: top + spot.subY, 'font-size': spot.subSize })
    subText.textContent = sub
    const tip = el('title')
    tip.textContent = String(badge.tip || '')
    node.append(mainText, subText, tip)
    const pick = ids.find((id) => S.items.has(id)) || ids[0]
    node.onkeydown = (event) => {
      if (event.key !== 'Enter' && event.key !== ' ') return
      event.preventDefault()
      event.stopPropagation()
      select(pick)
      notePick()
    }
    badgesLayer.append(node)
    if (focusKey !== null && node.dataset.key === focusKey) node.focus({ preventScroll: true })
  }

  // 공식과 견주기 그리기(층 상세 보기만 — 편집기·FAB 에는 그리지 않는다). 배율이 바뀌면 꼬리표 글자 크기를 다시 맞추므로
  // Main 설비명과 같이 `drawSelectionBox` 가 부른다. 꼬리표는 표지라 배율을 따라 0.75~1.25 배로만 바뀐다(`calloutScale`).
  // 재료가 없으면 층을 비운다.
  const COMPARE_TAG_PX = 11
  const COMPARE = VIEW && !FAB && data.compare && typeof data.compare === 'object' ? data.compare : null
  function drawCompare() {
    if (!compareLayer) return
    compareLayer.replaceChildren()
    if (!COMPARE) return
    const upp = unitsPerPx()
    const fs = COMPARE_TAG_PX * calloutScale(textScale(1 / upp)) * upp
    const boxOf = (id) => {
      const item = S.items.get(id)
      return item && isUnit(item) && onCanvas(item) && hasSize(item) ? item : null
    }
    for (const shape of compareShapes(COMPARE, boxOf, H(), fs)) {
      if (shape.kind === 'box') {
        compareLayer.append(el('rect', { class: 'sle-compare-box', x: shape.x, y: shape.y, width: shape.w, height: shape.h }))
      } else if (shape.kind === 'line') {
        compareLayer.append(el('line', { class: 'sle-compare-line', x1: shape.x1, y1: shape.y1, x2: shape.x2, y2: shape.y2 }))
      } else {
        const text = el('text', { class: 'sle-compare-tag', x: shape.x, y: shape.y, 'font-size': fs })
        text.textContent = shape.text
        compareLayer.append(text)
      }
    }
  }

  // ---------------------------------------------------------------- 정렬선(편집)
  // 끌어 옮기기·크기 바꾸기·서랍에서 놓기·새 도면 요소 놓기·붙여넣기 때(2026-10-23 사용자 요청), 움직이는 것의 왼·가운데·오른
  // x 와 아래·가운데·위 y 가 화면에 보이는 다른 호기·도면 요소(모듈 묶음은 범위)의 같은 선과 화면 GUIDE_PX 안이면 그 선에
  // 붙이고 정렬선을 그린다. 격자 붙임보다 먼저다. Alt 를 누른 채면 붙이지 않는다. 놓으면 선은 사라진다. 층·FAB 편집이 같다.
  const GUIDE_PX = 6
  const guideTol = () => GUIDE_PX * unitsPerPx()
  // 선이 맞닿았는가 — 눈금 반 칸 안(가운데 선은 눈금 반 칸 끝을 가질 수 있다).
  const GUIDE_EPS = 0.5 / SCALE
  // 정렬선을 줄 상자 — 이 층 도면에 서 있고 지금 화면(viewBox)에 걸친 호기·도면 요소. 모듈 묶음은 범위(도면에 선 모듈의 바깥
  // 상자) 하나다. exclude(움직이는 것의 id)는 빼고, 모듈 하나라도 빠지는 묶음은 통째로 뺀다. 숨은 모듈은 그 범위에만 든다.
  function guideTargets(exclude) {
    const view = { x0: S.view.x, x1: S.view.x + viewW(), y0: H() - (S.view.top + viewH()), y1: H() - S.view.top }
    const counts = groupCounts()
    const ranges = new Map()
    const boxes = []
    const keep = (b) => {
      if (b.x > view.x1 || b.x + b.w < view.x0 || b.y > view.y1 || b.y + b.h < view.y0) return
      boxes.push(b)
    }
    for (const m of [...S.items.values(), ...S.ghosts.values()]) {
      if (!onCanvas(m)) continue
      const key = isUnit(m) && m.group ? (m.ghost ? m.group : groupKeyOf(m)) : null
      if (key && (counts.get(key) || 0) >= 2) {
        const range = ranges.get(key) || { minX: Infinity, minY: Infinity, maxR: -Infinity, maxT: -Infinity, out: false, shown: false }
        range.minX = Math.min(range.minX, m.x)
        range.minY = Math.min(range.minY, m.y)
        range.maxR = Math.max(range.maxR, m.x + m.w)
        range.maxT = Math.max(range.maxT, m.y + m.h)
        if (exclude.has(m.id)) range.out = true
        if (!m.ghost) range.shown = true
        ranges.set(key, range)
        continue
      }
      if (m.ghost || exclude.has(m.id)) continue
      keep({ x: m.x, y: m.y, w: m.w, h: m.h })
    }
    for (const r of ranges.values()) {
      if (!r.out && r.shown) keep({ x: r.minX, y: r.minY, w: r.maxR - r.minX, h: r.maxT - r.minY })
    }
    return { boxes, xs: boxes.flatMap(linesX), ys: boxes.flatMap(linesY) }
  }
  // 정렬선(과 놓을 자리 미리 보기 preview {x, y, w, h})을 그린다. 맨 위 층이고 눌림을 받지 않는다.
  function drawGuides(segments, preview) {
    if (S.guideTimer) { clearTimeout(S.guideTimer); S.guideTimer = 0 }
    const nodes = segments.map((s) => (s.axis === 'x'
      ? el('line', { class: 'sle-guide', x1: s.at, x2: s.at, y1: H() - s.to, y2: H() - s.from })
      : el('line', { class: 'sle-guide', x1: s.from, x2: s.to, y1: H() - s.at, y2: H() - s.at })))
    if (preview) {
      nodes.unshift(el('rect', { class: 'sle-drop-preview', x: preview.x, y: H() - (preview.y + preview.h), width: preview.w, height: preview.h }))
    }
    guidesLayer.replaceChildren(...nodes)
  }
  function clearGuides() {
    if (S.guideTimer) { clearTimeout(S.guideTimer); S.guideTimer = 0 }
    if (guidesLayer.firstChild) guidesLayer.replaceChildren()
  }
  // 끌기 없이 붙인 것(붙여넣기)의 정렬선은 잠깐 보였다 사라진다.
  function flashGuides(segments) {
    if (!segments.length) return
    drawGuides(segments)
    S.guideTimer = setTimeout(clearGuides, 900)
  }
  // 상자 {minX, minY, maxR, maxT} → {x, y, w, h}.
  const boxRect = (b) => ({ x: b.minX, y: b.minY, w: b.maxR - b.minX, h: b.maxT - b.minY })
  // 끄는 것이 붙을 정렬선 상자 — 끄는 동안 한 번 구하고, 화면(배율·이동)·영역이 바뀌면 다시 구한다.
  function dragGuides(drag) {
    const key = `${S.view.x}|${S.view.top}|${S.view.z}|${W()}|${H()}`
    if (!drag.guides || drag.guides.key !== key) drag.guides = { key, ...guideTargets(new Set(drag.ids)) }
    return drag.guides
  }
  // 크기 손잡이 방향 → 움직이는 선 번호(세로선 x, 가로선 y). e 오른쪽(2)·w 왼쪽(0)·n 위(2)·s 아래(0).
  const edgeLines = (dir) => ({
    x: dir.includes('e') ? [2] : dir.includes('w') ? [0] : [],
    y: dir.includes('n') ? [2] : dir.includes('s') ? [0] : [],
  })
  // 끄는 중의 정렬선 붙임 — 손 그대로의 이동량(rawDx 오른쪽, rawDTop 화면 아래쪽)에서 정렬선에 닿는 축만 그 선에 붙인 이동량
  // {dx, dTop}(닿지 않은 축은 null — 격자 붙임). 옮기기는 함께 움직이는 범위(모듈 묶음은 범위)의 세 선씩, 크기 바꾸기는
  // 움직이는 변만 본다. free(Alt)면 붙이지 않는다.
  function alignDrag(drag, rawDx, rawDTop, free) {
    if (free || !['move', 'resize', 'range'].includes(drag.mode)) return { dx: null, dTop: null }
    const g = dragGuides(drag)
    const tol = guideTol()
    let sx = null
    let sy = null
    if (drag.mode === 'move') {
      if (!drag.box) return { dx: null, dTop: null }
      const raw = { ...boxRect(drag.box), x: drag.box.minX + rawDx, y: drag.box.minY - rawDTop }
      sx = nearestSnap(linesX(raw), g.xs, tol)
      sy = nearestSnap(linesY(raw), g.ys, tol)
    } else {
      const b = drag.mode === 'range' ? drag.groups[0].range : drag.befores.get(drag.id)
      const edges = edgeLines(drag.dir)
      // 손 그대로 옮긴 변의 자리 — 0 왼쪽·아래, 2 오른쪽·위.
      const xAt = { 0: b.x + rawDx, 2: b.x + b.w + rawDx }
      const yAt = { 0: b.y - rawDTop, 2: b.y + b.h - rawDTop }
      sx = nearestSnap(edges.x.map((k) => xAt[k]), g.xs, tol)
      sy = nearestSnap(edges.y.map((k) => yAt[k]), g.ys, tol)
    }
    return { dx: sx === null ? null : rawDx + sx, dTop: sy === null ? null : rawDTop - sy }
  }
  // 끈 뒤 자리의 정렬선을 그린다(free 면 지운다). 옮기기는 세 선씩, 크기 바꾸기는 움직이는 변만.
  function showDragGuides(drag, free) {
    if (free || !['move', 'resize', 'range'].includes(drag.mode)) { clearGuides(); return }
    const standing = drag.ids.map(itemOf).filter((m) => m && onCanvas(m))
    if (!standing.length) { clearGuides(); return }
    const edges = drag.mode === 'move' ? { x: [0, 1, 2], y: [0, 1, 2] } : edgeLines(drag.dir)
    drawGuides(guideSegments(boxRect(bbox(standing)), dragGuides(drag).boxes, GUIDE_EPS, edges.x, edges.y))
    if (EVEN_GAP && drag.mode === 'move') drawEvenGaps(boxRect(bbox(standing)), dragGuides(drag).boxes)
  }
  // 서랍·팔레트·붙여넣기로 놓을 자리(왼쪽 아래 {x, y, w, h, segments}) — 점 p(화면 좌표 {x, top})가 가운데인 w×h 상자를 격자에
  // 맞추고, 정렬선에 닿는 축은 그 선에 붙인다(free 면 붙이지 않는다). 영역 안으로 민다.
  function dropSpot(p, w, h, free) {
    const raw = { x: p.x - w / 2, y: H() - p.top - h / 2, w, h }
    let x = snapDelta(raw.x)
    let y = snapDelta(raw.y)
    const g = free ? null : guideTargets(new Set())
    if (g) {
      const sx = nearestSnap(linesX(raw), g.xs, guideTol())
      const sy = nearestSnap(linesY(raw), g.ys, guideTol())
      if (sx !== null) x = raw.x + sx
      if (sy !== null) y = raw.y + sy
    }
    const spot = { x: roundTo(clamp(x, 0, W() - w)), y: roundTo(clamp(y, 0, H() - h)), w, h }
    return { ...spot, segments: g ? guideSegments(spot, g.boxes, GUIDE_EPS) : [] }
  }

  // ---------------------------------------------------------------- 개편 켬 깃발 갈래(React 판 — views-35 · 36 · 38 · 저장 줄)
  // 깃발을 켠 판에서만 부른다(`EVEN_GAP` · `SELECT_PANE` · `DISTANCE` · `SAVE_ROW`). 꼴은 지금 앱 판 `editor.css` 를 그대로 두고 여기 서식표
  // 하나로 단다 — 그림자 뿌리에 만든 서식표(지원하지 않으면 칸 안 <style>).
  const REFORM_CSS = `
.sle-selpane-note { color: var(--sle-muted); font-size: 0.74rem; margin-bottom: 4px; }
.sle-selpane-list { display: flex; flex-direction: column; gap: 1px; max-height: 280px; overflow-y: auto; }
.sle-selpane-row { display: flex; align-items: center; gap: 6px; padding: 2px 6px; border-radius: 4px; cursor: pointer; line-height: 1.5; }
.sle-selpane-row:hover { background: var(--sle-stage); }
.sle-selpane-row[aria-selected="true"] { background: var(--sle-accent); color: var(--sle-on-accent); font-weight: 600; }
.sle-selpane-row[aria-selected="true"] .sle-selpane-covered { color: inherit; }
.sle-selpane-row:focus-visible { outline: 2px solid var(--sle-accent); outline-offset: -2px; }
.sle-selpane-name { flex: 1 1 auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.sle-selpane-covered { flex: none; color: var(--sle-muted); font-size: 0.72rem; }
.sle button.sle-distance-toggle[aria-pressed="true"] { background: var(--sle-accent); color: var(--sle-on-accent); border-color: var(--sle-accent); }
.sle-distance { pointer-events: none; }
.sle-measure-line { stroke: var(--sle-guide); stroke-width: 1.5; vector-effect: non-scaling-stroke; }
.sle-measure-ext { stroke: var(--sle-guide); stroke-width: 1; stroke-dasharray: 3 3; vector-effect: non-scaling-stroke; }
.sle-measure-tag rect { fill: var(--sle-guide); }
.sle-measure-tag text { fill: var(--sle-surface); font-weight: 600; }
.sle.is-host-save .sle-host-off { display: none !important; }
.sle-lead::slotted(*) { flex: none; }
.sle-daterow > .sle-lead::slotted(*) { margin-right: 12px; }
.sle-toolbar > .sle-lead::slotted(*) { margin-right: 2px; }
.sle-toolbar.is-hfit1:not(.is-fit6) .sle-keys-toggle-word, .sle-toolbar.is-hfit1:not(.is-fit6) .sle-lock-word {
  position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap;
}
.sle-toolbar.has-lead.is-hfit2:not(.is-fit6) > .sle-find { min-width: 100px; }
.sle-toolbar.has-lead.is-fit6 > .sle-find { flex: 1 1 120px; max-width: 200px; }
.sle-toolbar.has-floor-find:not(.is-hfit2) > .sle-pick { min-width: 120px; }
.sle-toolbar.has-floor-find.is-hfit2:not(.is-fit6) > .sle-find { flex-basis: 120px; min-width: 100px; }
.sle-toolbar.has-floor-find.is-fit6 > .sle-find { flex: 1 1 120px; max-width: 200px; }
`
  if (EVEN_GAP || SELECT_PANE || DISTANCE || SAVE_ROW) adoptReformCss()
  if (IMPROVE) adoptReformCss()
  function adoptReformCss() {
    if (parentElement.__sleReformCss) return
    parentElement.__sleReformCss = true
    try {
      const sheet = new CSSStyleSheet()
      sheet.replaceSync(REFORM_CSS)
      parentElement.adoptedStyleSheets = [...parentElement.adoptedStyleSheets, sheet]
    } catch {
      const style = document.createElement('style')
      style.textContent = REFORM_CSS
      host.append(style)
    }
  }
  // 잰 선 하나와 수치 꼬리표 — axis 'x' 는 가로(from · to 는 x, at 은 데이터 y), 'y' 는 세로. 꼬리표는 선 가운데이고 글자 크기는
  // 화면 px 로 둔다(확대해도 같은 크기 · 같은 수).
  function measureNodes(axis, from, to, at, text) {
    const upp = unitsPerPx()
    const line = axis === 'x'
      ? el('line', { class: 'sle-measure-line', x1: from, x2: to, y1: H() - at, y2: H() - at })
      : el('line', { class: 'sle-measure-line', x1: at, x2: at, y1: H() - from, y2: H() - to })
    const cx = axis === 'x' ? (from + to) / 2 : at
    const cy = axis === 'x' ? H() - at : H() - (from + to) / 2
    const fs = 11 * upp
    const w = emWidth(text) * fs + 8 * upp
    const h = fs * 1.55
    const tag = el('g', { class: 'sle-measure-tag' })
    tag.append(el('rect', { x: cx - w / 2, y: cy - h / 2, width: w, height: h, rx: 3 * upp }))
    const label = el('text', { x: cx, y: cy, 'font-size': fs, 'text-anchor': 'middle', 'dominant-baseline': 'central' })
    label.textContent = text
    tag.append(label)
    return [line, tag]
  }
  // 같은 간격 수치(views-35) — 끈 뒤 자리 box 가 이웃 둘 사이와 같은 간격이면(눈금 반 칸 안) 두 간격마다 선과 수치를 정렬선 층에
  // 더한다(끄는 동안만 — 놓거나 취소하면 `clearGuides` 가 함께 걷는다).
  function drawEvenGaps(box, boxes) {
    const nodes = []
    for (const axis of ['x', 'y']) {
      const hit = evenGapSnap(box, boxes, GUIDE_EPS, axis)
      if (!hit) continue
      for (const span of hit.spans) nodes.push(...measureNodes(axis, span.from, span.to, span.at, unitsText(span.to - span.from, DECIMALS)))
    }
    if (nodes.length) guidesLayer.append(...nodes)
  }
  // 끄는 중의 같은 간격 붙임(views-35) — `alignDrag` 가 정렬선에 붙이지 못한 축(null)만 이웃 둘 사이와 같은 간격에 붙인 이동량으로
  // 채운다(정렬선 다음 · 격자 앞). 옮기기만 본다 — 크기 바꾸기 · 범위는 그대로다.
  function evenGapDrag(aligned, drag, rawDx, rawDTop) {
    if (drag.mode !== 'move' || !drag.box || (aligned.dx !== null && aligned.dTop !== null)) return
    const g = dragGuides(drag)
    const raw = { ...boxRect(drag.box), x: drag.box.minX + rawDx, y: drag.box.minY - rawDTop }
    if (aligned.dx === null) {
      const hit = evenGapSnap(raw, g.boxes, guideTol(), 'x')
      if (hit) aligned.dx = rawDx + hit.d
    }
    if (aligned.dTop === null) {
      const hit = evenGapSnap(raw, g.boxes, guideTol(), 'y')
      if (hit) aligned.dTop = rawDTop - hit.d
    }
  }
  // 두 호기 사이 거리(views-38) — 거리 단추를 켰거나 Alt 를 누른 동안(끄는 중이 아닐 때만), 고른 호기에서 마우스 아래 호기까지
  // 가로 · 세로 거리(`edgeGaps`)를 도면 맨 위 거리 층에 그린다. 조건이 풀리면 지운다.
  function showDistance() {
    if (!distanceLayer) return
    const a = S.selected ? S.items.get(S.selected) : null
    const b = S.distanceHover ? S.items.get(S.distanceHover) : null
    const on = !S.drag && (S.distanceAlt || S.distanceButton)
    if (!on || !a || !b || a.id === b.id || !isUnit(a) || !isUnit(b) || !onCanvas(a) || !onCanvas(b)) {
      if (distanceLayer.firstChild) distanceLayer.replaceChildren()
      return
    }
    const nodes = []
    for (const gap of edgeGaps(a, b)) {
      if (gap.ext) {
        const ext = gap.ext
        nodes.push(gap.axis === 'x'
          ? el('line', { class: 'sle-measure-ext', x1: ext.pos, x2: ext.pos, y1: H() - ext.from, y2: H() - ext.to })
          : el('line', { class: 'sle-measure-ext', x1: ext.from, x2: ext.to, y1: H() - ext.pos, y2: H() - ext.pos }))
      }
      nodes.push(...measureNodes(gap.axis, gap.from, gap.to, gap.at, unitsText(gap.value, DECIMALS)))
    }
    distanceLayer.replaceChildren(...nodes)
  }
  // 선택 창(views-36) — 도면에 선 것을 겹친 차례로 다시 쓴다(줄이 같으면 고른 것 표지 · 초점 자리만). 한 화면 그림에 한 번.
  const PANE_KIND_NAMES = Object.fromEntries(Object.entries(MARK_KINDS).map(([kind, spec]) => [kind, spec.name]))
  function schedulePane() {
    if (!selectPaneList || S.paneFrame) return
    S.paneFrame = requestAnimationFrame(() => {
      S.paneFrame = 0
      paintSelectPane()
    })
  }
  function paintSelectPane() {
    if (!selectPaneList) return
    const items = [...S.items.values()]
      .filter((m) => onCanvas(m) && S.groups.has(m.id))
      .map((m) => ({ id: m.id, kind: m.kind, label: m.label, x: m.x, y: m.y, w: m.w, h: m.h, tier: tierOf(m) }))
    const rows = paneRows(items, PANE_KIND_NAMES)
    const key = JSON.stringify(rows)
    if (S.paneKey !== key || selectPaneList.childElementCount !== rows.length) {
      S.paneKey = key
      selectPaneList.replaceChildren(...rows.map((row) => {
        const node = document.createElement('div')
        node.className = 'sle-selpane-row'
        node.setAttribute('role', 'option')
        node.dataset.id = row.id
        const name = document.createElement('span')
        name.className = 'sle-selpane-name'
        name.textContent = row.text
        node.append(name)
        if (row.covered) {
          const mark = document.createElement('small')
          mark.className = 'sle-selpane-covered'
          mark.textContent = '가려짐'
          node.append(mark)
        }
        return node
      }))
    }
    const focusId = S.paneFocus && S.items.has(S.paneFocus) ? S.paneFocus : S.selected
    const nodes = [...selectPaneList.children]
    const tabbed = nodes.find((node) => node.dataset.id === focusId) || nodes[0]
    for (const node of nodes) {
      node.setAttribute('aria-selected', String(S.selection.has(node.dataset.id)))
      node.tabIndex = node === tabbed ? 0 : -1
    }
  }

  // ---------------------------------------------------------------- 확대·축소
  // viewBox 를 캔버스의 일부로 좁혀 확대한다. 좌표 변환은 getScreenCTM 이 viewBox 를 품어 끌기·손잡이가 그대로 맞는다.
  // 화면 옮기기는 영역+여백 안에서만. 보이는 폭이 그보다 넓은 축은 영역 가운데에 둔다. 단 좁은 화면(겹침 서랍)에서 편집의
  // 미배치 서랍이 열려 있으면 그 폭(데이터 단위)만큼 오른쪽으로 더 옮길 수 있다 — 서랍 아래에 놓인 것을 꺼내 보이는 자리다.
  // 서랍을 접으면 0 이 되어 화면이 제자리로 돌아온다. 넓은 화면의 오른쪽 칸은 도면을 덮지 않아 늘 0 이다.
  function trayReserve() {
    if (VIEW || FAB || !host.classList.contains('is-narrow') || !S.drawerOpen || trayBox.hidden || !S.port || S.port.w < 1) return 0
    return (trayBox.getBoundingClientRect().width + DRAWER_INSET_PX * 2) * (viewW() / S.port.w)
  }
  function clampView() {
    S.view.z = clamp(S.view.z, 1, MAX_ZOOM)
    const pad = margin()
    const vw = viewW()
    const vh = viewH()
    const reserve = trayReserve()
    const center = (W() - vw) / 2
    S.view.x = vw >= W() + pad * 2
      ? clamp(S.view.x, center, center + reserve)
      : clamp(S.view.x, -pad, W() + pad + reserve - vw)
    S.view.top = vh >= H() + pad * 2 ? (H() - vh) / 2 : clamp(S.view.top, -pad, H() + pad - vh)
  }
  function applyView({ reposition = true } = {}) {
    // 시선 끌기 테는 화면 좌표라 배율 · 자리 · 크기가 바뀌면 곧바로 걷는다.
    stopAttract()
    clampView()
    svg.setAttribute('viewBox', `${S.view.x} ${S.view.top} ${viewW()} ${viewH()}`)
    zoomLabel.textContent = `${Math.round(S.view.z * 100)}%`
    lockWith(zoomOut, S.view.z <= 1 ? '전체 보기보다 줄일 수 없음' : '')
    lockWith(zoomIn, S.view.z >= MAX_ZOOM ? '최대 배율' : '')
    svg.classList.toggle('is-zoomed', S.view.z > 1)
    if (DISTANCE) showDistance()
    // 손잡이 크기·글자 숨김은 화면 px 로 정하므로 배율이 바뀌면 다시 맞춘다.
    if (!reposition) return
    for (const [id, group] of S.groups) position(group, S.items.get(id))
    drawSelectionBox()
  }
  function zoomAt(z, anchor) {
    const a = anchor || { x: S.view.x + viewW() / 2, top: S.view.top + viewH() / 2 }
    const fx = (a.x - S.view.x) / viewW()
    const ft = (a.top - S.view.top) / viewH()
    S.view.z = clamp(z, 1, MAX_ZOOM)
    S.view.x = a.x - fx * viewW()
    S.view.top = a.top - ft * viewH()
    applyView()
  }
  // 상자 box 가 화면에 맞는 배율로(cap 까지 — 처음 MAX_ZOOM) 그 가운데를 보인다. 셈은 「고른 곳」 인쇄 범위와 같은 순수 셈
  // `printFocusView`(둘레 3칸 · 화면 맞춤까지 — 맞춘 자리라 `applyView` 의 맞춤은 그대로 둔다)다. 서랍 몫(`trayReserve` — 보이는 폭에
  // 비례)은 옮긴 뒤 배율로 재야 하므로 배율을 먼저 정한다(배율은 서랍 몫과 상관없다).
  function zoomToBox(box, cap = MAX_ZOOM) {
    const canvas = { w: W(), h: H() }
    const limit = Math.min(cap, MAX_ZOOM)
    S.view.z = printFocusView(box, baseBox(), canvas, margin(), limit).z
    const view = printFocusView(box, baseBox(), canvas, margin(), limit, trayReserve())
    S.view.x = view.x
    S.view.top = view.top
    applyView()
  }
  function panBy(dx, dTop) {
    const before = { x: S.view.x, top: S.view.top }
    S.view.x += dx
    S.view.top += dTop
    clampView()
    const moved = S.view.x !== before.x || S.view.top !== before.top
    if (moved) applyView({ reposition: false })
    return moved
  }

  // ---------------------------------------------------------------- 무대 높이(브라우저 안에서만)
  // 고른 높이는 브라우저(localStorage)에 범위별로 기억한다. 파이썬으로 보내지 않는다 — 보내면 페이지가 다시
  // 돈다. 사생활 창·막힌 저장소에서는 읽기·쓰기가 던지므로 이 편집기 안에서만 기억하고 기본 높이로 산다.
  function savedHeight() {
    try {
      const value = Number(window.localStorage.getItem(HEIGHT_STORE_KEY))
      return Number.isFinite(value) && value > 0 ? value : null
    } catch {
      return null
    }
  }
  function storeHeight(value) {
    try {
      if (value === null) window.localStorage.removeItem(HEIGHT_STORE_KEY)
      else window.localStorage.setItem(HEIGHT_STORE_KEY, String(Math.round(value)))
    } catch {
      // 기억하지 못해도 지금 화면은 S.chosenH 로 그대로 쓴다.
    }
  }
  const maxHeight = () => Math.max(MIN_DEFAULT_H, Math.round(window.innerHeight * MAX_H_RATIO))
  // 기본 높이 = 화면 높이에서 보기 화면의 머리·도구 몫을 뺀 만큼(스크롤·무대 위치와 무관). 단 영역+여백이 열
  // 폭을 꽉 채우는 높이를 넘지 않는다 — 넓적한 영역 위아래에 빈 띠를 만들지 않게.
  // 편집은 영역 비율로 줄이지 않는다 — 두 옆 칸(도구·미배치)이 무대 높이를 함께 쓰고, 옆 칸만큼 무대가 좁아져 비율
  // 높이가 너무 낮아진다(2026-11-03).
  function defaultHeight() {
    const width = stage.clientWidth || host.clientWidth || 0
    const pad = margin()
    const fitted = width > 0 && VIEW ? (width * (H() + pad * 2)) / (W() + pad * 2) : Infinity
    const room = window.innerHeight - CHROME_PX
    return Math.round(clamp(Math.min(room, fitted), MIN_DEFAULT_H, maxHeight()))
  }
  function setStageHeight(value) {
    const h = Math.round(value)
    if (stage.style.height !== `${h}px`) stage.style.height = `${h}px`
    S.stageH = h
    resizeHandle.setAttribute('aria-valuenow', String(h))
    resizeHandle.setAttribute('aria-valuemin', String(MIN_DRAG_H))
    resizeHandle.setAttribute('aria-valuemax', String(maxHeight()))
    resizeHandle.setAttribute('aria-valuetext', `높이 ${h}px`)
  }
  // 무대 px 크기를 S.port 에 적는다. 1px 미만 변화는 무시한다(스크롤 막대 들락날락에 흔들리지 않게). 바뀌었으면 true.
  function measurePort() {
    const w = stage.clientWidth
    const h = stage.clientHeight
    if (S.port && Math.abs(S.port.w - w) < 1 && Math.abs(S.port.h - h) < 1) return false
    S.port = { w, h }
    return true
  }
  // 무대 높이를 정한다 — 고른 값(이 편집기 → 브라우저 기억 순), 없으면 기본값.
  function fitStage() {
    // 스크롤 고정 중에는 창 높이에 맞춘 높이(`alignLock` 이 잰 값)다 — 고른 높이·기억은 건드리지 않는다.
    if (S.lock && S.lockH) {
      setStageHeight(S.lockH)
      return measurePort()
    }
    const chosen = S.chosenH ?? savedHeight()
    setStageHeight(chosen === null ? defaultHeight() : clamp(chosen, MIN_DRAG_H, maxHeight()))
    return measurePort()
  }
  function chooseHeight(value) {
    const h = Math.round(clamp(value, MIN_DRAG_H, maxHeight()))
    S.chosenH = h
    setStageHeight(h)
    storeHeight(h)
    if (measurePort()) applyView()
  }
  function resetHeight() {
    S.chosenH = null
    storeHeight(null)
    if (fitStage()) applyView()
  }

  function drawStatic() {
    // 영역 비율이 바뀌면 기본 높이도 바뀐다(고른 높이가 없을 때만).
    fitStage()
    bg.replaceChildren(el('rect', { class: 'sle-canvas-bg', x: 0, y: 0, width: W(), height: H() }))
    grid.replaceChildren()
    // 격자는 데이터 좌표로 긋는다 — 캔버스 높이가 소수여도 선이 스냅 자리와 맞는다. 굵은 선은 10칸마다.
    for (let k = 1; k < W(); k += 1) {
      grid.append(el('line', { class: k % 10 === 0 ? 'sle-grid-major' : 'sle-grid-minor', x1: k, y1: 0, x2: k, y2: H() }))
    }
    for (let k = 1; k < H(); k += 1) {
      const y = H() - k
      grid.append(el('line', { class: k % 10 === 0 ? 'sle-grid-major' : 'sle-grid-minor', x1: 0, y1: y, x2: W(), y2: y }))
    }
    if (!isFocused(areaW)) areaW.value = W()
    if (!isFocused(areaH)) areaH.value = H()
    areaW.min = MIN_EXTENT
    areaW.max = MAX_EXTENT
    areaH.min = MIN_EXTENT
    areaH.max = MAX_EXTENT
    applyView({ reposition: false })
  }

  function positionHandles(group, item, top) {
    const ring = group.querySelector('.sle-focus-ring')
    if (ring) {
      const gap = FOCUS_GAP_PX * unitsPerPx() + (group.__watchOut || 0)
      setBox(ring, item.x - gap, top - gap, item.w + gap * 2, item.h + gap * 2)
    }
    // 손잡이는 화면 px 로 크기를 정해 작은 호기에서도 잡힌다. 모서리·변의 가운데에 걸친다.
    const hs = HANDLE_PX * unitsPerPx()
    const xs = { w: item.x, c: item.x + item.w / 2, e: item.x + item.w }
    const ys = { n: top, c: top + item.h / 2, s: top + item.h }
    // 발자국은 선 꼴이다 — 걷는 축의 두 끝 손잡이만 둥글게 서고(작아도 숨기지 않는다) 띠 쪽 · 모서리 손잡이는 없다(발 크기는 고정).
    const ends = item.kind === 'footprints' ? footLineEnds(item.rot) : null
    for (const handle of group.querySelectorAll('.sle-handle')) {
      const dir = handle.dataset.dir
      const hx = dir.includes('w') ? xs.w : dir.includes('e') ? xs.e : xs.c
      const hy = dir.includes('n') ? ys.n : dir.includes('s') ? ys.s : ys.c
      handle.setAttribute('x', hx - hs / 2)
      handle.setAttribute('y', hy - hs / 2)
      handle.setAttribute('width', hs)
      handle.setAttribute('height', hs)
      if (ends) {
        handle.setAttribute('rx', hs / 2)
        handle.style.display = ends.includes(dir) ? '' : 'none'
        continue
      }
      // 작은 것은 변 가운데 손잡이가 모서리 손잡이와 겹친다 — 그때는 변 손잡이를 감춘다.
      const edge = dir.length === 1
      const tooSmall = (dir === 'n' || dir === 's') ? item.w < hs * 3 : item.h < hs * 3
      handle.style.display = edge && tooSmall ? 'none' : ''
    }
  }

  function position(group, item) {
    if (!group || !item) return
    const top = svgTop(item)
    const rect = group.querySelector('.sle-rect')
    rect.setAttribute('x', item.x)
    rect.setAttribute('y', top)
    rect.setAttribute('width', item.w)
    rect.setAttribute('height', item.h)
    if (isUnit(item)) {
      const label = group.querySelector('.sle-label')
      label.setAttribute('x', item.x + item.w / 2)
      label.setAttribute('y', top + item.h / 2)
      // 글자는 사각형 폭에 맞춰 줄이고 화면에서 14px × 글자 배율(`textScale`)을 넘지 않게 한다. 7px 아래면 숨긴다(밀집 층) —
      // 확대하면 다시 보인다. 이름은 선택하면 상태줄·옆 칸에, 올려 두면 풍선에 나온다. 폭은 잰 글자 폭이라
      // 이름이 상자 밖으로 넘치지 않는다.
      const upp = unitsPerPx()
      const fontSize = unitLabelSize(item, upp)
      label.setAttribute('font-size', fontSize)
      label.style.display = fontSize / upp < UNIT_LABEL_MIN_PX ? 'none' : ''
      positionUnitMarks(group, item, top)
      syncArrival(group, item)
      const ring = group.querySelector('.sle-filter-ring')
      if (ring) {
        const gap = FILTER_GAP_PX * upp
        setBox(ring, item.x - gap, top - gap, item.w + gap * 2, item.h + gap * 2)
      }
      syncLive(group, item, () => upp)
    } else {
      drawMark(group, item, top)
    }
    positionHandles(group, item, top)
    group.classList.toggle('is-changed', isChanged(item) || isRenamed(item))
  }
  // 호기 이름표 글자 크기(데이터 단위) — 상자 높이의 0.32 배·잰 글자 폭으로 상자 폭에 맞춘 크기·화면 14px × 글자 배율 가운데
  // 가장 작은 것(배율 상한만 바뀐다 — 축소하면 상자 맞춤보다 먼저 작아져 이웃 상자를 덮지 않는다).
  function unitLabelSize(item, upp) {
    const fitFont = (item.w * 0.94) / Math.max(labelEm(item.label), 1)
    return Math.min(item.h * 0.32, fitFont, 14 * textScale(1 / upp) * upp)
  }

  const setBox = (node, x, y, w, h) => {
    node.setAttribute('x', x)
    node.setAttribute('y', y)
    node.setAttribute('width', Math.max(w, 0))
    node.setAttribute('height', Math.max(h, 0))
  }
  // 보기 화면 호기의 덧표시 자리(2026-10-16 사용자 결정). 선택 후광은 상자 밖으로 띄우고, 테·빗금은 상자와 같은
  // 자리, 미확인 「!」는 오른쪽 위·운영 비가동 표식은 왼쪽 위·겹침 꼭지 삼각은 오른쪽 위 꼭지다. 표식은 화면 px 로
  // 정해(확대해도 같은 크기) 상자가 작으면 줄이고, 너무 작으면 숨긴다. 겹침 삼각이 서면 「!」를 그 옆으로 비킨다.
  function positionUnitMarks(group, item, top) {
    const parts = group.__parts
    if (!parts) return
    const upp = unitsPerPx()
    const gap = HALO_GAP_PX * upp
    setBox(parts.halo, item.x - gap, top - gap, item.w + gap * 2, item.h + gap * 2)
    for (const node of [parts.hatch, parts.ringOut, parts.ring]) setBox(node, item.x, top, item.w, item.h)
    const right = item.x + item.w
    const leg = Math.min(CORNER_PX * upp, item.w * 0.4, item.h * 0.4)
    parts.corner.setAttribute('points', `${right - leg},${top} ${right},${top} ${right},${top + leg}`)
    const r = Math.min(BADGE_PX * upp, item.w * 0.3, item.h * 0.3)
    const hidden = r / upp < 3 ? 'none' : ''
    const inset = 1.5 * upp
    const cy = top + inset + r
    const fx = right - inset - r - (group.classList.contains('is-overlap') ? leg : 0)
    parts.flagDot.setAttribute('cx', fx)
    parts.flagDot.setAttribute('cy', cy)
    parts.flagDot.setAttribute('r', r)
    parts.flagText.setAttribute('x', fx)
    parts.flagText.setAttribute('y', cy)
    parts.flagText.setAttribute('font-size', r * 1.5)
    parts.flag.style.display = hidden
    const ox = item.x + inset + r
    parts.offlineDot.setAttribute('cx', ox)
    parts.offlineDot.setAttribute('cy', cy)
    parts.offlineDot.setAttribute('r', r)
    parts.offlineBars.forEach((bar, k) => setBox(bar, ox + (k ? 0.18 : -0.46) * r, cy - 0.45 * r, 0.28 * r, 0.9 * r))
    parts.offline.style.display = hidden
  }

  // 요소는 돌리기 전 크기(lw×lh)의 제자리 좌표로 그린 뒤 가운데를 축으로 돌린다. 0° 일 때 아래 변이 벽이다.
  function drawMark(group, item, top) {
    const shape = group.querySelector('.sle-mark-shape')
    shape.replaceChildren()
    const rot = item.rot || 0
    const lw = rot % 180 ? item.h : item.w
    const lh = rot % 180 ? item.w : item.h
    const cx = item.x + item.w / 2
    const cy = top + item.h / 2
    // 베이·도형·발자국은 좌우 뒤집기(look.flip)를 돌리기 앞에 건다 — 가운데 축 거울(발자국은 걷는 쪽이 거꾸로). 글자는 뒤집지도
    // 돌리지도 않는다.
    const flip = ((item.kind === 'bay' || item.kind === 'shape') && lookValue(item.look, item.kind, 'flip') === true)
      || (item.kind === 'footprints' && lookValue(item.look, 'footprints', 'flip') === true)
    const inner = el('g', { transform: `translate(${cx} ${cy}) rotate(${rot})${flip ? ' scale(-1 1)' : ''} translate(${-lw / 2} ${-lh / 2})` })
    const upp = unitsPerPx()
    // 이름표 글자는 기준 크기(고른 크기, 없으면 LABEL_PX)에 배율 글자 배율을 곱한 화면 px 다 — 확대하면 커지고 축소하면
    // 작아지며(위 TEXT_SCALE_MAX 배), TEXT_MIN_PX 아래면 이름표를 숨긴다(`// <text-scale>`).
    const ts = textScale(1 / upp)
    const caption = scaledText(item.fontSize || LABEL_PX, ts)
    const fs = caption.px * upp
    // 비활성 층 블록은 고른 「글자 색」을 달지 않는다 — 인라인 색이 CSS 의 흐린 글자(muted)를 이긴다.
    const ink = blockOff(item) ? '' : fontInk(item)
    const text = (value, x, y, size, anchor) => {
      const node = el('text', { class: 'sle-mark-text', x, y, 'font-size': size, 'text-anchor': anchor || 'middle', 'dominant-baseline': 'central' })
      node.textContent = value
      if (ink) node.style.fill = ink
      return node
    }
    if (item.kind === 'zone') {
      const c = zoneColor(item)
      const fill = el('rect', { class: 'sle-zone-fill', x: 0, y: 0, width: lw, height: lh, rx: 0.4 })
      fill.style.fill = c
      inner.append(fill)
      if (item.hatch) inner.append(el('rect', { x: 0, y: 0, width: lw, height: lh, fill: 'url(#sle-hatch)' }))
      // 테두리는 고른 모양(점선 처음 값·실선)이다. 고른 영역의 강조는 바깥에 띄운 강조 테(`sle-zone-select`, CSS 가 고를 때만
      // 보인다)라 테두리 모양과 섞이지 않는다.
      const border = el('rect', { class: item.borderStyle === 'solid' ? 'sle-zone-border is-solid' : 'sle-zone-border', x: 0, y: 0, width: lw, height: lh, rx: 0.4 })
      border.style.stroke = c
      const pad = 3 * upp
      inner.append(border, el('rect', { class: 'sle-zone-select', x: -pad, y: -pad, width: lw + pad * 2, height: lh + pad * 2, rx: 0.6 }))
      // 이름표 꼬리표는 위 변의 왼쪽(처음 값)·가운데·오른쪽이다.
      const name = (item.label || '영역') + (item.keepOut ? ' · 설비 금지' : '')
      const tagW = Math.min(lw, emWidth(name) * fs + fs * 0.9)
      const tagX = zoneTagX(lw, tagW, item.labelAlign)
      // 작아서 숨기는 배율에서는 꼬리표 상자도 걷는다(영역은 테두리로 잡힌다).
      if (caption.shown) {
        const tag = el('rect', { class: 'sle-zone-tag', x: tagX, y: 0, width: tagW, height: fs * 1.6, rx: 0.3 })
        const words = text(name, tagX + fs * 0.45, fs * 0.8, fs, 'start')
        words.classList.add('sle-zone-name')
        inner.append(tag, words)
      }
      // 이름표가 차지하는 자리 — 영역은 돌리지 않아(`rotatable: false`) 도면 좌표 그대로다. 글이 꼬리표보다 길면 글 끝까지다.
      group.__tagBox = caption.shown ? { x: item.x + tagX, top, w: Math.max(tagW, emWidth(name) * fs + fs * 0.9), h: fs * 1.6, left: item.x } : null
    } else if (item.kind === 'shutter') {
      // 반입구: 아래 변에 굵은 셔터, 안쪽(위)으로 들어오는 화살표. 상자 전체가 비워 둘 앞 공간이다.
      // 셔터 선은 캔버스 테두리에 묻히지 않게 벽 안쪽으로 조금 들인다.
      const wall = lh - 2.5 * upp
      inner.append(el('rect', { class: 'sle-clear', x: 0, y: 0, width: lw, height: lh }))
      inner.append(el('line', { class: 'sle-shutter-bar', x1: 0, y1: wall, x2: lw, y2: wall }))
      for (let k = 1; k < 6; k += 1) inner.append(el('line', { class: 'sle-shutter-slat', x1: (lw * k) / 6, y1: wall - 2 * upp, x2: (lw * k) / 6, y2: wall + 2 * upp }))
      const head = Math.min(lw, lh) * 0.22
      inner.append(el('line', { class: 'sle-mark-line is-thick', x1: lw / 2, y1: lh * 0.75, x2: lw / 2, y2: lh * 0.12 + head }))
      inner.append(el('polygon', { class: 'sle-mark-head', points: `${lw / 2 - head},${lh * 0.12 + head} ${lw / 2},${lh * 0.12} ${lw / 2 + head},${lh * 0.12 + head}` }))
    } else if (item.kind === 'door') {
      // 여닫이문: 아래 변이 벽, 왼쪽 아래가 경첩. 문짝과 열리는 궤적(사분원) 안이 비워 둘 자리다.
      inner.append(el('path', { class: 'sle-clear', d: `M 0 ${lh} L 0 0 A ${lw} ${lh} 0 0 1 ${lw} ${lh} Z` }))
      inner.append(el('line', { class: 'sle-mark-line is-thick', x1: 0, y1: lh, x2: 0, y2: 0 }))
      inner.append(el('path', { class: 'sle-mark-line is-dashed', d: `M 0 0 A ${lw} ${lh} 0 0 1 ${lw} ${lh}` }))
    } else if (item.kind === 'column') {
      // 기둥: 이름이 없으면 X 두 줄, 있으면 X 없이 이름을 기둥 가운데에 쓴다(2026-10-16 사용자 결정 — 돌리지
      // 않는다). 글자는 자동이면 11, 고르면 그 기준 크기(배율을 따름)이고 기둥보다 길면 넘쳐 그린다(면색 테가 둘러 읽힌다).
      inner.append(el('rect', { class: 'sle-column', x: 0, y: 0, width: lw, height: lh }))
      if (!item.label) {
        inner.append(el('line', { class: 'sle-column-cross', x1: 0, y1: 0, x2: lw, y2: lh }))
        inner.append(el('line', { class: 'sle-column-cross', x1: lw, y1: 0, x2: 0, y2: lh }))
      }
    } else if (item.kind === 'text') {
      // 자동이면 상자에 맞추고, 크기를 골랐으면 그 기준 크기의 배율 크기로 쓴다(상자를 넘어도 그린다). 어느 쪽이든 화면
      // TEXT_MIN_PX 아래면 숨긴다.
      const value = item.label || '글자'
      const size = item.fontSize ? fs : Math.min(lh * 0.7, (lw * 0.95) / Math.max(emWidth(value), 1))
      const node = text(value, lw / 2, lh / 2, size)
      node.style.display = size / upp < TEXT_MIN_PX ? 'none' : ''
      inner.append(node)
    } else if (item.kind === 'arrow') {
      // 동선: 왼쪽에서 오른쪽으로(0°). 머리 크기는 look.head(처음 MM — 지금 그림). 선은 고르지 않으면 지금 모습(강조색 · 상자
      // 높이를 따르는 굵기 · 도면 단위 점선), 굵기를 고르면 화면 px(`is-px`)이고 선 모양도 화면 px 무늬다.
      const geo = arrowShape(lw, lh, lookValue(item.look, 'arrow', 'head'))
      const shaft = el('line', { class: 'sle-flow', ...geo.shaft })
      const width = lookValue(item.look, 'arrow', 'lineWidth')
      const style = lookValue(item.look, 'arrow', 'lineStyle')
      const color = lineInk(lookValue(item.look, 'arrow', 'line'))
      if (width) {
        shaft.classList.add('is-px')
        shaft.style.strokeWidth = String(width)
        shaft.style.strokeDasharray = lineDash(style, width) || 'none'
      } else {
        shaft.style.strokeWidth = String(Math.min(lh * 0.2, 5 * upp))
        if (style !== 'dashed') shaft.style.strokeDasharray = style === 'dotted' ? `0.01 ${Math.min(lh * 0.2, 5 * upp) * 2}` : 'none'
      }
      const point = el('polygon', { class: 'sle-flow-head', points: geo.head.map((pt) => pt.join(',')).join(' ') })
      if (color) { shaft.style.stroke = color; point.style.fill = color }
      inner.append(shaft, point)
    } else if (item.kind === 'footprints') {
      // 발자국: 0° 는 왼쪽에서 오른쪽으로 걷는다. 발 모양(look.foot)·간격(look.gap)의 발을 선 색(look.line — 동선과 같은 여덟)으로
      // 채운다. 발 크기는 도면 단위 고정값이라 확대를 따라 커지고 상자를 따르지 않는다(`// <foot-geometry>`). 새 발자국은 같은 색의
      // 도면 단위 선이다. 상자 전체가 잡힌다(동선과 같다).
      const geo = footprintsShape(lw, lookValue(item.look, 'footprints', 'foot'), lookValue(item.look, 'footprints', 'gap'))
      const color = lineInk(lookValue(item.look, 'footprints', 'line'))
      if (geo.fill) {
        const body = el('path', { class: 'sle-foot', d: geo.fill })
        if (color) body.style.fill = color
        inner.append(body)
      }
      if (geo.stroke) {
        const lines = el('path', { class: 'sle-foot-line', d: geo.stroke })
        lines.style.strokeWidth = String(FOOT_BIRD_STROKE)
        if (color) lines.style.stroke = color
        inner.append(lines)
      }
      // 고른 발자국은 점선 상자 대신 가운데 축 점선이다(CSS 가 고를 때만 보인다).
      inner.append(el('line', { class: 'sle-foot-axis', x1: 0, y1: lh / 2, x2: lw, y2: lh / 2 }))
    } else if (item.kind === 'bay') {
      // 베이(U자): 0° 는 ⊃ — 위 팔에서 굽은 곳을 돌아 아래 팔 왼쪽 끝 머리(왼쪽을 향함). 선은 화면 px 굵기(처음 2px)·모양(처음
      // 실선)·색(처음 도면 글자색), 머리는 선 색으로 채운다. 상자 전체가 잡힌다(동선과 같다).
      const geo = bayShape(lw, lh, lookValue(item.look, 'bay', 'head'))
      const width = lookValue(item.look, 'bay', 'lineWidth')
      const line = el('path', { class: 'sle-bay-line', d: geo.d })
      line.style.strokeWidth = String(width)
      const dash = lineDash(lookValue(item.look, 'bay', 'lineStyle'), width)
      if (dash) line.style.strokeDasharray = dash
      const point = el('polygon', { class: 'sle-bay-head', points: geo.head.map((pt) => pt.join(',')).join(' ') })
      const color = lineInk(lookValue(item.look, 'bay', 'line'))
      if (color) { line.style.stroke = color; point.style.fill = color }
      inner.append(line, point)
      // 가운데 글 「B<번호>」 — 두 팔 사이(머리를 비킨 틈의 가운데)를 돌린 뒤의 화면 자리에 가로로. 자동이면 틈에 맞추되 고를 수
      // 있는 가장 큰 크기(24)의 배율 크기를 넘지 않고(확대 끝에서 끝없이 커지지 않게), 고르면 기준 크기의 배율 크기. 화면
      // TEXT_MIN_PX 아래면 숨긴다.
      const number = bayCaption(item)
      const size = item.fontSize ? fs : Math.min(bayAutoSize(geo, rot, emWidth(number)), Math.max(...FONT_SIZES) * ts * upp)
      const spot = placeLocal(geo.text.x, geo.text.y, lw, lh, rot, flip)
      const node = text(number, cx + spot.x, cy + spot.y, size)
      node.classList.add('is-bay')
      node.style.display = size / upp < TEXT_MIN_PX ? 'none' : ''
      group.__flatText = node
    } else if (item.kind === 'shape') {
      // 도형(엑셀 도형처럼): 프리셋 경로(`shapePath`)를 채우기(색 · 불투명 look.fillAlpha — 0 은 채우기 없음)와 선(색 · 화면 px 굵기 ·
      // 모양)으로 그리고, 빗금을 켜면 같은 경로에 영역 빗금을 얹는다. 잡기는 경로 그대로(`sle-shape-hit` — 채우기·빗금이 없으면 테두리
      // 12px 띠만, 빈 안쪽을 끌면 고르기 사각형)이고 상자의 빈 귀는 잡히지 않는다. 이름표는 가운데에 돌리지 않고 가로로 — 자동이면
      // 상자에 맞추되 고를 수 있는 가장 큰 크기(24)의 배율 크기까지, 화면 TEXT_MIN_PX 아래면 숨긴다.
      const preset = shapeOf(item.look)
      const adj = shapeAdj(item.look)
      const geo = shapePath(preset, lw, lh, adj)
      const alpha = lookValue(item.look, 'shape', 'fillAlpha')
      const body = el('path', { class: 'sle-shape-body', d: geo.d, 'fill-rule': geo.rule })
      body.style.fill = shapeFillInk(shapeFillOf(item.color))
      body.style.fillOpacity = String(alpha / 100)
      const stroke = shapeLineInk(lookValue(item.look, 'shape', 'line'), shapeFillOf(item.color))
      if (stroke) {
        const width = lookValue(item.look, 'shape', 'lineWidth')
        body.style.stroke = stroke
        body.style.strokeWidth = String(width)
        const dash = lineDash(lookValue(item.look, 'shape', 'lineStyle'), width)
        if (dash) body.style.strokeDasharray = dash
      } else body.style.stroke = 'none'
      inner.append(body)
      if (item.hatch) inner.append(el('path', { class: 'sle-shape-hatch', d: geo.d, 'fill-rule': geo.rule, fill: 'url(#sle-hatch)' }))
      inner.append(el('path', { class: alpha > 0 || item.hatch ? 'sle-shape-hit' : 'sle-shape-hit is-hollow', d: geo.d, 'fill-rule': geo.rule }))
      if (item.label) {
        const size = item.fontSize ? fs
          : Math.min(item.h * 0.45, (item.w * 0.9) / Math.max(emWidth(item.label), 1), Math.max(...FONT_SIZES) * ts * upp)
        const node = text(item.label, cx, cy, size)
        node.classList.add('is-grab')
        node.style.display = size / upp < TEXT_MIN_PX ? 'none' : ''
        group.__flatText = node
      }
      drawAdjusts(group, item, preset, adj, { lw, lh, rot, flip, cx, cy, upp })
    } else if (item.kind === 'block') {
      // 층 블록: 면(고른 색 또는 Space 기본 면)·테두리·가운데 글자 줄. 글자는 블록에 맞춰 줄이고 화면에서 13px 를
      // 넘지 않는다. 줄이 다 안 들어가면 이름 줄만, 그것도 6px 아래면 숨긴다(풍선·초점 이름에는 남는다).
      const fill = el('rect', { class: 'sle-block-fill', x: 0, y: 0, width: lw, height: lh, rx: 0.4 })
      const off = blockOff(item)
      group.classList.toggle('is-inactive', Boolean(off))
      // 고른 색은 팔레트가 캔버스 위에 미리 섞어 둔 불투명 면이다(반투명이면 뒤의 도면·격자가 비친다). 비활성 층 블록은
      // 고른 색 대신 회색 면(`block-off`, CSS)과 영역 빗금 무늬다 — 인라인 색을 달지 않는다.
      if (item.color && markColors[item.color] && !off) fill.style.fill = `var(--sle-block-tint-${item.color})`
      inner.append(fill)
      if (off) inner.append(el('rect', { class: 'sle-block-hatch', x: 0, y: 0, width: lw, height: lh, rx: 0.4, fill: 'url(#sle-hatch)' }))
      inner.append(el('rect', { class: 'sle-block-border', x: 0, y: 0, width: lw, height: lh, rx: 0.4 }))
      // 보기 FAB 의 키보드 초점은 지금 상태를 따른다 — 비활성이면 Tab 이 건너뛰게 초점·역할을 걷는다. 새 epoch 의
      // `buildMark` 가 보통 다시 세우지만(뷰어 epoch 에 상태 지문) 두 겹이다.
      if (VIEW && FAB && !opensFloor(item)) {
        group.removeAttribute('tabindex')
        group.removeAttribute('role')
        group.removeAttribute('aria-label')
      }
      // 글자 크기를 골랐으면 모든 줄을 그 크기로 쓴다(맞추거나 숨기지 않는다). 아니면 줄마다 블록에 맞춘다
      // (`blockTextLayout` — 단축 줄은 따로 작아지거나 두 줄로 나뉜다).
      const { main, short } = blockLines(item)
      const rows = item.fontSize
        ? [...main, ...(short ? [short] : [])].map((value, k) => ({ text: value, size: fs, role: k === 0 ? 'head' : (k < main.length ? 'sub' : 'short') }))
        : blockTextLayout(main, short, Boolean(off), lw, lh, upp, emWidth, 13 * ts, Boolean(LIVE))
      const total = rows.reduce((sum, row) => sum + row.size * 1.3, 0)
      let y = lh / 2 - total / 2
      for (const row of rows) {
        const node = text(row.text, lw / 2, y + (row.size * 1.3) / 2, row.size)
        y += row.size * 1.3
        node.classList.add(row.role === 'head' ? 'is-head' : 'is-sub')
        if (row.role === 'short') node.classList.add('is-short')
        node.style.display = row.size / upp < TEXT_MIN_PX ? 'none' : ''
        inner.append(node)
      }
    }
    shape.append(inner)
    if (item.kind === 'zone') syncZoneTag(group)
    // 돌리지 않는 가운데 글(베이 「B<번호>」·도형 이름표) — 돌리는 그룹 밖에 가로로.
    if (group.__flatText) {
      shape.append(group.__flatText)
      group.__flatText = null
    }
    if (item.kind === 'column' && item.label && caption.shown) shape.append(text(item.label, cx, cy, fs))
    // 반입구·문·동선의 이름표는 돌리지 않는다(세로 글자가 되지 않게). 상자 바깥, 방 쪽(반입구·문)이나
    // 옆(동선 — 발자국도 같다)에 가로로 쓴다. 0° 일 때 방은 위쪽이다(아래 변이 벽).
    const lineLike = item.kind === 'arrow' || item.kind === 'footprints'
    // 문 · 반입구는 연결 층 「→ C1 2F」 를 이름표 뒤에 잇는다(이름표가 없어도 선다 — `sideCaption`).
    const words = sideCaption(item)
    if (words && caption.shown && (item.kind === 'shutter' || item.kind === 'door' || lineLike)) {
      const gap = fs * 0.4
      const sides = lineLike
        ? (rot % 180 ? 'right' : 'up')
        : ({ 0: 'up', 90: 'right', 180: 'down', 270: 'left' })[rot] || 'up'
      const left = item.x
      const right = item.x + item.w
      const placement = {
        up: [cx, top - gap - fs * 0.5, 'middle'],
        down: [cx, top + item.h + gap + fs * 0.5, 'middle'],
        right: [right + gap, cy, 'start'],
        left: [left - gap, cy, 'end'],
      }[sides]
      shape.append(text(words, placement[0], placement[1], fs, placement[2]))
    }
    const tip = group.querySelector('title')
    if (item.kind === 'block') {
      const words = blockTip(item)
      if (tip) tip.textContent = words
      if (group.hasAttribute('tabindex')) group.setAttribute('aria-label', words)
      return
    }
    if (tip) tip.textContent = `${markTitle(item)}${item.keepOut ? ' · 설비 금지' : ''}`
  }

  // 도형의 노란 모양 조절 손잡이(`sle-adjust` — 화면 HANDLE_PX 동그라미, 하나만 고른 도형에서만 보인다 — CSS). 제자리 손잡이
  // 자리(`shapeHandles`)를 뒤집기·돌림으로 화면 자리에 옮기고(`placeLocal` — 참 자리는 data-tx·ty), 크기 손잡이와 겹치면 비켜
  // 그린다(`nudgeHandle`). 커서는 돌린 뒤 값을 읽는 축이다.
  function drawAdjusts(group, item, preset, adj, at) {
    const box = group.querySelector('.sle-adjusts')
    if (!box) return
    const radius = (HANDLE_PX / 2) * at.upp
    const hs = HANDLE_PX * at.upp
    const top = at.cy - item.h / 2
    const centers = []
    for (const [hx, hy] of [[0, 0], [0.5, 0], [1, 0], [1, 0.5], [1, 1], [0.5, 1], [0, 1], [0, 0.5]]) {
      // 작은 상자에서 감춘 변 가운데 손잡이(`positionHandles`)는 비킬 까닭이 없다.
      if ((hx === 0.5 && item.w < hs * 3) || (hy === 0.5 && item.h < hs * 3)) continue
      centers.push({ x: item.x + item.w * hx, y: top + item.h * hy })
    }
    box.replaceChildren(...shapeHandles(preset, at.lw, at.lh, adj).map((handle) => {
      const spot = placeLocal(handle.x, handle.y, at.lw, at.lh, at.rot, at.flip)
      const across = (at.rot || 0) % 180 ? (handle.axis === 'x' ? 'y' : 'x') : handle.axis
      const truth = { x: at.cx + spot.x, y: at.cy + spot.y }
      const drawn = nudgeHandle(truth, across, centers, hs * 1.3, { x: at.cx, y: at.cy })
      const node = el('circle', { class: 'sle-adjust', cx: drawn.x, cy: drawn.y, r: radius })
      node.dataset.index = String(handle.index)
      node.dataset.tx = String(truth.x)
      node.dataset.ty = String(truth.y)
      node.style.cursor = across === 'x' ? 'ew-resize' : 'ns-resize'
      const tip = el('title')
      tip.textContent = `모양 조절 — ${SHAPE_PRESETS[preset].words[handle.index]}`
      node.append(tip)
      return node
    }))
  }

  function appendHandles(group) {
    // 키보드 초점 테 — 상자 밖으로 띄운 강조색 테이고 초점이 있을 때만 보인다(CSS). 손잡이 아래에 깐다.
    group.append(el('rect', { class: 'sle-focus-ring', rx: 0.6 }))
    for (const dir of HANDLE_DIRS) {
      const handle = el('rect', { class: 'sle-handle' })
      handle.dataset.dir = dir
      handle.style.cursor = HANDLE_CURSORS[dir]
      group.append(handle)
    }
  }

  function buildGroup(item) {
    const group = el('g', { class: item.arrived ? 'sle-item sle-unit is-arrived' : 'sle-item sle-unit' })
    group.dataset.id = item.id
    const rect = el('rect', { class: 'sle-rect', rx: 0.4 })
    const label = el('text', { class: 'sle-label' })
    label.textContent = item.label
    const tip = el('title')
    tip.textContent = unitTip(item)
    if (VIEW) {
      // 보기 화면의 의미 표시 — 테(반입 전 주황 점선·반출/이설 예정 노랑 두 겹)·정지 중 빗금·미확인 「!」·운영 비가동
      // 표식·겹침 꼭지·선택 후광. 무엇이 보일지는 class(`paintUnit`)와 CSS 가 정한다. 편집 화면에는 만들지 않는다
      // (편집의 테는 선택·묶음·다른 층·겹침 전용).
      const parts = {
        halo: el('rect', { class: 'sle-halo', rx: 0.8 }),
        hatch: el('rect', { class: 'sle-hatch', rx: 0.4, fill: 'url(#sle-unit-hatch)' }),
        ringOut: el('rect', { class: 'sle-ring-out', rx: 0.4 }),
        ring: el('rect', { class: 'sle-ring', rx: 0.4 }),
        offline: el('g', { class: 'sle-offline' }),
        offlineDot: el('circle', { class: 'sle-offline-dot' }),
        offlineBars: [el('rect', { class: 'sle-offline-bar' }), el('rect', { class: 'sle-offline-bar' })],
        flag: el('g', { class: 'sle-flag' }),
        flagDot: el('circle', { class: 'sle-flag-dot' }),
        flagText: el('text', { class: 'sle-flag-text' }),
        corner: el('polygon', { class: 'sle-corner' }),
        // 반입 일정 줄(`syncArrival` — 「반입 일정」 을 켠 층 보기에서만 보인다).
        arrival: el('text', { class: 'sle-arrival' }),
      }
      parts.flagText.textContent = '!'
      parts.offline.append(parts.offlineDot, ...parts.offlineBars)
      parts.flag.append(parts.flagDot, parts.flagText)
      group.__parts = parts
      group.append(parts.halo, rect, parts.hatch, parts.ringOut, parts.ring, label, parts.arrival, parts.offline, parts.flag, parts.corner, tip)
    } else {
      group.append(rect, label, tip)
    }
    // 「호기 정보」 창 필터에 맞는 호기의 테 — 보기·편집 모두(필터는 읽기만이다). 보일지는 class(`paintFilter`)와 CSS 가 정한다.
    group.append(el('rect', { class: 'sle-filter-ring', rx: 0.8 }))
    // 호기는 키보드로도 고른다 — Tab 이 상자마다 서고 Enter·Space 가 누르기와 같다(`host.onkeydown`). 이름은 풍선 글
    // (<title>)이다. 보기에서 기준일에 숨은 상자(visibility)는 초점도 받지 않는다.
    group.setAttribute('tabindex', '0')
    group.setAttribute('role', 'button')
    // 개선 섬의 호기는 누름을 받지 않는다 — Tab 이 핀 · 숫자 원에 바로 닿게 초점 자리에서 뺀다(이름 풍선은 그대로).
    if (IMPROVE && !FAB) {
      group.removeAttribute('tabindex')
      group.removeAttribute('role')
    }
    // 상자는 회차를 넘어 남는다 — 지금 회차의 함수를 부른다(그 회차의 표지 · 기준일로 쓰게).
    if (VIEW) group.onfocus = () => S.freshenTip(group)
    appendHandles(group)
    paintUnit(group, item)
    position(group, item)
    group.__tipAt = `${S.asOf}|${S.dataAsOf}`
    S.groups.set(item.id, group)
    paintFilter(group, item.id)
    return group
  }

  // 면·글자 색과 보기 화면의 의미 class 를 기준일로 다시 정한다. 의미 class 는 보기 화면에만 단다 — 편집 화면은
  // 채우기만 같은 규칙이고 테·덧표시를 그리지 않는다. 테는 실물 없음(is-pre)이 반출/이설 예정(is-exitplan)을 이긴다.
  // 판정·색을 한 글자 부호로 모아 지난 칠과 같으면 DOM 을 건드리지 않는다 — 페이더를 끄는 프레임마다 모든 호기를
  // 부르지만 실제로 바뀐 상자만 고친다. 판정 부품(`syncLive`)은 여기서 만지지 않는다 — 바로 뒤의 `position` 이나 `paintUnits` 가
  // 맞춘다(화면 배율을 호기마다 재지 않게).
  function paintUnit(group, item) {
    const st = unitState(item, S.asOf)
    const look = unitColors(item, st)
    // 층 상세 보기에서 그날 보이는 호기와 겹친 반입 예정 호기는 숨긴다(`coveredBy`). 숨긴 호기의 몫은 요약 줄에 센다.
    const covered = VIEW && !FAB && coveredAt(item, st)
    const code = `${look.fill}|${look.ink}|${+st.visible}${+st.real}${+st.exitPlan}${+st.stopped}${+st.flag}${+st.offline}${+covered}|${item.layer || ''}${+Boolean(item.dim)}|${item.arrivalPlan || ''}${+Boolean(item.arrivalDelayed)}|${LIVE ? 'L' : ''}${item.live ? `${item.live.code}${+item.live.hatch}${item.live.watch}${item.live.text}` : ''}`
    group.__visible = st.visible && !covered
    if (covered) S.covered.set(item.id, item.share)
    else S.covered.delete(item.id)
    if (group.__paint === code) return
    group.__paint = code
    group.querySelector('.sle-rect').style.fill = look.fill
    group.querySelector('.sle-label').style.fill = look.ink
    if (!VIEW) return
    group.classList.toggle('is-gone', !st.visible)
    group.classList.toggle('is-covered', covered)
    group.classList.toggle('is-pre', !st.real)
    group.classList.toggle('is-exitplan', st.real && st.exitPlan)
    group.classList.toggle('is-stopped', st.stopped)
    group.__parts.hatch.setAttribute('fill', LIVE && st.stopped ? stopHatch(look.ink) : 'url(#sle-unit-hatch)')
    group.classList.toggle('has-flag', st.flag)
    group.classList.toggle('is-offline', st.offline)
    // 「필요 단축」 — 표시된 호기·흐릴 호기(파이썬이 정해 보낸다 — 공정 칩 논리는 JS 에 없다).
    group.classList.toggle('is-layer', Boolean(item.layer))
    group.classList.toggle('is-dim', Boolean(item.dim))
    group.classList.toggle('is-watch', st.real && Boolean(item.live && item.live.watch))
    syncArrival(group, item)
  }

  function buildMark(item) {
    const group = el('g', { class: `sle-item sle-mark mark-${item.kind}` })
    // 호기 위로 올린 영역·도형은 `is-raised` — 도형의 안쪽은 누르기가 지나가 밑 호기를 누른다(설계 D (가), 영역과 같다).
    if (item.raised) group.classList.add('is-raised')
    group.dataset.id = item.id
    group.append(el('g', { class: 'sle-mark-shape' }), el('rect', { class: 'sle-rect sle-mark-box' }), el('title'))
    if (opensFloor(item)) {
      // 보기 전용 FAB 의 층 블록은 키보드로도 연다 — Tab 초점, Enter/Space 로 열기. 초점이 오면 선택 줄에 알린다.
      group.setAttribute('tabindex', '0')
      group.setAttribute('role', 'button')
      group.onfocus = () => { if (S.showBlockHint) S.showBlockHint(group) }
      group.onblur = () => { if (S.showBlockHint) S.showBlockHint(null) }
    } else if (!VIEW) {
      // 편집에서는 도면 요소도 호기처럼 Tab 으로 가서 Enter·Space 로 고른다(`host.onkeydown`).
      group.setAttribute('tabindex', '0')
      group.setAttribute('role', 'button')
    }
    appendHandles(group)
    // 도형의 노란 모양 조절 손잡이는 크기 손잡이 위에 깐다(겹치면 이것이 잡힌다). 편집에만 있다.
    if (item.kind === 'shape' && !VIEW) group.append(el('g', { class: 'sle-adjusts' }))
    position(group, item)
    S.groups.set(item.id, group)
    return group
  }

  // 트레이 칩. 묶음은 칩 하나다(대표 = 처음 만난 모듈).
  // 서랍 칩은 보이는 이름의 오름차순이다(2026-10-08 사용자 요청). 숫자는 수로 견준다 — `EQ2` 가 `EQ10` 앞.
  const TRAY_ORDER = new Intl.Collator('ko', { numeric: true, sensitivity: 'base' })
  const chipName = (entry) => String(entry.lead.group || entry.lead.label || '')

  // 서랍에 뜰 호기 — 미배치이고 다른 층으로 보내지 않은 것. 도면에 선 모듈이 있는 묶음의 좌표 없는 모듈(상자를 한 모듈에만
  // 그린 옛 설비)은 따로 내놓지 않는다 — 그 묶음을 옮기거나 키우면 바둑판 제 칸에 함께 놓인다.
  function trayKeep() {
    const standing = new Set()
    for (const m of S.items.values()) if (isUnit(m) && m.group && onCanvas(m)) standing.add(m.group)
    return (m) => !m.placed && !m.moveTo && !(m.group && standing.has(m.group))
  }

  function trayEntries(keep) {
    const seen = new Set()
    const out = []
    for (const item of S.items.values()) {
      if (!isUnit(item) || !keep(item) || seen.has(item.id)) continue
      const list = item.group ? members(item).filter(keep) : [item]
      for (const m of list) seen.add(m.id)
      out.push({ lead: item, list })
    }
    return out.sort((a, b) => TRAY_ORDER.compare(chipName(a), chipName(b)))
  }

  // 서랍 검색 — 찾는 호기만 남겨 바로 끌어 놓게 한다(2026-10-08 사용자 요청). 묶음 이름·호기 이름 어느 쪽에
  // 들어 있어도 맞고 대소문자는 가리지 않는다. 검색어는 같은 편집기의 다음 실행에도 이어진다(S 에 둔다).
  function trayMatches(entry) {
    const query = String(S.trayQuery || '').trim().toLowerCase()
    if (!query) return true
    const names = [entry.lead.group, entry.lead.label, ...entry.list.map((m) => m.label)]
    return names.some((name) => String(name || '').toLowerCase().includes(query))
  }

  // 그려 둔 칩에 검색을 건다 — 목록을 다시 만들지 않고 칩만 감춘다. 수는 「보이는/전체」로 적는다.
  // 칸 머리 수는 칩 수다 — 묶음도 1대라 도구 줄 요약 · 층 목록의 설비 대수와 같은 셈이다. 묶음 칩이 모듈 여럿을 담으면 묶음 칩의
  // 모듈만 세어 곁에 적는다(「3대(모듈 4)」 — 칩의 「모듈 n」 합과 같다. 단독 호기 칩은 세지 않는다 — 2026-11-08 사용자 답 d13).
  function applyTrayFilter() {
    let total = 0
    let groups = 0
    let modules = 0
    let shown = 0
    for (const chip of trayList.children) {
      const visible = !chip.__entry || trayMatches(chip.__entry)
      chip.hidden = !visible
      if (!chip.__entry) continue
      total += 1
      if (chip.__entry.lead.group) {
        groups += 1
        modules += chip.__entry.list.length
      }
      if (visible) shown += 1
    }
    const searching = Boolean(String(S.trayQuery || '').trim())
    const count = modules === groups ? `${total}대` : `${total}대(모듈 ${modules})`
    trayCount.textContent = searching ? `${shown}/${count}` : count
    trayEmpty.hidden = !(searching && total > 0 && shown === 0)
  }

  function buildChip({ lead, list }, leaving) {
    const chip = document.createElement('div')
    chip.className = 'sle-chip'
    chip.dataset.id = lead.id
    chip.__ids = list.map((m) => m.id)
    chip.__entry = { lead, list }
    const swatch = document.createElement('span')
    swatch.className = 'sle-chip-swatch'
    swatch.style.background = color(lead)
    const text = document.createElement('span')
    text.className = 'sle-chip-name'
    text.textContent = lead.group || lead.label
    const size = document.createElement('span')
    size.className = 'sle-chip-size'
    if (leaving) size.textContent = `→ ${lead.moveTo}${list.some((m) => m.placed) ? ' (같은 자리)' : ''}`
    else if (lead.group) size.textContent = `모듈 ${list.length}`
    else size.textContent = hasSize(lead) ? `${lead.w}×${lead.h}` : '크기 없음'
    if (list.some((m) => m.isNew)) chip.classList.add('is-new')
    if (lead.group) chip.classList.add('is-group')
    chip.append(swatch, text)
    if (!leaving && lead.floorless) {
      const tag = document.createElement('span')
      tag.className = 'sle-chip-tag'
      tag.textContent = '층 미정'
      chip.append(tag)
    }
    chip.append(size)
    if (leaving) {
      chip.classList.add('is-leaving')
      chip.title = WORDS
        ? '적용하면 그 층으로 갑니다. 놓여 있던 호기는 같은 좌표·크기로, 미배치였던 호기는 그 층 미배치 칸으로. 「되돌리기」 로 돌아옵니다.'
        : '적용하면 그 층으로 갑니다. 놓여 있던 호기는 같은 좌표·크기로, 미배치였던 호기는 그 층 미배치 칸으로. 되돌리려면 실행 취소.'
      return chip
    }
    chip.title = lead.group ? `${list.map((m) => m.label).join(', ')} — 함께 놓입니다${list.length >= 2 ? '(범위 안 바둑판)' : ''}` : lead.label
    // 칩은 키보드로도 놓고 고른다 — 이름이 단추다(칩 전체가 단추면 「×」 단추가 단추 안에 든다). Enter 는 끌어 놓기와 같다 —
    // 지금 보이는 도면 가운데에 놓는다(고른 칩 여럿 가운데 하나면 함께, Alt 는 정렬선에 붙이지 않음). Space 는 누르기와 같다 —
    // 그 칩 하나를 고르고 Ctrl(⌘)은 더하거나 빼고 Shift 는 범위다.
    text.tabIndex = 0
    text.setAttribute('role', 'button')
    text.setAttribute('aria-label', [
      lead.group ? `Main 설비 ${lead.group}` : lead.label, size.textContent, lead.floorless ? '층 미정' : '',
      list.some((m) => m.isNew) ? '신규' : '',
    ].filter(Boolean).join(' · ') + ' — Enter 도면에 놓기 · Space 고르기')
    text.onkeydown = (event) => {
      if (event.key !== 'Enter' && event.key !== ' ') return
      event.preventDefault()
      event.stopPropagation()
      if (event.repeat || S.drag) return
      if (event.key === ' ') pickChip(lead, list, { ctrl: event.ctrlKey || event.metaKey, shift: event.shiftKey })
      else placeChipByKey(lead, list, event.altKey)
    }
    chip.onpointerdown = (event) => {
      // Ctrl(⌘)을 누른 채 누르면 서랍 안에서 한 대씩 더하거나 빼고, Shift 는 기준 칩(마지막으로 그냥·Ctrl 로 누른 칩)부터 그
      // 칩까지 지금 보이는 차례로 고른다(Ctrl+Shift 는 그 범위를 더한다). 고른 칩 하나를 끌면 고른 것이 모두 함께 놓인다.
      const keys = { ctrl: event.ctrlKey || event.metaKey, shift: event.shiftKey }
      const picked = pickedTrayEntries()
      const together = picked.length > 1 && picked.some((entry) => entry.lead.id === lead.id)
      const units = together ? picked.reduce((n, entry) => n + entry.list.length, 0) : 0
      const dropping = together ? picked.flatMap((entry) => entry.list) : list
      ghostDrag(
        event,
        together ? `${picked.length}개 함께 (${units}대)` : lead.group ? `${lead.group} (모듈 ${list.length})` : lead.label,
        (p, free) => (together ? placeManyFromTray(lead, picked, p, free) : placeFromTray(lead, list, p, undefined, free)),
        () => pickChip(lead, list, keys),
        () => trayPlan(dropping).footprint,
      )
    }
    if (lead.created) {
      // 편집기에서 방금 넣은 호기는 적용 전이라 여기서 바로 뺄 수 있다.
      const remove = document.createElement('button')
      remove.type = 'button'
      remove.className = 'sle-chip-remove'
      remove.textContent = '×'
      remove.title = '추가 취소'
      // 낭독기에는 글자 「×」 가 아니라 할 일과 그 호기 이름이다.
      remove.setAttribute('aria-label', `${lead.group || lead.label} 추가 취소`)
      remove.onpointerdown = (event) => event.stopPropagation()
      remove.onclick = () => removeItems([lead])
      chip.append(remove)
    }
    paintChipFilter(chip)
    return chip
  }

  // 다시 그리면 상자·칩이 새 노드라 초점을 쥐었던 노드가 사라진다(초점이 BODY 로 빠진다). 그리기 전에 초점이 어디였는지
  // 적어 두고(`focusSpot`) 그린 뒤 같은 것(같은 id)의 새 노드에 돌려준다(`restoreFocus`) — 키보드로 고르고 옮기고 놓는 동안
  // 초점을 잃지 않게.
  function focusSpot() {
    const node = host.getRootNode().activeElement
    if (!node || node === svg || !host.contains(node)) return null
    const item = canvasItemOf(node)
    if (item) return { kind: 'item', id: item.dataset.id }
    const chip = node.closest ? node.closest('.sle-chip') : null
    if (!chip || chip.parentNode !== trayList) return null
    const shown = [...trayList.children].filter((c) => !c.hidden)
    return { kind: node.classList.contains('sle-chip-remove') ? 'remove' : 'chip', id: chip.dataset.id, index: shown.indexOf(chip) }
  }
  function restoreFocus(spot) {
    if (!spot) return
    const now = host.getRootNode().activeElement
    if (now && now !== svg && host.contains(now)) return
    const focus = (node) => node.focus({ preventScroll: true })
    if (spot.kind === 'item') {
      // 트레이로 뺐거나 지운 것이면 도면에 둔다(Delete 를 이어 누를 수 있다).
      const group = S.groups.get(spot.id)
      focus(group && group.hasAttribute('tabindex') ? group : svg)
      return
    }
    const shown = [...trayList.children].filter((c) => !c.hidden)
    const chip = shown.find((c) => c.dataset.id === spot.id)
    if (chip) {
      focus((spot.kind === 'remove' && chip.querySelector('.sle-chip-remove')) || chip.querySelector('.sle-chip-name'))
      return
    }
    // 그 칩이 서랍에서 사라졌으면(「×」 로 추가를 취소했다) 같은 자리의 이웃 칩(뒤 칩, 없으면 앞 칩 — 이름 단추가 초점을
    // 받지 않는 칩은 건너뛴다), 칩이 없으면 검색 칸에 둔다 — 초점이 BODY 로 빠지면 Tab 이 문서 처음부터 다시 돈다.
    const names = shown.map((c) => c.querySelector('.sle-chip-name'))
    const at = Math.max(spot.index, 0)
    const able = (i) => Boolean(names[i] && names[i].hasAttribute('tabindex'))
    let pick = -1
    for (let i = at; i < names.length && pick < 0; i += 1) if (able(i)) pick = i
    for (let i = Math.min(at, names.length) - 1; i >= 0 && pick < 0; i -= 1) if (able(i)) pick = i
    if (pick >= 0) focus(names[pick])
    else focus(trayBox.hidden ? svg : traySearch)
  }

  // 호기 아래 층(`sle-zones`)에 그리는 요소 — 영역과 도형(방·벽을 그려도 호기를 덮지 않는다). 호기 위로 올린 것(`raised` — 설비
  // `0034`)은 호기 위 층(`sle-marks`)에 요소 차례대로 그린다.
  const onZoneLayer = (item) => (item.kind === 'zone' || item.kind === 'shape') && !item.raised
  function renderItems() {
    // 서랍 목록을 비웠다 다시 채우는 동안 목록 높이가 줄어 브라우저가 서랍 스크롤을 맨 위로 잘라 낸다. 놓은 뒤에도
    // 보던 자리에서 이어 놓게 그 자리를 기억했다 되돌린다(2026-10-08 사용자 요청).
    const trayTop = trayScroll.scrollTop
    const focused = focusSpot()
    layer.replaceChildren()
    zonesLayer.replaceChildren()
    marksLayer.replaceChildren()
    zoneTagsLayer.replaceChildren()
    svg.querySelector('.sle-watches')?.remove()
    trayList.replaceChildren()
    leavingList.replaceChildren()
    S.groups = new Map()
    // 보기 화면은 기준일이 바뀌어도 숨김이 바뀐 호기의 짝만 다시 보도록 겹침 짝을 새로 만든다(그린 호기·자리가 바뀌는 때는
    // 여기뿐이다). 상자를 칠하기(`paintUnit` — 겹친 반입 예정 숨김이 짝을 본다) 전에 비운다.
    S.adjacency = null
    S.mates = null
    S.covered = new Map()
    // 모듈 묶음의 모듈 상자에는 손잡이가 없다(`is-module` — 크기는 묶음 범위 테두리의 손잡이로 바꾼다).
    const counts = groupCounts()
    for (const item of S.items.values()) {
      if (!onCanvas(item)) continue
      if (isUnit(item)) {
        const group = buildGroup(item)
        group.classList.toggle('is-module', (counts.get(groupKeyOf(item)) || 0) >= 2)
        layer.append(group)
      } else (onZoneLayer(item) ? zonesLayer : marksLayer).append(buildMark(item))
    }
    // 접힌 단추 수도 칸 머리와 같은 설비 대수다 — 칩 하나가 1대(묶음도 1대, 2026-11-08 사용자 답 d13).
    const tray = trayEntries(trayKeep())
    for (const entry of tray) trayList.append(buildChip(entry, false))
    const leaving = trayEntries((m) => Boolean(m.moveTo))
    for (const entry of leaving) leavingList.append(buildChip(entry, true))
    leavingBox.hidden = leaving.length === 0
    applyTrayFilter()
    drawerCount.textContent = leaving.length ? `${tray.length} · 보냄 ${leaving.length}` : String(tray.length)
    trayScroll.scrollTop = trayTop
    // 보기 화면은 기준일이 바뀌어도 바뀐 호기만 칠하도록 경계 날짜 목록을 새로 만든다.
    if (VIEW && !FAB) buildEvents()
    markSelection()
    markOverlaps()
    showSummary()
    restoreFocus(focused)
  }

  // 단계·라벨은 같은 epoch 안에서도 바뀐다(테마 전환·기준일). 기하는 그대로 두고 칠·글자만 다시 쓴다.
  function repaint() {
    for (const [id, group] of S.groups) {
      const item = S.items.get(id)
      if (!item) continue
      if (isUnit(item)) {
        paintUnit(group, item)
        group.querySelector('.sle-label').textContent = item.label
        group.querySelector('title').textContent = unitTip(item)
      }
      position(group, item)
    }
    if (VIEW) markOverlaps()
    for (const chip of host.querySelectorAll('.sle-chip')) {
      const item = S.items.get(chip.dataset.id)
      if (!item) continue
      chip.querySelector('.sle-chip-swatch').style.background = color(item)
      chip.querySelector('.sle-chip-name').textContent = item.group || item.label
      // 서랍 칩의 풍선(호기 이름, 묶음은 모듈 이름 목록)도 이름 바꿈을 따라간다. 보낸 칩은 따로 적는다.
      if (!chip.classList.contains('is-leaving') && chip.__entry && !item.group) chip.title = item.label
    }
  }

  function redrawMarks() {
    for (const [id, group] of S.groups) {
      const item = S.items.get(id)
      if (item && isMark(item)) position(group, item)
    }
  }

  // 판정이 바뀌는 날(경계 날짜)의 목록 — [날, 호기] 를 날 차례로(보기 화면, 새 epoch·받은 값이 바뀐 회차마다). 두 기준일
  // 사이(앞날 < 날 ≤ 뒷날)에 날이 든 호기만 판정이 바뀐다. 운영 비가동은 끝날까지 포함이라 그 다음 날에 바뀐다.
  function buildEvents() {
    const events = []
    for (const item of S.items.values()) {
      if (!isUnit(item)) continue
      const add = (day) => { if (day) events.push([day, item.id]) }
      add(item.realFrom)
      add(item.exitOn)
      add(item.stopOn)
      for (const [from, until] of item.delays || []) { add(from); add(until) }
      for (const [from, until] of item.offline || []) { add(from); if (until) add(isoOf(dayNumber(until) + 1)) }
    }
    events.sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0))
    S.events = events
  }
  function changedBetween(a, b) {
    const lo = a < b ? a : b
    const hi = a < b ? b : a
    const events = S.events || []
    let low = 0
    let high = events.length
    while (low < high) {
      const mid = (low + high) >> 1
      if (events[mid][0] <= lo) low = mid + 1
      else high = mid
    }
    const ids = new Set()
    for (let k = low; k < events.length && events[k][0] <= hi; k += 1) ids.add(events[k][1])
    return ids
  }

  // 판정 부호를 견주어 바뀐 상자만 class·면·글자색을 고친다(`paintUnit`). `ids` 가 없으면 모든 호기다. 기하·이름표
  // 크기(`position`)는 건드리지 않는다. 숨김이 바뀐 때만 겹침을 다시 센다.
  function paintUnits(ids) {
    const flipped = []
    // 배율은 판정 부품을 맞출 호기가 있을 때 한 번만 잰다.
    let upp = 0
    const measure = () => upp || (upp = unitsPerPx())
    // 반입 일정을 쓰는 동안 묶음 모듈의 칠(반입 전 · 후 · 반입 일정)이 바뀌면 묶음 날짜 자리(한 번 · 모듈마다)도 다시 정한다.
    let arrivalTurned = false
    const paintOne = (id) => {
      const group = S.groups.get(id)
      const item = S.items.get(id)
      if (!group || !item || !isUnit(item)) return
      const was = group.__visible
      const wasCode = group.__paint
      paintUnit(group, item)
      if (wasCode !== group.__paint) syncLive(group, item, measure)
      if (was !== group.__visible) flipped.push(id)
      else if (ARRIVAL_ON && item.group && wasCode !== group.__paint) arrivalTurned = true
    }
    if (ids) {
      // 겹친 반입 예정 숨김은 이웃의 판정에도 달렸다 — 판정이 바뀐 호기와 넓이가 겹치는 이웃도 다시 본다.
      const near = new Set(ids)
      if (VIEW && !FAB) {
        const pairs = overlapPairs()
        for (const id of ids) for (const other of pairs.get(id) || []) near.add(other)
        // 모듈은 묶음째 숨는다 — 판정이 바뀐 호기와 그 이웃의 묶음 형제도 다시 본다.
        const mates = groupMates()
        for (const id of [...near]) {
          const key = S.items.get(id)?.group
          for (const mate of (key && mates.get(key)) || []) near.add(mate.id)
        }
      }
      for (const id of near) paintOne(id)
    } else for (const id of S.groups.keys()) paintOne(id)
    if (flipped.length) markOverlaps(flipped)
    // 기준일에 묶음이 통째로 보이거나 숨으면 Main 설비명도 따라간다.
    if (arrivalTurned || flipped.some((id) => S.items.get(id)?.group)) drawGroupNames()
    else if (flipped.length && ASOF_PINNED) drawShortBadges()
    if (S.selection.size) updateStatus()
    showSummary()
  }
  // 칠한 날이 `previous` 에서 S.asOf 로 옮겨 갔다(페이더 프레임·놓은 뒤 파이썬이 따로 바꾼 날) — 그 사이에 경계 날짜가
  // 든 호기만 다시 칠한다. 1천여 호기를 프레임마다 다 돌지 않는다.
  function paintAsOf(previous) {
    paintUnits(previous && S.events ? changedBetween(previous, S.asOf) : null)
  }

  // 풍선 글은 올려 둘 때와 키보드 초점이 올 때(이 글이 화면 읽기 이름이다) 쓴다 — 페이더를 끄는 프레임마다 1천여 호기의 풍선을 다시 쓰지 않는다. 칠한 날·파이썬의 날이
  // 그대로이고 받은 값이 바뀌지 않았으면 그대로 둔다.
  function freshenTip(group) {
    const stamp = `${S.asOf}|${S.dataAsOf}`
    if (group.__tipAt === stamp) return
    const item = S.items.get(group.dataset.id)
    const tip = group.querySelector('title')
    if (!item || !isUnit(item) || !tip) return
    group.__tipAt = stamp
    tip.textContent = unitTip(item)
  }
  S.freshenTip = freshenTip

  // 같은 epoch 회차에 받은 호기 값이 쥔 값과 같은가 — 단계·공정 글자·이름표·면·글자·경계 날짜·설비지분을 견준다.
  const sameSpans = (a, b) => a.length === b.length && a.every((span, k) => span[0] === b[k][0] && span[1] === b[k][1])
  const sameLook = (o, n) => o.stage === n.stage && o.detail === n.detail && o.label === n.label
    && o.fill === n.fill && o.ink === n.ink && Boolean(o.storage) === Boolean(n.storage) && Boolean(o.flag) === Boolean(n.flag)
    && o.realFrom === n.realFrom && o.exitOn === n.exitOn && o.stopOn === n.stopOn && o.share === n.share
    && (o.layer || '') === (n.layer || '') && Boolean(o.dim) === Boolean(n.dim)
    && JSON.stringify(o.live || null) === JSON.stringify(n.live || null)
    && (o.arrivalPlan || null) === (n.arrivalPlan || null) && Boolean(o.arrivalDelayed) === Boolean(n.arrivalDelayed)
    && sameSpans(o.delays || [], n.delays || []) && sameSpans(o.offline || [], n.offline || [])

  // 보기 화면의 같은 epoch 회차 — 받은 값이 바뀐 호기만 고친다. 이름표가 바뀐 호기만 자리·글자 크기를 다시 맞추고, 풍선은
  // 다음에 올려 둘 때 새로 쓴다. 칠한 날이 옮겨 갔으면(`previous` — 파이썬이 따로 바꾼 날) 그 사이 경계 날짜가 든 호기도
  // 다시 칠한다. 받은 경계 날짜가 바뀌었으면 날 목록을 다시 만든다.
  function refreshUnits(touched, previous) {
    for (const item of touched) {
      const group = S.groups.get(item.id)
      if (!group) continue
      group.__tipAt = null
      const label = group.querySelector('.sle-label')
      if (label && label.textContent !== item.label) {
        label.textContent = item.label
        position(group, item)
      }
    }
    if (touched.length) buildEvents()
    if (!touched.length && !previous) {
      if (S.selection.size) updateStatus()
      return
    }
    if (previous === '*') {
      paintUnits(null)
      return
    }
    const ids = previous ? changedBetween(previous, S.asOf) : new Set()
    for (const item of touched) ids.add(item.id)
    paintUnits(ids)
  }

  function isChanged(item) {
    const o = S.original.get(item.id)
    if (!o) return true
    if (isMark(item)) {
      return !sameGeometry(o, item) || o.rot !== item.rot || o.label !== item.label
        || o.color !== item.color || o.hatch !== item.hatch || o.keepOut !== item.keepOut
        || (o.link || '') !== (item.link || '')
        || (o.fontSize ?? null) !== (item.fontSize ?? null) || (o.fontColor || '') !== (item.fontColor || '')
        || pickOr(o.borderStyle, BORDER_STYLES) !== pickOr(item.borderStyle, BORDER_STYLES)
        || pickOr(o.labelAlign, LABEL_ALIGNS) !== pickOr(item.labelAlign, LABEL_ALIGNS)
        || lookText(o.look) !== lookText(item.look)
    }
    if ((o.moveTo || null) !== (item.moveTo || null)) return true
    if (o.placed !== item.placed) return true
    // 미배치끼리는 크기만 견준다 — 놓고 키운 뒤 다시 빼면 새 크기가 남는데, 그것도 보내야 한다.
    // 추정 크기로 놓았다 그냥 뺀 호기는 NaN 으로 돌아가므로 NaN 끼리는 같다고 본다.
    if (!item.placed) return !sameSize(o, item)
    return !sameGeometry(o, item)
  }
  // 이름을 바꿨는가(설비명, 또는 모듈 묶음의 Main 설비). 배치 변경과 따로 보낸다 — 이름만 바꾼 호기는 `changes` 에
  // 넣지 않는다. 편집기에서 새로 넣은 호기는 이름을 고쳐도 그 이름의 새 호기다(바꿈이 아니다).
  function isRenamed(item) {
    if (!isUnit(item) || item.created) return false
    const o = S.original.get(item.id)
    return Boolean(o) && (o.label !== item.label || (o.group || null) !== (item.group || null))
  }
  // 적용값의 `renames`. 설비명은 호기마다, Main 설비는 묶음마다 한 항목이다. 자기 설비명을 Main 설비로 적은 한 행짜리
  // 묶음은 설비명 한 항목이다(파이썬이 Main 설비를 따라 바꾼다).
  function renames() {
    const out = []
    const groups = new Map()
    for (const item of S.items.values()) {
      if (!isRenamed(item)) continue
      const o = S.original.get(item.id)
      if (o.label !== item.label) out.push({ kind: 'unit', from: item.id, to: item.label })
      else if (o.group && !groups.has(o.group)) groups.set(o.group, item.group)
    }
    for (const [from, to] of groups) out.push({ kind: 'group', from, to })
    return out
  }
  const canvasChanged = () => S.canvas.w !== S.originalCanvas.w || S.canvas.h !== S.originalCanvas.h
  // 도면 요소의 변경 건수 = 새로 넣은 것 + 바뀐 것 + 지운 것.
  function markChangeCount() {
    let count = 0
    const present = new Set()
    for (const m of S.items.values()) {
      if (!isMark(m)) continue
      present.add(m.id)
      if (isChanged(m)) count += 1
    }
    for (const id of S.originalMarkIds) if (!present.has(id)) count += 1
    return count + (markOrderChanged() ? 1 : 0)
  }
  // 겹친 순서가 처음과 다른가 — 차례만 바꿔도 변경 한 건(층 · FAB 하나에 한 건)이고 적용이 새 차례의 요소 목록을(층이면 호기
  // 차례 · 올림도 — `stackChanged`) 보낸다. 새로 넣은 것 · 지운 것은 위에서 따로 센다. 셋을 본다 — 그리는 겹마다(호기 아래 · 위)
  // 처음부터 있던 요소끼리의 차례(겹 사이의 섞임은 그림이 같아 보지 않는다), 호기끼리 차례, 올림. `S.originalMarkIds` ·
  // `S.originalUnitIds` 는 받은 차례대로 넣은 모음, `S.originalRaised` 는 받은 올림이다.
  function markOrderChanged() {
    const below = (raised) => (id) => {
      const m = S.items.get(id)
      return (m.kind === 'zone' || m.kind === 'shape') && !raised(m)
    }
    const kept = [...S.originalMarkIds].filter((id) => {
      const m = S.items.get(id)
      return Boolean(m) && isMark(m)
    })
    const now = [...S.items.values()].filter((m) => isMark(m) && S.originalMarkIds.has(m.id)).map((m) => m.id)
    const then = below((m) => S.originalRaised.has(m.id))
    const later = below((m) => Boolean(m.raised))
    const same = (a, b) => a.length === b.length && a.every((id, k) => id === b[k])
    const layers = same(kept.filter(then), now.filter(later)) && same(kept.filter((id) => !then(id)), now.filter((id) => !later(id)))
    return !layers || stackChanged()
  }
  // 층 순서 표(설비 `0034`)로 가는 몫이 처음과 다른가 — 도면 위 호기끼리 차례(처음부터 있던 호기끼리) 또는 올린 영역·도형.
  function stackChanged() {
    const kept = [...S.originalUnitIds].filter((id) => S.items.has(id))
    const now = [...S.items.values()].filter((m) => isUnit(m) && S.originalUnitIds.has(m.id)).map((m) => m.id)
    if (kept.some((id, k) => now[k] !== id)) return true
    const lifted = raisedIds()
    const before = [...S.originalRaised].filter((id) => S.items.has(id))
    return lifted.length !== before.length || lifted.some((id) => !S.originalRaised.has(id))
  }
  // 호기 위로 올린 영역·도형 id(S.items 차례).
  function raisedIds() {
    return [...S.items.values()].filter((m) => isMark(m) && m.raised && RAISABLE_KINDS.has(m.kind)).map((m) => m.id)
  }
  // 올림을 ids 대로 다시 단다 — 영역·도형만, FAB 은 늘 없다.
  function setRaised(ids) {
    const lifted = new Set(ids)
    for (const m of S.items.values()) if (isMark(m) && RAISABLE_KINDS.has(m.kind)) m.raised = !FAB && lifted.has(m.id)
  }

  // ---------------------------------------------------------------- 겹친 순서(선택 칸 「순서」 · 단축키)
  // 고른 것을 움직인다(`// <stack-order>` — 호기는 묶음째 호기 겹 안, 영역·도형은 호기 겹을 넘나들고, 그 밖의 요소는 제 겹 안).
  // 순서를 바꾸지 않는 편집기(가정 설비 시나리오 — 겹친 순서는 공식 층 현행값이다, 보드 7-4)는 단추 넷을 잠그고 까닭을 풍선으로
  // 달며 키도 듣지 않는다.
  function orderLockReason() {
    return data.orderEditable === false ? String(data.orderLock || '이 편집기에서는 겹친 순서를 바꾸지 않습니다') : ''
  }
  function stackEntries() {
    return [...S.items.values()].map((m) => ({
      id: m.id, tier: onCanvas(m) && !m.ghost ? tierOf(m) : '', x: m.x, y: m.y, w: m.w, h: m.h,
      group: isUnit(m) ? m.group || null : null, raisable: !FAB && RAISABLE_KINDS.has(m.kind),
    }))
  }
  function stackChosen() {
    return new Set(selectedItems().filter((m) => onCanvas(m) && !m.ghost && tierOf(m)).map((m) => m.id))
  }
  // 한 번 누름(키)이 되돌리기 한 번이다(차례와 올림을 함께 되돌린다). 움직였으면 참.
  function stackOrder(how) {
    if (orderLockReason()) return false
    const chosen = stackChosen()
    if (!chosen.size) return false
    const plan = stackPlan(stackEntries(), chosen, how)
    if (!plan) return false
    const before = [...S.items.keys()]
    const raised = raisedIds()
    setItemOrder(plan.ids)
    setRaised(plan.raised)
    pushUndo([{ op: 'order', before, raised }])
    renderItems()
    updateStatus()
    return true
  }
  // 선택 칸 「순서」 줄 — 고른 것에 호기나 도면 요소가 있을 때 선다. 끝에 닿은 쪽 단추는 잠그고 「이미 맨 앞입니다」 · 「이미 맨
  // 뒤입니다」 풍선이다 — 위 겹 요소 밑에 호기 · 호기 아래 요소가 겹쳐 더 내리지 못하면 그 까닭(`KEEP_ABOVE_REASON`)이다. 올린
  // 영역·도형을 고르면 「뒤로 · 맨 뒤로」 는 겹친 것이 없어도 열린다(`stackDeck` 의 `stuck` — 올림을 푼다).
  function syncOrder() {
    const chosen = stackChosen()
    orderRow.hidden = chosen.size === 0
    if (!chosen.size) return
    const entries = stackEntries()
    const locked = orderLockReason()
    const pinned = stackPinned(entries, chosen)
    for (const button of orderButtons) {
      const how = button.dataset.order
      const up = how === 'front' || how === 'fwd'
      const edge = up ? '이미 맨 앞입니다' : pinned ? KEEP_ABOVE_REASON : '이미 맨 뒤입니다'
      lockWith(button, locked || (stackPlan(entries, chosen, how) ? '' : edge))
    }
  }

  // 함께 움직일 범위(모듈 묶음·여러 개 선택)를 점선 상자로 둘러 보인다 — 보기 화면의 모듈 묶음은 실선(`is-bundle`). 사각형으로
  // 고르는 중이면 그 사각형도.
  function drawSelectionBox() {
    // Main 설비명도 범위를 따라간다 — 자리·크기·배율이 바뀌는 길이 모두 여기를 지난다. 견주기 꼬리표도 같다.
    drawGroupNames()
    drawCompare()
    drawImprove()
    overlay.replaceChildren()
    const chosen = selectedItems()
    const list = expanded(chosen)
    const mods = !VIEW && chosen.length === 1 ? moduleMembers(chosen[0]) : null
    const range = mods ? groupRange(mods) : null
    if (range) {
      // 편집에서 고른 모듈 묶음 하나: 범위 테두리와 그 손잡이 여덟(모듈 상자에는 손잡이가 없다). 손잡이는 화면 px 로
      // 크기를 정하고, 작은 범위에서는 변 가운데 손잡이를 감춘다(호기 손잡이와 같은 규칙). 보기 화면은 그대로다.
      const top = H() - (range.y + range.h)
      overlay.append(el('rect', { class: 'sle-group-box is-range', x: range.x, y: top, width: range.w, height: range.h }))
      // 숨은 모듈이 차지한 칸은 점선으로만 보인다(그 모듈은 그리지 않는다).
      for (const g of mods.filter((m) => m.ghost && onCanvas(m))) {
        overlay.append(el('rect', { class: 'sle-ghost-cell', x: g.x, y: H() - (g.y + g.h), width: g.w, height: g.h }))
      }
      const hs = HANDLE_PX * unitsPerPx()
      for (const dir of HANDLE_DIRS) {
        const hx = dir.includes('w') ? range.x : dir.includes('e') ? range.x + range.w : range.x + range.w / 2
        const hy = dir.includes('n') ? top : dir.includes('s') ? top + range.h : top + range.h / 2
        const tooSmall = (dir === 'n' || dir === 's') ? range.w < hs * 3 : range.h < hs * 3
        if (dir.length === 1 && tooSmall) continue
        const handle = el('rect', { class: 'sle-handle sle-range-handle', x: hx - hs / 2, y: hy - hs / 2, width: hs, height: hs })
        handle.dataset.dir = dir
        handle.style.cursor = HANDLE_CURSORS[dir]
        overlay.append(handle)
      }
    } else if (VIEW && chosen.length >= 2) {
      // 보기에서 여러 대를 고르면 — 고른 묶음마다 한 대만 고른 묶음과 같은 둘레 실선, 고른 것 전체 둘레에 점선 하나(「고른 곳 보기」 ·
      // 「고른 곳」 인쇄가 감싸는 것).
      const around = (box, cls) => overlay.append(el('rect', {
        class: cls, rx: 0.6, x: box.minX - GROUP_PAD, y: H() - box.maxT - GROUP_PAD,
        width: box.maxR - box.minX + GROUP_PAD * 2, height: box.maxT - box.minY + GROUP_PAD * 2,
      }))
      for (const item of chosen.filter(viewBundled)) around(bbox(placedMembers(item)), 'sle-group-box is-bundle')
      around(bbox(list), 'sle-group-box')
    } else if (list.length >= 2) {
      const box = bbox(list)
      overlay.append(el('rect', {
        class: chosen.some(viewBundled) ? 'sle-group-box is-bundle' : 'sle-group-box', rx: 0.6,
        x: box.minX - GROUP_PAD, y: H() - box.maxT - GROUP_PAD,
        width: box.maxR - box.minX + GROUP_PAD * 2, height: box.maxT - box.minY + GROUP_PAD * 2,
      }))
    } else if (!VIEW && chosen.length === 1 && isMark(chosen[0]) && onZoneLayer(chosen[0])) {
      proxyHandles(chosen[0])
    }
    const rect = S.drag && S.drag.mode === 'marquee' ? S.drag.rect : null
    if (rect) overlay.append(el('rect', { class: 'sle-marquee', x: rect.x0, y: rect.t0, width: rect.x1 - rect.x0, height: rect.t1 - rect.t0 }))
  }

  // 호기 아래 층(영역·도형)에서 하나만 고른 것의 손잡이(크기 여덟 · 도형 노란 모양 조절)를 맨 위 층(`sle-overlay`)에 다시 세운다 —
  // 호기가 덮은 귀·변의 손잡이도 잡힌다(엑셀처럼 고른 것의 손잡이는 늘 위). 제 그룹 안의 손잡이는 CSS 가 감추고, 자리·크기·풍선은
  // 그 손잡이(`positionHandles`·`drawAdjusts`)를 그대로 옮긴다. 누르면 data-for 의 요소 손잡이를 누른 것과 같다(`onpointerdown`).
  function proxyHandles(item) {
    const group = S.groups.get(item.id)
    if (!group) return
    for (const handle of group.querySelectorAll('.sle-handle, .sle-adjust')) {
      if (handle.style.display === 'none') continue
      const proxy = handle.cloneNode(true)
      proxy.classList.add(handle.classList.contains('sle-adjust') ? 'sle-proxy-adjust' : 'sle-proxy-handle')
      proxy.dataset.for = item.id
      overlay.append(proxy)
    }
  }

  function markSelection() {
    const chosen = selectedItems()
    const together = new Set(expanded(chosen).map((m) => m.id))
    // 모듈 묶음은 모듈 하나를 골라도 묶음째 골라진 것이다 — 편집은 모듈 상자에 모두 「함께」 테만 두르고 손잡이는 범위
    // 테두리에 선다. 보기는 모듈 후광 없이 묶음 둘레 실선 하나다(`viewBundled` — 그린 모듈이 하나뿐인 묶음은 후광).
    const counts = VIEW ? null : groupCounts()
    const bundled = (m) => (VIEW ? viewBundled(m) : isUnit(m) && Boolean(m.group) && counts.get(groupKeyOf(m)) >= 2)
    const bundles = new Set(chosen.filter(bundled).map((m) => m.group))
    for (const [id, group] of S.groups) {
      const item = S.items.get(id)
      const selected = S.selection.has(id) && !(item && item.group && bundles.has(item.group))
      group.classList.toggle('is-selected', selected)
      group.classList.toggle('is-grouped', together.has(id) && !selected)
      // 키보드로 고르는 상자(초점을 받는 호기·요소)는 골라졌는지를 낭독기에도 알린다. FAB 보기의 층 블록은 여는 단추다.
      if (!(VIEW && FAB) && group.hasAttribute('tabindex')) setAttr(group, 'aria-pressed', String(selected || together.has(id)))
    }
    // 여러 개를 고르면 크기 손잡이를 감춘다(크기는 숫자 칸·Ctrl+방향키로 함께 바꾼다).
    svg.classList.toggle('is-multi', S.selection.size > 1)
    for (const chip of trayList.children) chip.classList.toggle('is-selected', Boolean(chip.__ids?.some((id) => S.selection.has(id))))
    drawSelectionBox()
    if (SELECT_PANE) schedulePane()
    if (DISTANCE) showDistance()
  }

  const overlaps = (p, q2) => p.x < roundTo(q2.x + q2.w) && q2.x < roundTo(p.x + p.w)
    && p.y < roundTo(q2.y + q2.h) && q2.y < roundTo(p.y + p.h)

  // 영역 이름표는 호기 아래 겹이라 호기가 지나가면 반쯤 덮여 잘려 보인다 — 덮이면 그 꼬리표·글을 호기 위 겹(`sle-zone-tags`)에
  // 다시 세운다. 자리는 위 변 바로 바깥, 도면 위 끝이면 제자리다(`zoneTagLift`, 설계 규칙 UI-ACC-04). 올린 이름표는 얇은 테를
  // 두르고 누르기를 받지 않는다 — 영역은 테두리 띠로 잡힌다. 자리(`__tagBox`)는 `drawMark` 가 배율마다 정하고(작아 숨는 배율이면
  // 없다), 호기가 움직이거나 기준일로 보이는 호기가 바뀌면 `markOverlaps` 가 다시 본다.
  function syncZoneTag(group) {
    const box = group.__tagBox
    const nodes = [...group.querySelectorAll('.sle-zone-tag, .sle-zone-name')]
    const covered = Boolean(box) && [...S.items.values()].some((m) => isUnit(m) && seenModule(m)
      && box.x < m.x + m.w && m.x < box.x + box.w && box.top < svgTop(m) + m.h && svgTop(m) < box.top + box.h)
    const lift = zoneTagLift(box, covered)
    for (const node of nodes) node.style.display = lift === null ? '' : 'none'
    // 같은 이름표(배율·자리가 바뀌면 `drawMark` 가 새로 그린다)를 같은 자리에 이미 올렸으면 그대로 둔다 — 페이더 칸마다 돈다.
    const held = group.__tagCopy
    if (held && lift !== null && held.__from === nodes[0] && held.__lift === lift) return
    if (held) held.remove()
    group.__tagCopy = null
    if (lift === null || !nodes.length) return
    const copy = el('g', { class: 'sle-zone-tagcopy', transform: `translate(${box.left} ${box.top + lift})` })
    for (const node of nodes) {
      const clone = node.cloneNode(true)
      clone.style.display = ''
      copy.append(clone)
    }
    copy.__from = nodes[0]
    copy.__lift = lift
    zoneTagsLayer.append(copy)
    group.__tagCopy = copy
  }

  // 겹침은 막지 않고 알린다(저장도 된다). 호기끼리, 그리고 호기와 반입구·문·기둥·설비 금지 영역.
  function markOverlaps(flipped) {
    for (const group of zonesLayer.querySelectorAll('.mark-zone')) syncZoneTag(group)
    if (VIEW) {
      // 보기 전용: 호기끼리 겹친 것만 오른쪽 위 꼭지 삼각으로 알린다 — 완전히 겹치면 아래 호기가 보이지도
      // 눌리지도 않는데 범례·요약은 그것을 센다. 테는 실물·반출/이설 뜻을 싣으므로 겹침은 테가 아니다. 반입구·문
      // 가림과 개수 문구는 편집 화면의 몫이다. 기준일에 보이지 않는 호기는 견주지 않는다. 보기에서는 자리가 바뀌지 않으므로
      // 겹치는 짝은 한 번 구해 두고(`overlapPairs`), 기준일이 바뀌면 보이는 짝이 남았는지만 본다(O(n²)를 되풀이하지 않는다).
      const pairs = overlapPairs()
      const shown = (id) => {
        const group = S.groups.get(id)
        return Boolean(group) && group.__visible !== false
      }
      // 숨김이 바뀐 호기(`flipped`)가 있으면 그 호기와 짝만 다시 본다.
      let targets = S.groups.keys()
      if (flipped) {
        const near = new Set(flipped)
        for (const id of flipped) for (const other of pairs.get(id) || []) near.add(other)
        targets = near
      }
      let upp = 0
      const measure = () => upp || (upp = unitsPerPx())
      for (const id of targets) {
        const group = S.groups.get(id)
        if (!group) continue
        const hit = shown(id) && (pairs.get(id) || []).some(shown)
        if (group.classList.contains('is-overlap') === hit) continue
        group.classList.toggle('is-overlap', hit)
        // 「!」는 겹침 삼각 옆으로 비킨다. 판정 글은 그 「!」 를 다시 비키고, 되돌아온 테 · 후광은 다시 바깥으로 민다.
        const item = S.items.get(id)
        if (!item || !isUnit(item)) continue
        positionUnitMarks(group, item, svgTop(item))
        syncLive(group, item, measure)
      }
      S.overlapPairs = 0
      S.blocked = 0
      return
    }
    const units = [...S.items.values()].filter((i) => isUnit(i) && onCanvas(i))
    const blockers = [...S.items.values()].filter((m) => isMark(m) && onCanvas(m) && blocks(m))
    const hit = new Set()
    let pairs = 0
    for (let a = 0; a < units.length; a += 1) {
      for (let b = a + 1; b < units.length; b += 1) {
        if (overlaps(units[a], units[b])) { hit.add(units[a].id); hit.add(units[b].id); pairs += 1 }
      }
    }
    const blocked = new Set()
    const violated = new Set()
    for (const unit of units) {
      for (const mark of blockers) {
        if (overlaps(unit, mark)) { blocked.add(unit.id); violated.add(mark.id) }
      }
    }
    for (const [id, group] of S.groups) {
      group.classList.toggle('is-overlap', hit.has(id))
      group.classList.toggle('is-blocked', blocked.has(id))
      group.classList.toggle('is-violated', violated.has(id))
    }
    S.overlapPairs = pairs
    S.blocked = blocked.size
  }

  // 층 상세 보기에서 기준일 판정 st 의 호기를 겹친 반입 예정으로 숨기는가(`coveredWithMates`). 이웃은 넓이가 겹치는
  // 호기(`overlapPairs`), 모듈의 형제는 이 층에 그린 같은 묶음 모듈(`groupMates`)이다.
  function coveredAt(item, st) {
    const stateOf = (other) => unitState(other, S.asOf)
    const alone = (unit) => {
      const neighbours = (overlapPairs().get(unit.id) || []).map((id) => S.items.get(id)).filter(Boolean)
      return coveredBy(unit, unit === item ? st : stateOf(unit), neighbours, stateOf)
    }
    const mates = (item.group && groupMates().get(item.group)) || [item]
    return coveredWithMates(item, st, mates, alone)
  }
  // 보기 화면의 묶음 형제(Main 설비 → 이 층 도면에 그린 모듈들). 겹침 짝과 같은 때(`renderItems`)만 다시 만든다.
  function groupMates() {
    if (S.mates) return S.mates
    const mates = new Map()
    for (const unit of S.items.values()) {
      if (!isUnit(unit) || !onCanvas(unit) || !unit.group) continue
      if (!mates.has(unit.group)) mates.set(unit.group, [])
      mates.get(unit.group).push(unit)
    }
    S.mates = mates
    return mates
  }
  // 도구 줄 오른쪽 한 줄 요약(파이썬 `summary` — 배치·미배치·점유율)에 겹쳐 숨긴 반입 예정 대수를 붙인다. 숨김은 기준일마다
  // 브라우저가 정하므로(페이더를 끄는 동안에도) 붙이는 것도 브라우저다. 범례 대수는 그대로다.
  function showSummary() {
    const base = String(data.summary || '')
    let hidden = 0
    for (const share of S.covered.values()) hidden += share
    const text = hidden > 0 ? `${base} · 겹쳐 숨긴 반입 예정 ${unitCountText(hidden)}대` : base
    setText(q('.sle-summary'), text)
  }
  // 보기 화면의 호기 겹침 짝(호기 → 겹치는 호기들). 격자 칸에 나눠 담아 같은 칸끼리만 견준다. 그린 호기가 바뀔 때
  // (`renderItems`)만 다시 만든다.
  const OVERLAP_CELL = 8
  function overlapPairs() {
    if (S.adjacency) return S.adjacency
    const pairs = new Map()
    const cells = new Map()
    for (const unit of S.items.values()) {
      if (!isUnit(unit) || !onCanvas(unit)) continue
      pairs.set(unit.id, [])
      const seen = new Set()
      const x0 = Math.floor(unit.x / OVERLAP_CELL)
      const x1 = Math.floor((unit.x + unit.w) / OVERLAP_CELL)
      const y0 = Math.floor(unit.y / OVERLAP_CELL)
      const y1 = Math.floor((unit.y + unit.h) / OVERLAP_CELL)
      for (let gx = x0; gx <= x1; gx += 1) {
        for (let gy = y0; gy <= y1; gy += 1) {
          const key = `${gx},${gy}`
          const bucket = cells.get(key)
          if (!bucket) { cells.set(key, [unit]); continue }
          for (const other of bucket) {
            if (seen.has(other.id)) continue
            seen.add(other.id)
            if (overlaps(unit, other)) { pairs.get(unit.id).push(other.id); pairs.get(other.id).push(unit.id) }
          }
          bucket.push(unit)
        }
      }
    }
    S.adjacency = pairs
    return pairs
  }

  // 끄는 동안에는 움직이는 것만 나머지와 견준다(O(n·k)).
  function markDragOverlap(moving) {
    const movers = [...moving].map((id) => S.items.get(id))
    const hit = new Set()
    for (const other of S.items.values()) {
      if (!onCanvas(other) || moving.has(other.id)) continue
      for (const m of movers) {
        const clash = (isUnit(m) && (isUnit(other) || blocks(other))) || (blocks(m) && isUnit(other))
        if (clash && overlaps(m, other)) { hit.add(other.id); hit.add(m.id) }
      }
    }
    for (const [id, group] of S.groups) group.classList.toggle('is-overlap-live', hit.has(id))
  }

  function clearDragOverlap() {
    for (const group of S.groups.values()) group.classList.remove('is-overlap-live')
  }

  // 호기 변경. 놓인 호기는 좌표·크기를, 트레이로 뺀 호기는 크기를 들고 간다(크기는 실제 설비 치수다).
  function changes() {
    const out = []
    for (const item of S.items.values()) {
      if (!isUnit(item) || !isChanged(item)) continue
      // 새 호기는 지금 이름으로 만든다(적용 전에 이름을 고쳤을 수 있다). 있던 호기는 옛 설비명이다.
      const change = { id: item.created ? item.label : item.id, placed: item.placed }
      if (item.created) change.created = item.created
      if (item.moveTo) change.moveTo = item.moveTo
      if (Number.isFinite(item.w) && Number.isFinite(item.h)) Object.assign(change, { w: item.w, h: item.h })
      if (item.placed) Object.assign(change, { x: item.x, y: item.y })
      out.push(change)
    }
    return out
  }

  // 묶음과 함께 옮겨진 숨은 모듈의 새 자리(파이썬 `EditorApply.hidden_moves`).
  function ghostChanges() {
    const out = []
    for (const g of S.ghosts.values()) {
      const o = S.original.get(g.id)
      if (o && sameGeometry(o, g)) continue
      out.push({ id: g.id, x: g.x, y: g.y, w: g.w, h: g.h })
    }
    return out
  }

  // 그리지 못한 요소(모르는 종류·숫자 아님)도 그대로 돌려보낸다 — 층 단위 교체라 빼면 지워진다.
  const marksPayload = () => [
    ...[...S.items.values()].filter(isMark).map((m) => ({
      id: m.id, kind: m.kind, x: m.x, y: m.y, w: m.w, h: m.h, rot: m.rot || 0,
      label: m.label || '', color: m.color || '', hatch: Boolean(m.hatch), keepOut: Boolean(m.keepOut),
      fontSize: m.fontSize ?? null, fontColor: m.fontColor || '',
      borderStyle: pickOr(m.borderStyle, BORDER_STYLES), labelAlign: pickOr(m.labelAlign, LABEL_ALIGNS),
      look: cleanLook(m.look, m.kind),
      ...(m.kind === 'block' ? { link: m.link || '' } : {}),
    })),
    ...S.passthrough,
  ]

  // 적용값 `stack` — 도면 위 호기(아래 → 위, 편집기에 실린 설비명 · 새 호기 이름)와 호기 위로 올린 영역·도형 id. 새 호기는
  // `changes()` 와 같이 지금 이름이다(열쇠는 만들 때 이름이라 적용 전에 고친 이름과 다르다 — 파이썬은 새 호기를 지금 이름으로 받는다).
  const stackPayload = () => ({
    units: [...S.items.values()].filter((m) => isUnit(m) && !m.ghost && onCanvas(m)).map((m) => (m.created ? m.label : m.id)),
    raised: raisedIds(),
  })

  // 고른 모듈 묶음의 한 줄 — Main 설비·모듈 수·바둑판(옛 묶음이면 「n등분이 아님」).
  function moduleCaption(item) {
    const mods = moduleMembers(item)
    const [cols, rows] = moduleGrid(mods.length)
    const loose = untiledModules(item)
    const hidden = mods.filter((m) => m.ghost).length
    return `Main 설비 ${item.group} · 모듈 ${mods.length} (${cols}×${rows} 바둑판${hidden ? ` · 숨은 모듈 ${hidden}` : ''})`
      + (loose ? ` · ${mods.length}등분이 아님 — 옮기거나 크기를 바꾸면 범위 안에 다시 놓입니다` : '')
  }
  // 도면에 선 모듈 묶음인데 바둑판이 아니면 그 모듈들(옛 데이터 — 읽을 때 바꾸지 않는다), 아니면 null.
  function untiledModules(item) {
    const mods = moduleMembers(item)
    return mods && groupRange(mods) && !isTiled(mods) ? mods : null
  }

  function syncInspector() {
    const chosen = selectedItems()
    const multi = chosen.length > 1
    const standing = chosen.filter(onCanvas)
    const editable = chosen.length > 0 && standing.length === chosen.length
    const single = chosen.length === 1 ? chosen[0] : null
    inspector.classList.toggle('is-empty', chosen.length === 0)
    if (!chosen.length) {
      inspectorName.textContent = '— 고른 것 없음'
    } else if (multi) {
      const together = expanded(chosen).length
      inspectorName.textContent = `${chosen.length}개${together > chosen.length ? ` (모듈 묶음까지 ${together}개)` : ''}`
    } else if (isMark(single)) {
      inspectorName.textContent = markTitle(single)
    } else if (moduleMembers(single)) {
      inspectorName.textContent = moduleCaption(single)
    } else if (single.group) {
      inspectorName.textContent = `${single.label} · Main 설비 ${single.group} (모듈 ${members(single).length})`
    } else {
      inspectorName.textContent = single.label
    }
    // 이름 줄은 한 줄 말줄임이다 — 다 못 보이는 글(모듈 묶음의 「n등분이 아님 …」)은 풍선으로.
    setAttr(inspectorName, 'title', inspectorName.textContent)
    const box = editable ? movePlan(standing).box : null
    // 모듈 묶음은 묶음 범위가 곧 그 위치·크기다(고치면 범위를 고친다 — 모듈 하나의 값은 보이지도 고치지도 않는다).
    const extent = (m) => {
      const mods = moduleMembers(m)
      return (mods && groupRange(mods)) || m
    }
    for (const input of fieldInputs) {
      input.disabled = !editable
      input.step = String(S.step)
      input.placeholder = ''
      if (!editable) { input.value = ''; continue }
      if (isFocused(input)) continue
      const field = input.dataset.field
      if (!multi) { input.value = String(extent(single)[field]); continue }
      // 여러 개: X·Y 는 함께 움직일 범위의 왼쪽 아래, 폭·높이는 모두 같을 때만 값을 보인다.
      if (field === 'x') { input.value = String(roundTo(box.minX)); continue }
      if (field === 'y') { input.value = String(roundTo(box.minY)); continue }
      const values = new Set(standing.map((m) => extent(m)[field]))
      input.value = values.size === 1 ? String([...values][0]) : ''
      input.placeholder = values.size === 1 ? '' : '여러 값'
    }
    const known = [...moveSelect.options].map((o) => o.value).join('|')
    if (known !== OTHER_FLOORS.join('|')) {
      moveSelect.replaceChildren(...OTHER_FLOORS.map((floor) => new Option(floor, floor)))
    }
    const units = chosen.filter(isUnit)
    sendBox.hidden = FAB || (chosen.length > 0 && units.length === 0)
    const canSend = units.length > 0 && units.every((m) => !m.moveTo) && OTHER_FLOORS.length > 0
    moveSelect.disabled = !canSend
    moveButton.disabled = !canSend
    // 바둑판이 아닌 옛 모듈 묶음 하나를 골랐으면 「범위에 맞춰 n등분」(옮기거나 키울 때와 같은 다시 놓기).
    const loose = single ? untiledModules(single) : null
    moduleTile.hidden = !loose
    moduleTile.disabled = !loose
    if (loose) setText(moduleTile, `범위에 맞춰 ${loose.length}등분`)
    // 모듈 묶음 하나를 골랐으면 「Main 설비명 위치」(가운데·위·아래). 다른 층으로 보낸 묶음은 이 층에 이름이 없다.
    const bundleItem = single && isUnit(single) && !single.moveTo && moduleMembers(single) ? single : null
    groupNameBox.hidden = !bundleItem
    groupNamePos.disabled = !bundleItem
    if (bundleItem) groupNamePos.value = groupLabelOf(groupKeyOf(bundleItem))
    // 이름: 호기 하나를 골랐을 때만. 모듈 묶음이면 그 Main 설비(묶음 이름)를 고친다.
    const named = single && isUnit(single) && !single.moveTo ? single : null
    unitLabel.disabled = !named
    if (!isFocused(unitLabel)) unitLabel.value = named ? renameTarget(named).name : ''
    unitLabel.title = !named
      ? '호기 하나를 고르면 이름을 바꿉니다'
      : (renameTarget(named).bundle
        ? '모듈 묶음의 Main 설비 이름입니다 — 묶음의 모든 모듈 행(편집기에 없는 형제 포함)에 적용됩니다.'
        : '설비명입니다 — 적용·저장하면 설비 마스터의 설비명이 바뀌고 비가동 일정이 따라갑니다.')
        + ' 설비 마스터 전체(다른 층·미배치 포함)의 설비명·Main 설비와 겹칠 수 없고, 대소문자·앞뒤 공백만 다른'
        + ' 이름도 같은 이름입니다. Enter·칸 밖 누르기로 바꾸고 Esc 로 되돌립니다'
    const mark = single && isMark(single) ? single : null
    markProps.hidden = !mark
    // 색 목록은 처음부터 채운다 — 숨긴 칸도 자리를 차지하니 처음 고를 때 넓어지면 칸 줄이 한 번 튄다.
    if (!markColor.options.length) {
      markColor.replaceChildren(...Object.keys(markColors).map((key) => new Option(ZONE_COLOR_NAMES[key] || key, key)))
    }
    // 글자 크기·색(모든 도면 요소). 같은 까닭으로 처음부터 채운다.
    if (!markFontSize.options.length) {
      markFontSize.replaceChildren(new Option('자동', ''), ...FONT_SIZES.map((size) => new Option(String(size), String(size))))
      markFontColor.replaceChildren(
        new Option('기본', ''),
        ...Object.keys(markColors).map((key) => new Option(ZONE_COLOR_NAMES[key] || key, key)),
      )
    }
    // 층 블록(FAB): 연결 층·색(기본 + 영역과 같은 여섯 색)·[열기]. 목록은 처음부터 채운다(칸 폭이 튀지 않게).
    if (FAB && !blockLink.options.length) {
      blockLink.replaceChildren(...LINK_TARGETS.map((target) => new Option(target, target)))
      blockColor.replaceChildren(
        new Option('기본', ''),
        ...Object.keys(markColors).map((key) => new Option(ZONE_COLOR_NAMES[key] || key, key)),
      )
    }
    blockProps.hidden = !mark || mark.kind !== 'block'
    syncTurns(chosen, mark)
    syncOrder()
    syncLineProps(chosen)
    syncLinkProps(chosen)
    syncShapeProps(chosen)
    footSyncProps(chosen, editable && single && isFootprints(single) ? single : null)
    if (mark) {
      // 베이는 이름 칸이 「번호」 이고 칸 앞에 고정 글 「B」 가 선다(그릴 때 늘 붙는다 — 칸에는 번호만).
      const bay = mark.kind === 'bay'
      setText(markNameWord, bay ? '번호' : '이름')
      bayPrefix.hidden = !bay
      markLabel.maxLength = bay ? 12 : 40
      setAttr(markLabel, 'aria-label', bay ? '베이 번호 — 앞에 B 가 붙습니다' : '요소 이름')
      if (!isFocused(markLabel)) markLabel.value = mark.label || ''
      markFontSize.value = mark.fontSize ? String(mark.fontSize) : ''
      markFontColor.value = mark.fontColor || ''
      for (const node of zoneOnly) node.hidden = mark.kind !== 'zone'
      markColor.value = mark.color || 'gray'
      markBorder.value = pickOr(mark.borderStyle, BORDER_STYLES)
      markAlign.value = pickOr(mark.labelAlign, LABEL_ALIGNS)
      markHatch.checked = Boolean(mark.hatch)
      markKeepOut.checked = Boolean(mark.keepOut)
      if (mark.kind === 'block') {
        blockLink.value = mark.link || ''
        blockColor.value = mark.color || ''
        // 적용하지 않은 FAB 편집이 있으면 열지 않는다 — 열면 이 편집기가 내려가 그 편집이 사라진다.
        const pending = hasPendingEdits()
        blockOpen.disabled = pending || !mark.link || Boolean(blockOff(mark))
        blockOpen.title = pending
          ? '먼저 적용하세요 — 적용하지 않은 FAB 편집이 있습니다'
          : blockOff(mark)
            ? '비활성 층 — 층 목록 표 「비활성 층」에서 엽니다'
            : `${withJosa(mark.link || '연결 층', '을')} 엽니다`
      }
    }
  }
  // ---------------------------------------------------------------- 동선·베이의 선·머리(선택 칸)
  // 고른 것 가운데 동선·베이(`lined`)가 있으면 선택 칸에 「머리 크기」(3×3 갤러리)·선 색·굵기·선 모양과 베이의 좌우·상하
  // 뒤집기가 선다(2026-11-03 사용자 요청 — 엑셀처럼). 여럿이면 모두에 걸고 되돌리기 한 번이다. 값이 서로 다르면 「여러 값」.
  const MIXED = '__mixed'
  const HEAD_WIDTH_WORDS = { S: '좁게', M: '보통', L: '넓게' }
  const HEAD_LENGTH_WORDS = { S: '짧게', M: '보통', L: '길게' }
  const LINE_COLOR_NAMES = { accent: '강조색', ink: '진하게', ...ZONE_COLOR_NAMES }
  const isLined = (m) => isMark(m) && (m.kind === 'arrow' || m.kind === 'bay' || m.kind === 'footprints')
  const headAria = (head) => `너비 ${HEAD_WIDTH_WORDS[head[0]]} · 길이 ${HEAD_LENGTH_WORDS[head[1]]}`
  const headShort = (head) => (head === 'MM' ? '보통' : `${HEAD_WIDTH_WORDS[head[0]]}·${HEAD_LENGTH_WORDS[head[1]]}`)
  // 갤러리·단추의 작은 동선 그림(24×12 — 몸통은 실선, 머리는 그 크기의 꼴).
  function drawHeadIcon(svgNode, head) {
    const geo = arrowShape(22, 6, head)
    const shaft = el('line', { class: 'ico-line', x1: 1 + geo.shaft.x1, y1: 6, x2: 1 + geo.shaft.x2, y2: 6 })
    const tip = el('polygon', { class: 'ico-fill', points: geo.head.map(([x, y]) => `${1 + x},${3 + y}`).join(' ') })
    svgNode.replaceChildren(shaft, tip)
  }
  function fillLineOptions() {
    if (lineColor.options.length) return
    const mixed = () => {
      const option = new Option('여러 값', MIXED)
      option.disabled = true
      option.hidden = true
      return option
    }
    lineColor.replaceChildren(mixed(), ...LINE_COLORS.map((key) => new Option(LINE_COLOR_NAMES[key] || key, key)))
    lineWidth.replaceChildren(mixed(), new Option('기본', ''), ...LINE_WIDTHS.map((w) => new Option(`${w}px`, String(w))))
    lineStyle.prepend(mixed())
    headGallery.replaceChildren(...ARROW_HEADS.map((head) => {
      const cell = el('svg', { viewBox: '0 0 24 12', 'aria-hidden': 'true' })
      drawHeadIcon(cell, head)
      const button = document.createElement('button')
      button.type = 'button'
      button.className = 'sle-head-cell'
      button.dataset.head = head
      button.setAttribute('aria-label', headAria(head))
      button.title = headAria(head)
      button.append(cell)
      return button
    }))
  }
  // 고른 동선·베이가 모두 같은 값이면 그 값, 다르면 null. 처음 값이 없는 키(동선 굵기 「기본」)는 ''.
  const sharedLook = (lined, key) => {
    const values = new Set(lined.map((m) => {
      const value = lookValue(m.look, m.kind, key)
      return value === undefined ? '' : value
    }))
    return values.size === 1 ? [...values][0] : null
  }
  function syncLineProps(chosen) {
    const lined = chosen.filter(isLined)
    lineProps.hidden = !lined.length
    // 머리 크기 · 굵기 · 선 모양은 동선 · 베이만 갖는다 — 발자국만이면 숨고, 섞어 고르면 동선 · 베이의 값만 본다(선 색은 모두).
    const headed = lined.filter((m) => m.kind !== 'footprints')
    for (const node of [headField, lineWidthField, lineStyleField]) node.hidden = !headed.length
    if (!headed.length) {
      headGallery.hidden = true
      headToggle.setAttribute('aria-expanded', 'false')
    }
    if (!lined.length) return
    fillLineOptions()
    const head = sharedLook(headed, 'head')
    drawHeadIcon(headNow, head || 'MM')
    setText(headWord, head ? headShort(head) : '여러 값')
    setAttr(headToggle, 'aria-label', `머리 크기 — ${head ? headAria(head) : '여러 값'}`)
    for (const cell of headGallery.children) setAttr(cell, 'aria-pressed', String(cell.dataset.head === head))
    const color = sharedLook(lined, 'line')
    lineColor.value = color === null ? MIXED : color
    const width = sharedLook(headed, 'lineWidth')
    lineWidth.value = width === null ? MIXED : String(width)
    const style = sharedLook(headed, 'lineStyle')
    lineStyle.value = style === null ? MIXED : style
  }
  // 고른 동선·베이 모두의 모양 값을 바꾼다(patch 의 null 은 처음 값으로). 그 종류가 받지 않는 키는 빠진다(`cleanLook`).
  // 바뀐 것이 있으면 되돌리기 한 번.
  function setLooks(patch, only) {
    const lined = selectedItems().filter((m) => isLined(m) && (!only || only(m)))
    const ops = []
    for (const m of lined) {
      const next = patchLook(m.look, patch, m.kind)
      if (lookText(next) === lookText(m.look)) continue
      ops.push({ op: 'set', id: m.id, before: snapshot(m) })
      m.look = next
    }
    if (!ops.length) { syncInspector(); return }
    pushUndo(ops)
    for (const op of ops) position(S.groups.get(op.id), S.items.get(op.id))
    drawSelectionBox()
    updateStatus()
  }
  // ---------------------------------------------------------------- 문 · 반입구의 연결 층(선택 칸)
  // 고른 것 가운데 문 · 반입구가 있으면 「연결」 칸이 선다(층 편집 — FAB 에는 문 · 반입구가 없다). 목록은 「연결 없음」 + `linkTargets`(이 층을
  // 뺀 고를 수 있는 층)에, 고른 것이 가리킨 목록 밖 층(비활성이 되었거나 없는 층)을 더한다 — 값이 「연결 없음」 으로 잘못 보이지 않게. 값이
  // 서로 다르면 「여러 값」. 바꾸면 모양 값(look.link)이라 적용 · 복사 · 되돌리기가 다른 모양 값처럼 따라간다.
  const isLinkable = (m) => isMark(m) && (m.kind === 'door' || m.kind === 'shutter')
  function syncLinkProps(chosen) {
    const linked = FAB ? [] : chosen.filter(isLinkable)
    linkProps.hidden = !linked.length
    if (!linked.length) return
    const values = linked.map(linkOf)
    const wanted = ['', ...LINK_TARGETS, ...new Set(values.filter((value) => value && !LINK_TARGETS.includes(value)))]
    const listed = [...markLink.options].filter((option) => option.value !== MIXED).map((option) => option.value)
    if (listed.join('|') !== wanted.join('|')) {
      const mixed = new Option('여러 값', MIXED)
      mixed.disabled = true
      mixed.hidden = true
      markLink.replaceChildren(mixed, ...wanted.map((value) => new Option(value || '연결 없음', value)))
    }
    markLink.value = new Set(values).size === 1 ? values[0] : MIXED
  }
  // 고른 문 · 반입구 모두의 연결 층을 바꾼다(빈 값은 연결 없음). 바뀐 것이 있으면 되돌리기 한 번.
  function setLinks(value) {
    const ops = []
    for (const m of selectedItems().filter(isLinkable)) {
      const next = patchLook(m.look, { link: value || null }, m.kind)
      if (lookText(next) === lookText(m.look)) continue
      ops.push({ op: 'set', id: m.id, before: snapshot(m) })
      m.look = next
    }
    if (!ops.length) { syncInspector(); return }
    pushUndo(ops)
    for (const op of ops) position(S.groups.get(op.id), S.items.get(op.id))
    drawSelectionBox()
    updateStatus()
  }
  // 고른 것 가운데 뒤집을 수 있는 것(베이 · 비대칭 도형 · 발자국 — `canFlip`)을 모두 뒤집는다 — 좌우(h)는 look.flip 만, 상하(v)는 180° 돌림
  // + 좌우 뒤집기(같은 상자). 되돌리기 한 번. 뒤집은 것이 있으면 참(단축키가 키를 막을지 가른다). 뒤집기는 서식이 아니다(서식 붓이
  // 옮기지 않는다 — `// <format-paint>`).
  const isBay = (m) => isMark(m) && m.kind === 'bay'
  const isShape = (m) => isMark(m) && m.kind === 'shape'
  const turnsShape = (m) => isShape(m) && SHAPE_PRESETS[shapeOf(m.look)].turn
  const isFootprints = (m) => isMark(m) && m.kind === 'footprints'
  const canFlip = (m) => onCanvas(m) && (isBay(m) || turnsShape(m) || isFootprints(m))
  function flipMarks(axis) {
    const list = selectedItems().filter(canFlip)
    if (!list.length) return false
    const ops = list.map((m) => ({ op: 'set', id: m.id, before: snapshot(m) }))
    for (const m of list) {
      m.look = cleanLook({ ...(m.look || {}), flip: lookValue(m.look, m.kind, 'flip') !== true }, m.kind)
      if (axis === 'v') m.rot = ((m.rot || 0) + 180) % 360
    }
    pushUndo(ops)
    for (const m of list) position(S.groups.get(m.id), m)
    drawSelectionBox()
    updateStatus()
    return true
  }
  // 돌리기·뒤집기 줄 — 90° 돌리기는 돌릴 수 있는 요소 하나를 골랐을 때(대칭 도형은 돌려도 같아 숨긴다), 뒤집기 둘은 고른 것 가운데
  // 뒤집을 것이 하나라도 있을 때 선다(대칭 도형만이면 숨긴다 — 2026-11-04 Space 결정 보드 답, 찾기 쉽게 이름표 칸 바로 밑).
  function syncTurns(chosen, mark) {
    const rotates = Boolean(mark && MARK_KINDS[mark.kind].rotatable && (!isShape(mark) || turnsShape(mark)))
    markRotate.hidden = !rotates
    const flips = chosen.some(canFlip)
    for (const button of flipButtons) button.hidden = !flips
    turnsRow.hidden = !rotates && !flips
  }

  // ---------------------------------------------------------------- 발자국 서식(선택 칸)
  // 고른 것 가운데 발자국이 있으면 선택 칸에 「발 모양」(그림 판 — 칸마다 작은 발 둘 · aria-pressed)과 「간격」(좁게 · 보통 · 넓게)이 선다
  // (2026-11-12 Space 시안 보드 6-2 · 6-3). 선 색은 동선 · 베이와 같은 칸이다(`syncLineProps`). 여럿이면 모두에 걸고 되돌리기 한 번이다
  // (`setLooks`). 값이 서로 다르면 「여러 값」. 발자국 하나를 고르면 숫자 칸이 선 꼴이다 — 걷는 축 칸이 「길이」 이고 띠 칸은 숨는다(이
  // 종류에 두께가 없다).
  const FOOT_GAP_NAMES = { narrow: '좁게', normal: '보통', wide: '넓게' }
  const FOOT_FIELD_WORDS = { w: '폭', h: '높이' }
  // 그림 판 · 단추의 작은 발 둘(좁게 — 5.2 × 3).
  function footDrawIcon(svgNode, foot) {
    const geo = footprintsShape(5.2, foot, 'narrow')
    const parts = []
    if (geo.fill) parts.push(el('path', { class: 'sle-foot-ico', d: geo.fill }))
    if (geo.stroke) parts.push(el('path', { class: 'sle-foot-ico-line', d: geo.stroke }))
    svgNode.replaceChildren(...parts)
  }
  function footFillOptions() {
    if (footGallery.children.length) return
    const mixed = new Option('여러 값', MIXED)
    mixed.disabled = true
    mixed.hidden = true
    footGap.replaceChildren(mixed, ...Object.keys(FOOT_STRIDE).map((key) => new Option(FOOT_GAP_NAMES[key] || key, key)))
    footGallery.replaceChildren(...Object.keys(FOOT_SHAPES).map((key) => {
      const icon = el('svg', { viewBox: '0 0 5.2 3', 'aria-hidden': 'true' })
      footDrawIcon(icon, key)
      const button = document.createElement('button')
      button.type = 'button'
      button.className = 'sle-foot-cell'
      button.dataset.foot = key
      button.title = FOOT_SHAPES[key].name
      button.setAttribute('aria-label', `발 모양 — ${FOOT_SHAPES[key].name}`)
      button.append(icon)
      return button
    }))
  }
  function footCloseGallery() {
    footGallery.hidden = true
    footToggle.setAttribute('aria-expanded', 'false')
  }
  // 숫자 칸 이름(폭 · 높이) — 발자국 하나(foot)를 고르면 걷는 축 칸이 「길이」, 띠 칸은 숨는다. 아니면 처음 이름으로 되돌린다.
  function footSyncFields(foot) {
    const along = foot ? (((foot.rot || 0) % 180) ? 'h' : 'w') : null
    for (const input of fieldInputs) {
      const field = input.dataset.field
      if (!FOOT_FIELD_WORDS[field]) continue
      const label = input.closest('.sle-field')
      label.hidden = Boolean(foot) && field !== along
      setText(label.querySelector('span'), field === along ? '길이' : FOOT_FIELD_WORDS[field])
    }
  }
  function footSyncProps(chosen, single) {
    footSyncFields(single)
    const feet = chosen.filter(isFootprints)
    footProps.hidden = !feet.length
    if (!feet.length) { footCloseGallery(); return }
    footFillOptions()
    const foot = sharedLook(feet, 'foot')
    footDrawIcon(footNow, foot || 'sole')
    setText(footWord, foot ? FOOT_SHAPES[foot].name : '여러 값')
    setAttr(footToggle, 'aria-label', `발 모양 — ${foot ? FOOT_SHAPES[foot].name : '여러 값'} · 눌러서 바꾸기`)
    for (const cell of footGallery.children) setAttr(cell, 'aria-pressed', String(cell.dataset.foot === foot))
    const gap = sharedLook(feet, 'gap')
    footGap.value = gap === null ? MIXED : gap
  }

  // ---------------------------------------------------------------- 도형 서식(선택 칸)
  // 고른 것 가운데 도형이 있으면 선택 칸에 「도형」(바꾸기 갤러리)·모양 조절(한 프리셋일 때 — 숫자 %)·채우기 색·투명도(엑셀처럼 100 −
  // 불투명)·선 색·굵기·선 모양·빗금·뒤집기가 선다(2026-11-03 사용자 요청). 여럿이면 모두에 걸고 되돌리기 한 번이다. 값이 서로
  // 다르면 「여러 값」.
  const SHAPE_FILL_NAMES = { ...ZONE_COLOR_NAMES, ink: '진하게', surface: '바탕' }
  const SHAPE_LINE_NAMES = { auto: '자동', none: '없음', ink: '진하게', ...ZONE_COLOR_NAMES }
  const sharedOf = (list, read) => {
    const values = new Set(list.map(read))
    return values.size === 1 ? [...values][0] : null
  }
  // 갤러리·단추의 작은 도형 그림(16×16, 처음 모양 조절 값).
  function drawShapeIcon(svgNode, key) {
    const geo = shapePath(key, 14, 12, SHAPE_PRESETS[key].adj.map((spec) => spec[2]))
    svgNode.replaceChildren(el('path', { class: 'ico-shape', d: geo.d, 'fill-rule': geo.rule, transform: 'translate(1 2)' }))
  }
  function shapeCells(onCell) {
    return SHAPE_KEYS.map((key) => {
      const button = document.createElement('button')
      button.type = 'button'
      button.className = 'sle-shape-cell'
      button.dataset.shape = key
      button.title = SHAPE_PRESETS[key].name
      const icon = el('svg', { viewBox: '0 0 16 16', 'aria-hidden': 'true' })
      drawShapeIcon(icon, key)
      const word = document.createElement('span')
      word.textContent = SHAPE_PRESETS[key].name
      button.append(icon, word)
      onCell(button, key)
      return button
    })
  }
  function fillShapeOptions() {
    if (shapeFill.options.length) return
    const mixed = () => {
      const option = new Option('여러 값', MIXED)
      option.disabled = true
      option.hidden = true
      return option
    }
    shapeFill.replaceChildren(mixed(), ...SHAPE_FILLS.map((key) => new Option(SHAPE_FILL_NAMES[key] || key, key)))
    shapeLine.replaceChildren(mixed(), ...SHAPE_LINES.map((key) => new Option(SHAPE_LINE_NAMES[key] || key, key)))
    shapeWidth.replaceChildren(mixed(), ...LINE_WIDTHS.map((w) => new Option(`${w}px`, String(w))))
    shapeStyle.prepend(mixed())
    shapeGallery.replaceChildren(...shapeCells((button, key) => {
      button.setAttribute('aria-label', `도형 바꾸기 — ${SHAPE_PRESETS[key].name}`)
    }))
  }
  function closeShapeGallery() {
    shapeGallery.hidden = true
    shapeSwap.setAttribute('aria-expanded', 'false')
  }
  function syncShapeProps(chosen) {
    const shapes = chosen.filter(isShape)
    shapeProps.hidden = !shapes.length
    if (!shapes.length) { closeShapeGallery(); return }
    fillShapeOptions()
    const preset = sharedOf(shapes, (m) => shapeOf(m.look))
    drawShapeIcon(shapeNow, preset || 'rect')
    setText(shapeWord, preset ? SHAPE_PRESETS[preset].name : '여러 값')
    setAttr(shapeSwap, 'aria-label', `도형 — ${preset ? SHAPE_PRESETS[preset].name : '여러 값'} · 눌러서 바꾸기`)
    for (const cell of shapeGallery.children) setAttr(cell, 'aria-pressed', String(cell.dataset.shape === preset))
    // 모양 조절 — 고른 도형이 모두 같은 프리셋일 때만(값의 뜻이 프리셋마다 다르다).
    const specs = preset ? SHAPE_PRESETS[preset].adj : []
    shapeAdjRows.forEach((row, k) => {
      row.hidden = k >= specs.length
      if (row.hidden) return
      setText(row.querySelector('.sle-shape-adj-word'), SHAPE_PRESETS[preset].words[k])
      const input = shapeAdjInputs[k]
      input.min = String(Math.round(specs[k][0] * 100))
      // 상한은 고른 도형 상자 가운데 가장 낮은 것, 값은 그린 값(`fitAdj` — 칸으로 상자를 좁혀 상한이 줄었으면 묶인 값)이다.
      input.max = String(Math.round(Math.min(...shapes.map((m) => adjTop(preset, k, ...shapeBox(m)))) * 100))
      if (isFocused(input)) return
      const value = sharedOf(shapes, (m) => fitAdj(preset, shapeAdj(m.look), ...shapeBox(m))[k])
      input.value = value === null ? '' : String(Math.round(value * 100))
      input.placeholder = value === null ? '여러 값' : ''
    })
    const fill = sharedOf(shapes, (m) => shapeFillOf(m.color))
    shapeFill.value = fill === null ? MIXED : fill
    if (!isFocused(shapeClear)) {
      const alpha = sharedOf(shapes, (m) => lookValue(m.look, 'shape', 'fillAlpha'))
      shapeClear.value = alpha === null ? '' : String(100 - alpha)
      shapeClear.placeholder = alpha === null ? '여러 값' : ''
    }
    const line = sharedOf(shapes, (m) => lookValue(m.look, 'shape', 'line'))
    shapeLine.value = line === null ? MIXED : line
    const width = sharedOf(shapes, (m) => lookValue(m.look, 'shape', 'lineWidth'))
    shapeWidth.value = width === null ? MIXED : String(width)
    const style = sharedOf(shapes, (m) => lookValue(m.look, 'shape', 'lineStyle'))
    shapeStyle.value = style === null ? MIXED : style
    const hatch = sharedOf(shapes, (m) => Boolean(m.hatch))
    shapeHatch.checked = hatch === true
    shapeHatch.indeterminate = hatch === null
  }
  // 고른 도형 모두의 모양 값(patch — 값 null 은 처음 값으로, 함수면 도형마다)과 요소 칸(fields — 채우기 색·빗금)을 바꾼다. 바뀐 것이
  // 있으면 되돌리기 한 번.
  function setShapes(patch, fields = {}) {
    const ops = []
    for (const m of selectedItems().filter(isShape)) {
      const next = patchLook(m.look, typeof patch === 'function' ? patch(m) : patch, 'shape')
      const moved = Object.entries(fields).some(([key, value]) => m[key] !== value)
      if (lookText(next) === lookText(m.look) && !moved) continue
      ops.push({ op: 'set', id: m.id, before: snapshot(m) })
      m.look = next
      Object.assign(m, fields)
    }
    if (!ops.length) { syncInspector(); return }
    pushUndo(ops)
    for (const op of ops) position(S.groups.get(op.id), S.items.get(op.id))
    drawSelectionBox()
    updateStatus()
  }

  // 브라우저가 쥔 적용 전 편집(요소·캔버스)이 있는가.
  function hasPendingEdits() {
    return markChangeCount() > 0 || canvasChanged()
  }

  // 층 블록 위에 올려 두거나 초점을 두면 선택 줄에 「C1 1F · 누르면 열기」. 떠나면 원래 줄로 돌린다.
  S.showBlockHint = (group) => {
    const item = group ? S.items.get(group.dataset.id) : null
    // 비활성 층 블록은 열지 않는다 — 어디서 여는지 알린다(초점은 오지 않는다 — tabindex 가 없다).
    if (VIEW && FAB && blockOff(item)) {
      pickBox.textContent = `${item.link} · 비활성(${blockOff(item)}) — 층 목록 표 아래 「비활성 층」에서 엽니다`
      pickBox.title = pickBox.textContent
      return
    }
    if (!opensFloor(item)) { updateStatus(); return }
    pickBox.textContent = `${item.link} · 누르면 열기`
    pickBox.title = pickBox.textContent
  }
  // FAB 편집의 선택 칸 [열기]: 고른 층 블록이고 적용하지 않은 편집이 없을 때만.
  const opensFromInspector = (item) => Boolean(!VIEW && FAB && item && item.kind === 'block' && item.link && !hasPendingEdits() && !blockOff(item))
  // 블록이 가리키는 층을 연다. 파이썬 `on_navigate_change` 콜백이 층을 바꿔 재실행 한 번으로 층 상세가 선다.
  // 보기 전용 FAB 의 블록 누르기·Enter, 그리고 FAB 편집 선택 칸의 [열기] 가 모두 여기로 온다. 버려질 층 사용 편집이
  // 있으면(`openConfirm` — epoch 밖, 탭 줄 떠나기 확인과 같은 꼴) 열기 전에 브라우저 확인 창으로 묻고, 「취소」 면 열지 않는다.
  // 「확인」 은 `discard` 로 함께 보낸다 — 묻지 않고 온 열기는 파이썬이 초안을 두고 열지 않는다.
  function openFloor(item, fromInspector = false) {
    if (!(opensFloor(item) || (fromInspector && opensFromInspector(item)))) return
    const discard = Boolean(OPEN_CONFIRM)
    if (discard && !window.confirm(OPEN_CONFIRM.replace('{target}', item.link))) return
    pickBox.textContent = `${item.link} 여는 중…`
    if (fromInspector) { S.note = `${item.link} 여는 중…`; updateStatus() }
    setTriggerValue('navigate', { epoch: S.epoch, target: item.link, discard })
  }

  function pickText(item) {
    if (isMark(item)) return `선택 ${MARK_KINDS[item.kind] ? markTitle(item) : item.kind}`
    const { stage, words } = unitWords(item)
    return `선택 ${item.label} · ${stage || '-'}${words ? ` · ${words}` : ''}${item.detail ? ` · ${item.detail}` : ''}`
      + `${item.group ? ` · Main 설비 ${item.group}` : ''} · X ${item.x} · Y ${item.y} · ${item.w}×${item.h}`
  }

  // 서랍에서 크기 없이 놓은 호기의 한 줄 — 「크기를 SMP-DAF-11 에서 불러옴」(같은 앞 3자리 설비에서 빌림), 빌릴 곳이 없어 이 층
  // 가운데 크기로 어림했으면 그렇게. 그 크기는 트레이로 다시 빼면 버린다(`sizeGuessed`). 사람이 크기를 고치면 사라진다.
  function sizeNote(list) {
    const guessed = list.filter((m) => m && isUnit(m) && !m.ghost && m.sizeGuessed && onCanvas(m))
    if (!guessed.length) return ''
    const sources = [...new Set(guessed.map((m) => m.sizeFrom).filter(Boolean))]
    const parts = []
    if (sources.length) {
      const named = sources.length > 3 ? `${sources.slice(0, 3).join(', ')} 외 ${sources.length - 3}곳` : sources.join(', ')
      parts.push(`크기를 ${named} 에서 불러옴`)
    }
    if (guessed.some((m) => !m.sizeFrom)) parts.push('크기 없는 호기는 이 층 가운데 크기로 놓음')
    return parts.join(' · ')
  }

  // 도면에 놓인 것을 다루는 단추가 잠긴 까닭 — 미배치 칩만 고른 경우와 아무것도 안 고른 경우를 가른다.
  const noPickReason = (chosen) => (chosen.length ? '고른 것이 도면에 없음' : '고른 것 없음')

  function updateStatus() {
    if (VIEW) {
      const chosen = selectedItems()
      // 호기 정보 줄은 마지막에 누른 것 하나(여러 대를 골라도 — 필요 단축 칸에 알린 것과 같다).
      const primary = S.selected && S.selection.has(S.selected) ? S.items.get(S.selected) : null
      // 글이 같으면 다시 쓰지 않는다 — 알림 칸(aria-live)이라, 저절로 다시 묻는 색 기준의 회차마다 같은 글을 또 읽지 않게.
      setText(pickBox, primary ? pickText(primary) : '')
      // 한 줄에서 잘리면 전체 문구는 풍선으로, 비었으면 안내 풍선(`pickTip`).
      setAttr(pickBox, 'title', pickBox.textContent || pickTip)
      lockWith(zoomSel, chosen.some(onCanvas) ? '' : noPickReason(chosen))
      // 레이아웃 인쇄 판이 열려 있으면 「고른 곳」 잠금 · 쪽 수를 고른 것에 맞춘다(판 구획이 실행마다 다시 건다).
      if (S.printSync) S.printSync()
      renderSheet()
      reportChosen()
      return
    }
    const chosen = selectedItems()
    const item = chosen.length === 1 ? chosen[0] : null
    // 「호기 정보」 창에서 고친 칸도 적용 안 한 변경이다(2026-11-12 시안 보드 답 5-5) — 칸만 고쳐도 「적용」 이 켜진다.
    const sheetCells = SHEET_EDIT ? sheetEditCells().size : 0
    const changed = changes().length + renames().length + markChangeCount() + groupLabelChangeCount() + (canvasChanged() ? 1 : 0) + sheetCells
    statusBox.replaceChildren()
    const add = (text, strong) => {
      if (statusBox.childNodes.length) statusBox.append(document.createTextNode(' · '))
      statusBox.append(document.createTextNode(text))
      if (strong === undefined) return
      const b = document.createElement('b')
      b.textContent = strong
      statusBox.append(b)
    }
    // 상태 줄은 값과 표지만이다 — 하는 법은 도구 줄 「단축키」 · 풍선 · Guide(설계 규칙 UI-TXT-04).
    // 든 서식 붓(한 번 · 잠금).
    if (S.paint) add(S.paint.sticky ? '서식 붓 잠금' : '서식 붓')
    // 방금 한 일의 한 줄(복사·붙여넣기) — 다음 고르기·편집에서 지운다.
    if (S.flash) add(S.flash)
    if (chosen.length > 1) {
      add('선택 ', `${chosen.length}개`)
      if (expanded(chosen).length !== chosen.length) add('함께 움직임 ', `${expanded(chosen).length}개`)
      const sized = sizeNote(expanded(chosen))
      if (sized) add(sized)
    } else if (item && isMark(item)) {
      add('선택 ', `${markKindName(item)}${item.kind === 'bay' ? ` ${bayCaption(item)}` : item.label ? ` ${item.label}` : ''}`)
      add(`X ${item.x} · Y ${item.y} · 크기 ${item.w}×${item.h}${item.rot ? ` · ${item.rot}°` : ''}`)
    } else if (item && moduleMembers(item)) {
      const mods = moduleMembers(item)
      const range = groupRange(mods)
      const [cols, rows] = moduleGrid(mods.length)
      add('선택 ', `Main 설비 ${item.group}`)
      if (range) add(`범위 X ${range.x} · Y ${range.y} · 크기 ${range.w}×${range.h}`)
      else add('미배치')
      add(`모듈 ${mods.length}대 · ${cols}×${rows}`)
      const hidden = mods.filter((m) => m.ghost).map((m) => m.id)
      if (hidden.length) add(`숨은 모듈 ${hidden.join(', ')}`)
      if (untiledModules(item)) add(`${mods.length}등분 아님`)
      const sized = sizeNote(mods)
      if (sized) add(sized)
    } else if (item) {
      add('선택 ', item.label)
      if (onCanvas(item)) add(`X ${item.x} · Y ${item.y} · 크기 ${item.w}×${item.h}`)
      else add('미배치')
      if (item.group) add(`Main 설비 ${item.group}`)
      const sized = sizeNote([item])
      if (sized) add(sized)
    }
    add('적용 안 한 변경 ', `${changed}건`)
    if (FAB) {
      // 두 블록이 같은 층을 가리키면 알린다(막지 않는다 — 누르면 둘 다 그 층을 연다).
      const seen = new Map()
      for (const m of S.items.values()) if (m.kind === 'block' && m.link) seen.set(m.link, (seen.get(m.link) || 0) + 1)
      const doubled = [...seen.values()].filter((n) => n > 1).length
      if (doubled) add('같은 층을 가리키는 블록(저장은 됨) ', `${doubled}개 층`)
    }
    if (canvasChanged()) add('캔버스 ', `${S.originalCanvas.w}×${S.originalCanvas.h} → ${W()}×${H()}`)
    if (S.passthrough.length) add('그리지 못한 도면 요소(그대로 둡니다) ', `${S.passthrough.length}개`)
    if (S.overlapPairs) add('겹침(저장은 됨) ', `${S.overlapPairs}쌍`)
    if (S.blocked) add('반입구·문·기둥·설비 금지 영역을 덮은 호기(저장은 됨) ', `${S.blocked}대`)
    // 잠긴 동안만 풍선이 까닭을 말한다(설계 규칙 UI-INP-07). 「처음 상태로」 는 실행 취소 기록까지 지워 되돌릴 수 없다 — 평소
    // 풍선이 그 결과를 말한다(UI-NTF-09).
    const noChange = changed === 0 ? '적용 안 한 변경 없음' : ''
    // 막힌(빨간) 창 칸이 있는 동안 「적용」 은 잠긴다 — 까닭은 칸 풍선이 말한다(5-6 메모 「창에서 즉시 막고」, UI-INP-07).
    const blockedCells = SHEET_EDIT ? sheetEditBlocked(sheetEditCells(), S.sheetVerdict || null) : 0
    const applyLock = noChange || (blockedCells ? `「호기 정보」 막힌 칸 ${blockedCells}개` : '')
    lockWith(applyButton, applyLock)
    lockWith(resetButton, noChange)
    applyButton.classList.toggle('is-pending', changed > 0)
    S.hostEdits = { changed, applyLock, resetLock: noChange }
    reportEdits()
    lockWith(undoButton, S.undo.length === 0 ? '되돌릴 것 없음' : '')
    lockWith(unplaceButton, chosen.some((m) => onCanvas(m) || m.created) ? '' : noPickReason(chosen))
    lockWith(zoomSel, chosen.some(onCanvas) ? '' : noPickReason(chosen))
    syncFindLock()
    for (const b of host.querySelectorAll('.sle-steps button')) b.setAttribute('aria-pressed', String(Number(b.dataset.step) === S.step))
    areaNote.textContent = S.note
    syncInspector()
    syncFormatPanel()
    renderSheet()
  }
  // 저장 줄 깃발(편집) — 적용 전 변경 수 · 「적용」 · 「처음 상태로」 의 잠긴 까닭 · 열린 「호기 정보」 칸(그 칸은 줄을 누르면 확정된다 —
  // 「버리기 ▾」 가 그때도 서야 한다)을 화면에 알린다. 회차 · 칸 여닫기마다 부르고 바뀐 때만 보낸다.
  function reportEdits() {
    if (!SAVE_ROW || VIEW || !S.hostEdits) return
    const edits = { epoch: S.epoch, ...S.hostEdits, cell: Boolean(S.sheetOpen) }
    const sign = JSON.stringify(edits)
    if (S.hostEditsSign === sign) return
    S.hostEditsSign = sign
    setStateValue('edits', edits)
  }
  // 저장 줄 깃발(층 보기) — 지금 고른 호기 하나(여럿이면 마지막에 누른 것 — 호기 정보 줄과 같다)를 상태 값 `chosen` 으로 화면에 알린다.
  // 화면은 「3D 보기」 를 켤 때 그 설비로 데려간다(서버로 보내지 않는다 — 필요 단축 칸의 `pick` 과 따로다). 고른 호기가 없으면(도면 요소 ·
  // 빈 곳 · Esc) id 는 null 이고, 그린 epoch 와 함께 바뀐 때만 보낸다.
  function reportChosen() {
    if (!SAVE_ROW || !VIEW || FAB) return
    const item = S.selected && S.selection.has(S.selected) ? S.items.get(S.selected) : null
    const chosen = { epoch: S.epoch, id: item && isUnit(item) ? item.id : null }
    const sign = JSON.stringify(chosen)
    if (S.hostChosenSign === sign) return
    S.hostChosenSign = sign
    setStateValue('chosen', chosen)
  }

  // 이름 칸(호기 `이름`·요소 `이름`)에 적던 글자는 그 칸에 들어갈 때 고른 대상의 것이다. 고르는 것이 바뀌기 전에 칸을
  // 떠나 그 대상에 확정한다 — 서랍 칩·팔레트는 누를 때 기본 동작을 막아 초점이 칸에 남아, 그대로 두면 다음 Enter 가
  // 새로 고른 호기에 이름을 붙였다(2026-10-08 병합 전 리뷰). 확정 중에는 목록을 다시 만들지 않는다 — 누른 칩이 그
  // 자리에서 사라지면 끌기·누르기가 끊긴다(`S.committing`, `renameUnit`).
  function commitTyping() {
    for (const input of [unitLabel, markLabel]) {
      if (!isFocused(input)) continue
      S.committing = true
      try {
        input.blur()
      } finally {
        S.committing = false
      }
    }
  }

  function setSelection(ids, primary) {
    commitTyping()
    S.flash = ''
    const known = ids.filter((id) => S.items.has(id))
    S.selection = new Set(onePerGroup(primary && known.includes(primary) ? [primary, ...known] : known))
    S.selected = primary && S.selection.has(primary) ? primary : ([...S.selection].pop() ?? null)
    markSelection()
    updateStatus()
  }

  function select(id) {
    setSelection(id ? [id] : [], id)
  }

  // Shift/Ctrl+클릭·Ctrl+Enter 뒤의 고른 것(차례 — 앞이 기준)과 기준. selection 은 지금 고른 것(`setSelection` 이 기준을 앞에 두므로
  // 앞일수록 최근에 누른 것), primary 는 지금 기준, bundle 은 누른 것의 묶음 id(모듈 묶음은 묶음째, 아니면 그것 하나), id 는 누른 것.
  // 묶음이 골라져 있었으면 빼고 기준은 그대로 둔다(뺀 것이 기준이었으면 남은 것 가운데 가장 최근 — 맨 앞). 아니면 더하고 누른 것이
  // 기준이다. {ids, primary}.
  function toggledPick(selection, primary, bundle, id) {
    const rest = selection.filter((one) => !bundle.includes(one))
    if (rest.length === selection.length) return { ids: [id, ...rest], primary: id }
    const keep = primary && rest.includes(primary) ? primary : (rest[0] ?? null)
    return { ids: keep ? [keep, ...rest.filter((one) => one !== keep)] : rest, primary: keep }
  }

  // Shift/Ctrl+클릭·Ctrl+Enter 는 고른 것에 더하거나 뺀다(`toggledPick`). 모듈 묶음은 묶음째 — 그 묶음이 골라져 있으면 뺀다. 층
  // 보기는 호기끼리만 여럿 고른다 — 그냥 눌러 고른 도면 요소(기둥 · 영역 테 …)는 고른 것에서 먼저 걷는다.
  function toggleSelected(item) {
    const bundle = (moduleMembers(item) || [item]).map((m) => m.id)
    const from = [...S.selection].filter((id) => !VIEW || isUnit(S.items.get(id) || {}))
    const next = toggledPick(from, S.selected, bundle, item.id)
    setSelection(next.ids, next.primary)
  }

  // 키 눌림·초점을 받은 노드가 도면의 호기·요소 상자(초점을 받는 `.sle-item`)면 그 상자. 첫 그리기(`renderItems`)보다 뒤에
  // 적혀 있어 끌어올려지는 함수 선언이다.
  function canvasItemOf(node) {
    const group = node && node !== svg && node.closest ? node.closest('.sle-item') : null
    return group && svg.contains(group) && group.hasAttribute('tabindex') ? group : null
  }

  // 오른쪽 미배치 칸을 펴고 접는다(`setPanelOpen` — 넓은 화면은 기억, 좁은 화면 겹침 서랍은 한 번에 하나). 좁은 화면에서
  // 접으면 서랍 몫으로 옮긴 화면을 제자리로 돌린다.
  function setDrawer(open) {
    setPanelOpen('right', open)
  }

  // 좁은 화면 겹침 서랍에서 놓은 호기가 서랍 아래에 들었으면 화면을 옮겨 꺼내 보인다(서랍은 열어 둔다 — 이어서 놓을 수
  // 있게). 옮길 수 있는 만큼만 옮긴다(trayReserve). 위아래로 서랍과 겹치지 않으면 그대로 둔다. 넓은 화면의 오른쪽 칸은
  // 도면을 덮지 않아 할 일이 없다.
  function revealFromTray(list) {
    if (!host.classList.contains('is-narrow') || !S.drawerOpen || trayBox.hidden) return
    const tray = trayBox.getBoundingClientRect()
    let right = -Infinity
    let top = Infinity
    let bottom = -Infinity
    for (const m of list) {
      const rect = S.groups.get(m.id)?.querySelector('.sle-rect')?.getBoundingClientRect()
      if (!rect) continue
      right = Math.max(right, rect.right)
      top = Math.min(top, rect.top)
      bottom = Math.max(bottom, rect.bottom)
    }
    const covered = right > tray.left && bottom > tray.top && top < tray.bottom
    if (covered) panBy((right - tray.left + DRAWER_INSET_PX * 2) * unitsPerPx(), 0)
  }

  function clearSelection() {
    S.selection = new Set()
    S.selected = null
  }

  // 사라졌거나 다른 층으로 보낸 것은 선택에서 뺀다.
  function pruneSelection() {
    for (const id of [...S.selection]) {
      const item = S.items.get(id)
      if (!item || item.moveTo) S.selection.delete(id)
    }
    if (!S.selection.has(S.selected)) S.selected = [...S.selection].pop() ?? null
  }

  // 실행 취소 기록. set = 값 되돌리기, create = 새로 만든 것 지우기, delete = 지운 것 되살리기(지운 자리에), order = 차례 되돌리기.
  function pushUndo(ops) {
    if (!ops.length) return
    S.flash = ''
    // 목록 줄 누르기가 창 아래에 적은 그 호기의 자리(「오른쪽 미배치 칸에 있습니다」 · 「도면에 없음 …」)는 편집 뒤에 틀릴 수 있다.
    if (sheetNote) setSheetNote('')
    S.undo.push({ kind: 'ops', ops })
    if (S.undo.length > 200) S.undo.shift()
  }
  const commit = (entries) => pushUndo(entries.map((e) => ({ op: 'set', id: e.id, before: e.before })))

  // ---------------------------------------------------------------- 캔버스 크기
  function setCanvas(requestedW, requestedH, { record = true } = {}) {
    // 층 캔버스를 고치지 않는 편집기(가정 설비 시나리오 — 공용 값). 칸은 꺼져 있지만 옛 단축키·되돌리기
    // 길도 막는다. 서버도 적용의 캔버스 값을 거부한다(두 겹).
    if (data.canvasEditable === false) { areaW.value = W(); areaH.value = H(); return }
    const ext = extents()
    const parts = extentParts()
    const minW = Math.max(MIN_EXTENT, ext.right)
    const minH = Math.max(MIN_EXTENT, ext.top)
    let w = roundTo(Number.isFinite(requestedW) ? requestedW : W())
    let h = roundTo(Number.isFinite(requestedH) ? requestedH : H())
    const notes = []
    const why = (axis) => ext[axis] > MIN_EXTENT
      ? `${withJosa(canvasLimitWords(axis, ext[axis], parts, ceilTo), '이')} 거기까지 놓여 있습니다`
      : `최소 ${MIN_EXTENT}`
    if (w < minW) { notes.push(`폭은 ${minW} 아래로 줄일 수 없습니다(${why('right')})`); w = minW }
    if (h < minH) { notes.push(`높이는 ${minH} 아래로 줄일 수 없습니다(${why('top')})`); h = minH }
    if (w > MAX_EXTENT) { notes.push(`폭은 최대 ${MAX_EXTENT} 입니다`); w = MAX_EXTENT }
    if (h > MAX_EXTENT) { notes.push(`높이는 최대 ${MAX_EXTENT} 입니다`); h = MAX_EXTENT }
    S.note = notes.join(' · ')
    if (w === W() && h === H()) { areaW.value = W(); areaH.value = H(); updateStatus(); return }
    if (record) {
      S.undo.push({ kind: 'canvas', before: { ...S.canvas } })
      if (S.undo.length > 200) S.undo.shift()
    }
    S.canvas = { w, h }
    areaW.value = w
    areaH.value = h
    drawStatic()
    renderItems()
    updateStatus()
  }

  // 트레이 칩·팔레트에서 끌어 도면에 놓는다. 끌지 않고 누르기만 하면 onClick. footprint()가 놓을 상자 크기 {w, h} 를 주면
  // 도면 위에서 놓일 자리(격자·정렬선에 맞춘 `dropSpot`)와 정렬선을 미리 보인다. onDrop(p, free) 의 free 는 Alt 다.
  function ghostDrag(event, label, onDrop, onClick, footprint) {
    if (event.button !== 0) return
    // 아래 preventDefault 가 초점 옮기기를 막는다 — 적던 이름은 지금 대상에 먼저 확정한다(`commitTyping`).
    commitTyping()
    event.preventDefault()
    const source = event.currentTarget
    source.setPointerCapture(event.pointerId)
    const startX = event.clientX
    const startY = event.clientY
    const ghost = document.createElement('div')
    ghost.className = 'sle-ghost'
    ghost.textContent = label
    const move = (e) => { ghost.style.left = `${e.clientX + 8}px`; ghost.style.top = `${e.clientY + 8}px` }
    let shown = false
    // 서랍에서 끈 칩이 서랍 밖으로 나가면 서랍을 비치게 해 그 아래 도면에도 놓게 한다. 비치기 전의 서랍 위는
    // 도면이 아니다 — 거기 놓으면 서랍 아래에 숨은 채 배치된다.
    const fromTray = Boolean(source.closest && source.closest('.sle-tray')) && host.classList.contains('is-narrow')
    let peek = false
    const overTray = (e) => {
      if (trayBox.hidden) return false
      const r = trayBox.getBoundingClientRect()
      return e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom
    }
    // 놓을 수 있는 도면 위 점(화면 좌표 {x, top}) — 도면 밖이거나 비치기 전의 서랍 위면 null.
    const dropPoint = (e) => {
      const box = svg.getBoundingClientRect()
      const inside = e.clientX >= box.left && e.clientX <= box.right && e.clientY >= box.top && e.clientY <= box.bottom
        && !(overTray(e) && !peek)
      return inside ? toUser(e) : null
    }
    let size = null
    const preview = (e) => {
      const p = footprint ? dropPoint(e) : null
      if (p && !size) size = footprint()
      if (!p || !size) { clearGuides(); return }
      const spot = dropSpot(p, size.w, size.h, e.altKey)
      drawGuides(spot.segments, spot)
    }
    const finish = (e, dropped) => {
      source.onpointermove = null
      source.onpointerup = source.onpointercancel = source.onlostpointercapture = null
      ghost.remove()
      drawer.classList.remove('is-peek')
      clearGuides()
      if (!dropped) return
      const still = Math.hypot(e.clientX - startX, e.clientY - startY) < DRAG_THRESHOLD_PX
      if (still) { onClick(); return }
      const p = dropPoint(e)
      if (p) onDrop(p, e.altKey)
    }
    source.onpointermove = (e) => {
      if (!shown && Math.hypot(e.clientX - startX, e.clientY - startY) >= DRAG_THRESHOLD_PX) { host.append(ghost); shown = true }
      if (shown && fromTray && !peek && !overTray(e)) { peek = true; drawer.classList.add('is-peek') }
      move(e)
      if (shown) preview(e)
    }
    source.onpointerup = (e) => finish(e, true)
    source.onpointercancel = (e) => finish(e, false)
    source.onlostpointercapture = (e) => { if (source.onpointerup) finish(e, false) }
  }

  // 서랍에서 고른 칩들(미배치 호기 묶음 가운데 하나라도 골라진 것). 서랍 차례 그대로다.
  function pickedTrayEntries() {
    // 검색으로 가려진 칩은 고른 채여도 함께 놓지 않는다 — 보이는 것만 끌려간다.
    return trayEntries(trayKeep())
      .filter((entry) => trayMatches(entry) && entry.list.some((m) => S.selection.has(m.id)))
  }

  // 서랍 칩을 더하거나 뺀다. 도면 위 호기는 함께 고르지 않는다 — 서랍에서 고른 것만 함께 끌어 놓는다.
  function toggleTrayPick(list) {
    const tray = new Set(trayEntries(trayKeep()).flatMap((entry) => entry.list.map((m) => m.id)))
    const ids = new Set([...S.selection].filter((id) => tray.has(id)))
    // 모듈 묶음은 선택에 한 대만 남으므로(`onePerGroup`) 하나라도 골라져 있으면 고른 칩이다.
    const on = list.some((m) => ids.has(m.id))
    for (const m of list) on ? ids.delete(m.id) : ids.add(m.id)
    setSelection([...ids], on ? null : list[0].id)
  }

  // 서랍 칩 누르기(끌지 않음). 그냥 누르면 그 칩 하나, Ctrl 은 더하거나 빼기 — 둘 다 그 칩이 Shift 범위의 기준 칩이 된다. Shift 는
  // 기준 칩부터 누른 칩까지 지금 보이는 차례(검색 반영)로 고르고(기준 칩은 그대로), Ctrl+Shift 는 그 범위를 더한다. 묶음 칩은
  // 한 칸이다. 기준 칩이 서랍에 없으면(놓았거나 처음) 그냥 누른 것과 같다.
  function pickChip(lead, list, keys) {
    if (keys.shift) {
      const order = [...trayList.children]
        .filter((chip) => chip.__entry)
        .map((chip) => ({ id: chip.dataset.id, visible: !chip.hidden, ids: chip.__ids }))
      const range = trayRangeIds(order, S.trayAnchor, lead.id)
      if (range) {
        const tray = new Set(order.flatMap((chip) => chip.ids))
        const kept = keys.ctrl ? [...S.selection].filter((id) => tray.has(id)) : []
        setSelection([...kept, ...range], lead.id)
        return
      }
    }
    S.trayAnchor = lead.id
    if (keys.ctrl) toggleTrayPick(list)
    else select(lead.id)
  }

  // 고른 칩 여럿을 한 번에 놓는다 — 모두 한 격자로 붙여(`placeFromTray` 와 같은 배치) 놓은 자리가 가운데다.
  function placeManyFromTray(lead, picked, p, free) {
    const list = picked.flatMap((entry) => entry.list)
    placeFromTray(lead, list, p, `${picked.length}개(${list.length}대)`, free)
  }

  // 칩에서 Enter — 끌어 놓기의 키보드 길. 놓는 점은 지금 보이는 도면 가운데(열린 서랍이 덮은 오른쪽은 빼고)이고, 고른 칩
  // 여럿 가운데 하나면 끌 때처럼 함께 놓는다. 놓았으면 초점을 놓은 호기로 옮긴다 — 이어서 방향키로 자리를 다듬는다.
  // 못 놓았으면(캔버스보다 큼 — 까닭은 캔버스 칸 알림) 초점은 칩에 남는다.
  function placeChipByKey(lead, list, free) {
    const picked = pickedTrayEntries()
    const together = picked.length > 1 && picked.some((entry) => entry.lead.id === lead.id)
    const p = { x: S.view.x + Math.max(viewW() - trayReserve(), 0) / 2, top: S.view.top + viewH() / 2 }
    if (together) placeManyFromTray(lead, picked, p, free)
    else placeFromTray(lead, list, p, undefined, free)
    if (!onCanvas(lead) && !list.some(onCanvas)) return
    const group = S.groups.get(S.selected) || [...S.selection].map((id) => S.groups.get(id)).find(Boolean)
    if (group) group.focus({ preventScroll: true })
  }

  // 크기를 빌려 줄 종류 — Main 설비 모듈 묶음의 모듈('module')과 그 밖의 호기('unit')는 서로 빌리지 않는다(모듈 크기는 묶음
  // 범위의 한 칸이다). 모듈은 설비 마스터(편집본) 전체에서 Main 설비가 같은 행이 둘 이상인 행이다(파이썬 `prefix_sizes` 와 같은
  // 기준 — 형제가 이 편집기에 실리지 않은 모듈도 모듈이다). 이 편집기에서 묶음인 것도 모듈로 본다.
  const sizeKind = (m) => {
    const key = groupKeyOf(m)
    return (key && MODULE_PARENTS.has(key)) || moduleMembers(m) ? 'module' : 'unit'
  }
  // 이번 편집에서 서랍으로 놓은 호기(놓은 차례 — 뒤가 나중)의 지금 크기 [{name, kind, w, h}]. 아직 도면에 서 있고, 이 층 가운데
  // 크기로 어림한 것이 아닌(제 크기·사람이 고친 크기·다른 설비에서 불러온 크기) 호기만 크기를 빌려 준다(`borrowedSize`).
  function recentSizes() {
    return S.placedLog
      .map((id) => S.items.get(id))
      .filter((m) => m && isUnit(m) && onCanvas(m) && hasSize(m) && !(m.sizeGuessed && !m.sizeFrom))
      .map((m) => ({ name: m.label, kind: sizeKind(m), w: m.w, h: m.h }))
  }

  // 서랍에서 놓을 덩이와 그 격자. 크기는 실제 설비 치수라 영역에 맞춰 자르지 않는다. 크기(Xsize·Ysize)가 없는 호기만 같은 앞
  // 3자리·같은 종류 설비의 크기를 빌린다(2026-10-23 사용자 결정 — 이번 편집에서 마지막으로 놓은 것 → 편집본에서 설비명 자연 정렬이
  // 가장 뒤인 것 → 이 층 가운데 크기). 빌리거나 어림한 크기는 `sizeGuessed` 로 기억한다 — 다시 트레이로 빼면 버려 「크기
  // 없음」으로 돌아간다. 같이 놓는 호기 가운데 제 크기가 있는 것도 이번에 놓은 것으로 본다.
  function trayPlan(list) {
    const recent = recentSizes()
    for (const m of list) {
      for (const u of moduleMembers(m) || [m]) {
        if (!u.ghost && hasSize(u)) recent.push({ name: u.label, kind: sizeKind(u), w: u.w, h: u.h })
      }
    }
    const sizeOf = (m) => {
      if (hasSize(m)) return { w: roundTo(m.w), h: roundTo(m.h), guessed: false, from: '' }
      const borrowed = borrowedSize(m.label, sizeKind(m), recent, PREFIX_SIZES)
      const size = borrowed || defaultSize
      return { w: roundTo(size.w), h: roundTo(size.h), guessed: true, from: borrowed ? borrowed.from : '' }
    }
    // 놓을 덩이. 모듈 묶음은 묶음 하나다 — 범위는 열 × 가장 큰 모듈 폭, 행 × 가장 큰 모듈 높이(`trayModuleRange`)이고 안은
    // 그 범위를 똑같이 나눈 바둑판(새로 놓기라 자연 정렬 — 첫 모듈 왼쪽 위)이다. 숨은 모듈도 제 칸에 함께 놓인다. 그 밖의
    // 호기는 제 크기 하나씩이다.
    const pieces = []
    const seen = new Set()
    for (const m of list) {
      if (seen.has(m.id)) continue
      const mods = moduleMembers(m)
      const units = mods || [m]
      for (const u of units) seen.add(u.id)
      const sizes = units.map(sizeOf)
      const box = mods ? trayModuleRange(sizes, SCALE) : sizes[0]
      pieces.push({ units, sizes, mods, w: box.w, h: box.h })
    }
    // 덩이 여럿은 거의 정사각 격자로 붙여 놓는다(첫 덩이가 왼쪽 위 — 셋이면 2×2). 칸은 가장 큰 덩이 크기이고 덩이는 칸
    // 왼쪽 아래에 선다. 덩이 하나면 놓은 자리가 가운데다. 모듈 묶음 안 바둑판(`moduleGrid` — 셋까지 한 줄)과는 따로다.
    const cols = Math.max(1, Math.ceil(Math.sqrt(pieces.length)))
    const rows = Math.max(1, Math.ceil(pieces.length / cols))
    const cellW = Math.max(...pieces.map((piece) => piece.w))
    const cellH = Math.max(...pieces.map((piece) => piece.h))
    return { pieces, cols, rows, cellW, cellH, footprint: { w: roundTo(cols * cellW), h: roundTo(rows * cellH) } }
  }

  function placeFromTray(lead, list, p, name, free) {
    const { pieces, cols, rows, cellW, cellH, footprint } = trayPlan(list)
    if (footprint.w > W() || footprint.h > H()) {
      const who = name || lead.group || lead.label
      S.note = `${who} (${footprint.w}×${footprint.h})${josaOf(who, '이')} 캔버스 ${W()}×${H()} 보다 커서 놓지 않았습니다 — 캔버스를 넓힌 뒤 놓으세요`
      updateStatus()
      return
    }
    S.note = ''
    const placed = pieces.flatMap((piece) => piece.units)
    const entries = placed.map((m) => ({ id: m.id, before: snapshot(m) }))
    // 놓은 점이 가운데인 격자 상자를 격자·정렬선에 맞춘 자리(`dropSpot` — 끄는 동안 미리 보인 자리와 같다).
    const at = dropSpot(p, footprint.w, footprint.h, free)
    const spots = pieces.map((piece, i) => ({
      x: roundTo(at.x + (i % cols) * cellW),
      y: roundTo(at.y + (rows - 1 - Math.floor(i / cols)) * cellH),
      w: piece.w,
      h: piece.h,
    }))
    const shift = clampShift(bbox(spots), 0, 0)
    pieces.forEach((piece, i) => {
      piece.units.forEach((m, k) => {
        m.w = piece.sizes[k].w
        m.h = piece.sizes[k].h
        m.sizeGuessed = piece.sizes[k].guessed
        m.sizeFrom = piece.sizes[k].from
      })
      const spot = { ...spots[i], x: roundTo(spots[i].x + shift.dx), y: roundTo(spots[i].y + shift.dy) }
      if (piece.mods) {
        layModules(piece.mods, fitRange(spot, piece.mods.length), naturalSlots(piece.mods.map((m) => m.id)))
        return
      }
      const m = piece.units[0]
      m.x = spot.x
      m.y = spot.y
      m.placed = true
      fit(m)
    })
    commit(entries)
    // 여럿을 함께 놓았으면 놓은 것을 모두 고른 채로 둔다 — 그대로 끌어 자리를 옮길 수 있다(모듈 묶음은 한 대로). 숨은 모듈은
    // 고르지도 보이지도 않는다.
    const shown = placed.filter((m) => !m.ghost)
    S.placedLog.push(...shown.map((m) => m.id))
    S.selection = new Set(onePerGroup(name ? shown.map((m) => m.id) : [lead.id]))
    S.selected = lead.id
    renderItems()
    updateStatus()
    // 서랍은 열어 둔다(이어서 놓는다). 놓은 호기가 서랍 아래면 화면을 옮겨 보인다.
    revealFromTray(shown)
    svg.focus({ preventScroll: true })
  }

  // 이 도면의 층 블록이 가리키는 층.
  const linkedFloors = () => [...S.items.values()].filter((m) => m.kind === 'block').map((m) => m.link)
  // 도면 요소를 넣는다. 자리를 주지 않으면(누르기) 지금 보이는 화면의 가운데, 끌어 놓았으면 놓은 점이 가운데이고 격자·정렬선에
  // 맞춘다(`dropSpot`, free 면 정렬선에 붙이지 않는다).
  function addMark(kind, at, free, preset) {
    const spec = MARK_KINDS[kind]
    if (!spec) return
    // 도형은 프리셋마다 넣는 크기가 다르다(`SHAPE_PRESETS`).
    const shape = kind === 'shape' ? presetOf(preset) : null
    const [w, h] = shape ? SHAPE_PRESETS[shape].size : spec.size
    S.seq += 1
    const id = `MK-${Date.now().toString(36)}-${S.seq}`
    const center = at || { x: S.view.x + viewW() / 2, top: S.view.top + viewH() / 2 }
    const spot = at ? dropSpot(at, w, h, free) : { x: snapDelta(center.x - w / 2), y: snapDelta(H() - center.top - h / 2) }
    // 새 층 블록은 아직 블록이 없는 첫 층을 가리킨다(모두 있으면 첫 층). 선택 칸에서 바꾼다 — 블록은 연결이 필수다.
    const link = kind === 'block' ? freeLinks(1, linkedFloors(), LINK_TARGETS)[0] : ''
    const item = {
      id, kind, label: spec.label, stage: '', group: null, placed: true, moveTo: null, isNew: false, arrived: false,
      x: spot.x, y: spot.y, w, h, rot: 0,
      color: kind === 'zone' || shape ? 'blue' : '', hatch: false, keepOut: false, link, fontSize: null, fontColor: '',
      borderStyle: BORDER_STYLES[0], labelAlign: LABEL_ALIGNS[0], look: shape ? cleanLook({ shape }, 'shape') : {},
    }
    fit(item)
    S.items.set(id, item)
    pushUndo([{ op: 'create', id }])
    renderItems()
    setSelection([id], id)
    svg.focus({ preventScroll: true })
  }

  // ---------------------------------------------------------------- 도면 요소 복사·붙여넣기
  // Ctrl+C 는 고른 것 가운데 도면 요소만 복사한다 — 호기는 복사하지 않는다(2026-10-23 사용자 요청). 클립보드는 시스템 클립보드가
  // 아니라 이 편집기의 것이다 — 같은 브라우저 탭에서 층을 바꿔도 남게 sessionStorage(범위마다 — 층끼리, FAB 은 FAB 끼리)에 두고,
  // 막힌 창에서는 이 페이지 안 쪽지(`window.__capaSpaceClipboard`)로 산다. Ctrl+V 는 마우스가 도면 위면 그 자리(묶음 가운데,
  // 모양 그대로 — 격자·정렬선에 맞춘다), 아니면 원본에서 격자 한 칸씩 비켜(거듭 붙이면 한 칸씩 더) 붙인다. 영역 안으로 밀고, 새
  // id 를 받고, 되돌리기 한 번이며, 붙인 것이 골라진다. 층 블록은 새로 넣을 때처럼 아직 블록이 없는 층을 가리킨다.
  const CLIP_KEY = `capa.space.clipboard.${SCOPE}`
  const clipMemo = window.__capaSpaceClipboard || (window.__capaSpaceClipboard = {})
  // 복사해 둘 도면 요소 값(자리·모양·글자 — id 는 붙일 때 새로 받는다).
  const clipOf = (m) => ({
    kind: m.kind, x: m.x, y: m.y, w: m.w, h: m.h, rot: m.rot || 0, label: m.label || '', color: m.color || '',
    hatch: Boolean(m.hatch), keepOut: Boolean(m.keepOut), link: m.link || '', fontSize: m.fontSize ?? null,
    fontColor: m.fontColor || '', borderStyle: pickOr(m.borderStyle, BORDER_STYLES), labelAlign: pickOr(m.labelAlign, LABEL_ALIGNS),
    look: cleanLook(m.look, m.kind),
  })
  function writeClipboard(marks) {
    const clip = { at: Date.now(), marks }
    clipMemo[SCOPE] = clip
    try {
      window.sessionStorage.setItem(CLIP_KEY, JSON.stringify(clip))
    } catch {
      // 저장소가 막힌 창 — 이 페이지 안 쪽지로 붙인다.
    }
  }
  // 붙일 수 있는 클립보드(이 범위에서 그리는 종류이고 자리·크기가 숫자인 요소만) — 둘 가운데 나중 것. 없으면 null.
  function readClipboard() {
    let stored = null
    try {
      stored = JSON.parse(window.sessionStorage.getItem(CLIP_KEY) || 'null')
    } catch {
      stored = null
    }
    const memo = clipMemo[SCOPE] || null
    const clip = [stored, memo].filter((c) => c && Array.isArray(c.marks)).sort((a, b) => (Number(b.at) || 0) - (Number(a.at) || 0))[0]
    if (!clip) return null
    const marks = clip.marks
      .filter((m) => m && typeof m === 'object' && drawable(String(m.kind)))
      .map((m) => ({ ...m, kind: String(m.kind), x: num(m.x), y: num(m.y), w: num(m.w), h: num(m.h) }))
      .filter((m) => [m.x, m.y, m.w, m.h].every(Number.isFinite) && m.w > 0 && m.h > 0)
    return marks.length ? { at: Number(clip.at) || 0, marks } : null
  }
  function copyMarks() {
    const chosen = selectedItems()
    const marks = chosen.filter(isMark)
    const units = chosen.length - marks.length
    if (!marks.length) {
      if (!units) return false
      S.flash = '호기는 복사하지 않습니다'
      updateStatus()
      return true
    }
    writeClipboard(marks.map(clipOf))
    S.pasteSerial = 0
    S.flash = `도면 요소 ${marks.length}개 복사${units ? ' · 호기는 복사하지 않습니다' : ''}`
    updateStatus()
    return true
  }
  // 이 이동량으로 붙인 사본 가운데 하나라도 지금 도면의 같은 종류 요소와 자리·크기까지 똑같이 겹치는가 — 그런 사본은 보이지
  // 않은 채 두 겹으로 저장된다(요소끼리 겹침은 경고하지 않는다).
  function stacksOnMarks(marks, shift) {
    const same = (a, b) => Math.abs(a - b) < 0.5 / SCALE
    const standing = [...S.items.values()].filter(isMark)
    return marks.some((c) => standing.some((m) => m.kind === c.kind && same(m.x, c.x + shift.dx)
      && same(m.y, c.y + shift.dy) && same(m.w, c.w) && same(m.h, c.h)))
  }
  function pasteMarks(free) {
    const clip = readClipboard()
    if (!clip) return false
    if (S.clipAt !== clip.at) { S.clipAt = clip.at; S.pasteSerial = 0 }
    const outer = boxRect(bbox(clip.marks))
    const canvas = { w: W(), h: H() }
    let shift = null
    let segments = []
    if (S.hover) {
      // 마우스 자리(묶음 가운데 — 격자·정렬선에 맞춘 자리). 그 자리가 원본 그대로면(고른 직후 마우스를 그대로 둔 채 Ctrl+C·V —
      // 정렬선이 원본 선에 도로 붙인다) 비켜 붙이기로 넘긴다.
      const spot = dropSpot(S.hover, outer.w, outer.h, free)
      shift = pasteShift(clip.marks, canvas, { x: spot.x, y: spot.y }, 0, SCALE)
      segments = spot.segments
      if (shift && stacksOnMarks(clip.marks, shift)) { shift = null; segments = [] }
    }
    if (!shift) {
      S.pasteSerial += 1
      shift = pasteShift(clip.marks, canvas, null, Math.max(S.step, 1) * S.pasteSerial, SCALE)
    }
    if (!shift) {
      S.note = `붙일 도면 요소(${roundTo(outer.w)}×${roundTo(outer.h)})가 캔버스 ${W()}×${H()} 보다 커서 붙이지 않았습니다`
      updateStatus()
      return true
    }
    if (stacksOnMarks(clip.marks, shift)) {
      S.note = '붙일 자리가 같은 요소와 똑같이 겹쳐 붙이지 않았습니다 — 마우스를 비어 있는 자리에 두고 Ctrl+V 하거나 캔버스를 넓히세요'
      updateStatus()
      return true
    }
    const links = freeLinks(clip.marks.filter((m) => m.kind === 'block').length, linkedFloors(), LINK_TARGETS)
    const ids = []
    for (const source of clip.marks) {
      S.seq += 1
      const id = `MK-${Date.now().toString(36)}-${S.seq}`
      const item = readMark({ ...source, id, x: source.x + shift.dx, y: source.y + shift.dy })
      if (item.kind === 'block') item.link = links.shift()
      // 다른 층에서 복사한 문 · 반입구가 이 층을 가리키면 연결을 뗀다(자기 층으로 가는 통로는 없다 — 3D 도 통로로 치지 않는다).
      if (!FAB && item.look && item.look.link && item.look.link === linkName(FLOOR)) item.look = patchLook(item.look, { link: null }, item.kind)
      fit(item)
      S.items.set(id, item)
      ids.push(id)
    }
    pushUndo(ids.map((id) => ({ op: 'create', id })))
    S.note = ''
    renderItems()
    setSelection(ids, ids[ids.length - 1])
    S.flash = `도면 요소 ${ids.length}개를 붙였습니다`
    updateStatus()
    flashGuides(segments)
    svg.focus({ preventScroll: true })
    return true
  }

  // 자리를 바꾼 것을 다시 그린다. 도면에 새로 서거나 빠진 것(좌표 없던 모듈이 바둑판에 놓임 등)이 있으면 목록째 다시 만든다.
  function redraw(list) {
    const shown = list.filter((m) => m && !m.ghost)
    if (shown.some((m) => onCanvas(m) !== S.groups.has(m.id))) { renderItems(); return }
    for (const m of shown) position(S.groups.get(m.id), m)
    drawSelectionBox()
    markOverlaps()
    if (SELECT_PANE) schedulePane()
  }

  // ---------------------------------------------------------------- 서식 복사·붙여넣기(엑셀 서식 붓)
  // 2026-11-03 사용자 요청 — 크기·색 같은 서식을 담아 다른 것에 붙인다. Alt+Shift+C 는 고른 것 가운데 기준(마지막으로 누른 것
  // `S.selected`) 하나의 서식을 담고, Alt+Shift+V 는 지금 고른 것 모두(담은 원본 하나는 빼고)에 붙인다(Ctrl+Shift+C/V 도 — 키는
  // `// <format-key>`, 엑셀은 붓뿐이다). 왼쪽 칸 「서식」 의 붓은 엑셀과 같다 — 한 번 누르면 담고 붓을 들어 다음에 누른 것 하나(묶음은 묶음째)에
  // 붙이고 내린다. 두 번 누르면 잠가 누를 때마다 붙이고 Esc·붓 단추·편집기 다시 서기(새 epoch)에 내린다. 붓을 든 채 빈 곳을 끌면
  // 사각형 안 전부에 붙는다(옮기기는 일어나지 않는다). 무엇이 어디에 붙는지는 순수 판정 `// <format-paint>` 이고, 붙일 것(크기·
  // 색·선·글자)은 체크로 고른다(`capa.space.formatPaint.v1` 에 기억). 담은 서식은 sessionStorage(층·FAB 공용 — 같은 브라우저
  // 탭에서 층을 바꿔도 남는다) + 페이지 안 쪽지(저장소가 막힌 창)다. 한 번 붙이기(여럿 포함)가 되돌리기 한 번이고, 붙인 것은 지금
  // 바뀜 판정·적용값·저장으로 그대로 간다.
  const FORMAT_CLIP_KEY = 'capa.space.formatClip.v1'
  const FORMAT_PARTS_KEY = 'capa.space.formatPaint.v1'
  const formatMemo = window.__capaSpaceFormat || (window.__capaSpaceFormat = {})
  const LINE_STYLE_WORDS = { solid: '실선', dashed: '점선', dotted: '점' }
  // 담은 원본의 표지(범위·층·id) — 붙여넣기가 그 하나를 뺀다.
  const formatOrigin = (item) => `${SCOPE}:${FLOOR}:${item.id}`
  // 서식으로 견줄 꼴 — 도면 요소는 그대로, 호기는 낱 호기(그 크기)와 Main 설비 모듈 묶음(범위 크기 — 도면에 없으면 크기 없음).
  function formatShell(item) {
    if (!isUnit(item)) return item
    const mods = moduleMembers(item)
    if (!mods) return { kind: 'unit', module: false, w: item.w, h: item.h }
    const range = groupRange(mods)
    return { kind: 'unit', module: true, w: range ? range.w : NaN, h: range ? range.h : NaN }
  }
  // 담은 서식 한 줄 — 「영역 · 20×12 · 파랑 · 점선 · 글자 13」.
  function formatWords(fmt) {
    const kind = fmt.kind === 'unit' ? (fmt.module ? 'Main 설비 묶음' : '호기')
      : MARK_KINDS[fmt.kind] ? MARK_KINDS[fmt.kind].name : fmt.kind
    const words = [kind]
    if (fmt.size) words.push(`${fmt.size.w}×${fmt.size.h}`)
    const paint = fmt.paint || {}
    if (typeof paint.color === 'string') words.push(paint.color ? SHAPE_FILL_NAMES[paint.color] || paint.color : '기본 색')
    if (LINE_STYLE_WORDS[paint.lineStyle]) words.push(LINE_STYLE_WORDS[paint.lineStyle])
    if (ARROW_HEADS.includes(paint.head)) words.push(`머리 ${headShort(paint.head)}`)
    if (FOOT_GAP_NAMES[paint.gap]) words.push(`간격 ${FOOT_GAP_NAMES[paint.gap]}`)
    if (fmt.text) words.push(fmt.text.fontSize ? `글자 ${fmt.text.fontSize}` : '글자 자동')
    return words.join(' · ')
  }
  // 붙일 것 체크(크기·색·선·글자) — 처음엔 모두 켬, 브라우저에 기억(이 편집기 안에서만 쓰는 보기 상태).
  function formatParts() {
    if (!S.formatParts) {
      let stored = null
      try {
        stored = JSON.parse(window.localStorage.getItem(FORMAT_PARTS_KEY) || 'null')
      } catch {
        stored = null
      }
      S.formatParts = Object.fromEntries(FORMAT_PARTS.map((part) => [part, !(stored && stored[part] === false)]))
    }
    return S.formatParts
  }
  function storeFormatParts() {
    try {
      window.localStorage.setItem(FORMAT_PARTS_KEY, JSON.stringify(formatParts()))
    } catch {
      // 이 마운트 안에서만 기억한다.
    }
  }
  function writeFormat(clip) {
    formatMemo.clip = clip
    try {
      window.sessionStorage.setItem(FORMAT_CLIP_KEY, JSON.stringify(clip))
    } catch {
      // 저장소가 막힌 창 — 이 페이지 안 쪽지로 붙인다.
    }
  }
  // 담은 서식 {at, fmt, origin} — 저장소와 쪽지 가운데 나중 것(꼴이 맞을 때만, `formatFrom`). 없으면 null.
  function readFormat() {
    let stored = null
    try {
      stored = JSON.parse(window.sessionStorage.getItem(FORMAT_CLIP_KEY) || 'null')
    } catch {
      stored = null
    }
    const clip = [stored, formatMemo.clip || null]
      .filter((c) => c && typeof c === 'object')
      .sort((a, b) => (Number(b.at) || 0) - (Number(a.at) || 0))[0]
    const fmt = clip ? formatFrom(clip.fmt, FONT_SIZES) : null
    return fmt ? { at: Number(clip.at) || 0, fmt, origin: String(clip.origin || '') } : null
  }
  // 회차마다 한 번 읽어 둔다(상태 줄·서식 칸이 끌기 중에도 자주 본다) — 담을 때 바꾼다.
  S.formatClip = readFormat()
  // 고른 것의 기준 하나의 서식을 담는다. 고른 것이 없으면 알리고 null.
  function copyFormat() {
    const item = S.selected ? S.items.get(S.selected) : null
    if (!item) {
      S.flash = '서식을 담을 것을 먼저 고르세요'
      updateStatus()
      return null
    }
    const clip = { at: Date.now(), fmt: formatOf(formatShell(item)), origin: formatOrigin(item) }
    writeFormat(clip)
    S.formatClip = readFormat() || clip
    S.flash = `서식 복사 — ${formatWords(clip.fmt)}`
    updateStatus()
    return S.formatClip
  }
  // 서식 clip 을 targets 에 붙인다 — 받는 쪽마다 켠 묶음의 `formatPatch` 로 요소 칸·모양 값을 바꾸고 크기는 `sizeEntries`(모듈 묶음은
  // 범위째 바둑판)로 바꾼다. 바뀐 것 모두를 되돌리기 한 번에 담고 상태 줄 한 줄(`S.flash`)을 남긴다. 붙은 대상 수를 돌려준다.
  function applyFormat(targets, clip) {
    const parts = formatParts()
    const befores = new Map()
    const keep = (id, before) => { if (!befores.has(id)) befores.set(id, before) }
    const seen = new Set()
    const hits = []
    let matched = 0
    let units = 0
    for (const item of targets) {
      const mods = moduleMembers(item)
      const key = mods ? `g:${groupKeyOf(item)}` : `i:${item.id}`
      if (seen.has(key)) continue
      seen.add(key)
      if (isUnit(item)) units += 1
      const patch = formatPatch(formatShell(item), clip.fmt, parts)
      if (!patch) continue
      matched += 1
      if (Object.keys(patch.fields).length || Object.keys(patch.look).length) {
        keep(item.id, snapshot(item))
        Object.assign(item, patch.fields)
        if (Object.keys(patch.look).length) item.look = patchedLook(item.look, patch.look, item.kind)
      }
      if (patch.size) for (const e of sizeEntries([item], () => ({ ...patch.size })).entries) keep(e.id, e.before)
      hits.push(mods ? mods.map((m) => m.id) : [item.id])
    }
    const same = (before, item) => JSON.stringify({ ...before, look: lookText(before.look) })
      === JSON.stringify({ ...snapshot(item), look: lookText(item.look) })
    const changed = [...befores].filter(([id, before]) => !same(before, itemOf(id)))
    const changedIds = new Set(changed.map(([id]) => id))
    const count = hits.filter((ids) => ids.some((id) => changedIds.has(id))).length
    if (changed.length) {
      pushUndo(changed.map(([id, before]) => ({ op: 'set', id, before })))
      redraw(changed.map(([id]) => itemOf(id)))
    }
    const unitOnly = clip.fmt.kind === 'unit' || units > 0
    if (count) {
      const left = seen.size - matched
      S.flash = `서식을 ${count}개에 붙였습니다${left ? ` · 맞는 칸이 없는 ${left}개는 그대로${unitOnly ? '(호기에는 같은 호기의 크기만 붙습니다)' : ''}` : ''}`
    } else if (!FORMAT_PARTS.some((part) => parts[part])) {
      S.flash = '붙일 것(크기·색·선·글자)이 모두 꺼져 있습니다'
    } else if (matched) {
      S.flash = '이미 같은 서식입니다'
    } else if (unitOnly) {
      S.flash = '호기에는 같은 호기의 크기만 붙습니다'
    } else {
      S.flash = '붙일 서식이 없습니다 — 크기는 같은 종류끼리만 붙습니다'
    }
    return count
  }
  // Alt+Shift+V(Ctrl+Shift+V)·「붙이기」 — 담은 서식을 지금 고른 것 모두(도면에 선 것, 담은 원본 하나는 빼고)에 붙인다.
  function pasteFormat() {
    const clip = S.formatClip
    if (!clip) {
      S.flash = '담은 서식이 없습니다'
      updateStatus()
      return
    }
    const targets = selectedItems().filter((m) => onCanvas(m) && formatOrigin(m) !== clip.origin)
    if (!targets.length) {
      S.flash = '서식을 붙일 것을 고르세요'
      updateStatus()
      return
    }
    applyFormat(targets, clip)
    updateStatus()
  }
  // 서식 붓 — S.paint = {clip, sticky}(든 동안) 또는 null.
  function setBrush(next) {
    S.paint = next
    updateStatus()
  }
  // 붓에 담을 서식 — 고른 것이 있으면 그것을 새로 담고, 없으면 앞서 담은 서식(다른 층에서 담은 것 포함). 둘 다 없으면 알리고 null.
  function brushClip() {
    if (S.selected && S.items.has(S.selected)) return copyFormat()
    if (!S.formatClip) {
      S.flash = '서식을 담을 것을 먼저 고르세요'
      updateStatus()
    }
    return S.formatClip
  }
  // 붓을 든 채 누른(또는 사각형으로 고른) 것에 붙인다. 한 번 붓이면 내린다. 붙인 것이 골라진다.
  function paintOnto(targets) {
    const brush = S.paint
    if (!brush || !targets.length) return
    applyFormat(targets, brush.clip)
    const flash = S.flash
    if (!brush.sticky) S.paint = null
    const ids = targets.map((m) => m.id)
    setSelection(ids, ids[ids.length - 1])
    S.flash = flash
    updateStatus()
  }
  // 붓을 든 채 누른 자리의 받을 것 — 호기·요소(맨 위 층에 다시 세운 손잡이는 그 요소), 고른 모듈 묶음의 범위 손잡이·범위 안 빈
  // 칸은 그 묶음. 빈 곳이면 null.
  function paintTargetAt(node, p) {
    const proxyFor = node.dataset ? node.dataset.for : undefined
    const group = proxyFor ? S.groups.get(proxyFor) || null : node.closest ? node.closest('.sle-item') : null
    if (group) return S.items.get(group.dataset.id) || null
    const picked = selectedItems()
    if (node.classList && node.classList.contains('sle-range-handle')) return picked.find((m) => moduleMembers(m)) || null
    return pickedRangeAt(picked, p)
  }
  // 왼쪽 칸 「서식」 — 붓 단추 눌림·잠금, 붙이기 단추, 붙일 것 체크, 담은 서식 한 줄. 상태 줄과 함께 고친다.
  function syncFormatPanel() {
    const clip = S.formatClip
    setAttr(paintButton, 'aria-pressed', String(Boolean(S.paint)))
    paintButton.classList.toggle('is-sticky', Boolean(S.paint && S.paint.sticky))
    svg.classList.toggle('is-painting', Boolean(S.paint))
    paintPaste.disabled = !clip || !selectedItems().some((m) => onCanvas(m) && formatOrigin(m) !== clip.origin)
    const parts = formatParts()
    for (const box of paintParts) box.checked = parts[box.dataset.part] !== false
    setText(paintNow, clip ? `담은 서식 — ${formatWords(clip.fmt)}` : '담은 서식 없음')
  }
  // 붓 단추 — 한 번 누르면(키보드 Enter·Space 포함) 담고 들기 / 든 붓 내리기, 두 번 누르면 잠금(엑셀처럼). 두 번 누름의 첫 누름이
  // 이미 붓을 들었으면 그 붓을 잠근다.
  paintButton.onclick = (event) => {
    if (event.detail >= 2) {
      const clip = S.paint ? S.paint.clip : brushClip()
      if (clip) setBrush({ clip, sticky: true })
      return
    }
    if (S.paint) { setBrush(null); return }
    const clip = brushClip()
    if (clip) setBrush({ clip, sticky: false })
  }
  paintPaste.onclick = () => pasteFormat()
  for (const box of paintParts) {
    box.onchange = () => {
      formatParts()[box.dataset.part] = box.checked
      storeFormatParts()
      updateStatus()
    }
  }

  // 방향키·숫자 칸의 X·Y 는 고른 것 전부를 함께 옮긴다. 호기·요소는 모양 그대로, 모듈 묶음은 범위를 옮겨 바둑판으로 다시
  // 놓는다(옛 묶음은 이때 바둑판이 된다 — 벽에 막혀 이동량이 0 이면 다시 놓지 않는다). 되돌리기 한 번에 모두 돌아온다.
  function moveItems(list, dx, dy) {
    const plan = movePlan(list)
    if (!plan.items.length) return
    const entries = plan.items.map((m) => ({ id: m.id, before: snapshot(m) }))
    const shift = clampShift(plan.box, dx, dy)
    for (const m of plan.loose) {
      m.x = roundTo(m.x + shift.dx)
      m.y = roundTo(m.y + shift.dy)
    }
    for (const g of plan.groups) relayGroup(g, { ...g.range, x: roundTo(g.range.x + shift.dx), y: roundTo(g.range.y + shift.dy) })
    const moved = entries.filter((e) => !sameSpot(e.before, itemOf(e.id)))
    if (!moved.length) { syncInspector(); return }
    commit(moved)
    redraw(plan.items)
    updateStatus()
  }

  // 크기는 고른 것 하나하나에 적용한다 — 호기·요소는 그 하나, 모듈 묶음은 범위를 바꿔 바둑판으로 다시 놓는다(범위가 그대로면
  // 다시 놓지 않는다). 폭은 오른쪽으로, 높이는 위로 자란다.
  function setSizes(list, patchOf) {
    const { entries, touched } = sizeEntries(list, patchOf)
    if (!entries.length) { syncInspector(); return }
    commit(entries)
    redraw(touched)
    updateStatus()
  }
  // `setSizes` 의 크기 바꾸기 — 바꾸기만 하고 기록하지 않는다. 바뀐 것의 처음 값({id, before})과 다시 그릴 것을 돌려준다(서식
  // 붙여넣기가 다른 칸 바꿈과 함께 한 기록으로 모은다).
  function sizeEntries(list, patchOf) {
    const entries = []
    const touched = []
    const done = new Set()
    for (const item of list) {
      const mods = moduleMembers(item)
      if (mods) {
        const key = groupKeyOf(item)
        const range = done.has(key) ? null : groupRange(mods)
        done.add(key)
        if (!range) continue
        const befores = mods.map((m) => ({ id: m.id, before: snapshot(m) }))
        if (!relayGroup({ mods, range, slots: groupSlots(mods) }, fitRange({ ...range, ...patchOf(range) }, mods.length))) continue
        for (const e of befores) {
          const m = itemOf(e.id)
          if (sameSpot(e.before, m)) continue
          m.sizeGuessed = false
          entries.push(e)
        }
        touched.push(...mods)
        continue
      }
      const before = snapshot(item)
      Object.assign(item, patchOf(item))
      fit(item)
      // 도형은 두께 · 둥글기 · 머리 길이를 지킨다(손잡이 끌기와 같다 — `sizedLook`).
      if (item.kind === 'shape') item.look = sizedLook(before, item)
      if (!sameGeometry(item, before)) {
        item.sizeGuessed = false
        entries.push({ id: item.id, before })
        touched.push(item)
      }
    }
    return { entries, touched }
  }

  // 「범위에 맞춰 n등분」 — 바둑판이 아닌 옛 묶음을 지금 바깥 상자 안에 다시 놓는다(옮기거나 키울 때와 같다).
  function retileModules(item) {
    const mods = moduleMembers(item)
    const range = mods ? groupRange(mods) : null
    if (!range) return
    const entries = mods.map((m) => ({ id: m.id, before: snapshot(m) }))
    layModules(mods, range)
    const moved = entries.filter((e) => !sameSpot(e.before, itemOf(e.id)))
    if (!moved.length) { updateStatus(); return }
    commit(moved)
    redraw(mods)
    updateStatus()
  }

  function setMarkProps(item, patch) {
    const before = snapshot(item)
    Object.assign(item, patch)
    fit(item)
    pushUndo([{ op: 'set', id: item.id, before }])
    position(S.groups.get(item.id), item)
    drawSelectionBox()
    markOverlaps()
    updateStatus()
  }

  // 가운데를 축으로 90° 돌린다(상자 폭·높이가 바뀐다).
  function rotateMark(item) {
    if (item.h > W() || item.w > H()) {
      S.note = `돌리면 ${item.h}×${withJosa(item.w, '이')} 되어 캔버스 ${W()}×${withJosa(H(), '을')} 넘어 돌리지 않았습니다`
      updateStatus()
      return
    }
    const cx = item.x + item.w / 2
    const cy = item.y + item.h / 2
    setMarkProps(item, { rot: ((item.rot || 0) + 90) % 360, w: item.h, h: item.w, x: cx - item.h / 2, y: cy - item.w / 2 })
  }

  // 모듈 묶음이 이 층 도면에서 통째로 빠지면(빼기·Delete·다른 층 보내기) 그 묶음의 숨은 모듈을 처음(편집기에 실린) 자리로
  // 되돌린다 — 묶음을 옮기지 않고 바로 뺀 것과 같다. 숨은 모듈은 빼면 이 층 제자리에 남고, 보내면 파이썬이 층을 맞추며 X·Y 를
  // 비운다(`_harmonize_groups`). 따라 옮겨진 자리에 두면 적용값 `ghosts` 로 가서 파이썬이 「숨은 모듈만 옮겨 왔습니다」로
  // 적용 전체를 거부한다. 돌려주는 기록(set)은 빼기·보내기 기록에 함께 담는다 — 되돌리기 한 번에 같이 돌아온다.
  function restoreGhosts(units) {
    const keys = new Set(units.filter((m) => isUnit(m) && m.group).map(groupKeyOf))
    if (!keys.size) return []
    const standing = new Set([...S.items.values()].filter((m) => isUnit(m) && m.group && onCanvas(m)).map(groupKeyOf))
    const ops = []
    for (const g of S.ghosts.values()) {
      if (!keys.has(g.group) || standing.has(g.group)) continue
      const o = S.original.get(g.id)
      if (!o || sameGeometry(o, g)) continue
      ops.push({ op: 'set', id: g.id, before: snapshot(g) })
      Object.assign(g, { x: o.x, y: o.y, w: o.w, h: o.h })
    }
    return ops
  }

  // 빼기·지우기: 호기는 트레이로(크기는 남는다), 도면 요소와 방금 넣은 호기는 지운다. 한 번에 되돌린다.
  function removeItems(list) {
    const fresh = list.filter((m) => isUnit(m) && m.created)
    const units = expanded(list.filter((m) => isUnit(m) && !m.created))
    const marks = list.filter(isMark)
    const ops = []
    for (const m of units) {
      ops.push({ op: 'set', id: m.id, before: snapshot(m) })
      m.placed = false
      if (m.sizeGuessed) {
        m.w = NaN
        m.h = NaN
        m.sizeGuessed = false
        m.sizeFrom = ''
      }
    }
    ops.push(...restoreGhosts(units))
    for (const m of [...marks, ...fresh]) {
      // 지운 자리(그때 S.items 차례의 칸 — 그리는 차례 · 저장 차례)를 쥔다. 되돌리면 그 자리에 다시 선다(`restoreItem`).
      ops.push({ op: 'delete', item: { ...m }, at: [...S.items.keys()].indexOf(m.id) })
      S.items.delete(m.id)
    }
    if (!ops.length) return
    pushUndo(ops)
    clearSelection()
    renderItems()
    updateStatus()
  }

  // 다른 층으로 보낸다. 묶음은 함께 간다(모듈 행은 동·층이 같아야 한다). 놓여 있던 호기는 같은 좌표·크기로
  // 그 층에 서고(파이썬이 그 층 영역 안으로 맞춘다), 미배치였던 호기는 그 층 트레이로 간다. 숨은 모듈은 처음 자리로
  // 돌아가고(`restoreGhosts`) 층은 파이썬이 묶음째 맞춘다.
  function sendItems(list, floor) {
    if (!floor || floor === FLOOR || !OTHER_FLOORS.includes(floor)) return
    const targets = new Map()
    for (const item of list.filter(isUnit)) for (const m of members(item)) if (!m.moveTo) targets.set(m.id, m)
    if (!targets.size) return
    const sent = [...targets.values()]
    const ops = sent.map((m) => ({ op: 'set', id: m.id, before: snapshot(m) }))
    for (const m of sent) m.moveTo = floor
    pushUndo([...ops, ...restoreGhosts(sent)])
    clearSelection()
    renderItems()
    updateStatus()
  }

  // ---------------------------------------------------------------- 이름 바꾸기
  // 표시 별칭이 아니라 설비 마스터의 설비명을 바꾼다(2026-10-08 사용자 결정). 모듈 묶음(Main 설비가 자기 설비명이
  // 아닌 호기)은 묶음 이름(Main 설비)을 바꾼다 — 모듈 행 하나의 설비명은 설비 마스터에서 고친다. 자기 설비명을 Main
  // 설비로 적은 한 행짜리 묶음은 설비명을 바꾸고 Main 설비가 따라간다. 적용 전까지는 이 편집기 안에만 있고 파이썬이
  // 적용 때 다시 검사한다(겹침 규칙이 같다).
  const renameTarget = (item) => {
    const bundle = Boolean(item.group && item.group !== item.label)
    return { bundle, name: bundle ? item.group : item.label }
  }
  // 이름 비교 열쇠 — 대소문자·앞뒤 공백만 다른 두 이름은 같은 이름이다(파이썬 `match_key`).
  const nameKey = (value) => String(value ?? '').trim().toLowerCase()
  // 설비명 글자 다듬기(호기 추가 폼과 같다): 제어 문자·특수 공백은 보통 공백으로, 겹친 공백은 하나로, 40자까지.
  const cleanName = (value) => String(value ?? '')
    .replace(/[\u0000-\u001f\u007f-\u009f\u00a0\u1680\u2000-\u200f\u2028-\u202f\u205f\u3000\ufeff]/g, ' ')
    .replace(/ {2,}/g, ' ')
    .trim()
    .slice(0, 40)
  // 이 이름을 이미 쓰는 것. 설비 마스터 전체(다른 층·미배치 포함)의 설비명·Main 설비에서, 이 편집기 호기·묶음은
  // 지금(바꾼) 이름으로 본다. 자기 자신(묶음이면 그 묶음 이름)은 빼고, 새로 넣은 호기는 이미 있던 이름 전체를 피한다.
  function nameClash(name, item, bundle) {
    const key = nameKey(name)
    const inside = new Set()
    for (const m of S.items.values()) {
      if (!isUnit(m)) continue
      const o = S.original.get(m.id)
      if (!o) continue
      inside.add(o.label)
      if (o.group) inside.add(o.group)
    }
    for (const other of EXISTING_IDS) {
      if ((item.created || !inside.has(other)) && nameKey(other) === key) return other
    }
    // 묶음 이름은 자기 모듈 행의 설비명과도 겹칠 수 없다. 호기 이름은 자기 이름(과 따라가는 자기 묶음)만 뺀다.
    const ownGroup = bundle || item.group === item.label ? item.group : null
    for (const m of S.items.values()) {
      if (!isUnit(m)) continue
      if ((bundle || m !== item) && nameKey(m.label) === key) return m.label
      if (m.group && m.group !== ownGroup && nameKey(m.group) === key) return m.group
    }
    return null
  }
  function renameUnit(item, raw) {
    const target = renameTarget(item)
    const name = cleanName(raw)
    if (!name || name === target.name) {
      S.note = name ? '' : '이름은 비울 수 없습니다'
      unitLabel.value = target.name
      updateStatus()
      return
    }
    const clash = nameClash(name, item, target.bundle)
    if (clash) {
      // 문구는 짧게 둔다(이 칸이 길어지면 칸 줄이 접혀 도면이 내려간다). 대소문자 규칙은 이름 칸 풍선이 말한다.
      S.note = `이름 ${name}: 이미 쓰는 이름(${clash})이라 바꾸지 않았습니다`
      unitLabel.value = target.name
      updateStatus()
      return
    }
    const list = target.bundle ? [...S.items.values()].filter((m) => isUnit(m) && m.group === item.group) : [item]
    pushUndo(list.map((m) => ({ op: 'set', id: m.id, before: snapshot(m) })))
    for (const m of list) {
      if (target.bundle) {
        m.group = name
        continue
      }
      // 자기 설비명을 Main 설비로 적은 한 행짜리 묶음은 Main 설비도 따라간다.
      if (m.group && m.group === m.label) m.group = name
      m.label = name
    }
    S.note = ''
    // 고르는 것을 바꾸는 중의 확정(`commitTyping`)이면 글자만 고친다 — 목록을 다시 만들면 방금 누른 칩·상자가 사라져
    // 그 누르기가 끊긴다. 서랍 차례는 다음 다시 그리기 때 맞춰진다.
    if (S.committing) repaint()
    else renderItems()
    updateStatus()
  }

  // S.items 의 차례(그리는 차례 = 요소 저장 차례)를 ids 대로 다시 세운다. ids 에 없는 것은 제 차례대로 뒤에 붙고, 없는 id 는
  // 건너뛴다.
  function setItemOrder(ids) {
    const next = new Map()
    for (const id of ids) if (S.items.has(id) && !next.has(id)) next.set(id, S.items.get(id))
    for (const [id, item] of S.items) if (!next.has(id)) next.set(id, item)
    S.items = next
  }
  // 지운 것을 지운 자리(`at`)에 되살린다 — 끝(맨 위)으로 가지 않는다. 자리를 모르면(옛 기록) 끝이다.
  function restoreItem(item, at) {
    const ids = [...S.items.keys()]
    ids.splice(Number.isInteger(at) && at >= 0 ? Math.min(at, ids.length) : ids.length, 0, item.id)
    S.items.set(item.id, item)
    setItemOrder(ids)
  }

  function undo() {
    const last = S.undo.pop()
    if (!last) return
    let sheetEdited = false
    if (last.kind === 'canvas') {
      S.canvas = { ...last.before }
      S.note = ''
      drawStatic()
    } else {
      let applied = 0
      for (const op of [...last.ops].reverse()) {
        if (op.op === 'set') {
          // 추가를 취소해 사라진 것의 기록은 건너뛴다. 숨은 모듈도 같은 기록으로 돌아온다.
          const item = itemOf(op.id)
          if (!item) continue
          Object.assign(item, op.before)
          applied += 1
        } else if (op.op === 'create') {
          if (S.items.delete(op.id)) applied += 1
        } else if (op.op === 'delete') {
          restoreItem({ ...op.item }, op.at)
          applied += 1
        } else if (op.op === 'order') {
          setItemOrder(op.before)
          // 올림도 함께 되돌린다(겹을 넘은 영역·도형 — 옛 기록에는 없다).
          if (Array.isArray(op.raised)) setRaised(op.raised)
          applied += 1
        } else if (op.op === 'groupLabel') {
          if (op.before === null) S.groupLabels.delete(op.key)
          else S.groupLabels.set(op.key, op.before)
          applied += 1
        } else if (op.op === 'cell') {
          // 「호기 정보」 창 칸 — 앞의 글로(없었으면 원래 글로) 돌린다.
          S.sheetCells = sheetEditRestore(sheetEditCells(), op.key, op.before)
          S.sheetEditRev = (S.sheetEditRev || 0) + 1
          sheetEdited = true
          applied += 1
        }
      }
      if (!applied) { undo(); return }
    }
    pruneSelection()
    renderItems()
    updateStatus()
    // 되돌린 창 칸도 곧바로 다시 판정받는다(빨강이 풀리거나 남는다 — 단추 op 는 묶지 않는다).
    if (sheetEdited) sheetEditSend(true)
  }

  // 노란 손잡이 index 를 화면 점 p({x, top})에 끌었을 때 도형 item 의 새 모양 값 — 같은 값이면 null.
  function adjustedLook(item, index, p) {
    const rot = item.rot || 0
    const lw = rot % 180 ? item.h : item.w
    const lh = rot % 180 ? item.w : item.h
    const flip = lookValue(item.look, 'shape', 'flip') === true
    const local = unplaceLocal(p.x - (item.x + item.w / 2), p.top - (svgTop(item) + item.h / 2), lw, lh, rot, flip)
    const preset = shapeOf(item.look)
    const value = handleValue(preset, index, local.x, local.y, lw, lh)
    if (value === null) return null
    const adj = shapeAdj(item.look).slice()
    adj[index] = value
    const next = cleanLook({ ...(item.look || {}), adj }, 'shape')
    return lookText(next) === lookText(item.look) ? null : next
  }

  // 도형(또는 그 처음 상태) box 의 제자리 상자 [lw, lh] — 90°·270° 돌린 것은 폭·높이가 바뀐다.
  function shapeBox(box) {
    return (box.rot || 0) % 180 ? [box.h, box.w] : [box.w, box.h]
  }
  // 비율 없이 크기를 바꾼 도형 item 의 모양 값 — 처음 상태 before(크기·돌림·모양 값)에서 그린 두께 · 둥글기 · 머리 길이를 지킨
  // 것(`resizedAdj`). 짧은 변이 그대로이거나 바뀐 값이 없으면 before.look 그대로다. 손잡이 끌기 · 폭·높이 칸 · Ctrl+방향키 ·
  // 서식 붙이기의 크기가 쓰고, Shift 비율 유지는 쓰지 않는다(모두 같은 배율이라 비율 값 그대로가 맞는 그림이다).
  function sizedLook(before, item) {
    const [lw0, lh0] = shapeBox(before)
    const [lw1, lh1] = shapeBox(item)
    const adj = shapeAdj(before.look)
    const next = resizedAdj(shapeOf(before.look), adj, lw0, lh0, lw1, lh1)
    if (next === adj || next.every((value, k) => value === adj[k])) return before.look
    return cleanLook({ ...(before.look || {}), adj: next }, 'shape')
  }

  function cancelDrag() {
    const drag = S.drag
    if (!drag) return
    S.drag = null
    clearGuides()
    svg.classList.remove('is-panning')
    if (drag.mode === 'pan') return
    if (drag.mode === 'marquee') {
      S.selection = new Set(drag.before)
      S.selected = drag.beforePrimary
      markSelection()
      updateStatus()
      return
    }
    for (const [id, before] of drag.befores) Object.assign(itemOf(id), before)
    drawer.classList.remove('is-drop-target')
    redraw([...drag.befores.keys()].map(itemOf))
    clearDragOverlap()
    restackMarks([...drag.befores.keys()])
    updateStatus()
  }

  // 끄는 동안 맨 위에 붙였던 호기 · 도면 요소(누를 때 제 층 맨 뒤로 `append`)를 손을 뗀 뒤 제 차례 자리로 되돌린다 — 그리는
  // 차례가 S.items 차례(호기 차례 · 요소 저장 차례)와 같아야 눌러 고르기만 한 영역이 맨 위로 튀지 않고, 끈 호기가 다음 다시
  // 그리기까지 맨 위에 남지 않으며(설비 `0034` — 호기끼리 차례가 저장된다), 순서 단추가 보이는 대로 움직인다. 뒤 차례부터 놓아
  // 앞 것이 놓일 자리가 이미 맞다.
  function restackMarks(ids) {
    const keys = [...S.items.keys()]
    const rank = new Map(keys.map((id, k) => [id, k]))
    const moved = ids.filter((id) => {
      const m = S.items.get(id)
      return Boolean(m && S.groups.get(id)?.parentNode)
    }).sort((a, b) => rank.get(b) - rank.get(a))
    for (const id of moved) {
      const group = S.groups.get(id)
      let next = null
      for (let k = rank.get(id) + 1; k < keys.length && !next; k += 1) {
        const other = S.groups.get(keys[k])
        if (other && other.parentNode === group.parentNode) next = other
      }
      group.parentNode.insertBefore(group, next)
    }
  }

  // 오른쪽·왼쪽·위·아래 변 가운데 움직이는 것만 옮긴다. 반대쪽 변은 그대로다. 폭·높이는 minW·minH 아래로 줄지 않는다.
  function resizedBox(b, dir, dx, dTop, minW, minH) {
    let left = b.x
    let right = b.x + b.w
    let bottom = b.y
    let top = b.y + b.h
    if (dir.includes('e')) right = clamp(right + dx, left + minW, W())
    if (dir.includes('w')) left = clamp(left + dx, 0, right - minW)
    if (dir.includes('n')) top = clamp(top - dTop, bottom + minH, H())
    if (dir.includes('s')) bottom = clamp(bottom - dTop, 0, top - minH)
    const x = roundTo(left)
    const y = roundTo(bottom)
    return { x, y, w: roundTo(Math.min(roundTo(right), floorTo(W())) - x), h: roundTo(Math.min(roundTo(top), floorTo(H())) - y) }
  }
  function resizeTo(item, b, dir, dx, dTop) {
    // 발자국은 걷는 축이 FOOT_MIN_LENGTH 아래로 줄지 않는다(끝 손잡이 둘만 선다 — 띠는 그대로).
    const foot = item.kind === 'footprints'
    const turned = Boolean((item.rot || 0) % 180)
    Object.assign(item, resizedBox(b, dir, dx, dTop, foot && !turned ? FOOT_MIN_LENGTH : minSize(), foot && turned ? FOOT_MIN_LENGTH : minSize()))
    item.sizeGuessed = false
  }

  // 호기의 색 기준 면·글자와 경계 날짜(파이썬 `boundary_payload`). 같은 epoch 회차에도 이것만은 새로 받아 칠한다 —
  // 체크·색 기준·기준일만 바뀐 회차는 epoch 가 그대로라 배율·편집을 지킨 채 색·테만 바뀐다. 이름에 `group`(Main 설비
  // 묶음)·`arrived`(다른 층에서 옴)는 이미 쓰인다.
  // 설비지분(파이썬 기준일의 보유 지분 — 범례와 같은 칸, 일부 모듈만 반입한 Main 설비의 반입 전 모듈은 0) — 층 상세 보기
  // 요약의 「겹쳐 숨긴 반입 예정 n대」를 설비 대수로 센다. 0 이상의 수가 아니면 한 대.
  const shareOf = (value) => (typeof value === 'number' && Number.isFinite(value) && value >= 0 ? value : 1)
  const unitLook = (raw) => ({
    fill: hexOr(raw.fill), ink: hexOr(raw.ink), storage: Boolean(raw.storage), flag: Boolean(raw.flag),
    realFrom: dayOr(raw.realFrom), exitOn: dayOr(raw.exitOn), stopOn: dayOr(raw.stopOn),
    delays: spansOf(raw.delays), offline: spansOf(raw.offline), share: shareOf(raw.share),
    layer: SHORT_LAYERS.has(raw.layer) ? raw.layer : '', dim: raw.dim === true, live: liveOf(raw.live),
    arrivalPlan: dayOr(raw.arrivalPlan), arrivalDelayed: raw.arrivalDelayed === true,
  })
  const readUnit = (raw) => ({
    id: String(raw.id), kind: 'unit', label: String(raw.label ?? raw.id), stage: String(raw.stage || ''),
    group: raw.group ? String(raw.group) : null, x: num(raw.x), y: num(raw.y), w: num(raw.w), h: num(raw.h),
    isNew: Boolean(raw.isNew), arrived: Boolean(raw.arrived), floorless: Boolean(raw.floorless), moveTo: null, created: null,
    sizeGuessed: false, detail: String(raw.detail || ''), ...unitLook(raw),
  })
  const readMark = (raw) => ({
    id: String(raw.id), kind: String(raw.kind), label: String(raw.label || ''), stage: '', group: null,
    x: num(raw.x), y: num(raw.y), w: num(raw.w), h: num(raw.h), rot: Number(raw.rot) || 0,
    color: String(raw.color || ''), hatch: Boolean(raw.hatch), keepOut: Boolean(raw.keepOut),
    // 바깥 link 는 FAB 층 블록의 연결이다 — 문 · 반입구의 연결 층은 모양 값(look.link)에만 쥔다(파이썬이 펼쳐 싣는 바깥 칸은 읽지 않는다).
    link: String(raw.kind) === 'block' ? String(raw.link || '') : '', placed: true, moveTo: null, isNew: false, arrived: false,
    // 호기 위로 올린 영역·도형(설비 `0034` — 파이썬이 층 순서 표대로 단다). 복사본 · 새 요소는 처음 겹이다(`clipOf` 가 싣지 않는다).
    raised: !FAB && raw.raised === true && RAISABLE_KINDS.has(String(raw.kind)),
    fontSize: fontSizeOf(raw.fontSize), fontColor: String(raw.fontColor || ''),
    borderStyle: pickOr(raw.borderStyle, BORDER_STYLES), labelAlign: pickOr(raw.labelAlign, LABEL_ALIGNS),
    // 모양 값(동선·베이의 머리 크기·선·뒤집기, 도형의 프리셋·모양 조절·채우기·선)은 처음 값이 아닌 것만 쥔다. 베이 이름표는
    // 번호다(앞 B 를 뗀다). 도형의 채우기 색은 모르는 값이면 파랑이다.
    look: cleanLook(raw.look, String(raw.kind)),
    ...(String(raw.kind) === 'bay' ? { label: bayNumber(raw.label) } : {}),
    ...(String(raw.kind) === 'shape' ? { color: shapeFillOf(raw.color) } : {}),
  })

  function initFromData() {
    S.items = new Map()
    S.ghosts = new Map()
    S.original = new Map()
    S.originalMarkIds = new Set()
    S.originalUnitIds = new Set()
    S.originalRaised = new Set()
    S.passthrough = []
    // 호기는 받은 차례(파이썬이 층 순서 표로 줄 세운 것 — 아래 → 위)대로 넣는다.
    for (const raw of data.items || []) {
      const item = readUnit(raw)
      item.placed = Boolean(raw.placed) && [item.x, item.y, item.w, item.h].every(Number.isFinite)
      S.items.set(item.id, item)
      S.original.set(item.id, snapshot(item))
      S.originalUnitIds.add(item.id)
    }
    // 숨은 모듈(파이썬 `EditorInputs.ghosts`) — 그리지 않고 묶음 바둑판의 칸만 차지한다. 처음 값은 S.original 에 둔다
    // (`ghostChanges` 가 견준다).
    for (const raw of data.ghosts || []) {
      const ghost = {
        id: String(raw.id), kind: 'unit', ghost: true, label: String(raw.id), group: raw.group ? String(raw.group) : null,
        x: num(raw.x), y: num(raw.y), w: num(raw.w), h: num(raw.h), placed: true, moveTo: null, sizeGuessed: false,
      }
      if (!ghost.group || S.items.has(ghost.id) || ![ghost.x, ghost.y, ghost.w, ghost.h].every(Number.isFinite)) continue
      S.ghosts.set(ghost.id, ghost)
      S.original.set(ghost.id, snapshot(ghost))
    }
    // Main 설비명 위치(처음 받은 Main 설비 이름 → 가운데·위·아래). 없는 묶음은 그 모양의 처음 위치다(`groupLabelDefault`).
    S.groupLabels = new Map()
    for (const [name, position] of Object.entries(data.groupLabels || {})) {
      if (GROUP_LABEL_POSITIONS.includes(position)) S.groupLabels.set(String(name), position)
    }
    S.originalGroupLabels = new Map(S.groupLabels)
    for (const raw of data.marks || []) {
      const mark = readMark(raw)
      if (!drawable(mark.kind) || ![mark.x, mark.y, mark.w, mark.h].every(Number.isFinite)) {
        S.passthrough.push(raw)
        continue
      }
      S.items.set(mark.id, mark)
      S.original.set(mark.id, snapshot(mark))
      S.originalMarkIds.add(mark.id)
      if (mark.raised) S.originalRaised.add(mark.id)
    }
  }

  // 같은 epoch 회차의 기준일. 파이썬이 쥔 날(`incoming`)이 지난 회차와 같으면 브라우저가 칠한 날을 그대로 둔다 — 끄는
  // 중이거나, 보낸 날이 아직 돌아오지 않았거나, 다른 위젯이 돌린 회차다. 보낸 날이 돌아온 것이면 맞았다고 보고, 그 밖에
  // 파이썬이 따로 바꾼 날이면(범위 끝 맞춤 등) 따른다. 페이더가 없는 화면(편집·FAB)은 늘 받은 날이다. 칠한 날이
  // 바뀌었으면 그 앞의 날(앞의 날이 없었으면 '*'), 아니면 ''.
  function adoptAsOf(incoming) {
    const previous = S.asOf
    if (!FADER) {
      S.asOf = incoming
      S.dataAsOf = incoming
      return previous !== incoming ? previous || '*' : ''
    }
    if (incoming === S.dataAsOf) return ''
    S.dataAsOf = incoming
    if (S.sent.has(incoming)) {
      if (incoming === S.lastSent) S.sent.clear()
      return ''
    }
    if (S.faderBusy || S.commitTimer) return ''
    S.asOf = incoming
    S.faderTarget = incoming
    return previous !== incoming ? previous || '*' : ''
  }

  // ------------------------------------------------------------- 회차마다
  if (S.epoch !== data.epoch) {
    S.epoch = data.epoch
    S.undo = []
    // 「호기 정보」 창에서 고친 칸은 그 도면의 것이다 — 받아들인 적용 뒤 · 다른 층의 새 도면에서 비운다.
    resetSheetEdit()
    clearSelection()
    S.drag = null
    stopAttract()
    S.note = ''
    // 복사·붙여넣기 알림은 그 도면의 것이다 — 적용 뒤·다른 층의 새 도면까지 상태 줄에 남기지 않는다.
    S.flash = ''
    // 편집기가 다시 서면 든 서식 붓을 내린다(담은 서식은 남는다).
    S.paint = null
    // 새 epoch(층 이동·저장본·요소·그리는 호기가 바뀜)에서는 data 의 기준일을 그대로 쓴다.
    S.asOf = AS_OF
    S.dataAsOf = AS_OF
    S.faderTarget = AS_OF
    S.sent = new Set()
    S.lastSent = ''
    S.faderBusy = false
    if (S.commitTimer) clearTimeout(S.commitTimer)
    S.commitTimer = 0
    const cw = clamp(roundTo(Number(data.canvas?.width) || 100), MIN_EXTENT, MAX_EXTENT)
    const ch = clamp(roundTo(Number(data.canvas?.height) || 60), MIN_EXTENT, MAX_EXTENT)
    S.canvas = { w: cw, h: ch }
    S.originalCanvas = { w: cw, h: ch }
    // 층이 바뀌면 전체 보기로. 같은 층의 다시 맞춤(적용 뒤)은 보던 배율을 지킨다.
    if (String(S.viewFloor) !== FLOOR) S.view = { z: 1, x: 0, top: 0 }
    S.viewFloor = FLOOR
    initFromData()
    drawStatic()
    renderItems()
    // 새로 선 도면은 파이썬이 쥔 고른 호기(`data.picked`)를 다시 고른다(아래 `syncPick`).
    S.pickData = undefined
  } else {
    // 같은 epoch: 기하는 브라우저가 쥔 것을 지키고, 단계·라벨·면·경계 날짜처럼 보기만 바뀐 것은 합친다. 받은 값이
    // 쥔 값과 같은 호기는 건드리지 않는다 — 페이더를 놓은 뒤 돌아온 회차처럼 기준일도 호기 값도 그대로면 아무것도
    // 다시 칠하지 않는다(1,289대 전체 다시 칠하기 `repaint` 는 70~100ms). 적용하지 않은 이름 바꿈은 브라우저가 쥔
    // 편집이다 — 다른 위젯을 건드린 회차가 그것을 옛 이름으로 되돌리지 않게 둔다.
    let previous = adoptAsOf(AS_OF)
    // 「필요 단축」 을 켜고 끈 회차는 모든 호기의 지연·보관 면이 바뀐다(결정 D12) — 다 다시 본다(바뀐 상자만 칠한다).
    if (VIEW && !FAB && S.lastPinned !== undefined && S.lastPinned !== ASOF_PINNED) previous = '*'
    const touched = []
    for (const raw of data.items || []) {
      const item = S.items.get(String(raw.id))
      if (!item) continue
      const next = { stage: String(raw.stage || ''), detail: String(raw.detail || ''), ...unitLook(raw) }
      next.label = isRenamed(item) ? item.label : String(raw.label ?? raw.id)
      if (sameLook(item, next)) continue
      Object.assign(item, next)
      touched.push(item)
    }
    // 도면 요소는 적어(층마다 수십 개) 늘 다시 그린다 — 영역 색(테마)·층 블록 대수(`linkStats`)가 data 로 온다.
    if (VIEW && !FAB) {
      refreshUnits(touched, previous)
      redrawMarks()
    } else if (touched.length || previous) repaint()
    else redrawMarks()
  }
  showSummary()
  // 견주기는 epoch 밖이다 — 토글을 켜고 끄거나 기준일·필터만 바뀐 회차에도 다시 마운트하지 않고 이 층만 다시 그린다.
  drawCompare()
  drawImprove()
  S.lastPinned = ASOF_PINNED
  // 「반입 일정」 토글(epoch 밖)이 같은 epoch 회차에 바뀌면 묶음 날짜 자리를 다시 정하고(`drawGroupNames`) 모든 호기의 이름 · 날짜
  // 줄을 다시 맞춘다. 새 epoch 는 처음 그리기가 맞춘다.
  if (VIEW && !FAB && S.lastArrival !== undefined && S.lastArrival !== ARRIVAL_ON) {
    drawGroupNames()
    for (const [id, group] of S.groups) {
      const item = S.items.get(id)
      if (item && isUnit(item)) syncArrival(group, item)
    }
  }
  S.lastArrival = ARRIVAL_ON
  // 배지만 바뀐 회차(목표를 바꿔 일수 글만 바뀜·임박 날수만 바뀜)는 호기 값이 그대로라 위 길이 다시 그리지 않는다 — 배지
  // 지문으로 가른다(팔레트와 같은 꼴).
  const badgeKey = ASOF_PINNED ? JSON.stringify(SHORT_BADGES) : ''
  if (S.badgeKey !== badgeKey) {
    S.badgeKey = badgeKey
    drawShortBadges()
  }

  // ------------------------------------------------------------- 필요 단축 칸에 고른 호기(층 상세 보기)
  // 층 상세 보기에서 호기를 누르면(끌지 않고) 그 호기를 `pick` 으로 알린다(2026-10-23 사용자 요청 3). 받는 쪽 파이썬
  // `on_pick_change` 콜백이 필요 단축 칸의 누른 호기 상세를 세운다 — 블록 열기(`navigate`)와 같은 꼴이고 epoch 가 다른 옛 값은
  // 버린다. 호기가 아닌 것(도면 요소)을 누르거나 빈 곳을 누르거나 Esc 로 풀면 고른 호기가 없다는 값(id null)을 보낸다. 같은 값은
  // 다시 보내지 않는다. 필요 단축 칸의 표에서 파이썬이 고르면 `data.picked` 로 도면의 고르기도 따라간다. 보내는 것은 그 보기를 켠
  // 동안뿐이다(`data.pickToServer` — 사양 D11, 누를 때마다 앱 전체가 돌지 않게. 고른 호기의 칸은 「호기 정보」 창이 브라우저 안에서
  // 보인다). 배치 편집기와 FAB 는 보내지 않는다.
  const PICKS = VIEW && !FAB && data.pickToServer !== false
  function notePick() {
    if (!PICKS) return
    const item = S.selected ? S.items.get(S.selected) : null
    const id = item && isUnit(item) ? item.id : null
    if (id === S.pickSent) return
    S.pickSent = id
    setTriggerValue('pick', { epoch: S.epoch, id })
  }
  // 파이썬이 쥔 고른 호기가 지난 회차와 다르면(누른 회차·필요 단축 칸의 표·새로 선 도면) 도면의 고르기를 그것에 맞춘다. 보내지
  // 않는 동안은 파이썬 값을 잊는다(파이썬도 그 동안 풀어 둔다) — 다시 보내기 시작한 회차에 브라우저가 이미 호기를 골라 두었으면
  // 그 호기를 한 번 보낸다(그린 뒤에 — 받은 data 로 불린 함수 안에서는 보내지 않는다).
  function syncPick() {
    if (!PICKS) {
      S.pickData = undefined
      S.pickSent = null
      return
    }
    const picked = typeof data.picked === 'string' && data.picked ? data.picked : null
    if (picked === S.pickData) return
    const resumed = S.pickData === undefined
    S.pickData = picked
    S.pickSent = picked
    if (picked && S.items.has(picked)) {
      // 이미 고른 것 안의 호기(보낸 값이 돌아온 회차 — 여러 대를 고른 채)면 고르기를 그대로 두고 기준(마지막으로 누른 것)만 맞춘다.
      if (!S.selection.has(picked)) select(picked)
      else if (S.selected !== picked) { S.selected = picked; markSelection(); updateStatus() }
    } else if (!picked && S.selected && isUnit(S.items.get(S.selected) || {})) {
      if (resumed) (typeof queueMicrotask === 'function' ? queueMicrotask : setTimeout)(notePick)
      else select(null)
    }
  }
  syncPick()

  // ------------------------------------------------------------- 끌기(속성 대입이라 겹쳐 쌓이지 않는다)
  svg.onmousedown = (event) => { if (event.button === 1) event.preventDefault() }
  // 고른 것 가운데 도면 점 p(화면 좌표 {x, top})를 범위 안에 품은 모듈 묶음(그 고른 호기 — 없으면 null).
  function pickedRangeAt(picked, p) {
    const y = H() - p.top
    return picked.find((item) => {
      const mods = moduleMembers(item)
      const range = mods && groupRange(mods)
      return Boolean(range) && p.x >= range.x && p.x <= range.x + range.w && y >= range.y && y <= range.y + range.h
    }) || null
  }
  svg.onpointerdown = (event) => {
    if (event.button !== 0 && event.button !== 1) return
    const p = toUser(event)
    if (!p) return
    event.preventDefault()
    // 도면에 초점을 옮기기 전에 적던 이름을 확정한다 — 그 사이 누른 호기의 상자가 다시 만들어지지 않게.
    commitTyping()
    svg.focus({ preventScroll: true })
    if (VIEW) {
      // 보기 전용: 끌면 화면 이동(확대했을 때), 끌지 않고 떼면 누른 호기를 고른다 — Ctrl · Shift(Mac ⌘)를 누른 채면 고른 것에
      // 더하거나 뺀다(배치 편집과 같은 손짓). 「필요 단축」 배지를 누르면 그 호기(묶음은 첫 모듈)를 누른 것과 같다.
      const badge = event.target.closest ? event.target.closest('.sle-short-badge') : null
      const target = badge || (event.target.closest ? event.target.closest('.sle-item') : null)
      S.drag = {
        mode: 'view', pointerId: event.pointerId, startClientX: event.clientX, startClientY: event.clientY,
        view: { ...S.view }, upp: unitsPerPx(), id: target ? (badge ? badge.dataset.pick : target.dataset.id) : null,
        moved: false, additive: event.shiftKey || event.ctrlKey || event.metaKey,
        imp: IMPROVE ? improveTargetOf(event.target) : null, at: p,
      }
      svg.setPointerCapture(event.pointerId)
      return
    }
    const start = { pointerId: event.pointerId, startX: p.x, startTop: p.top, startClientX: event.clientX, startClientY: event.clientY, moved: false }
    if (event.button === 1 || S.spaceDown) {
      // 화면 옮기기: 가운데 버튼 끌기, 또는 Space 를 누른 채 끌기.
      S.drag = { ...start, mode: 'pan', view: { ...S.view }, upp: unitsPerPx() }
      svg.classList.add('is-panning')
      svg.setPointerCapture(event.pointerId)
      return
    }
    if (S.paint) {
      // 서식 붓을 든 채 — 누른 호기·요소(손잡이·고른 묶음 범위 안 빈 칸도 그것)에 붙이고 끌지 않는다. 빈 곳은 사각형 고르기이고
      // 놓을 때 그 안 전부에 붙인다(`paintOnto`).
      const target = paintTargetAt(event.target, p)
      if (target) { paintOnto([target]); return }
      S.drag = { ...start, mode: 'marquee', paint: true, additive: false, before: new Set(S.selection), beforePrimary: S.selected, rect: null }
      svg.setPointerCapture(event.pointerId)
      return
    }
    const rangeDir =event.target.classList && event.target.classList.contains('sle-range-handle') ? event.target.dataset.dir : null
    const picked = selectedItems()
    if (rangeDir && picked.length === 1 && moduleMembers(picked[0])) {
      // 고른 모듈 묶음의 범위 테두리 손잡이 — 범위 크기를 바꾸면 안의 모듈이 바둑판으로 다시 선다.
      const plan = movePlan(picked)
      if (!plan.groups.length) return
      S.drag = {
        ...start, id: picked[0].id, mode: 'range', dir: rangeDir, loose: [], groups: plan.groups,
        ids: plan.items.map((m) => m.id), befores: new Map(plan.items.map((m) => [m.id, snapshot(m)])), box: plan.box,
        collapse: false,
      }
      svg.setPointerCapture(event.pointerId)
      return
    }
    // 맨 위 층에 다시 세운 손잡이(`proxyHandles`)는 그 요소의 손잡이다.
    const proxyFor = event.target.dataset ? event.target.dataset.for : undefined
    const group = proxyFor ? S.groups.get(proxyFor) || null : (event.target.closest ? event.target.closest('.sle-item') : null)
    const additive = event.shiftKey || event.ctrlKey || event.metaKey
    if (!group && !additive && pickedRangeAt(picked, p)) {
      // 고른 모듈 묶음의 범위 안 빈 칸(모듈 셋·다섯 묶음의 남는 칸, 숨은 모듈 칸)도 묶음이다 — 누르면 그 묶음을 끈다.
      const plan = movePlan(picked)
      S.drag = {
        ...start, id: S.selected, mode: 'move', dir: null, loose: plan.loose, groups: plan.groups, hasUnit: true,
        ids: plan.items.map((m) => m.id), befores: new Map(plan.items.map((m) => [m.id, snapshot(m)])), box: plan.box,
        collapse: false,
      }
      svg.setPointerCapture(event.pointerId)
      return
    }
    if (!group) {
      // 빈 곳을 끌면 사각형 안에 다 들어온 것을 고른다. Shift/Ctrl 이면 지금 고른 것에 더한다.
      S.drag = { ...start, mode: 'marquee', additive, before: new Set(S.selection), beforePrimary: S.selected, rect: null }
      svg.setPointerCapture(event.pointerId)
      return
    }
    const item = S.items.get(group.dataset.id)
    if (!item) return
    // 손잡이(크기·도형 모양 조절)는 고른 것 하나에만 서고, Shift 를 누른 채 잡아도 끈다 — 도형 모서리의 Shift 는 가로세로 비율
    // 유지다(엑셀처럼).
    const grip = event.target.classList && (event.target.classList.contains('sle-handle') || event.target.classList.contains('sle-adjust'))
    if (additive && !grip) {
      // Shift/Ctrl+클릭은 고른 것에 더하거나 뺀다(끌지 않는다).
      toggleSelected(item)
      return
    }
    const chosen = selectedItems()
    const inSelection = expanded(chosen).some((m) => m.id === item.id)
    const onlyThis = chosen.length === 1 && S.selected === item.id
    if (onlyThis && item.kind === 'shape' && event.target.classList.contains('sle-adjust')) {
      // 도형 하나를 고른 채 노란 손잡이를 잡았다 — 모양 조절 값을 끈다(놓을 때 바뀌었으면 되돌리기 한 번).
      // 잡은 자리와 손잡이 참 자리의 차이(grab)를 지켜 끈다 — 비켜 그린 손잡이·한가운데가 아닌 곳을 잡아도 값이 튀지 않는다.
      const tx = Number(event.target.dataset.tx)
      const ty = Number(event.target.dataset.ty)
      S.drag = {
        ...start, id: item.id, mode: 'adjust', index: Number(event.target.dataset.index) || 0, ids: [item.id],
        befores: new Map([[item.id, snapshot(item)]]), loose: [], groups: [], box: null, collapse: false,
        grab: { x: Number.isFinite(tx) ? tx - p.x : 0, top: Number.isFinite(ty) ? ty - p.top : 0 },
      }
      svg.setPointerCapture(event.pointerId)
      return
    }
    if (!inSelection) select(item.id)
    else if (S.selection.has(item.id)) { S.selected = item.id; markSelection(); updateStatus() }
    const dir = event.target.classList.contains('sle-handle') ? event.target.dataset.dir : null
    // 손잡이는 이미 하나만 고른 것에서만 듣는다 — 처음 누른 모서리가 크기를 바꾸지 않게. 모듈 상자의 크기는 고치지
    // 못한다(손잡이를 감추고, 눌려도 옮기기다 — 크기는 묶음 범위 테두리의 손잡이로).
    const mode = onlyThis && dir && !moduleMembers(item) ? 'resize' : 'move'
    // 옮기기는 고른 것 전부 — 모듈 묶음은 묶음째(범위를 옮겨 바둑판으로 다시 놓는다). 모듈 하나만 옮기는 길은 없다.
    const plan = mode === 'move' ? movePlan(selectedItems()) : { loose: [item], groups: [], items: [item], box: bbox([item]) }
    const list = plan.items
    // 끄는 것이 맨 위에 그려지도록 제 층(호기·영역·요소)의 맨 뒤로 옮긴다. 손을 떼면 제 차례로 돌아간다(`restackMarks`).
    for (const m of list) {
      const g = S.groups.get(m.id)
      if (g && g.parentNode) g.parentNode.append(g)
    }
    S.drag = {
      ...start, id: item.id, mode, dir, loose: plan.loose, groups: plan.groups, hasUnit: list.some((m) => isUnit(m) && !m.ghost),
      ids: list.map((m) => m.id), befores: new Map(list.map((m) => [m.id, snapshot(m)])), box: plan.box,
      // 여러 개를 고른 채 하나를 눌렀다 떼기만 하면 그 하나만 고른 상태로 좁힌다.
      collapse: inSelection && (S.selection.size > 1 || !S.selection.has(item.id)),
    }
    svg.setPointerCapture(event.pointerId)
  }
  svg.onpointermove = (event) => {
    // 붙여넣기 자리(마우스가 도면 위면 그 자리)로 마지막 포인터 자리를 기억한다 — 편집에서만.
    if (!VIEW) S.hover = toUser(event)
    const drag = S.drag
    if (!drag || event.pointerId !== drag.pointerId) return
    if (drag.mode === 'pan' || drag.mode === 'view') {
      const far = Math.hypot(event.clientX - drag.startClientX, event.clientY - drag.startClientY) >= DRAG_THRESHOLD_PX
      // 문턱을 넘은 끌기는 블록을 열지 않는다(전체 보기에서 화면이 움직이지 않아도).
      if (far) drag.travelled = true
      if (drag.mode === 'view' && S.view.z <= 1) return
      if (drag.mode === 'view' && !drag.moved && !far) return
      svg.classList.add('is-panning')
      S.view.x = drag.view.x - (event.clientX - drag.startClientX) * drag.upp
      S.view.top = drag.view.top - (event.clientY - drag.startClientY) * drag.upp
      applyView({ reposition: false })
      drag.moved = true
      return
    }
    if (event.buttons === 0) { svg.onpointerup(event); return }
    if (!drag.moved && Math.hypot(event.clientX - drag.startClientX, event.clientY - drag.startClientY) < DRAG_THRESHOLD_PX) return
    const p = toUser(event)
    if (!p) return
    if (drag.mode === 'marquee') {
      drag.moved = true
      const x0 = clamp(Math.min(drag.startX, p.x), 0, W())
      const x1 = clamp(Math.max(drag.startX, p.x), 0, W())
      const t0 = clamp(Math.min(drag.startTop, p.top), 0, H())
      const t1 = clamp(Math.max(drag.startTop, p.top), 0, H())
      drag.rect = { x0, x1, t0, t1 }
      // 화면 사각형을 데이터 좌표(Y 위로)로 바꿔, 사각형 안에 다 들어온 것만 고른다.
      const y0 = H() - t1
      const y1 = H() - t0
      const inside = [...S.items.values()]
        .filter((m) => onCanvas(m) && m.x >= x0 && m.x + m.w <= x1 && m.y >= y0 && m.y + m.h <= y1)
        .map((m) => m.id)
      // 모듈 묶음은 한 대만 남긴다(`onePerGroup`) — 묶음째 골라진다.
      S.selection = new Set(onePerGroup(drag.additive ? [...drag.before, ...inside] : inside))
      const last = inside.length ? inside[inside.length - 1] : (drag.additive ? drag.beforePrimary : null)
      S.selected = last && S.selection.has(last) ? last : ([...S.selection].pop() ?? null)
      markSelection()
      updateStatus()
      return
    }
    if (drag.mode === 'adjust') {
      // 노란 손잡이 끌기 — 포인터를 도형 제자리 좌표로 되돌려 그 손잡이의 값을 낸다(격자·정렬선에 붙이지 않는다).
      drag.moved = true
      const item = S.items.get(drag.id)
      const next = item ? adjustedLook(item, drag.index, { x: p.x + drag.grab.x, top: p.top + drag.grab.top }) : null
      if (next) {
        item.look = next
        position(S.groups.get(item.id), item)
        drawSelectionBox()
        syncInspector()
      }
      return
    }
    // 이동량은 격자에 맞추되, 정렬선에 닿는 축은 그 선에 붙인 이동량이 이긴다(Alt 를 누른 채면 붙이지 않는다).
    const aligned = alignDrag(drag, p.x - drag.startX, p.top - drag.startTop, event.altKey)
    // 같은 간격 붙임(React 판 켬 깃발 — views-35): 정렬선에 닿지 않은 축만 이웃 둘 사이 간격에 — 격자보다 먼저, Alt 면 붙지 않는다.
    if (EVEN_GAP && !event.altKey) evenGapDrag(aligned, drag, p.x - drag.startX, p.top - drag.startTop)
    const dx = aligned.dx ?? snapDelta(p.x - drag.startX)
    const dTop = aligned.dTop ?? snapDelta(p.top - drag.startTop)
    if (drag.mode === 'move') {
      // 도면의 호기를 오른쪽 미배치 칸(접힌 단추 포함) 위로 끌면 놓을 때 미배치로 돌아간다(2026-11-03 사용자 요청 — 미배치
      // 슬롯 이동성). 칸에 「여기 놓으면 미배치로」 테가 선다. 호기가 든 끌기만이다(도면 요소만이면 칸이 받지 않는다).
      const toTray = HAS_RIGHT && drag.hasUnit && insideRect(drawer.getBoundingClientRect(), event.clientX, event.clientY)
      if (toTray !== Boolean(drag.toTray)) {
        drag.toTray = toTray
        drawer.classList.toggle('is-drop-target', toTray)
      }
      // 이동량을 격자에 맞춘다(제자리 좌표를 격자로 끌어당기지 않는다). 화면에서 아래로 끌면 Y 는 준다. 모듈 묶음은
      // 범위를 옮겨 바둑판으로 다시 놓는다.
      const shift = clampShift(drag.box, dx, -dTop)
      for (const m of drag.loose) {
        const b = drag.befores.get(m.id)
        m.x = roundTo(b.x + shift.dx)
        m.y = roundTo(b.y + shift.dy)
      }
      // 이동량이 0 이면(제자리로 돌아옴) 묶음은 처음 값 그대로다(`relayGroup`).
      for (const g of drag.groups) {
        relayGroup(g, { ...g.range, x: roundTo(g.range.x + shift.dx), y: roundTo(g.range.y + shift.dy) }, drag.befores)
      }
    } else if (drag.mode === 'range') {
      // 모듈 묶음 범위 크기 — 칸마다 최소 크기 한 칸(열·행 × 1 눈금) 아래로 줄지 않는다. 범위가 그대로면 처음 값이다.
      const g = drag.groups[0]
      const [cols, rows] = moduleGrid(g.mods.length)
      if (relayGroup(g, resizedBox(g.range, drag.dir, dx, dTop, cols / SCALE, rows / SCALE), drag.befores)) {
        for (const m of g.mods) m.sizeGuessed = false
      }
    } else {
      const item = S.items.get(drag.id)
      const before = drag.befores.get(drag.id)
      resizeTo(item, before, drag.dir, dx, dTop)
      // 도형의 모서리 손잡이를 Shift 를 누른 채 끌면 가로세로 비율을 지킨다(원은 원으로 — 엑셀처럼). 모양 값은 처음 값 그대로다.
      // 비율 없이 끌면 두께 · 둥글기 · 머리 길이를 지킨다(`sizedLook` — 늘 처음 상태에서 다시 셈해 끄는 동안 쌓이지 않는다).
      if (item.kind === 'shape') {
        const aspect = event.shiftKey && drag.dir.length === 2
        if (aspect) {
          Object.assign(item, keepAspect(before, item, drag.dir, W(), H(), minSize(), SCALE))
          fit(item)
        }
        item.look = aspect ? before.look : sizedLook(before, item)
      }
    }
    // 숨은 모듈은 그리지 않는다.
    const dragged = drag.ids.map(itemOf).filter((m) => !m.ghost)
    // 좌표 없던 모듈이 처음 놓이면 상자가 아직 없다 — 그때 한 번 목록을 다시 만든다.
    if (dragged.some((m) => onCanvas(m) !== S.groups.has(m.id))) renderItems()
    else for (const m of dragged) position(S.groups.get(m.id), m)
    drag.moved = true
    drawSelectionBox()
    showDragGuides(drag, event.altKey)
    markDragOverlap(new Set(drag.ids))
    updateStatus()
  }
  svg.onpointerup = svg.onpointercancel = (event) => {
    const drag = S.drag
    if (!drag || (event && event.pointerId !== undefined && event.pointerId !== drag.pointerId)) return
    S.drag = null
    clearGuides()
    if (drag.mode === 'pan') { svg.classList.remove('is-panning'); return }
    if (drag.mode === 'view') {
      svg.classList.remove('is-panning')
      // 끌어서 옮긴 직후의 더블클릭(누르고 곧바로 그 자리에서 끈 경우)은 확대·전체 보기가 아니다.
      S.lastViewDragMoved = drag.moved
      // 포인터 캡처 때문에 뒤따르는 click·dblclick 의 target 은 캔버스로 바뀐다. 블록 위를 눌렀는지는 여기서 기억한다.
      const item = drag.id ? S.items.get(drag.id) : null
      // 블록 위인지는 종류로 정한다 — 비활성·연결 없는 블록도 블록이라 고르지 않는다(보기 FAB 에는 고르기가 없다).
      // 열지 말지는 `openFloor` 가 거른다.
      S.lastViewOnBlock = Boolean(FAB && item && item.kind === 'block')
      // 개선 섬 — 넣는 중 · 핀 · 숫자 원 위의 누름과 개선 누름 바로 뒤 누름(두 번 누름의 둘째 — 숫자 원이 확대돼 그 자리가 빈 곳 ·
      // 핀으로 바뀌었거나 넣기가 끝났다)은 확대 더블클릭이 아니고, 둘째 누름은 다시 넣거나 카드를 열지 않는다.
      const impAgain = IMPROVE && Date.now() - S.improveActAt <= DOUBLE_PRESS_MS
      S.lastViewOnImp = Boolean(IMPROVE && (IMP.placing || drag.imp || impAgain))
      if (drag.moved) return
      // 개선 섬의 누름(넣는 자리 · 핀 · 숫자 원)이 층 블록 열기보다 먼저다(`improvePress` — 할 일이 없으면 지금 누름으로 간다).
      if (IMPROVE && !drag.travelled && !impAgain && improvePress(drag)) return
      // FAB 의 층 블록은 누르면 그 층을 연다(끌었으면 열지 않는다). 나머지는 고르기다.
      if (S.lastViewOnBlock) {
        if (!drag.travelled) openFloor(item)
        return
      }
      // 문턱을 넘은 끌기는 누르기가 아니다(전체 보기에서 화면이 움직이지 않아도) — 고르지도 알리지도 않는다.
      if (drag.travelled) return
      // 개선 섬의 호기는 고르지 않는다(정보 한 줄 · 필요 단축 기준도 없음 — 도면은 핀의 바탕이다).
      if (IMPROVE) return
      // Ctrl · Shift+누르기는 고른 호기에 더하거나 뺀다(모듈 묶음은 묶음째 — `toggleSelected`). 빈 곳 · 도면 요소(기둥 · 영역 테
      // …)는 고른 것을 그대로 둔다 — 층 바닥은 대개 영역 안이라 호기를 살짝 빗겨 눌러도 요소가 끼어 고른 곳이 커지지 않게.
      // 필요 단축 칸에는 늘 기준 하나를 알린다(`notePick` — 마지막에 누른 것. 그것을 뺐으면 남은 것 가운데 가장 최근에 누른 것,
      // 다른 것을 뺐으면 기준 그대로 — `toggledPick`).
      if (drag.additive && !FAB) {
        if (item && isUnit(item)) { toggleSelected(item); notePick() }
        return
      }
      select(drag.id)
      notePick()
      return
    }
    if (drag.mode === 'marquee') {
      // 서식 붓의 사각형 — 그 안 전부에 붙인다. 누르기만 했거나 안에 든 것이 없으면 고른 것을 그대로 두고 붓도 든 채다.
      if (drag.paint && drag.moved && S.selection.size) { paintOnto(selectedItems()); return }
      if (drag.paint) {
        S.selection = new Set(drag.before)
        S.selected = drag.beforePrimary
        markSelection()
        updateStatus()
        return
      }
      // 끌지 않고 빈 곳을 누르기만 했으면 선택을 푼다(Shift/Ctrl 이면 그대로 둔다).
      if (!drag.moved && !drag.additive) clearSelection()
      markSelection()
      updateStatus()
      return
    }
    if (drag.mode === 'adjust') {
      const before = drag.befores.get(drag.id)
      const item = S.items.get(drag.id)
      if (item && lookText(before.look) !== lookText(item.look)) pushUndo([{ op: 'set', id: item.id, before }])
      updateStatus()
      return
    }
    clearDragOverlap()
    restackMarks(drag.ids)
    if (drag.toTray) {
      // 오른쪽 칸에 놓았다 — 끈 자리를 처음으로 돌린 뒤 고른 호기만 빼기·지우기와 같은 길로 미배치(도면 요소는 제자리,
      // 모듈 묶음은 묶음째). 되돌리기 한 번에 돌아온다.
      drawer.classList.remove('is-drop-target')
      for (const [id, before] of drag.befores) Object.assign(itemOf(id), before)
      const units = drag.ids.map(itemOf).filter((m) => m && isUnit(m) && !m.ghost && onCanvas(m))
      const count = expanded(units).filter(onCanvas).length
      removeItems(units)
      S.flash = `미배치로 ${count}대`
      updateStatus()
      return
    }
    const entries = drag.ids
      .map((id) => ({ id, before: drag.befores.get(id) }))
      .filter((e) => !sameSpot(e.before, itemOf(e.id)))
    // 호기 두 번 누름 — 편집 화면은 눌린 상자를 끌 준비로 맨 위에 다시 붙여 브라우저의 dblclick 이 서지 않는다. 움직이지 않은
    // 누름 둘을 직접 잡아 보기 화면(`svg.ondblclick`)과 같이 「호기 정보」 창을 연다.
    const pressedAt = performance.now()
    const pressedTwice = drag.mode === 'move' && !drag.moved && isDoublePress(S.lastPress, drag.id, pressedAt)
    S.lastPress = drag.mode === 'move' && !drag.moved && !pressedTwice ? { id: drag.id, at: pressedAt } : null
    if (drag.moved && entries.length) {
      commit(entries)
      markOverlaps()
    } else if (!drag.moved && drag.collapse) {
      select(drag.id)
      return
    }
    if (pressedTwice && SHEET && isUnit(S.items.get(drag.id))) openSheet('picked')
    updateStatus()
  }
  svg.onlostpointercapture = () => { if (S.drag) svg.onpointerup({ pointerId: S.drag.pointerId }) }
  svg.onpointerleave = () => { S.hover = null }
  // Ctrl+휠(터치패드 오므리기 포함)은 마우스 자리를 축으로 확대·축소한다. 스크롤 고정 중이면 맨 휠은 도면 이동이다.
  // 고정이 아니면 맨 휠은 확대 중에도 도면을 옮기지 않고 페이지로 보낸다 — 확대한 도면이 먼저 굴러가다 끝에 닿아야 페이지가 굴러가면, 도면
  // 위아래의 단추로 가려던 스크롤이 도면부터 옮겨 놓는다(2026-10-10 사용자 요청). 화면 이동은 끌기
  // (보기)·Space+끌기·가운데 버튼 끌기(편집)·방향키(보기)로 한다. 예외는 편집기에서 호기·요소를 끌어
  // 옮기거나 크기를 바꾸는 동안이다 — 단추를 누른 채라 페이지로 갈 일이 없고, 화면 밖 자리로 끌고 가려면
  // 휠로 도면을 옮겨야 한다.
  svg.onwheel = (event) => {
    const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? 400 : 1
    if (event.ctrlKey || event.metaKey) {
      event.preventDefault()
      zoomAt(S.view.z * Math.exp(-event.deltaY * unit * 0.002), toUser(event))
      if (!VIEW) S.hover = toUser(event)
      return
    }
    if (S.lock) {
      // 스크롤 고정 중 — 페이지는 굴러가지 않으니 맨 휠은 도면을 옮긴다(세로, Shift 는 가로, 터치패드 옆 밀기는 가로).
      // 전체 보기(확대 1)에서는 옮길 데가 없어 아무 일도 없다.
      event.preventDefault()
      const upp = unitsPerPx()
      panBy((event.shiftKey ? event.deltaY : event.deltaX) * unit * upp, (event.shiftKey ? 0 : event.deltaY) * unit * upp)
      return
    }
    const placing = S.drag && (S.drag.mode === 'move' || S.drag.mode === 'resize' || S.drag.mode === 'range')
    if (!placing || S.view.z <= 1) return
    const upp = unitsPerPx()
    const dx = (event.shiftKey ? event.deltaY : event.deltaX) * unit * upp
    const dTop = (event.shiftKey ? 0 : event.deltaY) * unit * upp
    if (panBy(dx, dTop)) event.preventDefault()
  }
  svg.onblur = () => { S.spaceDown = false; svg.classList.remove('is-pan-ready') }
  // 층 블록에 올려 두면 선택 줄에 열 층을 알리고, 블록을 떠나면 되돌린다(보기 전용 FAB 만). 층 보기에서는 올려 둔
  // 호기의 풍선 글을 지금 칠한 기준일로 새로 쓴다(`freshenTip`).
  svg.onpointerover = (event) => {
    if (VIEW && !FAB) {
      const unit = event.target.closest ? event.target.closest('.sle-unit') : null
      if (unit) freshenTip(unit)
      return
    }
    if (!(VIEW && FAB) || S.drag) return
    const group = event.target.closest ? event.target.closest('.mark-block') : null
    if (group) S.showBlockHint(group)
  }
  svg.onpointerout = (event) => {
    if (!(VIEW && FAB)) return
    const from = event.target.closest ? event.target.closest('.mark-block') : null
    const into = event.relatedTarget && event.relatedTarget.closest ? event.relatedTarget.closest('.mark-block') : null
    if (from && from !== into) S.showBlockHint(into)
  }
  // 보기 전용 더블클릭: 확대 중이면 전체 보기, 전체 보기면 그 자리를 2.5배로.
  svg.ondblclick = (event) => {
    if (IMPROVE && (IMP.placing || S.lastViewOnImp)) return
    // 블록 위에서는 확대하지 않는다 — 첫 누름이 이미 그 층을 열었다.
    if (VIEW && (S.lastViewDragMoved || S.lastViewOnBlock)) return
    // 호기를 두 번 누르면 「호기 정보」 창의 「고른 호기」 를 연다(층 보기·편집). 그 밖의 곳은 보기에서 확대/전체 보기다.
    const unit = SHEET && !S.drag ? unitAt(toUser(event)) : null
    if (unit) {
      event.preventDefault()
      openSheet('picked')
      return
    }
    if (!VIEW) return
    event.preventDefault()
    if (S.view.z > 1) zoomAt(1)
    else zoomAt(2.5, toUser(event))
  }
  // 단축키는 편집기 어디에 포커스가 있어도 듣는다(툴바 단추를 누른 뒤에도). 입력 칸에서는 비킨다.
  host.onkeyup = (event) => {
    if (event.key === ' ') { S.spaceDown = false; svg.classList.remove('is-pan-ready') }
  }
  host.onkeydown = (event) => {
    // 첫 줄 칸(`lead`)에 비친 화면 것(「배치 편집」 켜기)의 키는 도면 단축키가 아니다 — 그대로 화면으로 올려 보낸다.
    if (leadSlot && !host.contains(event.target)) return
    // 칸의 Enter 는 초점을 뺀다(`input.blur()`) — 칸을 고친 뒤의 Esc 가 창에 닿아야 한다.
    if (event.key === 'Enter') keepKeysInSheet()
    // 단축키 판 · 레이아웃 인쇄 판은 Esc 가 먼저 닫는다(고른 것 · 붓은 그대로) — 마우스로 연 판은 초점이 판 밖(단추)에 있다.
    if (event.key === 'Escape' && keysOpen()) { event.preventDefault(); setKeysOpen(false, true); return }
    if (event.key === 'Escape' && printOpen()) { event.preventDefault(); setPrintOpen(false, true); return }
    // 떠 있는 풍선도 Esc 가 먼저 걷는다 — 초점을 옮기지 않고 가린 자리를 볼 수 있어야 한다.
    if (event.key === 'Escape' && S.tipFor && !tipBox.hidden) { event.preventDefault(); hideTip(); return }
    if (VIEW) {
      // 개선 섬 — 넣는 중 Esc 는 취소, 핀 · 숫자 원의 Enter · Space 는 누름과 같다(`improveKey`). 그 밖은 아래 보기 키다.
      if (IMPROVE && improveKey(event)) return
      // 보기 전용 단축키: 확대·축소·전체 보기, 방향키 화면 이동, Esc 선택 풀기. 고치는 키는 없다. 층 보기의 호기에 초점이 있으면
      // Ctrl(⌘)·Shift+Enter·Space 가 Ctrl · Shift+누르기와 같다 — 고른 것에 더하거나 뺀다(도면 요소에서는 고른 것을 그대로 둔다).
      const addNode = FAB || event.altKey ? null : canvasItemOf(event.target)
      if (addNode && (event.key === 'Enter' || event.key === ' ') && (event.ctrlKey || event.metaKey || event.shiftKey)) {
        event.preventDefault()
        const item = S.items.get(addNode.dataset.id)
        if (item && isUnit(item)) { toggleSelected(item); notePick() }
        return
      }
      if (event.ctrlKey || event.metaKey || event.altKey) return
      // 열린 「호기 정보」 창은 편집기 어디에 초점이 있든 Esc 가 먼저 닫는다(고른 것은 다음 Esc 가 푼다).
      if (event.key === 'Escape' && escapeSheet()) { event.preventDefault(); return }
      // FAB 의 층 블록에 초점이 있으면 Enter·Space 로 그 층을 연다(Space 가 페이지를 굴리지 않게 막는다).
      const block = FAB && event.target && event.target.closest ? event.target.closest('.mark-block') : null
      if (block && (event.key === 'Enter' || event.key === ' ')) {
        event.preventDefault()
        openFloor(S.items.get(block.dataset.id))
        return
      }
      // 층 보기의 호기에 초점이 있으면 Enter·Space 가 누르기와 같다 — 그 호기 정보 한 줄·「호기 정보」 창과 `pick`.
      const unitNode = FAB ? null : canvasItemOf(event.target)
      if (unitNode && (event.key === 'Enter' || event.key === ' ')) {
        event.preventDefault()
        if (!S.items.has(unitNode.dataset.id)) return
        select(unitNode.dataset.id)
        notePick()
        return
      }
      const step = 0.1
      const moves = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }
      if (event.key === '+' || event.key === '=') zoomAt(S.view.z * ZOOM_STEP)
      else if (event.key === '-') zoomAt(S.view.z / ZOOM_STEP)
      else if (event.key === '0') zoomAt(1)
      else if (event.key === 'Escape') { select(null); notePick() }
      else if (moves[event.key]) {
        if (!panBy(moves[event.key][0] * viewW(), moves[event.key][1] * viewH())) return
      } else return
      event.preventDefault()
      return
    }
    if (event.key === 'Escape' && S.drag) { event.preventDefault(); cancelDrag(); return }
    // 든 서식 붓은 Esc 가 먼저 내린다(고른 것은 그대로).
    if (event.key === 'Escape' && S.paint) { event.preventDefault(); setBrush(null); return }
    // 열린 「호기 정보」 창도 입력 칸보다 먼저다 — 칸의 값은 건드리지 않고 창만 닫는다(Esc 를 쓰는 칸은 키를 여기 올리지 않는다).
    if (event.key === 'Escape' && escapeSheet()) { event.preventDefault(); return }
    const typing = event.target && ['INPUT', 'SELECT', 'TEXTAREA'].includes(event.target.tagName)
    const ctrl = event.ctrlKey || event.metaKey
    if (ctrl && event.key.toLowerCase() === 'z' && !typing) { event.preventDefault(); undo(); return }
    if (typing) return
    // Tab 으로 초점이 온 호기·요소는 Enter·Space 가 누르기와 같다 — 그것 하나를 고르고, Ctrl(⌘)·Shift 는 고른 것에 더하거나
    // 뺀다(Shift/Ctrl+클릭). 고른 뒤의 방향키(옮기기)·Ctrl+방향키(크기)·Delete(빼기·지우기)는 도면에서와 같다.
    const focusedItem = canvasItemOf(event.target)
    if (focusedItem && (event.key === 'Enter' || event.key === ' ') && !event.altKey) {
      event.preventDefault()
      const item = S.items.get(focusedItem.dataset.id)
      if (!item || S.drag) return
      if (ctrl || event.shiftKey) toggleSelected(item)
      else select(item.id)
      return
    }
    if (event.key === ' ' && event.target === svg) {
      event.preventDefault()
      S.spaceDown = true
      svg.classList.add('is-pan-ready')
      return
    }
    if (ctrl && event.key.toLowerCase() === 'a') {
      // 이 층 도면의 것을 모두 고른다(편집기 안에 포커스가 있을 때만 — 페이지 전체 선택을 막지 않는다).
      event.preventDefault()
      const all = [...S.items.values()].filter(onCanvas).map((m) => m.id)
      setSelection(all, all[all.length - 1])
      return
    }
    if (!ctrl && (event.key === '+' || event.key === '=')) { event.preventDefault(); zoomAt(S.view.z * ZOOM_STEP); return }
    if (!ctrl && event.key === '-') { event.preventDefault(); zoomAt(S.view.z / ZOOM_STEP); return }
    if (!ctrl && event.key === '0') { event.preventDefault(); zoomAt(1); return }
    if (event.key === 'Escape' && S.selection.size) { event.preventDefault(); select(null); return }
    if (S.drag) return
    // 서식 복사·붙여넣기 — Alt+Shift+C/V(macOS ⌥+⇧, 기본)와 Ctrl(⌘)+Shift+C/V(브라우저가 넘겨주면) 둘 다(`formatKeyOf` — 글쇠
    // 자리 code, IME 조합 중은 비킴). 요소 복사 갈래보다 먼저 보고, 요소 복사는 Shift 가 없을 때만이라 서로 겹치지 않는다. 글 칸의
    // 키(Ctrl+Shift+V 서식 없이 붙여넣기, macOS ⌥+⇧ 글자)는 위에서 비켜 그대로 브라우저 것이다.
    const formatKey = formatKeyOf(event)
    if (formatKey === 'c') { event.preventDefault(); copyFormat(); return }
    if (formatKey === 'v') { event.preventDefault(); pasteFormat(); return }
    // 뒤집기 — Shift+H 좌우 · Shift+V 상하(`flipKeyOf` — 수정 키는 Shift 하나만). 뒤집을 것이 없으면 키를 막지 않는다.
    const flipKey = flipKeyOf(event)
    if (flipKey) { if (flipMarks(flipKey)) event.preventDefault(); return }
    // 겹친 순서 — Ctrl+Shift+] · Ctrl+] · Ctrl+[ · Ctrl+Shift+[(`orderKeyOf` — 글쇠 자리 code, Ctrl 만). 움직일 것이 없으면 키를 막지
    // 않는다.
    const orderKey = orderKeyOf(event)
    if (orderKey) { if (stackOrder(orderKey)) event.preventDefault(); return }
    // 도면 요소 복사·붙여넣기(호기는 복사하지 않는다). 한글 자판에서도 듣게 글쇠 자리(code)도 본다. 글 칸에서는 위에서 비켰다.
    const letter = event.code === 'KeyC' ? 'c' : event.code === 'KeyV' ? 'v' : event.key.toLowerCase()
    if (ctrl && !event.shiftKey && letter === 'c') { if (copyMarks()) event.preventDefault(); return }
    if (ctrl && !event.shiftKey && letter === 'v') { if (pasteMarks(event.altKey)) event.preventDefault(); return }
    const chosen = selectedItems()
    const standing = chosen.filter(onCanvas)
    // 지우기는 도면(또는 도면의 호기·요소)에 포커스가 있을 때만 — 툴바 단추를 누른 뒤 Backspace 가 고른 것을 지우지 않게.
    if (event.key === 'Delete' || event.key === 'Backspace') {
      if (!chosen.length || (event.target !== svg && !focusedItem)) return
      event.preventDefault()
      removeItems(chosen)
      return
    }
    if (!standing.length) return
    const unit = S.step * (event.shiftKey ? 5 : 1)
    const arrows = { ArrowLeft: [-unit, 0], ArrowRight: [unit, 0], ArrowUp: [0, unit], ArrowDown: [0, -unit] }
    if (arrows[event.key]) {
      event.preventDefault()
      const [ax, ay] = arrows[event.key]
      // Ctrl+방향키는 크기 — 고른 것마다 오른쪽 폭, 위 높이(왼쪽 아래 모서리는 그대로). 모듈 묶음은 범위다.
      if (ctrl) setSizes(standing, (m) => ({ w: m.w + ax, h: m.h + ay }))
      else moveItems(standing, ax, ay)
    }
  }

  for (const input of fieldInputs) {
    input.onchange = () => {
      const chosen = selectedItems()
      const standing = chosen.filter(onCanvas)
      const value = Number(input.value)
      if (!standing.length || standing.length !== chosen.length || input.value === '' || !Number.isFinite(value)) {
        syncInspector()
        return
      }
      const field = input.dataset.field
      // X·Y 의 기준은 함께 움직일 것의 왼쪽 아래(하나면 그 상자, 모듈 묶음이면 그 범위)다.
      const box = movePlan(standing).box
      if (field === 'x') moveItems(standing, value - box.minX, 0)
      else if (field === 'y') moveItems(standing, 0, value - box.minY)
      else setSizes(standing, () => ({ [field]: value }))
    }
    input.onkeydown = (event) => { if (event.key === 'Enter') input.blur() }
  }
  const selectedMark = () => {
    const chosen = selectedItems()
    return chosen.length === 1 && isMark(chosen[0]) ? chosen[0] : null
  }
  // 두 이름 칸은 들어갈 때 고른 대상에 묶는다(`S.markLabelFor`·`S.unitLabelFor`). change 는 칸을 떠날 때 나므로, 그
  // 사이 고른 것이 바뀌어도 적던 글자가 새로 고른 대상에 붙지 않는다(`commitTyping` 이 먼저 확정하지만 그것을 거치지
  // 않는 길까지 막는다).
  const singleSelected = () => {
    const chosen = selectedItems()
    return chosen.length === 1 ? chosen[0] : null
  }
  markLabel.onfocus = () => {
    const one = singleSelected()
    S.markLabelFor = one && isMark(one) ? one.id : null
  }
  markLabel.onblur = () => { S.markLabelFor = null }
  markLabel.onchange = () => {
    const mark = S.items.get(S.markLabelFor)
    // 베이는 번호만 쥔다 — 「80」·「B80」·「b 80」 모두 「80」(그릴 때 「B80」).
    const value = mark && mark.kind === 'bay' ? bayNumber(markLabel.value) : markLabel.value.trim().slice(0, 40)
    if (mark && isMark(mark) && value !== (mark.label || '')) setMarkProps(mark, { label: value })
    else syncInspector()
  }
  markLabel.onkeydown = (event) => { if (event.key === 'Enter') markLabel.blur() }
  unitLabel.onfocus = () => {
    const one = singleSelected()
    S.unitLabelFor = one && isUnit(one) && !one.moveTo ? one.id : null
  }
  unitLabel.onblur = () => { S.unitLabelFor = null }
  unitLabel.onchange = () => {
    const item = S.items.get(S.unitLabelFor)
    if (item && isUnit(item) && !item.moveTo) renameUnit(item, unitLabel.value)
    else syncInspector()
  }
  unitLabel.onkeydown = (event) => {
    if (event.key === 'Enter') unitLabel.blur()
    if (event.key !== 'Escape') return
    // Esc 는 고치던 글자를 버린다(지금 이름으로 되돌리고 칸을 떠난다 — 바뀐 것이 없으니 change 가 나지 않는다).
    event.preventDefault()
    event.stopPropagation()
    const item = S.items.get(S.unitLabelFor)
    unitLabel.value = item && isUnit(item) ? renameTarget(item).name : ''
    unitLabel.blur()
    keepKeysInSheet()
  }
  markColor.onchange = () => { const mark = selectedMark(); if (mark) setMarkProps(mark, { color: markColor.value }) }
  markBorder.onchange = () => { const mark = selectedMark(); if (mark && mark.kind === 'zone') setMarkProps(mark, { borderStyle: pickOr(markBorder.value, BORDER_STYLES) }) }
  markAlign.onchange = () => { const mark = selectedMark(); if (mark && mark.kind === 'zone') setMarkProps(mark, { labelAlign: pickOr(markAlign.value, LABEL_ALIGNS) }) }
  groupNamePos.onchange = () => {
    const one = singleSelected()
    if (one && isUnit(one) && moduleMembers(one)) setGroupLabel(groupKeyOf(one), groupNamePos.value)
    else syncInspector()
  }
  markFontSize.onchange = () => { const mark = selectedMark(); if (mark) setMarkProps(mark, { fontSize: fontSizeOf(markFontSize.value) }) }
  markFontColor.onchange = () => { const mark = selectedMark(); if (mark) setMarkProps(mark, { fontColor: markFontColor.value }) }
  markHatch.onchange = () => { const mark = selectedMark(); if (mark) setMarkProps(mark, { hatch: markHatch.checked }) }
  markKeepOut.onchange = () => { const mark = selectedMark(); if (mark) setMarkProps(mark, { keepOut: markKeepOut.checked }) }
  markRotate.onclick = () => { const mark = selectedMark(); if (mark) rotateMark(mark) }
  headToggle.onclick = () => {
    const open = headGallery.hidden
    headGallery.hidden = !open
    headToggle.setAttribute('aria-expanded', String(open))
    if (open) (headGallery.querySelector('[aria-pressed="true"]') || headGallery.firstElementChild)?.focus()
  }
  headGallery.onclick = (event) => {
    const cell = event.target.closest('.sle-head-cell')
    if (!cell) return
    headGallery.hidden = true
    headToggle.setAttribute('aria-expanded', 'false')
    setLooks({ head: cell.dataset.head })
    headToggle.focus()
  }
  headGallery.onkeydown = (event) => {
    if (event.key !== 'Escape') return
    event.preventDefault()
    event.stopPropagation()
    headGallery.hidden = true
    headToggle.setAttribute('aria-expanded', 'false')
    headToggle.focus()
  }
  lineColor.onchange = () => { if (lineColor.value !== MIXED) setLooks({ line: lineColor.value }) }
  lineWidth.onchange = () => { if (lineWidth.value !== MIXED) setLooks({ lineWidth: lineWidth.value === '' ? null : Number(lineWidth.value) }) }
  lineStyle.onchange = () => { if (lineStyle.value !== MIXED) setLooks({ lineStyle: lineStyle.value }) }
  footToggle.onclick = () => {
    const open = footGallery.hidden
    footGallery.hidden = !open
    footToggle.setAttribute('aria-expanded', String(open))
    if (open) (footGallery.querySelector('[aria-pressed="true"]') || footGallery.firstElementChild)?.focus()
  }
  footGallery.onclick = (event) => {
    const cell = event.target.closest('.sle-foot-cell')
    if (!cell) return
    footCloseGallery()
    setLooks({ foot: cell.dataset.foot })
    footToggle.focus()
  }
  footGallery.onkeydown = (event) => {
    if (event.key !== 'Escape') return
    event.preventDefault()
    event.stopPropagation()
    footCloseGallery()
    footToggle.focus()
  }
  footGap.onchange = () => { if (footGap.value !== MIXED) setLooks({ gap: footGap.value }) }
  for (const button of flipButtons) button.onclick = () => flipMarks(button.dataset.flip)
  shapeSwap.onclick = () => {
    const open = shapeGallery.hidden
    shapeGallery.hidden = !open
    shapeSwap.setAttribute('aria-expanded', String(open))
    if (open) (shapeGallery.querySelector('[aria-pressed="true"]') || shapeGallery.firstElementChild)?.focus()
  }
  // 바꾸기 갤러리 칸은 한 번만 만들어 두므로 누르기는 회차마다 다시 다는 위임이다(지난 회차의 닫힘을 쥐지 않게).
  shapeGallery.onclick = (event) => {
    const cell = event.target.closest('.sle-shape-cell')
    if (!cell) return
    closeShapeGallery()
    setShapes({ shape: cell.dataset.shape, adj: null })
    shapeSwap.focus()
  }
  shapeGallery.onkeydown = (event) => {
    if (event.key !== 'Escape') return
    event.preventDefault()
    event.stopPropagation()
    closeShapeGallery()
    shapeSwap.focus()
  }
  shapeAdjInputs.forEach((input, k) => {
    input.onchange = () => {
      const value = Number(input.value)
      if (input.value === '' || !Number.isFinite(value)) { syncInspector(); return }
      setShapes((m) => {
        const preset = shapeOf(m.look)
        const spec = SHAPE_PRESETS[preset].adj[k]
        if (!spec) return {}
        // 상한은 그 도형 상자의 것이다(`adjTop` — ㄴ자 세로 팔은 폭까지).
        const [lw, lh] = shapeBox(m)
        const adj = shapeAdj(m.look).slice()
        adj[k] = Math.min(Math.max(Math.round(value) / 100, spec[0]), adjTop(preset, k, lw, lh))
        return { adj }
      })
      // 상자 상한으로 묶였으면 칸에도 그린 값을 보인다(칸에 초점이 남아 `syncInspector` 가 이 칸을 건너뛴다).
      const shown = sharedOf(selectedItems().filter(isShape), (m) => fitAdj(shapeOf(m.look), shapeAdj(m.look), ...shapeBox(m))[k])
      if (shown !== null) input.value = String(Math.round(shown * 100))
    }
    input.onkeydown = (event) => { if (event.key === 'Enter') input.blur() }
  })
  shapeFill.onchange = () => { if (shapeFill.value !== MIXED) setShapes({}, { color: shapeFill.value }) }
  // 투명도는 엑셀처럼 「0% 불투명 · 100% 채우기 없음」 이다 — 저장 값은 불투명도(look.fillAlpha = 100 − 투명도, 5 단위).
  shapeClear.onchange = () => {
    const value = Number(shapeClear.value)
    if (shapeClear.value === '' || !Number.isFinite(value)) { syncInspector(); return }
    const clear = Math.min(Math.max(Math.round(value / FILL_ALPHA_STEP) * FILL_ALPHA_STEP, 0), 100)
    setShapes({ fillAlpha: 100 - clear })
  }
  shapeClear.onkeydown = (event) => { if (event.key === 'Enter') shapeClear.blur() }
  shapeLine.onchange = () => { if (shapeLine.value !== MIXED) setShapes({ line: shapeLine.value }) }
  shapeWidth.onchange = () => { if (shapeWidth.value !== MIXED) setShapes({ lineWidth: Number(shapeWidth.value) }) }
  shapeStyle.onchange = () => { if (shapeStyle.value !== MIXED) setShapes({ lineStyle: shapeStyle.value }) }
  shapeHatch.onchange = () => setShapes({}, { hatch: shapeHatch.checked })
  // 도면 요소 칸 「도형 ▾」 — 펼친 갤러리의 칸을 누르면 보이는 화면 가운데에, 끌면 놓은 자리에 그 프리셋을 넣는다(크기는 프리셋마다).
  // 키보드(Enter·Space 의 click)로도 넣는다.
  shapeToggle.onclick = () => {
    const open = shapePalette.hidden
    shapePalette.hidden = !open
    shapeToggle.setAttribute('aria-expanded', String(open))
  }
  shapePalette.replaceChildren(...shapeCells((button, key) => {
    const [w, h] = SHAPE_PRESETS[key].size
    button.title = `${SHAPE_PRESETS[key].name} — 눌러서 넣거나 도면으로 끌어 놓기`
    button.onpointerdown = (event) => ghostDrag(event, `도형 · ${SHAPE_PRESETS[key].name}`, (p, free) => addMark('shape', p, free, key), () => addMark('shape', null, false, key), () => ({ w, h }))
    button.onclick = (event) => { if (event.detail === 0) addMark('shape', null, false, key) }
  }))
  blockLink.onchange = () => { const mark = selectedMark(); if (mark && mark.kind === 'block' && blockLink.value) setMarkProps(mark, { link: blockLink.value }) }
  markLink.onchange = () => { if (markLink.value !== MIXED) setLinks(markLink.value) }
  blockColor.onchange = () => { const mark = selectedMark(); if (mark && mark.kind === 'block') setMarkProps(mark, { color: blockColor.value }) }
  blockOpen.onclick = () => openFloor(selectedMark(), true)
  for (const button of host.querySelectorAll('.sle-palette [data-kind]')) {
    const kind = button.dataset.kind
    const [w, h] = MARK_KINDS[kind].size
    button.onpointerdown = (event) => ghostDrag(event, MARK_KINDS[kind].name, (p, free) => addMark(kind, p, free), () => addMark(kind), () => ({ w, h }))
  }

  // ---------------------------------------------------------------- 편집기에서 호기 추가
  // 적용 전까지는 이 편집기 안에만 있다(층 미정·미배치). 설비 마스터가 꼭 요구하는 값만 받는다 — 공정·공정구분·
  // 투자구분·크기. 신규 설비의 반입·Qual 일정은 비워도 되고(반입이 비면 입고 예정, Qual 이 비면 셋업 진행중으로
  // 남는다), Qual상태는 Qual 일정을 넣었을 때만 필요하다. 다른 호기의 일정·Qual상태를 베끼지 않는다. 마스터의
  // 나머지 칸은 가용설비에서 채운다.
  const fillSelect = (node, values, blank) => {
    const wanted = [blank === undefined ? null : blank, ...values].filter((v) => v !== null)
    if ([...node.options].map((o) => o.value).join('|') === wanted.join('|')) return
    node.replaceChildren(...wanted.map((v) => new Option(v === '' ? '(비움)' : v, v)))
  }
  fillSelect(newProcess, (NEW_UNIT.processes || []).map(String))
  fillSelect(newLine, (NEW_UNIT.lines || []).map(String), '')
  fillSelect(newUse, (NEW_UNIT.uses || []).map(String), '')
  fillSelect(newConfirm, (NEW_UNIT.confirmations || ['계획']).map(String), '')
  newKind.onchange = () => { newDates.hidden = newKind.value === 'existing' }
  newDates.hidden = newKind.value === 'existing'
  // Qual상태는 Qual 일정을 넣었을 때만 필요하다 — 그때만 필수로 표시한다(검사는 추가 단추에서).
  const markConfirmRequired = () => {
    const needed = Boolean(newQual.value)
    newConfirm.setAttribute('aria-required', String(needed))
    newConfirmRow.classList.toggle('is-required', needed)
  }
  const drawNewDate = (place, name, slot) => {
    const root = place.querySelector('.capa-date-root')
    const now = new Date()
    const year = now.getFullYear()
    const today = TODAY || `${year}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
    const held = newDays[slot] || null
    // 고를 수 있는 범위 — 끝을 주지 않은 파이썬 칸과 같은 앞뒤 십 년(해 단위).
    mountDatePanel(root, {
      mode: 'single', label: name, emptyText: '비어 있음', start: held, end: held,
      minDay: `${year - 10}-01-01`, maxDay: `${year + 10}-12-31`, today, clearable: true, bounded: false, disabled: false,
    }, (value) => {
      newDays[slot] = value.start || ''
      markConfirmRequired()
      // 판이 닫힌 뒤 새 값으로 다시 세운다(「적용」 은 같은 호출 안에서 판을 닫는다).
      queueMicrotask(() => drawNewDate(place, name, slot))
    })
    // 판은 칸의 조각이지만 줄 풍선(일정 칸 설명)을 물려받지 않고, 판 안 키가 도면 단축키로 새지 않는다.
    root.querySelector('.capa-date-dialog').title = ''
    place.onkeydown = (event) => event.stopPropagation()
  }
  drawNewDate(q('.sle-new-arrival'), '반입', 'arrival')
  drawNewDate(q('.sle-new-qual'), 'Qual', 'qual')
  markConfirmRequired()
  const sizeHint = () => {
    const hint = (NEW_UNIT.sizeHints || {})[newProcess.value]
    return Array.isArray(hint) && hint.length === 2 ? hint : [defaultSize.w, defaultSize.h]
  }
  const showHint = () => { const [w, h] = sizeHint(); newW.placeholder = String(w); newH.placeholder = String(h) }
  showHint()
  newProcess.onchange = showHint
  // 새 호기 폼을 끈 편집(그 시나리오에 더 새 리비전이 있는 세션·찍힌 역할이 바뀐 세션 등 — 일정이 생기는
  // 새 호기는 저장에서 막힌다). 단추를 끄고 까닭을 풍선으로 보인다. 다른 편집은 그대로다. 회차마다 받은 값대로
  // 다시 켜고 끈다 — 편집기 key 는 설비 시나리오가 바뀌어도 같아 같은 DOM 이 남는다.
  lockNewUnitToggle(addToggle, addForm, NEW_UNIT.disabled)
  addToggle.onclick = () => {
    if (NEW_UNIT.disabled) return
    addForm.hidden = !addForm.hidden
    addToggle.setAttribute('aria-expanded', String(!addForm.hidden))
    if (!addForm.hidden) newId.focus()
  }
  q('.sle-addunit-close').onclick = () => { addForm.hidden = true; addToggle.setAttribute('aria-expanded', 'false') }
  addForm.onsubmit = (event) => {
    event.preventDefault()
    const id = cleanName(newId.value)
    const [hintW, hintH] = sizeHint()
    const w = newW.value === '' ? hintW : roundTo(Number(newW.value))
    const h = newH.value === '' ? hintH : roundTo(Number(newH.value))
    // 이름 바꾸기와 같은 겹침 검사다 — 편집기 호기는 지금(바꾼) 이름으로 보고, 대소문자·앞뒤 공백만 다른 이름도
    // 같은 이름이다(파이썬 `_parse_created` 도 같다). 키(`S.items` 의 열쇠)는 옛 이름이라 이름 검사에 쓰지 않는다.
    const clash = id ? nameClash(id, { created: true, label: id, group: null }, false) : null
    let error = ''
    if (!id) error = '설비명을 적어 주세요.'
    else if (clash) error = `${withJosa(id, '은')} 이미 있는 이름입니다(${clash}).`
    else if (!newProcess.value) error = '공정을 골라 주세요.'
    else if (!(w > 0 && h > 0 && w <= MAX_EXTENT && h <= MAX_EXTENT)) error = `크기는 0 보다 크고 ${MAX_EXTENT} 이하여야 합니다.`
    const existing = newKind.value === 'existing'
    if (!error && !existing && newArrival.value && newQual.value && newQual.value < newArrival.value) error = 'Qual일정은 반입일정보다 빠를 수 없습니다.'
    else if (!error && !existing && newQual.value && !newConfirm.value) error = 'Qual일정을 넣으면 Qual상태를 골라 주세요.'
    newError.textContent = error
    if (error) return
    // 열쇠는 편집기 안에서만 쓴다(적용값의 새 호기 이름은 `label`). 이름을 바꾼 새 호기가 이 이름을 열쇠로 쥐고
    // 있으면 다른 열쇠를 쓴다 — 같은 열쇠로 덮으면 그 호기가 사라진다.
    let key = id
    while (S.items.has(key)) { S.seq += 1; key = `${id}~${S.seq}` }
    const item = {
      id: key, kind: 'unit', label: id, stage: existing ? '가용' : '입고 예정', group: null, x: NaN, y: NaN, w, h,
      placed: false, moveTo: null, isNew: true, arrived: false, floorless: true, sizeGuessed: false, ...unitLook({}),
      created: {
        process: newProcess.value, line: newLine.value, use: newUse.value, existing,
        arrival: existing ? '' : newArrival.value, qual: existing ? '' : newQual.value, confirm: existing ? '' : newConfirm.value,
      },
    }
    S.items.set(key, item)
    pushUndo([{ op: 'create', id: key }])
    newId.value = ''
    newW.value = ''
    newH.value = ''
    renderItems()
    setSelection([key], key)
  }

  // ---------------------------------------------------------------- 잠금(회차마다)
  // 칸 잠금은 받은 값대로 켜고 끈다. 처음 본 풍선 글은 `data-base-title` 에 두었다가 풀 때 되돌린다.
  function lockCanvasControls(controls, locked, reason) {
    for (const control of controls) {
      if (control.dataset.baseTitle === undefined) control.dataset.baseTitle = control.title || ''
      control.disabled = locked
      control.title = locked ? reason : control.dataset.baseTitle
    }
  }
  // 새 호기 단추 — `reason` 이 있으면 끄고 폼을 닫는다. 없으면 다시 켠다(풍선은 비운다).
  function lockNewUnitToggle(toggle, form, reason) {
    toggle.disabled = Boolean(reason)
    toggle.title = reason ? String(reason) : ''
    if (reason) {
      form.hidden = true
      toggle.setAttribute('aria-expanded', 'false')
    }
  }

  // ---------------------------------------------------------------- 단추
  moveButton.onclick = () => sendItems(selectedItems(), moveSelect.value)
  for (const button of orderButtons) button.onclick = () => stackOrder(button.dataset.order)
  // FAB 에는 호기 겹이 없어 같은 겹 안 순서만이다(설계 F (가)) — 단추 풍선도 그 뜻으로 바꾼다(층 편집기 글은 editor.html).
  if (FAB) {
    for (const button of orderButtons) button.title = FAB_ORDER_TITLES[button.dataset.order] || button.title
  }
  moduleTile.onclick = () => {
    const chosen = selectedItems()
    if (chosen.length === 1) retileModules(chosen[0])
  }
  const areaValue = (input, current) => {
    const value = input.value === '' ? NaN : Number(input.value)
    if (!Number.isFinite(value)) { input.value = current; return null }
    return value
  }
  // 캔버스 칸을 끄면 까닭은 칸을 감싼 묶음의 풍선이다(보기는 그대로 — 폭·높이 값은 지금 캔버스, 설계 규칙 UI-INP-07 — 빨간
  // 글은 방금 거부 `S.note` 에만 쓴다). 회차마다 받은 값대로 켜고 끈다 — 가정 세션에서 끈 칸이 공식 세션으로 돌아와도(편집기
  // key·DOM 이 같다) 꺼진 채 남지 않게.
  const canvasLocked = data.canvasEditable === false
  const canvasLockReason = data.canvasLock || '이 편집기에서는 캔버스를 바꾸지 않습니다'
  lockCanvasControls(q('.sle-area').querySelectorAll('input, button'), canvasLocked, canvasLockReason)
  q('.sle-area').classList.toggle('is-locked', canvasLocked)
  setTip(q('.sle-area'), canvasLocked ? canvasLockReason : '')
  if (!S.note) areaNote.textContent = ''
  areaW.onchange = () => { const v = areaValue(areaW, W()); if (v !== null) setCanvas(v, H()) }
  areaH.onchange = () => { const v = areaValue(areaH, H()); if (v !== null) setCanvas(W(), v) }
  // Enter 로 바로 반영한다(숫자 칸은 Enter 만으로는 change 가 안 나는 경우가 있다).
  for (const input of [areaW, areaH]) input.onkeydown = (event) => { if (event.key === 'Enter') input.blur() }
  for (const button of host.querySelectorAll('[data-area]')) {
    button.onclick = () => {
      const [axis, delta] = [button.dataset.area[0], Number(button.dataset.area.slice(1))]
      if (axis === 'w') setCanvas(W() + delta, H())
      else setCanvas(W(), H() + delta)
    }
  }
  q('.sle-area-fit').onclick = () => {
    const ext = extents()
    setCanvas(Math.ceil(ext.right), Math.ceil(ext.top))
  }
  zoomOut.onclick = () => zoomAt(S.view.z / ZOOM_STEP)
  zoomIn.onclick = () => zoomAt(S.view.z * ZOOM_STEP)
  zoomFit.onclick = () => zoomAt(1)
  zoomSel.onclick = () => {
    const list = expanded(selectedItems())
    if (list.length) zoomToBox(bbox(list))
  }
  // 칸을 연 채 「처음 상태로」 · 「되돌리기」 를 누르면 누름 시작(칸을 확정하는 blur 보다 먼저)에서 열린 칸을 확정 없이 닫는다 —
  // 버릴 값이 「확인만」 으로 나가 막힌 값이면 창에 빨간 칸이 없는데 `EQ-25` 가 선다. 「되돌리기」 는 친 글이 칸을
  // 바꾸는 글이면 그 누름이 친 글 버리기 하나다 — 앞 고침까지 되돌리지 않게 그 누름의 click 을 삼킨다(`sheetUndoPress` — 칸을
  // 확정하고 그것을 되돌린 것과 같은 결과). 잠긴 단추는 누름을 받지 않는다(`.sle-tiphost > button:disabled` 의 pointer-events
  // 없음 — 감싼 칸이 받는다): 다른 곳 누름처럼 칸을 확정하고, 그 확정이 단추를 풀어도 click 은 감싼 칸에 가 단추 동작은 없다.
  function dropOpenSheetCell() {
    const open = S.sheetOpen
    if (!open) return false
    const typed = sheetEditPut(sheetEditCells(), SHEET_EDIT, open.id, open.col, String(open.input.value)).changed
    closeSheetCell(false)
    return typed
  }
  resetButton.onpointerdown = (event) => {
    if (event.button === 0 && !resetButton.disabled) dropOpenSheetCell()
  }
  undoButton.onpointerdown = (event) => {
    const dropped = event.button === 0 && !undoButton.disabled && dropOpenSheetCell()
    S.undoSwallow = sheetUndoPress(S.undoSwallow, { type: 'pointerdown', button: event.button, dropped }).swallow
  }
  undoButton.onclick = (event) => {
    const press = sheetUndoPress(S.undoSwallow, { type: 'click', detail: event.detail })
    S.undoSwallow = press.swallow
    if (press.run) undo()
  }
  unplaceButton.onclick = () => removeItems(selectedItems())
  resetButton.onclick = () => {
    resetSheetEdit()
    initFromData()
    S.canvas = { ...S.originalCanvas }
    S.undo = []
    clearSelection()
    S.note = ''
    drawStatic()
    renderItems()
    updateStatus()
  }
  for (const button of host.querySelectorAll('.sle-steps button')) {
    button.onclick = () => { S.step = Number(button.dataset.step); updateStatus() }
  }
  applyButton.onclick = () => {
    // 열린 창 칸은 확정하고 보낸다. 고친 칸은 보내기 전에 지우지 않는다 — 서버가 거부하면 epoch 가 그대로라 편집기가 다시 서지
    // 않는다(시안 결함 — 친 값이 사라졌다). 지우는 것은 받아들인 적용 뒤의 새 epoch 다.
    closeSheetCell(true)
    // 묶어 두던 칸 확인은 적용보다 먼저 곧바로 보낸다 — 같은 틱의 두 트리거는 한 요청에 실려, 확인이 판정 · 알림을 세우고 적용
    // 판정(`sheetRefused`)이 막힌 칸을 거른다.
    sheetSendFlush(S.sheetSend, S.sheetEnv)
    const cells = SHEET_EDIT ? sheetEditPayload(sheetEditCells()) : []
    if (SHEET_EDIT && sheetEditBlocked(sheetEditCells(), S.sheetVerdict || null)) return
    const unitChanges = changes()
    const nameChanges = renames()
    const marksChanged = markChangeCount() > 0
    const labelsChanged = groupLabelChangeCount() > 0
    if (!unitChanges.length && !nameChanges.length && !marksChanged && !labelsChanged && !canvasChanged() && !cells.length) return
    // 이 적용이 판정할 칸의 seq — 막힌 칸으로 거부되면 그 seq 까지의 확인 기다림을 걷는다(`adoptSheetEdit`). 그 거부가 닿기 전에
    // 확인이 다시 나가지 않게 다시 보냄을 미룬다(`sheetSendDefer`).
    if (SHEET_EDIT) {
      S.sheetApplySeq = S.sheetSeq || 0
      sheetSendDefer(S.sheetSend, S.sheetEnv)
    }
    setTriggerValue('apply', {
      // 「호기 정보」 창에서 고친 칸 [{id(편집기에 실린 설비명), col, text}] — 판정은 파이썬 `check_sheet_cells`.
      cells,
      epoch: S.epoch,
      changes: unitChanges,
      ghosts: ghostChanges(),
      renames: nameChanges,
      canvas: canvasChanged() ? { width: W(), height: H() } : null,
      marks: marksChanged ? marksPayload() : null,
      // 이 층에 남는 모듈 묶음의 Main 설비명 위치(늘 보낸다 — 다른 층으로 보낸 묶음이 빠지는 것도 여기서 안다).
      groupLabels: FAB ? null : groupLabelsPayload(),
      // 겹친 순서(설비 `0034`) — 호기 차례 · 올림이 바뀌었을 때만(요소 차례는 `marks` 가 싣는다). FAB 은 없다.
      stack: !FAB && stackChanged() ? stackPayload() : null,
    })
  }
  // 저장 줄 깃발(편집) — 「적용」 · 「처음 상태로」 는 화면 저장 줄이 쥔다. 두 단추는 칸째 숨기고 그대로 둔다 — 줄의 누름(그림자 뿌리
  // 사건 `HOST_COMMAND` — act 'apply' · 'reset')이 숨은 단추를 누르므로 잠김 · 칸 확정 · 보낼 값이 지금 단추와 같다(잠긴 단추는
  // 눌리지 않는다). act 'focus' 는 도면에 초점을 둔다(줄 메뉴가 걷혀 초점이 갈 곳을 잃었을 때 — 섬 단추를 누른 뒤처럼 단축키가 바로
  // 산다). act 'stay' 는 화면이 층을 열지 않기로 했다는 알림이다(화면이 묻는 확인창을 걷음) — 열기가 적은 「… 여는 중…」 을 걷으며
  // 보기에서도 듣는다. 듣는 쪽은 회차마다 이번 실행의 것으로 갈아 단다.
  if (SAVE_ROW && !VIEW) for (const button of [applyButton, resetButton]) button.parentElement.classList.add('sle-host-off')
  if (S.onHostCommand) parentElement.removeEventListener(HOST_COMMAND, S.onHostCommand)
  S.onHostCommand = null
  if (SAVE_ROW) {
    S.onHostCommand = (event) => {
      const act = event && event.detail ? event.detail.act : ''
      if (act === 'stay') {
        S.note = ''
        pickBox.textContent = ''
        updateStatus()
      } else if (VIEW) return
      else if (act === 'apply') applyButton.click()
      else if (act === 'reset') resetButton.click()
      else if (act === 'focus') svg.focus({ preventScroll: true })
    }
    parentElement.addEventListener(HOST_COMMAND, S.onHostCommand)
  }

  // ---------------------------------------------------------------- 두 옆 칸 — 폭·접힘·기억(브라우저 안에서만)
  // 칸 폭·접힘은 파이썬으로 보내지 않고 epoch 에 넣지 않는다(무대 높이 `capa.space.viewerHeight.<범위>` 와 같은 꼴 — AGENTS 9장
  // 「브라우저 전용 보기 상태」). 저장소가 막힌 브라우저에서는 이 마운트 안에서만 기억한다(S.panels).
  const panelSpec = (side) => (side === 'left' && VIEW ? PANEL_SPECS.view : PANEL_SPECS.edit)
  const sideEl = (side) => (side === 'left' ? leftSide : drawer)
  const splitEl = (side) => (side === 'left' ? leftSplit : rightSplit)
  const hasSide = (side) => (side === 'left' ? HAS_LEFT : HAS_RIGHT)
  const isNarrow = () => host.classList.contains('is-narrow')
  function readPanelStore() {
    try {
      return storedPanels(window.localStorage.getItem(PANELS_STORE_KEY))
    } catch {
      return null
    }
  }
  function panelState(side) {
    if (!S.panels) S.panels = {}
    if (!S.panels[PANEL_MODE]) {
      const all = readPanelStore()
      S.panels[PANEL_MODE] = { ...((all && all[PANEL_MODE]) || {}) }
    }
    const mode = S.panels[PANEL_MODE]
    if (!mode[side]) mode[side] = { w: null, min: false }
    return mode[side]
  }
  function storePanel(side) {
    const state = panelState(side)
    const all = readPanelStore()
    if (!all) return
    all[PANEL_MODE] = { ...(all[PANEL_MODE] || {}), [side]: { w: state.w, min: state.min } }
    try {
      window.localStorage.setItem(PANELS_STORE_KEY, JSON.stringify(all))
    } catch {
      // 기억하지 못해도 이 마운트는 S.panels 로 그대로 쓴다.
    }
  }
  // 칸이 펼쳐져 있는가 — 넓은 화면은 기억한 접힘, 좁은 화면 겹침 서랍은 지금 열린 하나.
  function panelOpen(side) {
    if (!hasSide(side)) return false
    return isNarrow() ? S.narrowOpen === side : !panelState(side).min
  }
  function setPanelOpen(side, open) {
    if (!hasSide(side)) return
    if (isNarrow()) {
      if (open) S.narrowOpen = side
      else if (S.narrowOpen === side) S.narrowOpen = null
    } else {
      panelState(side).min = !open
      storePanel(side)
    }
    layoutPanels()
    // 좁은 화면 서랍을 접으면 서랍 몫(`trayReserve`)으로 옮긴 화면을 제자리로.
    if (!open) applyView({ reposition: false })
  }
  // 칸 폭을 정해 몸의 가로 칸(grid)에 건다. 넓은 화면은 칸마다 기억 폭(없으면 기본, 접혔으면 0 — 접힌 단추는 무대 위에 뜬다)을 한계 안으로 맞추고
  // 무대가 STAGE_MIN_PX 아래로 가면 마지막에 끈 칸부터 줄인다. 좁은 화면은 두 칸이 무대 위 겹침 서랍이라 칸 폭은 0 이고
  // 서랍 폭(`--side-panel-w`)만 준다. 무대 폭이 바뀌면 무대 관찰자(S.ro)가 viewBox 를 다시 맞춘다.
  function layoutPanels() {
    const width = host.clientWidth || 0
    leftSide.hidden = !HAS_LEFT
    leftSplit.hidden = !HAS_LEFT
    if (!width) return
    const narrow = width < NARROW_PX
    if (!narrow) S.narrowOpen = null
    host.classList.toggle('is-narrow', narrow)
    const info = {}
    for (const side of ['left', 'right']) {
      if (!hasSide(side)) continue
      const bounds = panelBounds(width, panelSpec(side))
      const open = panelOpen(side)
      sideEl(side).classList.toggle('is-min', !open)
      info[side] = { bounds, open, w: open ? clampPanel(panelState(side).w, bounds) : 0 }
    }
    if (narrow) {
      bodyBox.style.gridTemplateColumns = '0px 0px minmax(0, 1fr) 0px 0px'
      for (const side of Object.keys(info)) {
        const w = Math.max(160, Math.min(info[side].w, width - 48))
        sideEl(side).style.setProperty('--side-panel-w', `${Math.round(w)}px`)
      }
      S.panelWidths = { left: 0, right: 0 }
    } else {
      const part = (side) => (info[side]
        ? { w: info[side].w, lo: info[side].open ? info[side].bounds.lo : info[side].w, open: info[side].open }
        : { w: 0, lo: 0, open: false })
      const left = part('left')
      const right = part('right')
      const fitted = fitPanels(width, left, right, S.panelLast, STAGE_MIN_PX, PANEL_SPLIT_PX)
      const splitL = left.open ? PANEL_SPLIT_PX : 0
      const splitR = right.open ? PANEL_SPLIT_PX : 0
      bodyBox.style.gridTemplateColumns = `${fitted.left}px ${splitL}px minmax(0, 1fr) ${splitR}px ${fitted.right}px`
      for (const side of Object.keys(info)) sideEl(side).style.removeProperty('--side-panel-w')
      S.panelWidths = { left: fitted.left, right: fitted.right }
    }
    for (const side of ['left', 'right']) {
      const split = splitEl(side)
      const on = Boolean(info[side] && info[side].open && !narrow)
      split.classList.toggle('is-off', !on)
      split.tabIndex = on ? 0 : -1
      if (!info[side]) continue
      split.setAttribute('aria-valuemin', String(Math.round(info[side].bounds.lo)))
      split.setAttribute('aria-valuemax', String(Math.round(info[side].bounds.hi)))
      split.setAttribute('aria-valuenow', String(Math.round(S.panelWidths[side] || info[side].w)))
      sideEl(side).querySelector('.sle-side-strip').setAttribute('aria-expanded', String(info[side].open))
    }
    // 오른쪽 미배치 칸이 펼쳐져 있는가(`S.drawerOpen` — 서랍 몫·초점 되돌림·화면 확인이 본다).
    S.drawerOpen = panelOpen('right')
    trayBox.hidden = !S.drawerOpen
  }
  // 칸 폭을 바꾼다 — 한계 안, 무대 STAGE_MIN_PX 를 남기는 만큼까지. 끄는 동안은 S 에만, 놓을 때(`store`) 기억한다.
  function resizePanel(side, px, store) {
    const width = host.clientWidth || 0
    const bounds = panelBounds(width, panelSpec(side))
    const other = side === 'left' ? 'right' : 'left'
    const otherW = hasSide(other) ? (S.panelWidths && S.panelWidths[other]) || 0 : 0
    const splits = (panelOpen('left') ? PANEL_SPLIT_PX : 0) + (panelOpen('right') ? PANEL_SPLIT_PX : 0)
    const limit = dragLimit(width, otherW, splits, STAGE_MIN_PX, bounds.lo)
    panelState(side).w = Math.min(clampPanel(px, bounds), limit)
    S.panelLast = side
    layoutPanels()
    if (store) storePanel(side)
  }
  // 칸막이 — 끌기(포인터 캡처), 두 번 누르기 = 기본 폭, 키 ←/→(Shift 크게)·Home 최대·End 최소·Enter 접기. 키는 도면
  // 단축키(호기 옮기기)로 새지 않게 여기서 멈춘다. 설비 마스터 오른쪽 칸 칸막이와 같은 꼴이다.
  function bindSplit(side) {
    const split = splitEl(side)
    if (!split) return
    split.onpointerdown = (event) => {
      if (event.button !== 0 || isNarrow() || !panelOpen(side)) return
      event.preventDefault()
      split.setPointerCapture(event.pointerId)
      S.splitDrag = { side, pointerId: event.pointerId, startX: event.clientX, startW: sideEl(side).getBoundingClientRect().width, moved: false }
    }
    split.onpointermove = (event) => {
      const drag = S.splitDrag
      if (!drag || drag.side !== side || event.pointerId !== drag.pointerId) return
      const dx = event.clientX - drag.startX
      if (!drag.moved && Math.abs(dx) < DRAG_THRESHOLD_PX) return
      drag.moved = true
      split.classList.add('is-dragging')
      resizePanel(side, side === 'left' ? drag.startW + dx : drag.startW - dx, false)
    }
    split.onpointerup = split.onpointercancel = (event) => {
      const drag = S.splitDrag
      if (!drag || drag.side !== side || (event && event.pointerId !== undefined && event.pointerId !== drag.pointerId)) return
      S.splitDrag = null
      split.classList.remove('is-dragging')
      if (drag.moved) storePanel(side)
    }
    split.onlostpointercapture = (event) => { if (S.splitDrag && S.splitDrag.side === side) split.onpointerup(event) }
    split.ondblclick = (event) => {
      event.preventDefault()
      panelState(side).w = null
      S.panelLast = side
      storePanel(side)
      layoutPanels()
    }
    split.onkeydown = (event) => {
      const bounds = panelBounds(host.clientWidth || 0, panelSpec(side))
      const now = (S.panelWidths && S.panelWidths[side]) || sideEl(side).getBoundingClientRect().width
      const action = splitKey(event.key, event.shiftKey, side, now, bounds)
      if (!action) return
      event.preventDefault()
      event.stopPropagation()
      if (action.fold) {
        setPanelOpen(side, false)
        sideEl(side).querySelector('.sle-side-strip').focus({ preventScroll: true })
        return
      }
      resizePanel(side, action.width, true)
    }
  }

  // ---------------------------------------------------------------- 왼쪽 칸 묶음 접힘(브라우저 안에서만)
  // 묶음(범례·도면 요소·선택·서식·격자·캔버스)과 미배치 칸 도움말의 접힘 — `capa.space.sections.v1` = {이름: 접힘}. 처음엔
  // 미배치 칸 도움말만 접힘. 층 보기(범례 하나)는 묶음 머리가 없어 늘 펼침이다.
  function sectionFolded(name, fallback) {
    if (!S.sections) {
      try {
        const value = JSON.parse(window.localStorage.getItem(SECTIONS_STORE_KEY) || 'null')
        S.sections = value && typeof value === 'object' && !Array.isArray(value) ? value : {}
      } catch {
        S.sections = {}
      }
    }
    return typeof S.sections[name] === 'boolean' ? S.sections[name] : fallback
  }
  function storeSection(name, folded) {
    sectionFolded(name, folded)
    S.sections[name] = Boolean(folded)
    try {
      window.localStorage.setItem(SECTIONS_STORE_KEY, JSON.stringify(S.sections))
    } catch {
      // 이 마운트 안에서만 기억한다.
    }
  }
  function applySections() {
    for (const section of host.querySelectorAll('.sle-sec')) {
      const name = section.dataset.sec
      const head = section.querySelector('.sle-sec-head')
      const folded = !VIEW && sectionFolded(name, false)
      section.classList.toggle('is-folded', folded)
      head.setAttribute('aria-expanded', String(!folded))
      head.onclick = () => {
        const next = !section.classList.contains('is-folded')
        storeSection(name, next)
        section.classList.toggle('is-folded', next)
        head.setAttribute('aria-expanded', String(!next))
      }
    }
  }

  // ---------------------------------------------------------------- 범례(왼쪽 칸)
  // 범례 칸은 파이썬이 보낸 꼴(`data.legend` — 견본 꼴 `css`·안 글자 `inner`·글 `label`, 끝 줄 `asOf`)이다. 견본 꼴은
  // `style.cssText`, 글은 `textContent` 로만 단다(HTML 로 읽지 않는다). epoch 밖이라 기준일·체크가 바뀐 회차마다 온다 — 같은
  // 값이면 다시 쓰지 않는다. 범례가 없으면(FAB) 묶음째 숨긴다.
  function drawLegend() {
    const legend = data.legend && Array.isArray(data.legend.entries) ? data.legend : null
    // 개선 섬은 Space 줄 뒤에 개선 묶음(핀 꼴 · 분류)을 붙인다(`improveLegendRows`).
    const impRows = IMPROVE && !FAB ? improveLegendRows(IMP) : []
    legendSection.hidden = !legend && !impRows.length
    const key = legend || impRows.length ? JSON.stringify([legend, LIVE_MARK, LIVE_NOTES]) + JSON.stringify(impRows) : ''
    if (S.legendKey === key) return
    S.legendKey = key
    if (!legend && !impRows.length) { legendBox.replaceChildren(); return }
    const nodes = (legend ? legend.entries : []).map((entry) => {
      const row = document.createElement('div')
      row.className = 'sle-legend-item'
      const swatch = document.createElement('span')
      swatch.setAttribute('aria-hidden', 'true')
      swatch.style.cssText = String(entry.css || '')
      swatch.textContent = String(entry.inner || '')
      const text = document.createElement('span')
      text.textContent = String(entry.label || '')
      row.append(swatch, text)
      return row
    })
    if (LIVE_MARK) {
      const mark = document.createElement('b')
      mark.className = 'sle-virtual'
      mark.textContent = LIVE_MARK
      nodes.unshift(mark)
    }
    for (const note of LIVE_NOTES) {
      const line = document.createElement('div')
      line.className = 'sle-legend-asof'
      line.textContent = note
      nodes.push(line)
    }
    if (legend && legend.asOf) {
      const day = document.createElement('div')
      day.className = 'sle-legend-asof'
      day.textContent = String(legend.asOf)
      nodes.push(day)
    }
    nodes.push(...impRows.map(improveLegendNode))
    legendBox.replaceChildren(...nodes)
  }
  // ---------------------------------------------------------------- 개선 지도 핀(개선 섬 — data `improve` 가 있을 때만)
  // 보기 종류(`IMP.mode`)마다 한 겹을 `.sle-imp`(견주기 위 · 덧그림 아래)에 그린다 — 핀은 핀 · 숫자 원 · 도면 밖 가장자리 표지, 밀도는
  // 서버가 센 칸 네모, 구역은 그날 영역 상자다(밀도 · 구역 칠은 누름을 받지 않는다). 넣는 중 점선 핀은 세 갈래 모두 선다. 묶음은 지금
  // 그림 배율(1칸 px)로 `improveCluster` 가 가르고, 핀 · 표지 · 수 글자는 화면 px 크기(`IMPROVE_PIN_LOOK` — 배율을 따르지 않음)라
  // 배율 · 무대 크기가 바뀌면 다시 그린다. 같은 그림이면 건드리지 않는다(`S.improveKey`). 초점을 쥔 핀 · 숫자 원 · 표지는 다시 그린
  // 뒤 같은 번호를 품은 새 것으로 돌려준다(키보드로 고르던 자리를 잃지 않게). 누름 · 키 · 맞춤은 순수 셈(`improvePressPlan` ·
  // `improveKeyPlan` · `improveFocusPlan`)이 정하고 여기서는 사건과 화면 옮기기만 한다. 배율 · 묶음 · 칠은 브라우저 안 보기 상태라
  // 보내지 않는다(셈은 서버 — UI-PRF-04).
  function drawImprove() {
    if (!IMPROVE || !S.canvas) {
      if (impLayer.firstChild) impLayer.replaceChildren()
      S.improveKey = ''
      return
    }
    const upp = unitsPerPx()
    const key = JSON.stringify([
      S.epoch, W(), H(), Math.round(100 / upp), IMP.mode, IMP.pins, IMP.cats, IMP.draft, IMP.open, IMP.words, IMP.settings.clusterPx,
      IMP.cells, IMP.cellSize, IMP.zones, IMP.edges, markColors,
    ])
    if (S.improveKey === key) return
    S.improveKey = key
    const pinMode = IMP.mode === 'pin'
    S.improveClusters = pinMode ? improveCluster(IMP.pins, H(), 1 / upp, IMP.settings.clusterPx) : []
    const active = svg.getRootNode().activeElement
    const held = active && active.__nos && impLayer.contains(active) ? active.__nos[0] : null
    const nodes = []
    const steps = IMP.settings.shadeSteps
    if (IMP.mode === 'density') {
      for (const box of improveDensityBoxes(IMP.cells, IMP.cellSize, { w: W(), h: H() }, steps)) nodes.push(improveShadeMark(box, 'sle-imp-cell', upp))
    } else if (IMP.mode === 'zone' && IMP.zones) {
      for (const box of improveZoneBoxes(IMP.zones.zones, steps)) nodes.push(improveShadeMark(box, 'sle-imp-zone', upp))
    }
    if (pinMode) {
      nodes.push(...S.improveClusters.map((group) => improveMark(group, upp)))
      const spots = improveEdgeSpots(IMP.edges, { w: W(), h: H() }, 1 / upp)
      nodes.push(...spots.map((spot) => improveEdgeMark(spot, upp)))
    }
    if (IMP.draft) nodes.push(improveDraftMark(IMP.draft, upp))
    impLayer.replaceChildren(...nodes)
    const back = held === null ? null : nodes.find((node) => node.__nos && node.__nos.includes(held))
    if (back) back.focus({ preventScroll: true })
  }
  // 밀도 칸 · 구역 상자 하나 — 진하기 단계(`lv-<n>` — 0 단계는 칠하지 않음)로 칠한 네모와, 짧은 변이 화면에서 `countRoom` px 이상이고
  // 수가 1 이상이면 가운데 수 글자(화면 px 크기 · 테두리 글자 — 칠 위에서도 읽힘, UI-ACC-03). 읽지 않는 겹이다(수는 범례 · 목록이
  // 나른다). 칸은 원점 왼쪽 아래라 y 를 뒤집는다.
  function improveShadeMark(box, kind, upp) {
    const node = el('g', { class: `${kind} lv-${box.level}`, 'aria-hidden': 'true' })
    node.dataset.key = box.key
    node.append(el('rect', { x: box.x, y: H() - box.y - box.h, width: box.w, height: box.h }))
    if (box.count > 0 && Math.min(box.w, box.h) / upp >= IMPROVE_PIN_LOOK.countRoom) {
      const label = el('g', { transform: `translate(${box.x + box.w / 2} ${H() - box.y - box.h / 2}) scale(${upp})` })
      const text = el('text', { class: 'sle-imp-count', 'font-size': IMPROVE_PIN_LOOK.font })
      text.textContent = String(box.count)
      label.append(text)
      node.append(label)
    }
    return node
  }
  // 도면 밖 가장자리 표지 하나(`improveEdgeSpots` 자리 — 넘어간 변 안쪽) — 테 원 + 그 변을 가리키는 화살. Tab 자리(단추)이고 읽기
  // 이름은 「도면 밖 <번호> <제목>」(마우스 풍선 — SVG `<title>` — 도 같은 글), 누름 · Enter 가 `improveOff`(카드 목록의 그 번호)다.
  // 화면 px 크기라 이름표를 덮는 넓이가 핀만하다.
  function improveEdgeMark(spot, upp) {
    const edge = IMP.edges.find((one) => one.no === spot.no)
    const node = el('g', {
      class: 'sle-imp-edge', tabindex: 0, role: 'button',
      transform: `translate(${spot.px * upp} ${spot.py * upp}) scale(${upp})`,
    })
    node.__nos = [spot.no]
    node.dataset.no = String(spot.no)
    node.dataset.side = spot.side
    const name = improveEdgeLabel(edge, IMP.words)
    node.setAttribute('aria-label', name)
    node.append(el('circle', { class: 'sle-imp-ring', r: IMPROVE_PIN_LOOK.ring }), el('circle', { class: 'sle-imp-dot', r: IMPROVE_PIN_LOOK.pin }))
    const text = el('text', { 'font-size': IMPROVE_PIN_LOOK.font })
    text.textContent = IMPROVE_EDGE_ARROWS[spot.side]
    const tip = el('title')
    tip.textContent = name
    node.append(text, tip)
    return node
  }
  // 묶음 하나 — 핀 하나면 핀(진행 중은 테만 · 완료는 찬 꼴, 분류 색 — 분류 없음은 회색, 연 카드면 `is-open`), 둘 이상이면 숫자 원.
  // 상태는 빈 · 찬 꼴로도 가르고 숫자 원은 수를 싣는다(UI-ACC-03). 분류는 색만이고 글자를 그리지 않는다 — 이름은 읽기 이름
  // (`improvePinLabel` · `improveClusterLabel` — 분류 없으면 뺀다) · 범례 · 카드 창이 나른다(UI-ACC-03 예외, 분류 글자는 종이 몫).
  // 마우스 풍선은 도면 호기 · 블록처럼 SVG `<title>`(브라우저 풍선 — UI-NAV-04 예외)이고 글은 읽기 이름 그대로다.
  function improveMark(group, upp) {
    const single = group.count === 1
    const node = el('g', {
      class: single ? 'sle-imp-pin' : 'sle-imp-cluster', tabindex: 0, role: 'button',
      transform: `translate(${group.x} ${H() - group.y}) scale(${upp})`,
    })
    node.__nos = group.nos
    if (!single) {
      node.dataset.key = group.key
      const name = improveClusterLabel(group, IMP.words, IMP.pins, IMP.cats)
      node.setAttribute('aria-label', name)
      node.append(el('circle', { class: 'sle-imp-ring', r: IMPROVE_PIN_LOOK.ring + 3 }), el('circle', { class: 'sle-imp-disc', r: IMPROVE_PIN_LOOK.cluster }))
      const text = el('text', { 'font-size': IMPROVE_PIN_LOOK.font })
      text.textContent = String(group.count)
      const tip = el('title')
      tip.textContent = name
      node.append(text, tip)
      return node
    }
    const pin = IMP.pins.find((each) => each.no === group.nos[0])
    const cat = IMP.cats.find((each) => each.id === pin.cat) || null
    const color = cat ? improveColor(cat.color, markColors) : ''
    node.dataset.no = String(pin.no)
    node.classList.add(pin.state === 'done' ? 'is-done' : 'is-doing')
    node.classList.toggle('is-none', !color)
    node.classList.toggle('is-open', IMP.open === pin.no)
    if (color) node.style.setProperty('--imp-c', color)
    const name = improvePinLabel(pin, IMP.words, IMP.cats)
    node.setAttribute('aria-label', name)
    const tip = el('title')
    tip.textContent = name
    node.append(el('circle', { class: 'sle-imp-ring', r: IMPROVE_PIN_LOOK.ring }), el('circle', { class: 'sle-imp-dot', r: IMPROVE_PIN_LOOK.pin }), tip)
    return node
  }
  // 넣는 중 점선 핀 — 저장 · 취소까지 남는다(화면이 `draft` 를 걷을 때까지). 묶음에 넣지 않고 누름도 받지 않는다.
  function improveDraftMark(draft, upp) {
    const node = el('g', { class: 'sle-imp-draft', 'aria-hidden': 'true', transform: `translate(${draft.x} ${H() - draft.y}) scale(${upp})` })
    node.append(el('circle', { r: IMPROVE_PIN_LOOK.pin }))
    return node
  }
  // 누른 것 — 핀 {pin: 번호} · 숫자 원 {cluster: 열쇠} · 가장자리 표지 {edge: 번호} · 그 밖 null. 포인터 캡처 뒤 대상이 캔버스로
  // 바뀌므로 누를 때(`pointerdown`) 잰다.
  function improveTargetOf(node) {
    const mark = node && node.closest ? node.closest('.sle-imp-pin, .sle-imp-cluster, .sle-imp-edge') : null
    if (!mark || !impLayer.contains(mark)) return null
    if (mark.classList.contains('sle-imp-edge')) return { edge: Number(mark.dataset.no) }
    return mark.dataset.key ? { cluster: mark.dataset.key } : { pin: Number(mark.dataset.no) }
  }
  // 보기에서 끌지 않은 누름 — 넣는 중이면 자리(`improvePoint` — 칸 점 소수 1자리), 핀은 카드(`improvePin`), 가장자리 표지는 목록의
  // 그 번호(`improveOff`), 숫자 원은 섬 안 확대다. 할 일이 없으면 거짓(지금 보기 누름 — FAB 층 블록 열기). 넣기는 FAB 에서 오지
  // 않는다(화면이 잠금).
  function improvePress(drag) {
    const point = drag.at ? improveCanvasPoint(drag.at.x, drag.at.top, H(), 1) : null
    const plan = improvePressPlan(drag.imp, IMP.placing && !FAB, point, { w: W(), h: H() })
    return improveAct(plan)
  }
  // 키 — 넣는 중 Esc 는 취소(`improveCancel`), 핀 · 숫자 원 · 가장자리 표지의 Enter · Space 는 누름과 같다.
  function improveKey(event) {
    const modified = event.ctrlKey || event.metaKey || event.altKey || event.shiftKey
    const plan = improveKeyPlan(event.key, modified, improveTargetOf(event.target), IMP.placing && !FAB)
    if (plan) event.preventDefault()
    return improveAct(plan)
  }
  function improveAct(plan) {
    if (!plan) return false
    if (plan.act === 'point') setTriggerValue('improvePoint', { epoch: S.epoch, x: plan.x, y: plan.y })
    else if (plan.act === 'pin') setTriggerValue('improvePin', { epoch: S.epoch, no: plan.no })
    else if (plan.act === 'off') setTriggerValue('improveOff', { epoch: S.epoch, no: plan.no })
    else if (plan.act === 'cancel') setTriggerValue('improveCancel', { epoch: S.epoch })
    else if (plan.act === 'cluster') improveZoomInto(plan.key)
    S.improveActAt = Date.now()
    return true
  }
  // 숫자 원을 누르면 그 묶음 가운데로 한 걸음 확대한다(`improveZoomTo` — maxZoom 까지). 사건은 없다.
  function improveZoomInto(key) {
    const group = (S.improveClusters || []).find((one) => one.key === key)
    if (!group) return
    S.view.z = improveZoomTo(S.view.z, IMP.settings)
    S.view.x = group.x - viewW() / 2
    S.view.top = H() - group.y - viewH() / 2
    applyView()
  }
  // 목록에서 넘어온 맞춤(`improve.focus` — 토큰마다 이 마운트에서 한 번, 그 핀이 이번 그림(`S.improveClusters`)에 있을 때만 쓴다).
  // 찾아가기 배율(LIST_ROW_ZOOM — UI-NAV-03)에서 시작해 그 핀이 숫자 원에 묶여 있으면 갈라질 때까지(최대 maxZoom) 올려 핀 자리를
  // 보이고 그 핀에 시선을 한 번 끈다(UI-NAV-02).
  // 핀이 없으면 토큰을 남겨 다음 회차(층 · 범위가 바뀜)에 다시 본다. 무대 크기를 잰 뒤(`S.onResize` 다음)에 부른다.
  function applyImproveFocus() {
    if (!IMPROVE || FAB || !S.canvas) return
    const plan = improveFocusPlan(IMP.focus, S.improveSeen, S.improveClusters)
    if (!plan) return
    S.improveSeen.add(plan.token)
    const pin = IMP.pins.find((one) => one.no === plan.no)
    const unitPx = 1 / unitsPerPx() / S.view.z
    const zoom = improveSplitZoom(IMP.pins, plan.no, H(), unitPx, LIST_ROW_ZOOM, IMP.settings)
    zoomToBox({ minX: pin.x, minY: pin.y, maxR: pin.x, maxT: pin.y }, Math.min(zoom, IMP.settings.maxZoom))
    const mark = [...impLayer.children].find((node) => node.__nos && node.__nos.includes(plan.no))
    if (mark) attractTo([mark.getBoundingClientRect()], 'pick')
  }
  // 범례 끝 개선 묶음 한 줄(`improveLegendRows`) — 견본은 핀 · 표지 · 칠과 같은 꼴(`.sle-imp-key` — 진하기 줄은 `lv-<n>`, 분류는 핀처럼
  // 색 점만)이고 글은 `textContent` 로만 단다.
  function improveLegendNode(row) {
    if (row.kind === 'head') {
      const head = document.createElement('div')
      head.className = 'sle-imp-legend-head'
      head.textContent = row.text
      return head
    }
    const line = document.createElement('div')
    line.className = 'sle-legend-item'
    const swatch = document.createElement('span')
    swatch.setAttribute('aria-hidden', 'true')
    swatch.className = `sle-imp-key is-${row.kind}`
    if (row.kind === 'cluster') swatch.textContent = '2'
    if (row.kind === 'shade') swatch.classList.add(`lv-${row.level}`)
    if (row.kind === 'edge') swatch.textContent = IMPROVE_EDGE_ARROWS.right
    if (row.kind === 'cat') {
      const color = improveColor(row.color, markColors)
      if (color) swatch.style.setProperty('--imp-c', color)
    }
    const text = document.createElement('span')
    text.textContent = row.text
    line.append(swatch, text)
    return line
  }
  // ---------------------------------------------------------------- 단축키 판(도구 줄 「단축키」)
  // 지금 화면의 줄(`shortcutRows`)을 「키조합 : 기능」 으로 그린다. 판 밖(사이드바 포함 앱 어디든)을 누르거나 Esc·단추·×로 닫는다
  // (열림은 보기 상태라 파이썬으로 보내지 않고 새 마운트는 닫힌 채다). 밖 누르기는 문서에서 먼저 듣는다 — 도면 칸이 전파를 멈추기도
  // 하고, 그림자 DOM 이라 지나온 길(`composedPath`)로 가른다. 듣는 쪽은 하나(S)이고 실행마다 판단 함수만 새로 건다.
  const keysToggle = q('.sle-keys-toggle')
  const keysPanel = q('.sle-keys')
  const keysList = q('.sle-keys-list')
  const keysOpen = () => !keysPanel.hidden
  function placeKeys() {
    // 앞 자리를 지우고 잰다 — 남은 `left` 로 재면 판이 편집기 오른쪽 끝까지의 자리만큼 눌린 폭이 나온다.
    keysPanel.style.left = ''
    const frame = bodyBox.getBoundingClientRect()
    const anchor = keysToggle.getBoundingClientRect()
    const width = keysPanel.offsetWidth
    keysPanel.style.left = `${Math.round(Math.max(8, Math.min(anchor.left - frame.left, frame.width - width - 8)))}px`
  }
  function setKeysOpen(open, focusBack) {
    keysPanel.hidden = !open
    keysToggle.setAttribute('aria-expanded', String(open))
    if (open) placeKeys()
    if (!open && focusBack) keysToggle.focus({ preventScroll: true })
  }
  const keysScreen = `${VIEW ? 'v' : 'e'}${FAB ? 'b' : 'f'}`
  if (keysList.dataset.screen !== keysScreen) {
    keysList.dataset.screen = keysScreen
    keysList.replaceChildren(...shortcutRows(keysScreen).map(([combo, does]) => {
      const row = document.createElement('li')
      const key = document.createElement('b')
      key.textContent = combo
      const text = document.createElement('span')
      text.textContent = `: ${does}`
      row.append(key, text)
      return row
    }))
  }
  // React 판 켬 깃발(views-35 · 38) — 켠 판만 Alt 줄 글을 바꾸고 거리 줄을 더한 표로 다시 쓴다(꺼지면 위 지금 판 줄 그대로).
  if (EVEN_GAP || DISTANCE || WORDS) {
    const flaggedKey = `${keysScreen}|${EVEN_GAP ? 'gap' : ''}|${DISTANCE ? 'distance' : ''}|${WORDS ? 'words' : ''}`
    if (keysList.dataset.reform !== flaggedKey) {
      keysList.dataset.reform = flaggedKey
      keysList.replaceChildren(...flaggedShortcutRows(keysScreen, { evenGap: EVEN_GAP, distance: DISTANCE, words: WORDS }).map(([combo, does]) => {
        const row = document.createElement('li')
        const key = document.createElement('b')
        key.textContent = combo
        const text = document.createElement('span')
        text.textContent = `: ${does}`
        row.append(key, text)
        return row
      }))
    }
  }
  keysToggle.onclick = () => setKeysOpen(!keysOpen(), false)
  q('.sle-keys-close').onclick = () => setKeysOpen(false, true)
  S.keysOutside = (event) => {
    const path = event.composedPath()
    if (keysOpen() && !path.includes(keysPanel) && !path.includes(keysToggle)) setKeysOpen(false, false)
  }
  if (!S.onKeysPointer) {
    S.onKeysPointer = (event) => S.keysOutside(event)
    document.addEventListener('pointerdown', S.onKeysPointer, true)
  }

  // ---------------------------------------------------------------- 레이아웃 인쇄(층 보기 도구 줄 「레이아웃 인쇄」 — 2026-12-01 요청)
  // 단추를 누르면 작은 설정 판(용지 · 장수 · 최소 글자 · 여백 · 범위 — 설명 글 없이 풍선만)이 뜨고, 「인쇄」 를 누르면 이 층 도면만 종이
  // 크기로 다시 그린 인쇄 전용 문서(숨은 iframe — 그 문서만의 `@page` 용지 · 여백 0, 앱 전역 인쇄 여백과 부딪히지 않는다)를 브라우저
  // 인쇄 창으로 보낸다. 화면을 찍지 않는다 — 이름(설비명 · 기둥 · 영역 · 요소 이름표)은 도면 재료(`S.items`)에서 다시 쓰고, 모듈로
  // 나뉜 설비는 Main 설비 하나로 모으며, 고른 장수로 나누기 · 1칸 mm · 이름 꼴 · 기둥 비키기는 순수 셈(`print_fit.js`)이 한다. 상자 · 테 ·
  // 요소 모양은 지금 화면 SVG 를 떠서 쓰되(그리기를 두 벌 두지 않는다) 화면 전용 꾸밈과 글자를 걷고, 색은 파이썬이 실은 밝은
  // 팔레트(`data.print`)로 바꾼다 — 어두운 테마여도 늘 밝다. 서식은 편집기 서식(그림자 뿌리의 것)을 그대로 옮긴다. 판 열림은 보기
  // 상태라 보내지 않고, 고른 값은 이 브라우저에만 기억한다(`PRINT_STORE_KEY`). 빠진 설비명 · 인쇄 실패는 `printNote` 를 한 번 보내
  // 파이썬이 알림창으로 말한다(보낼 것이 있을 때만 — 보내면 앱이 한 번 돈다).
  const PRINT_STORE_KEY = 'capa.space.print.v1'
  const PRINT = VIEW && !FAB && data.print && typeof data.print === 'object' ? data.print : null
  const printToggle = q('.sle-print-toggle')
  const printPanel = q('.sle-print')
  const printGo = q('.sle-print-go')
  const printMinInput = q('.sle-print-minpt')
  const printMiss = q('.sle-print-miss')
  const printOpen = () => !printPanel.hidden
  if (!S.printChoice) {
    let stored = null
    try {
      stored = JSON.parse(window.localStorage.getItem(PRINT_STORE_KEY) || 'null')
    } catch (error) {
      stored = null
    }
    S.printChoice = printChoice(stored)
  }
  function rememberPrint() {
    try {
      window.localStorage.setItem(PRINT_STORE_KEY, JSON.stringify(S.printChoice))
    } catch (error) {
      // 기억하지 못해도 인쇄는 된다(사생활 창 · 막힌 저장소).
    }
  }
  // 글자 폭(em) — 인쇄 문서와 같은 글꼴(팔레트 `font`)·굵기로 캔버스에서 재고 기억한다. 재지 못하면 어림이다.
  function printEm() {
    const memo = S.printEmMemo || (S.printEmMemo = new Map())
    const family = String((PRINT && PRINT.palette && PRINT.palette.font) || palette.font || getComputedStyle(host).fontFamily)
    return (text, weight = 400) => {
      const key = `${weight}|${family}|${text}`
      if (memo.has(key)) return memo.get(key)
      let em = emWidth(String(text)) * (weight >= 700 ? 1.05 : 1)
      try {
        const ctx = S.measureCtx || (S.measureCtx = document.createElement('canvas').getContext('2d'))
        if (ctx) {
          ctx.font = `${weight} 100px ${family}`
          const measured = ctx.measureText(String(text)).width / 100
          if (measured > 0) em = measured
        }
      } catch (error) {
        em = emWidth(String(text))
      }
      if (!document.fonts || document.fonts.status === 'loaded') memo.set(key, em)
      return em
    }
  }
  // 찍을 범위(칸, 위가 0) — 층 전체, 또는 고른 호기(묶음째)의 「고른 곳」 범위(순수 셈 `printPickView` — 「고른 곳 보기」 단추가 지금
  // 무대에서 보일 범위를 캔버스로 자른 것).
  function printView(scope) {
    if (scope !== 'pick') return { x: 0, top: 0, w: W(), h: H() }
    return printPickView(expanded(selectedItems()), { w: W(), h: H() }, baseBox(), margin(), MAX_ZOOM)
  }
  // 도면 재료 — 그 날 보이는 호기(기준일 · 겹쳐 숨김은 화면과 같은 판정 `__visible` — 모듈은 Main 설비명 `group` 을 싣고 한 객체로
  // 모으는 것은 순수 셈 `printObjects` 다), 이름 있는 기둥, 영역. 개선 섬이면 핀 재료(`improve` — `printPinMaterial`)도 싣는다.
  function printMaterial() {
    const units = []
    for (const item of S.items.values()) {
      if (!isUnit(item) || !onCanvas(item) || item.ghost) continue
      const group = S.groups.get(item.id)
      if (!group || group.__visible === false) continue
      units.push({
        id: item.id,
        name: String(item.label || item.id),
        x: item.x,
        top: svgTop(item),
        w: item.w,
        h: item.h,
        group: item.group ? String(item.group) : null,
        flag: group.classList.contains('has-flag'),
        offline: group.classList.contains('is-offline'),
        looks: PRINT_BUNDLE_LOOKS.flat().filter((look) => group.classList.contains(look)),
      })
    }
    const columns = []
    const zones = []
    for (const item of S.items.values()) {
      if (isUnit(item)) continue
      const box = { id: item.id, x: item.x, top: svgTop(item), w: item.w, h: item.h }
      if (item.kind === 'column' && item.label) columns.push({ ...box, label: String(item.label) })
      if (item.kind === 'zone') zones.push({ ...box, label: (item.label || '영역') + (item.keepOut ? ' · 설비 금지' : ''), align: item.labelAlign })
    }
    return { units, columns, zones, ...(IMPROVE && !FAB ? { improve: printPinMaterial() } : {}) }
  }
  // 개선 섬의 핀 재료(순수 셈 `printLayout` 의 improve) — 화면이 넘긴 도면 안 핀(번호 · 자리 · 상태 · 분류 — y 는 위가 0 인 칸으로
  // 뒤집는다)과 분류(글자 · 이름 · 색). 분류 색 키는 지금 테마 색으로 푼 뒤(`improveColor`) 밝은 색 표(`print.recolor`)로 바꾼다 — 어두운
  // 테마여도 종이는 밝다. 넣는 중 점선 핀 · 연 핀 · 도면 밖 카드는 싣지 않는다.
  function printPinMaterial() {
    const recolor = (PRINT && PRINT.recolor) || {}
    return {
      pins: IMP.pins.map((pin) => ({ no: pin.no, x: pin.x, y: H() - pin.y, state: pin.state, cat: pin.cat })),
      cats: IMP.cats.map((cat) => ({ id: cat.id, letter: cat.letter, name: cat.name, color: printRecolor(improveColor(cat.color, markColors), recolor) })),
    }
  }
  // 제목 칸 재료 — 낱말(`print.words`) · 범례 칸(화면 범례 `data.legend` 와 같은 글) · 값(기준일 · 인쇄일 · 가정 배치). 칸은 순수 셈
  // `printTitleCells` 가 짓는다(여기서는 값만 모은다). 개선 섬은 범례 칸 뒤에 핀 견본(`printPinLegend` — 핀이 쓴 분류만)을, 값에 화면이
  // 넘긴 조회 범위(`IMP.range` — 있을 때만 제목 칸 한 칸)를 더한다.
  function printTitle() {
    const entries = data.legend && Array.isArray(data.legend.entries) ? data.legend.entries : []
    const values = { asOf: S.asOf || data.asOf || '', today: data.today || '', assumption: Boolean(PRINT && PRINT.assumption),
      live: { mark: LIVE_MARK, notes: LIVE_NOTES } }
    if (!IMPROVE || FAB) return { words: PRINT && PRINT.words, entries, values }
    const pins = printPinLegend(printPinMaterial(), IMP.words)
    return { words: PRINT && PRINT.words, entries: [...entries, ...pins], values: { ...values, improveRange: IMP.range || null } }
  }
  // 쪽 하나의 제목 칸 칸 — 짜기가 정한 1칸 · 쪽 · 뗀 앞글자를 끼운다.
  function printBandCells(values) {
    const title = printTitle()
    return printTitleCells(title.words, { ...title.values, ...values }, title.entries)
  }
  // 인쇄 짜기(순수 셈) — 고른 값 choice 로. 범위가 없으면(고른 호기 없음) null.
  function printPlanFor(choice, material, em) {
    const view = printView(choice.scope)
    if (!view || !(view.w > 0) || !(view.h > 0)) return null
    return printPlan({ ...material, view, settings: choice, title: printTitle(), em, live: printLiveOf })
  }
  // 반출/이설 예정 · 들여다볼 테가 종이에서 상자 안으로 들어온 몫(px — 테는 화면 px 굵기 그대로 찍힌다, `editor.css`). 반출/이설 예정 테는
  // 상자 변에 서고(들여다볼 테와 겹치면 더 굵다), 들여다볼 테는 굵기 절반만큼 상자 밖으로 넓힌 자리에 서되 바탕색 한 겹(굵기 + 2.5px)이
  // 그만큼 안으로 들어온다.
  function printRimPx(exit, watch) {
    if (exit) return watch ? PRINT_WATCH_PX / 2 + 2.25 : 2.5
    return watch ? (PRINT_WATCH_PX + 2.5) / 2 - PRINT_WATCH_PX / 2 : 0
  }
  // 판정 글 재료(짜기 `printPlan` 의 live) — 종이에 그릴 설비 unit(`printObjects` 의 것)의 상태 · 차이 글과 테가 상자 안으로 들어온
  // 몫(mm). 그리기(`printDrawing`)와 같은 판정이다: 묶음(ids)은 판정이 있는 첫 모듈(`faceOf`)의 글 · 들여다볼 테와 짜기가 정한 꼴
  // (look — 반입 전이면 들여다볼 테 없음), 낱 설비는 화면 상자의 class 다. 새 색 기준이 아니거나 글이 없으면 null.
  function printLiveOf(unit) {
    if (!LIVE) return null
    const face = (unit.ids && unit.ids.map((id) => S.items.get(id)).find((one) => one && one.live)) || S.items.get(unit.id)
    const text = face && face.live && face.live.text
    if (!text) return null
    const looks = (unit.ids ? unit.look : unit.looks) || []
    const on = unit.ids ? null : S.groups.get(unit.id)?.classList
    const exit = on ? on.contains('is-exitplan') : looks.includes('is-exitplan')
    const watch = on ? on.contains('is-watch') : Boolean(face.live.watch) && !looks.includes('is-pre')
    return { text: String(text), rim: (printRimPx(exit, watch) * 25.4) / 96 }
  }
  // 요소 이름표(기둥 · 영역 밖) — 화면의 자리 규칙(`drawMark`)을 따르되 글자는 종이 pt(최소 글자 이상)다. 선 자리가 찍을 범위 밖으로
  // 나가면(도면 끝 「출입문」 — 여백 0 이면 종이 밖) 기둥 이름처럼 안으로 민다(순수 셈 `printCaptionInside`, 글 폭은 굵은 글 — `.sle-mark-text`
  // 700). [{text, x, y, size, anchor, ink}].
  function printCaptions(view, mpu, minPt, em) {
    const out = []
    const put = (caption) => {
      out.push({ ...caption, ...printCaptionInside(caption, em(caption.text, 700) * caption.size, caption.size * 1.2, view) })
    }
    const units = (pt) => (pt * PRINT_PT_MM) / mpu
    const ptOf = (size) => (size * mpu) / PRINT_PT_MM
    for (const item of S.items.values()) {
      if (isUnit(item) || item.kind === 'column' || item.kind === 'zone' || item.kind === 'block') continue
      const top = svgTop(item)
      if (!(item.x < view.x + view.w && view.x < item.x + item.w && top < view.top + view.h && view.top < top + item.h)) continue
      const rot = item.rot || 0
      const lw = rot % 180 ? item.h : item.w
      const lh = rot % 180 ? item.w : item.h
      const cx = item.x + item.w / 2
      const cy = top + item.h / 2
      const ink = fontInk(item)
      const chosen = (fallbackPt) => Math.max(item.fontSize ? printMarkPt(item.fontSize, minPt) : fallbackPt, minPt)
      if (item.kind === 'text') {
        const value = item.label || '글자'
        const auto = ptOf(Math.min(lh * 0.7, (lw * 0.95) / Math.max(em(value, 700), 1e-9)))
        put({ text: value, x: cx, y: cy, size: units(chosen(auto)), anchor: 'middle', ink })
      } else if (item.kind === 'bay') {
        const flip = lookValue(item.look, 'bay', 'flip') === true
        const geo = bayShape(lw, lh, lookValue(item.look, 'bay', 'head'))
        const number = bayCaption(item)
        const auto = ptOf(bayAutoSize(geo, rot, em(number, 700)))
        const spot = placeLocal(geo.text.x, geo.text.y, lw, lh, rot, flip)
        put({ text: number, x: cx + spot.x, y: cy + spot.y, size: units(chosen(auto)), anchor: 'middle', ink })
      } else if (item.kind === 'shape' && item.label) {
        const auto = ptOf(Math.min(item.h * 0.45, (item.w * 0.9) / Math.max(em(item.label, 700), 1e-9)))
        put({ text: item.label, x: cx, y: cy, size: units(chosen(auto)), anchor: 'middle', ink })
      } else if (sideCaption(item) && (item.kind === 'shutter' || item.kind === 'door' || item.kind === 'arrow' || item.kind === 'footprints')) {
        const fs = units(chosen(printMarkPt(item.fontSize, minPt)))
        const gap = fs * 0.4
        const lineLike = item.kind === 'arrow' || item.kind === 'footprints'
        const side = lineLike ? (rot % 180 ? 'right' : 'up') : ({ 0: 'up', 90: 'right', 180: 'down', 270: 'left' })[rot] || 'up'
        const spot = {
          up: [cx, top - gap - fs * 0.5, 'middle'],
          down: [cx, top + item.h + gap + fs * 0.5, 'middle'],
          right: [item.x + item.w + gap, cy, 'start'],
          left: [item.x - gap, cy, 'end'],
        }[side]
        put({ text: sideCaption(item), x: spot[0], y: spot[1], size: fs, anchor: spot[2], ink })
      }
    }
    return out
  }
  // 편집기 서식(그림자 뿌리에 붙은 것)의 글 — 인쇄 문서가 화면과 같은 꼴(테 · 빗금 · 요소 모양)로 그리도록 옮긴다.
  function printHostCss() {
    const root = host.getRootNode()
    const sheets = [...(root.adoptedStyleSheets || []), ...(root.styleSheets ? [...root.styleSheets] : [])]
    const parts = []
    for (const sheet of sheets) {
      try {
        for (const rule of sheet.cssRules) parts.push(rule.cssText)
      } catch (error) {
        // 읽지 못하는 서식(다른 출처)은 건너뛴다.
      }
    }
    return parts.join('\n')
  }
  // 범례 견본(제목 칸 SVG, mm) — 화면 범례(테 · 빗금 · 비가동 · 「!」)와 같은 뜻의 모양을 밝은 팔레트 색으로. 개선 섬의 핀 견본은
  // `printPinSwatch` 다.
  function printSwatch({ look, fill, hatch, letter }, x, y, size, pal, recolor) {
    if (PRINT_PIN_LOOKS.includes(look)) return printPinSwatch({ look, fill, letter }, x, y, size, pal)
    const s = size
    const top = y - s / 2
    const nodes = []
    const box = (attrs) => el('rect', { x, y: top, width: s * 1.3, height: s, rx: s * 0.15, ...attrs })
    if (look === 'pre') nodes.push(box({ fill: 'none', stroke: pal['ring-pre'], 'stroke-width': s * 0.18, 'stroke-dasharray': `${s * 0.35} ${s * 0.2}` }))
    else if (look === 'exit') {
      nodes.push(box({ fill: 'none', stroke: pal['ring-exit-outline'], 'stroke-width': s * 0.3 }))
      nodes.push(box({ fill: 'none', stroke: pal['ring-exit'], 'stroke-width': s * 0.16 }))
    } else if (look === 'stopped') {
      nodes.push(box({ fill: pal['unit-default-fill'], stroke: pal.frame, 'stroke-width': s * 0.06 }))
      for (let k = 1; k < 5; k += 1) nodes.push(el('line', { x1: x + (k * s * 1.3) / 5 - s * 0.3, y1: top + s, x2: x + (k * s * 1.3) / 5 + s * 0.3, y2: top, stroke: pal.hatch, 'stroke-width': s * 0.08 }))
    } else if (look === 'offline') {
      const r = s / 2
      nodes.push(el('circle', { cx: x + r, cy: y, r: r * 0.9, fill: pal.surface, stroke: pal.text, 'stroke-width': s * 0.1 }))
      for (const dx of [-0.25, 0.1]) nodes.push(el('rect', { x: x + r + dx * s, y: y - r * 0.45, width: s * 0.14, height: r * 0.9, fill: pal.text }))
    } else if (look === 'flag') {
      const r = s / 2
      nodes.push(el('circle', { cx: x + r, cy: y, r, fill: pal.flag }))
      const mark = el('text', { x: x + r, y, 'font-size': s * 0.8, 'font-weight': 700, 'text-anchor': 'middle', 'dominant-baseline': 'central', fill: pal['flag-ink'] })
      mark.textContent = '!'
      nodes.push(mark)
    } else if (look === 'dim') {
      // 「흐림 = 단축 없음」 — 도면의 흐린 호기(`is-dim`)와 같은 비침.
      nodes.push(box({ fill: printRecolor(fill, recolor) || pal['unit-default-fill'], stroke: pal.frame, 'stroke-width': s * 0.06, opacity: pal['short-dim-opacity'] }))
    } else if (look === 'watch') nodes.push(box({ fill: 'none', stroke: pal['short-imminent'], 'stroke-width': s * 0.26 }))
    else {
      nodes.push(box({ fill: printRecolor(fill, recolor) || pal['unit-default-fill'], stroke: pal.frame, 'stroke-width': s * 0.06 }))
      // 판정 빗금 견본 — 도면과 같은 쪽으로 기운 선(화면 범례의 `hatch` 칸).
      if (hatch) nodes.push(el('path', { d: liveHatch(x, top, s * 1.3, s, s * 0.32), fill: 'none', stroke: pal['unit-default-ink'], 'stroke-opacity': 0.55, 'stroke-width': s * 0.08 }))
    }
    return nodes
  }
  // 핀 견본(제목 칸 SVG, mm) — 화면 범례 `.sle-imp-key` 와 같은 꼴에 분류 글자를 더한다(화면 핀 · 견본은 분류 색만 — UI-ACC-03 예외,
  // 종이는 색 + 글자). 진행 중은 회색 테만 · 완료는 회색으로 찬 원, 숫자 원은 글자색 원 + 「2」, 분류는 분류 색으로 찬 원 + 분류
  // 글자(분류 없음은 회색 · 글자 없음). 색은 이미 밝은 색이다(`printPinMaterial`).
  function printPinSwatch({ look, fill, letter }, x, y, size, pal) {
    const r = size / 2
    const ring = el('circle', { cx: x + r, cy: y, r: r * 0.9 })
    const paint = { 'imp-doing': [pal.surface, pal.muted], 'imp-done': [pal.muted, 'none'], 'imp-cluster': [pal.text, 'none'] }[look]
      || [fill || pal.muted, 'none']
    ring.style.setProperty('fill', paint[0])
    ring.style.setProperty('stroke', paint[1])
    ring.style.setProperty('stroke-width', `${r * 0.3}`)
    const mark = look === 'imp-cluster' ? '2' : look === 'imp-cat' ? String(letter || '') : ''
    if (!mark) return [ring]
    const text = el('text', { x: x + r, y, 'font-size': size * 0.62, 'font-weight': 700, 'text-anchor': 'middle', 'dominant-baseline': 'central' })
    text.style.setProperty('fill', pal.surface)
    text.textContent = mark
    return [ring, text]
  }
  // 쪽 하나의 제목 칸(SVG, mm 단위) — 칸 글 · 범례 견본, 여러 장이면 오른쪽 끝에 전체 속 이 쪽 자리. 자리는 순수 셈
  // `printBandPage`(짜기가 잡은 띠 높이 · 글 폭 그대로)이고 여기서는 그리기만 한다.
  function printBandSvg(plan, page, cells, em, pal, recolor) {
    const width = printRoomW(plan.sheet)
    const height = Math.max(plan.sheet.h - plan.sheet.foot - plan.band.top, 1)
    const layout = printBandPage(plan, cells, page, em)
    const node = el('svg', { class: 'lp-band', viewBox: `0 0 ${width} ${height}` })
    node.setAttribute('style', printPlace(plan.sheet, { left: plan.sheet.left, top: plan.band.top, w: width, h: height }))
    for (const item of layout.items) {
      const size = item.pt * PRINT_PT_MM
      if (item.swatch) {
        for (const part of printSwatch(item.swatch, item.x, item.y, size, pal, recolor)) node.append(part)
      }
      const text = el('text', { x: item.tx, y: item.y, 'font-size': size, 'font-weight': item.weight || 400, 'dominant-baseline': 'central', fill: item.strong ? (pal.accent || pal.text) : pal.text })
      text.textContent = item.text
      node.append(text)
    }
    const mini = layout.mini
    if (mini) {
      node.append(el('rect', { x: mini.x, y: mini.y, width: mini.w, height: mini.h, fill: pal.surface, stroke: pal.frame, 'stroke-width': PRINT_SETTINGS.miniLine }))
      const f = mini.frame
      node.append(el('rect', { x: f.x, y: f.y, width: f.w, height: f.h, fill: pal.text, 'fill-opacity': 0.18, stroke: pal.text, 'stroke-width': PRINT_SETTINGS.miniFrameLine }))
    }
    return node
  }
  // 도면 SVG 한 벌(쪽마다 viewBox 만 바꿔 쓴다) — 화면 SVG 를 떠서 화면 전용 꾸밈 · 글자를 걷고, 이름표 겹을 더한다.
  function printDrawing(plan, em, pal, recolor) {
    const base = svg.cloneNode(true)
    for (const name of ['tabindex', 'role', 'aria-label', 'style', 'viewBox', 'width', 'height']) base.removeAttribute(name)
    base.setAttribute('class', 'sle-canvas lp-map')
    const shown = new Set(printMaterial().units.map((unit) => unit.id))
    const drop = ['.sle-grid > *', '.sle-compare > *', '.sle-overlay > *', '.sle-guides > *', '.sle-short-badges > *',
      '.sle-group-names > *', '.sle-zone-tags > *', '.sle-watches', '.sle-handle', '.sle-focus-ring', '.sle-halo', '.sle-filter-ring', '.sle-corner',
      '.sle-arrival', '.sle-zone-select', '.sle-zone-tag', '.sle-adjusts', '.sle-imp', 'text', 'title']
    for (const selector of drop) for (const node of base.querySelectorAll(selector)) node.remove()
    for (const group of base.querySelectorAll('.sle-unit')) {
      if (!shown.has(group.dataset.id)) { group.remove(); continue }
      group.classList.remove('is-selected', 'is-filter-hit', 'is-filter-out', 'is-hover', 'is-overlap')
    }
    for (const group of base.querySelectorAll('.sle-mark')) group.classList.remove('is-selected', 'is-grouped', 'is-violated', 'is-overlap-live')
    // 모듈로 나뉜 설비(`printPlan` 의 merged) — 첫 모듈 상자를 모듈을 모두 감싼 범위로 넓히고(면 · 글자 색은 그 모듈 것) 나머지
    // 모듈 상자는 걷는다. 테 · 빗금은 짜기가 정한 꼴(`bundle.look` — 모듈 가운데 가장 무거운 상태)대로
    // `PRINT_BUNDLE_LOOKS` class 를 모두 다시 단다(꼴에 없는 것은 걷는다 — 첫 모듈의 반입 전 점선이 반출 노란 테에 섞이지 않게).
    // 「!」 · 운영 비가동은 모듈 가운데 하나라도 있으면 단다(자리는 아래 표지 다시 놓기).
    // 새 색 기준에서 한 객체로 묶은 설비의 면 · 글 · 판정 빗금 · 들여다볼 테는 판정이 있는 첫 모듈 것이다(첫 모듈만 멈춘 묶음이 빈
    // 면으로 남지 않게). 들여다볼 테는 반입 전 점선 테와 섞지 않는다.
    const faceOf = (id) => {
      const bundle = LIVE && (plan.merged || []).find((one) => one.lead === id)
      return (bundle && bundle.ids.map((one) => S.items.get(one)).find((one) => one && one.live)) || S.items.get(id)
    }
    for (const bundle of plan.merged || []) {
      const units = new Map([...base.querySelectorAll('.sle-unit')].map((node) => [node.dataset.id, node]))
      const lead = units.get(bundle.lead)
      for (const id of bundle.ids) if (id !== bundle.lead) units.get(id)?.remove()
      if (!lead) continue
      for (const node of lead.querySelectorAll('.sle-rect, .sle-hatch, .sle-ring-out, .sle-ring')) setBox(node, bundle.x, bundle.top, bundle.w, bundle.h)
      for (const look of PRINT_BUNDLE_LOOKS.flat()) lead.classList.toggle(look, (bundle.look || []).includes(look))
      const face = LIVE && faceOf(bundle.lead)
      if (face) {
        lead.querySelector('.sle-rect').style.fill = face.fill
        lead.classList.toggle('is-watch', Boolean(face.live && face.live.watch) && !lead.classList.contains('is-pre'))
      }
      const badge = (plan.badges || {})[bundle.lead]
      lead.classList.toggle('has-flag', Boolean(badge && badge.flag))
      lead.classList.toggle('is-offline', Boolean(badge && badge.offline))
    }
    for (const node of base.querySelectorAll('*')) {
      for (const prop of ['fill', 'stroke']) {
        const value = node.style.getPropertyValue(prop)
        const next = printRecolor(value, recolor)
        if (value && next !== value) node.style.setProperty(prop, next)
        const attr = node.getAttribute(prop)
        const nextAttr = printRecolor(attr, recolor)
        if (attr && nextAttr !== attr) node.setAttribute(prop, nextAttr)
      }
    }
    const units = (pt) => (pt * PRINT_PT_MM) / plan.mpu
    // 표지(「!」 · 운영 비가동) — 종이 크기로 다시 놓는다(화면은 화면 px 크기).
    for (const [id, badge] of Object.entries(plan.badges || {})) {
      const group = [...base.querySelectorAll('.sle-unit')].find((node) => node.dataset.id === id)
      if (!group) continue
      const flag = group.querySelector('.sle-flag')
      if (flag && badge.flag) {
        const dot = flag.querySelector('.sle-flag-dot')
        dot.setAttribute('cx', badge.flag.cx)
        dot.setAttribute('cy', badge.flag.cy)
        dot.setAttribute('r', badge.r)
        const mark = el('text', { class: 'sle-flag-text', x: badge.flag.cx, y: badge.flag.cy, 'font-size': badge.r * 1.5 })
        mark.textContent = '!'
        flag.append(mark)
        flag.removeAttribute('style')
      }
      const offline = group.querySelector('.sle-offline')
      if (offline && badge.offline) {
        const { cx, cy } = badge.offline
        const r = badge.r
        const dot = offline.querySelector('.sle-offline-dot')
        dot.setAttribute('cx', cx)
        dot.setAttribute('cy', cy)
        dot.setAttribute('r', r)
        offline.querySelectorAll('.sle-offline-bar').forEach((bar, k) => setBox(bar, cx + (k ? 0.18 : -0.46) * r, cy - 0.45 * r, 0.28 * r, 0.9 * r))
        offline.removeAttribute('style')
      }
    }
    // 판정 빗금 · 테 — 모듈 묶음은 감싼 범위로 다시 긋고, 선 색은 밝은 면의 글자색으로, 테는 이름을 덮지 않게 가늘게.
    const inks = (PRINT && PRINT.inks) || {}
    const inkOf = (item) => inks[String(item.fill || '').toUpperCase()] || ''
    for (const group of base.querySelectorAll('.sle-unit')) {
      const item = faceOf(group.dataset.id)
      if (!item || !LIVE) continue
      group.querySelector('.sle-hatch')?.setAttribute('fill', stopHatch(inkOf(item) || item.ink, base))
      if (!item.live) continue
      group.style.removeProperty('--live-fill')
      const box = (plan.merged || []).find((one) => one.lead === group.dataset.id) || { x: item.x, top: svgTop(item), w: item.w, h: item.h }
      if (group.classList.contains('is-watch')) {
        const grow = group.classList.contains('is-exitplan') ? 0 : (PRINT_WATCH_PX / 2) * (25.4 / 96 / plan.mpu)
        group.style.setProperty('--watch-w', `${PRINT_WATCH_PX}px`)
        for (const node of group.querySelectorAll('.sle-ring-out, .sle-ring')) setBox(node, box.x - grow, box.top - grow, box.w + grow * 2, box.h + grow * 2)
      }
      if (!item.live.hatch) continue
      const lines = group.querySelector('.sle-live-hatch') || el('path', { class: 'sle-live-hatch' })
      if (!lines.parentNode) group.querySelector('.sle-hatch').before(lines)
      lines.style.stroke = item.ink
      lines.setAttribute('d', liveHatch(box.x, box.top, box.w, box.h, LIVE_HATCH_STEP))
      if (inkOf(item)) lines.style.stroke = inkOf(item)
    }
    // 들여다볼 테는 종이에서도 호기 겹 위다(`raiseWatch` 와 같은 까닭) — 떠 낸 사본이라 제 상자의 테를 그대로 옮긴다.
    const raised = el('g', { class: 'sle-watches' })
    for (const group of base.querySelectorAll('.sle-unit.is-watch:not(.is-exitplan)')) {
      const rings = el('g', { class: 'sle-watch' })
      rings.style.setProperty('--watch-w', `${PRINT_WATCH_PX}px`)
      for (const [from, name] of [['.sle-ring-out', 'sle-watch-out'], ['.sle-ring', 'sle-watch-in']]) {
        const node = group.querySelector(from)
        node.setAttribute('class', name)
        rings.append(node)
      }
      raised.append(rings)
    }
    if (raised.childElementCount) base.querySelector('.sle-items').after(raised)
    const labels = el('g', { class: 'lp-labels' })
    // 반출/이설 예정 테가 상자 안으로 들어온 만큼(칸) — 그 테에 닿는 이름의 테두리를 가늘게 한다(판정 글 자리는 짜기가 같은 테 몫
    // `printLiveOf` 를 빼고 잡는다).
    const drawn = new Map([...base.querySelectorAll('.sle-unit')].map((node) => [node.dataset.id, node.classList]))
    const exitRim = (id) => {
      const on = drawn.get(id)
      return on && on.contains('is-exitplan') ? (printRimPx(true, on.contains('is-watch')) * 25.4) / 96 / plan.mpu : 0
    }
    // 설비명(모듈로 나뉜 설비는 Main 설비명) — 글자 색은 화면 상자의 글자 색(색 기준 · 지연 · 보관)을 밝은 색으로. 새 색 기준은 면을
    // 준 모듈(`faceOf`)의 글자색이다.
    for (const label of plan.units || []) {
      const live = S.groups.get(label.id)?.querySelector('.sle-label')
      const size = units(label.pt)
      const text = el('text', { class: 'sle-label', 'font-size': size })
      const unit = faceOf(label.id)
      const ink = (unit && inkOf(unit)) || printRecolor((LIVE && unit && unit.ink) || (live && live.style.fill), recolor)
      if (ink) text.style.fill = ink
      const gap = size * PRINT_SETTINGS.lineGap
      label.lines.forEach((line, k) => {
        const span = el('tspan', { x: label.x, y: label.y + (k - (label.lines.length - 1) / 2) * gap })
        span.textContent = line
        text.append(span)
      })
      // 빗금 위 이름 — 밝은 면 색 테를 둘러 선과 떼어 놓는다. 반출/이설 예정은 이름이 테에 닿아 있어 테를 덮지 않게 가늘게 두른다.
      const rim = exitRim(label.id)
      const halo = rim ? 0.15 : 0.35
      if (unit && unit.live && unit.live.hatch) text.setAttribute('style', `${text.getAttribute('style') || ''};paint-order:stroke;stroke:${printRecolor(unit.fill, recolor)};stroke-width:${size * halo};stroke-linejoin:round`)
      labels.append(text)
      // 상태 · 차이 글자 — 짜기가 이름 아래 남은 자리에 놓은 것(`printPlan` 의 units[].live). 자리가 없으면 쓰지 않는다(면 · 테 · 범례가 말한다).
      const said = unit && unit.live && unit.live.text
      const spot = said ? label.live : null
      if (spot) {
        const tone = el('text', { class: 'sle-live-text', x: spot.x, y: spot.y, 'font-size': units(spot.pt) })
        if (ink) tone.style.fill = ink
        if (unit.live.hatch) tone.setAttribute('style', `${tone.getAttribute('style') || ''};paint-order:stroke;stroke:${printRecolor(unit.fill, recolor)};stroke-width:${units(spot.pt) * halo};stroke-linejoin:round`)
        tone.textContent = said
        labels.append(tone)
      }
    }
    // 영역 이름표 — 위 변 안쪽 꼬리표.
    for (const zone of plan.zones || []) {
      const size = units(zone.pt)
      labels.append(el('rect', { class: 'sle-zone-tag', x: zone.x, y: zone.y, width: zone.w, height: zone.h, rx: 0.3 }))
      const text = el('text', { class: 'sle-mark-text sle-zone-name', x: zone.x + size * 0.45, y: zone.y + zone.h / 2, 'font-size': size, 'text-anchor': 'start', 'dominant-baseline': 'central' })
      text.textContent = zone.label
      labels.append(text)
    }
    // 그 밖 요소 이름표.
    for (const caption of printCaptions(plan.view, plan.mpu, plan.markMinPt, em)) {
      const text = el('text', { class: 'sle-mark-text', x: caption.x, y: caption.y, 'font-size': caption.size, 'text-anchor': caption.anchor, 'dominant-baseline': 'central' })
      if (caption.ink) text.style.fill = caption.ink
      text.textContent = caption.text
      labels.append(text)
    }
    // 기둥 이름 — 가운데, 겹치면 비킨 자리(순수 셈).
    for (const column of plan.columns || []) {
      const text = el('text', { class: 'sle-mark-text', x: column.x, y: column.y, 'font-size': units(column.pt), 'text-anchor': 'middle', 'dominant-baseline': 'central' })
      text.textContent = column.label
      labels.append(text)
    }
    base.append(labels)
    // 개선 섬의 핀 겹 — 이름표 위 맨 위 겹(짜기가 이름을 비킨 자리).
    if (plan.pins) base.append(printPinLayer(plan, em, pal))
    return base
  }
  // 개선 핀 겹(SVG, 칸 — 짜기 `printPinSpots` 의 종이 mm 를 1칸 mm 로 나눈다). 비킨 머리의 끌줄 · 닻 점을 먼저, 머리를 위에 그린다.
  // 진행 중은 흰 속에 분류 색 테와 글자, 완료는 분류 색으로 찬 머리에 흰 글자, 분류 없음은 회색 · 글자 없음, 묶음은 글자색 원에 흰
  // 수다 — 빈 · 찬 꼴과 글자 · 수가 함께 가 색만으로 나르지 않는다(UI-ACC-03). 화면 겹(`.sle-imp`)과 class 를 나누지 않는다(그 겹은
  // 떠 낸 사본에서 걷히고 인쇄 서식에서도 숨는다). 칠은 인라인 서식이다 — 인쇄 문서로 옮긴 편집기 서식이 덮지 않게.
  function printPinLayer(plan, em, pal) {
    const look = PRINT_PIN_SETTINGS
    const k = 1 / plan.mpu
    const cats = new Map(printPinMaterial().cats.map((cat) => [cat.id, cat]))
    const layer = el('g', { class: 'lp-pins' })
    const paint = (node, fill, stroke, width) => {
      node.style.setProperty('fill', fill)
      node.style.setProperty('stroke', stroke)
      if (width) node.style.setProperty('stroke-width', `${width}`)
      return node
    }
    for (const pin of plan.pins) {
      if (!pin.moved) continue
      layer.append(paint(el('line', { x1: pin.ax * k, y1: pin.ay * k, x2: pin.hx * k, y2: pin.hy * k }), 'none', pal.text, look.lineMm * k))
      layer.append(paint(el('circle', { cx: pin.ax * k, cy: pin.ay * k, r: (look.anchorMm / 2) * k }), pal.text, 'none'))
    }
    for (const pin of plan.pins) {
      const single = pin.count === 1
      const r = (single ? look.headMm : look.countMm) / 2
      const cat = single ? cats.get(pin.cat) : null
      const color = (cat && cat.color) || pal.muted
      const head = el('circle', { class: single ? 'lp-pin' : 'lp-pin-count', cx: pin.hx * k, cy: pin.hy * k, r: (r - look.lineMm / 2) * k })
      const mark = single ? String((cat && cat.letter) || '') : String(pin.count)
      let ink = pal.surface
      if (!single) paint(head, pal.text, pal.surface, look.lineMm * k)
      else if (pin.state === 'done') paint(head, color, pal.surface, look.lineMm * k)
      else {
        paint(head, pal.surface, color, look.lineMm * 1.6 * k)
        ink = color
      }
      head.dataset.nos = pin.nos.join(' ')
      layer.append(head)
      if (!mark) continue
      // 글자는 머리 안(지름의 0.7)에 들게 줄인다 — 세 자리 수도 원을 넘지 않는다.
      const size = Math.min(look.fontPt * PRINT_PT_MM, (r * 1.4) / Math.max(em(mark, 700), 1e-9))
      const text = el('text', { x: pin.hx * k, y: pin.hy * k, 'font-size': size * k, 'font-weight': 700, 'text-anchor': 'middle', 'dominant-baseline': 'central' })
      text.style.setProperty('fill', ink)
      text.textContent = mark
      layer.append(text)
    }
    return layer
  }
  // 인쇄 전용 문서 글 — 쪽마다 도면 SVG(viewBox = 그 쪽 범위) + 제목 칸. 서식을 읽지 못하면 null(그리면 테 · 표지가 망가진다).
  function printDocument(plan, em) {
    const css = printHostCss()
    if (!css) return null
    const pal = (PRINT && PRINT.palette) || {}
    const recolor = (PRINT && PRINT.recolor) || {}
    const drawing = printDrawing(plan, em, pal, recolor)
    const serial = new XMLSerializer()
    const sheets = plan.pages.map((page) => {
      const map = drawing.cloneNode(true)
      const w = page.window
      map.setAttribute('viewBox', `${w.x} ${w.top} ${w.w} ${w.h}`)
      map.setAttribute('preserveAspectRatio', 'xMidYMid meet')
      map.setAttribute('style', printPlace(plan.sheet, page.map))
      const cells = printBandCells({ mm: plan.mpu.toFixed(2), page: page.index + 1, pages: plan.pages.length, prefix: plan.prefix, missing: plan.missing })
      const band = printBandSvg(plan, page, cells, em, pal, recolor)
      return `<div class="lp-sheet">${serial.serializeToString(map)}${serial.serializeToString(band)}</div>`
    })
    const vars = Object.entries(pal).map(([name, value]) => `--sle-${name}: ${String(value).replace(/[;<>{}]/g, '')};`).join(' ')
    const words = (PRINT && PRINT.words) || {}
    const title = String(words.title || '').replace(/[<>&]/g, '')
    return [
      '<!doctype html><html lang="ko"><head><meta charset="utf-8">',
      `<title>${title}</title>`,
      `<style>${css.replace(/<\/style/gi, '')}\n${printPageCss(plan.sheet)}\n.sle.lp-root { display: block; gap: 0; position: static; font-family: var(--sle-font); color: var(--sle-text); }</style>`,
      `</head><body><div class="sle is-view lp-root" style="${vars.replace(/"/g, '')}">${sheets.join('')}</div></body></html>`,
    ].join('')
  }
  function sendPrintNote(body) {
    const later = typeof queueMicrotask === 'function' ? queueMicrotask : setTimeout
    later(() => setTriggerValue('printNote', { epoch: S.epoch, ...body }))
  }
  // 「인쇄」 — 문서를 짓고 숨은 iframe 에 실어 그 창의 인쇄를 부른다. 앞 인쇄 틀이 남았으면 걷는다.
  function runPrint() {
    const choice = { ...S.printChoice }
    let doc = null
    let plan = null
    try {
      const em = printEm()
      plan = printPlanFor(choice, printMaterial(), em)
      doc = plan ? printDocument(plan, em) : null
    } catch (error) {
      doc = null
    }
    setPrintOpen(false, true)
    if (!doc) { sendPrintNote({ failed: true }); return }
    if (S.printFrame) S.printFrame.remove()
    const frame = document.createElement('iframe')
    frame.className = 'sle-print-frame'
    frame.setAttribute('aria-hidden', 'true')
    frame.setAttribute('tabindex', '-1')
    // 쪽 칸이 창 크기의 100% 라 틀도 용지 크기로 둔다(보이지 않고 눌림도 받지 않는다 — `.sle-print-frame`).
    frame.style.width = `${plan.sheet.w}mm`
    frame.style.height = `${plan.sheet.h}mm`
    S.printFrame = frame
    const hidden = plan.hidden.length
    frame.onload = () => {
      const win = frame.contentWindow
      // 틀을 걷을 때 인쇄 창에 준 초점(`win.focus()`)을 틀이 쥐고 있었으면 인쇄 전 자리(「레이아웃 인쇄」 단추 — `setPrintOpen`)로
      // 돌린다 — 틀과 함께 걷히면 초점이 body 로 빠져 Esc · 단축키가 편집기에 닿지 않는다.
      const done = () => {
        if (S.printFrame !== frame) return
        const held = frame.getRootNode().activeElement === frame
        frame.remove()
        S.printFrame = null
        if (held) printToggle.focus({ preventScroll: true })
      }
      const go = () => {
        let failed = false
        try {
          win.addEventListener('afterprint', () => setTimeout(done, 0))
          win.focus()
          win.print()
        } catch (error) {
          failed = true
          done()
        }
        if (failed || hidden) sendPrintNote(failed ? { failed: true } : { hidden, minPt: plan.minPt })
      }
      const fonts = win && win.document && win.document.fonts
      if (fonts && fonts.ready) fonts.ready.then(go, go)
      else go()
    }
    frame.srcdoc = doc
    host.append(frame)
  }
  // 설정 판 — 칸마다 고를 단추와 「최소 글자」 숫자 칸. 고른 호기가 없으면 「고른 곳」 은 잠근다.
  const PRINT_FIELDS = [
    ['paper', PRINT_SETTINGS.papers.map((paper) => paper.id)],
    ['pages', PRINT_SETTINGS.pageCounts],
    ['margin', PRINT_SETTINGS.margins],
    ['scope', PRINT_SETTINGS.scopes],
  ]
  const printValueWord = (field, value) => {
    if (field === 'paper') return String(value)
    if (field === 'pages') return `${value}장`
    if (field === 'margin') return value ? `${value}mm` : '표기 자리만'
    return value === 'pick' ? '고른 곳' : '층 전체'
  }
  // 「최소 글자」 칸 — 비면 안내 글이 지금 고른 값에서 종이에 설 가장 작은 설비명 글자(「자동 5.5」)이고, 들지 않아 빠질 설비명이 있으면
  // 칸 곁에 그 수를 값으로 보인다. 단추를 다시 세우지 않는다(값을 적다가 단추를 누를 때 그 단추가 바뀌면 누름이 사라진다).
  const showPrintPt = () => { printMinInput.value = S.printChoice.minPt === null ? '' : String(S.printChoice.minPt) }
  function syncPrintPt() {
    let plan = null
    try {
      plan = printPlanFor(S.printChoice, printMaterial(), printEm())
    } catch (error) {
      plan = null
    }
    if (!isFocused(printMinInput)) showPrintPt()
    printMinInput.placeholder = plan && plan.leastPt ? `자동 ${plan.leastPt}` : '자동'
    const left = plan ? plan.hidden.length : 0
    printMiss.hidden = !left
    printMiss.textContent = left ? `이름 빠짐 ${left}` : ''
  }
  // 칸마다 고를 단추 하나(감싼 풍선 칸 속) — 처음 열 때와 그 칸의 고를 값 목록이 바뀐 때만 세운다.
  function printButton(field, value) {
    const spot = document.createElement('span')
    spot.className = 'sle-tiphost'
    spot.setAttribute('aria-describedby', 'sle-tip')
    const button = document.createElement('button')
    button.type = 'button'
    button.setAttribute('role', 'radio')
    button.dataset.pick = `${field}|${value}`
    spot.append(button)
    bindTip(spot)
    return button
  }
  // 고를 값이 같으면 선 단추를 그대로 두고 표시 · 잠금 · 누름만 고친다 — 회차마다(저절로 다시 묻는 색 기준 등) 단추를 다시
  // 세우면 초점을 쥔 단추가 사라져 Esc 가 판에 닿지 않고, 새 단추로 초점을 옮겨 주면 화면 읽기가 같은 이름을 또 읽는다.
  // 누름 함수는 이 회차의 것으로 바꿔 단다(지난 회차의 data 를 쥐지 않게).
  function syncPrint() {
    if (!printOpen()) return
    const choice = S.printChoice
    const picked = expanded(selectedItems()).length > 0
    if (choice.scope === 'pick' && !picked) choice.scope = 'floor'
    for (const [field, values] of PRINT_FIELDS) {
      const box = printPanel.querySelector(`[data-field="${field}"]`)
      const picks = values.map((value) => `${field}|${value}`)
      let buttons = [...box.querySelectorAll('button[data-pick]')]
      if (buttons.length !== picks.length || buttons.some((button, at) => button.dataset.pick !== picks[at])) {
        buttons = values.map((value) => printButton(field, value))
        box.replaceChildren(...buttons.map((button) => button.parentElement))
      }
      values.forEach((value, at) => {
        const button = buttons[at]
        setAttr(button, 'aria-checked', String(choice[field] === value))
        setText(button, printValueWord(field, value))
        button.onclick = () => {
          S.printChoice = printChoice({ ...S.printChoice, [field]: value })
          rememberPrint()
          syncPrint()
        }
        if (field === 'scope' && value === 'pick') lockWith(button, picked ? '' : noPickReason(selectedItems()))
      })
    }
    syncPrintPt()
    lockWith(printGo, PRINT ? '' : '인쇄 재료 없음')
  }
  S.printSync = syncPrint
  printMinInput.min = String(PRINT_SETTINGS.minPtRange[0])
  printMinInput.max = String(PRINT_SETTINGS.minPtRange[1])
  // 칸 범위 밖 값은 끝 값으로, 소수는 반올림해 적는다(`printMinPt`) — 초점이 남아 있어도 쓴 값을 바로 보인다.
  printMinInput.onchange = () => {
    S.printChoice = printChoice({ ...S.printChoice, minPt: printMinInput.value })
    showPrintPt()
    rememberPrint()
    syncPrintPt()
  }
  // Enter 도 값을 정하고 초점은 칸에 남긴다 — 초점을 놓으면 판 밖으로 빠져 Esc 가 판에 닿지 않는다.
  printMinInput.onkeydown = (event) => { if (event.key === 'Enter') printMinInput.onchange() }
  function placePrint() {
    printPanel.style.left = ''
    const frame = bodyBox.getBoundingClientRect()
    const anchor = printToggle.getBoundingClientRect()
    const width = printPanel.offsetWidth
    printPanel.style.left = `${Math.round(Math.max(8, Math.min(anchor.left - frame.left, frame.width - width - 8)))}px`
  }
  function setPrintOpen(open, focusBack) {
    printPanel.hidden = !open
    printToggle.setAttribute('aria-expanded', String(open))
    if (open) {
      if (keysOpen()) setKeysOpen(false, false)
      syncPrint()
      placePrint()
    }
    if (!open && focusBack) printToggle.focus({ preventScroll: true })
  }
  lockWith(printToggle, PRINT ? '' : '인쇄 재료 없음')
  printToggle.onclick = () => setPrintOpen(!printOpen(), false)
  q('.sle-print-close').onclick = () => setPrintOpen(false, true)
  printGo.onclick = () => runPrint()
  // 판 안의 키는 도면 단축키(확대 · 화면 옮기기)로 새지 않는다. Esc 는 판을 닫는다.
  printPanel.onkeydown = (event) => {
    if (event.key === 'Escape') { event.preventDefault(); setPrintOpen(false, true) }
    event.stopPropagation()
  }
  S.printOutside = (event) => {
    const path = event.composedPath()
    if (printOpen() && !path.includes(printPanel) && !path.includes(printToggle)) setPrintOpen(false, false)
  }
  if (!S.onPrintPointer) {
    S.onPrintPointer = (event) => S.printOutside(event)
    document.addEventListener('pointerdown', S.onPrintPointer, true)
  }
  if (printOpen()) syncPrint()

  // ---------------------------------------------------------------- 화면 고정(도구 줄 「화면 고정」)
  // 켜면 본문 스크롤 칸을 굴려 편집기 맨 위를 가림 끝(화면 탭 줄 아래) + 8px 에 맞추고, `<html data-space-lock="1">` 을 달아
  // 페이지 서식(파이썬 `space_lock_style`)이 본문 스크롤을 막게 한다 — 다른 화면으로 가면 그 서식이 사라져 정리 함수가 돌지
  // 않아도 풀린다. 무대는 창 높이에 맞춘다(고른 높이·기억은 그대로). 고정은 이 마운트에만 둔다 — 다시 마운트되면(층·FAB 바꾸기,
  // 배치 편집 켜고 끄기) 풀린 채다. Streamlit DOM 에 기대는 곳(1.63 — 판올림에서 다시 본다): 본문 스크롤 칸
  // `section[data-testid="stMain"]`, 화면 탭 줄 `.st-key-page_tabs_strip`(sticky), 본문 내용 상자
  // `[data-testid="stMainBlockContainer"]`, 컴포넌트가 같은 문서라 `document` 를 본다.
  // 고정 깃발(`hostLock` — React 판 주인)은 Streamlit DOM 대신 섬 칸(그림자 뿌리 주인)을 품은 가장 가까운 스크롤 칸을 굴린다. 머리 띠 ·
  // 탭 줄은 그 칸 밖 고정 틀이라 가림 끝은 그 칸 위 끝이고, 막는 것도 그 칸 하나다(속성 — 숨은 다른 화면 칸에는 닿지 않는다). 칸 안이
  // 바뀌는 것은 그 칸의 아이들 크기로 본다.
  const docEl = document.documentElement
  const islandOwner = HOST_LOCK && parentElement.host instanceof Element ? parentElement.host : null
  if (!S.lockReady) {
    S.lockReady = true
    if (!S.lock) docEl.removeAttribute(LOCK_ATTR)
  }
  // 섬 칸을 품은 가장 가까운 스크롤 칸 — 고정이 막은 칸(속성을 단 칸)도 그 칸이다.
  function hostScroller() {
    for (let node = islandOwner ? islandOwner.parentElement : null; node && node !== docEl; node = node.parentElement) {
      const flow = typeof window.getComputedStyle === 'function' ? window.getComputedStyle(node).overflowY : ''
      if (flow === 'auto' || flow === 'scroll' || node.hasAttribute(LOCK_ATTR)) return node
    }
    return null
  }
  const mainScroller = () => islandOwner ? S.lockScroller || hostScroller() : document.querySelector('[data-testid="stMain"]')
  // 고정 깃발 판 — 막은 스크롤 칸을 쥐고(속성) 풀 때 · 내릴 때 걷는다.
  function holdScroller(on) {
    if (S.lockScroller) S.lockScroller.removeAttribute(LOCK_ATTR)
    S.lockScroller = on && islandOwner ? hostScroller() : null
    if (S.lockScroller) S.lockScroller.setAttribute(LOCK_ATTR, '1')
  }
  // 가림 끝(창 위에서 px) — 화면 탭 줄이 sticky 면 붙었을 때의 아래 끝(본문 칸 위 + 붙는 top + 높이), 아니면 지금 아래 끝. 고정 깃발
  // 판은 스크롤 칸 위 끝이다.
  function coverBottom() {
    if (islandOwner) {
      const main = mainScroller()
      return main ? main.getBoundingClientRect().top : 0
    }
    const strip = document.querySelector('.st-key-page_tabs_strip')
    if (!strip) return 0
    const rect = strip.getBoundingClientRect()
    const style = typeof window.getComputedStyle === 'function' ? window.getComputedStyle(strip) : null
    const stuck = style && style.position === 'sticky' ? parseFloat(style.top) : NaN
    if (!Number.isFinite(stuck)) return rect.bottom
    const main = mainScroller()
    return (main ? main.getBoundingClientRect().top : 0) + stuck + rect.height
  }
  // 고정 맞춤 자리 — 고정 깃발 판은 스크롤 칸 안 저장 줄 표지(`data-space-lock-frame` — React 판 화면 저장 줄)가 편집기 위에
  // 서 있으면 그 줄 위 끝이다(저장 줄 · 도구 줄 · 도면을 한 틀로 고정 — 2026-12-13 보드 D6-BULK ① 가 「남김」). 아니면 편집기 맨 위.
  function lockAnchor() {
    const main = islandOwner ? mainScroller() : null
    const frame = main ? main.querySelector('[data-space-lock-frame]') : null
    return frame && frame.getBoundingClientRect().top <= host.getBoundingClientRect().top ? frame : host
  }
  // 고정 중이면 위 「저장 안 한 배치」 상자가 화면 밖이다 — 「화면 고정」 단추의 점과 풍선이 말한다(저장 줄이 틀 안에 남으면 서지 않는다).
  function showLockMark() {
    const offScreen = Boolean(S.lock && data.pendingSave && lockAnchor() === host)
    lockDot.hidden = !offScreen
    setAttr(lockButton, 'title', offScreen ? `저장 안 한 배치가 있습니다 — 화면 고정을 풀고 위 상자에서 저장합니다 · ${S.lockTip}` : S.lockTip)
  }
  function alignLock() {
    if (!S.lock) return
    const main = mainScroller()
    const top = lockTop(coverBottom())
    const anchor = lockAnchor()
    const offset = stage.getBoundingClientRect().top - anchor.getBoundingClientRect().top
    S.lockH = lockHeight(window.innerHeight, top + offset, statusBox.getBoundingClientRect().height, MIN_DRAG_H)
    setStageHeight(S.lockH)
    if (main) {
      const delta = anchor.getBoundingClientRect().top - top
      if (Math.abs(delta) >= 1) main.scrollTop += delta
    }
    if (measurePort()) applyView()
  }
  // 고정 중 위 칸(저장 안 한 배치 상자 등)이 서거나 사라져 편집기가 밀리면 다시 맞춘다 — 본문 내용 상자의 크기 관찰.
  function watchMain(on) {
    if (S.mainRo) S.mainRo.disconnect()
    S.mainRo = null
    if (!on || typeof ResizeObserver !== 'function') return
    const main = islandOwner ? mainScroller() : null
    const boxes = islandOwner ? (main ? [...main.children] : []) : [document.querySelector('[data-testid="stMainBlockContainer"]')]
    if (!boxes.length || !boxes[0]) return
    S.mainRo = new ResizeObserver(() => {
      if (S.lockFrame) return
      S.lockFrame = requestAnimationFrame(() => {
        S.lockFrame = 0
        if (S.lock && S.relock) S.relock()
      })
    })
    for (const box of boxes) S.mainRo.observe(box)
  }
  function setLock(on) {
    S.lock = Boolean(on)
    host.classList.toggle('is-locked', S.lock)
    lockButton.setAttribute('aria-pressed', String(S.lock))
    if (S.lock) {
      docEl.setAttribute(LOCK_ATTR, '1')
      holdScroller(true)
      alignLock()
    } else {
      docEl.removeAttribute(LOCK_ATTR)
      holdScroller(false)
      S.lockH = null
      if (fitStage()) applyView()
    }
    watchMain(S.lock)
    showLockMark()
  }

  // ---------------------------------------------------------------- 두 옆 칸(왼쪽 도구 · 오른쪽 미배치)
  // 접힌 단추를 누르면 펴고 칸 머리 끝 단추로 접는다. 초점은 짝 단추로 옮긴다. 좁은 화면 겹침 서랍은 Esc 로도 접는다(넓은 화면의
  // 고정 칸은 Esc 가 검색어·선택 풀기다).
  for (const [side, box] of [['left', leftSide], ['right', drawer]]) {
    if (!box) continue
    const strip = box.querySelector('.sle-side-strip')
    const fold = box.querySelector('.sle-side-fold')
    strip.onclick = () => {
      setPanelOpen(side, true)
      fold.focus({ preventScroll: true })
    }
    fold.onclick = () => {
      setPanelOpen(side, false)
      strip.focus({ preventScroll: true })
    }
    box.onkeydown = (event) => {
      if (event.key !== 'Escape' || !isNarrow() || !panelOpen(side) || S.drag) return
      event.preventDefault()
      event.stopPropagation()
      setPanelOpen(side, false)
      strip.focus({ preventScroll: true })
    }
  }
  bindSplit('left')
  bindSplit('right')
  applySections()
  drawLegend()
  // 왼쪽 칸 이름 — 층 보기는 범례 하나라 「범례」, 편집은 「도구」.
  const leftName = VIEW ? '범례' : '도구'
  setText(q('.sle-side.is-left .sle-side-title'), leftName)
  setText(q('.sle-side.is-left .sle-side-strip-text'), leftName)
  setAttr(leftSide, 'aria-label', VIEW ? '범례 칸' : '도구 칸')
  setAttr(leftSplit, 'aria-label', VIEW ? '왼쪽 범례 칸 폭' : '왼쪽 도구 칸 폭')
  lockButton.onclick = () => setLock(!S.lock)
  host.classList.toggle('is-locked', S.lock)
  lockButton.setAttribute('aria-pressed', String(Boolean(S.lock)))
  S.relock = alignLock
  traySearch.value = S.trayQuery || ''
  traySearch.oninput = () => {
    S.trayQuery = traySearch.value
    applyTrayFilter()
    trayScroll.scrollTop = 0
  }
  // 검색어가 있으면 Esc 는 서랍을 접기 전에 검색어부터 지운다.
  traySearch.onkeydown = (event) => {
    if (event.key !== 'Escape' || !traySearch.value) return
    event.preventDefault()
    event.stopPropagation()
    traySearch.value = ''
    S.trayQuery = ''
    applyTrayFilter()
  }
  layoutPanels()

  // ---------------------------------------------------------------- 「호기 정보」 창(층 보기·편집 — 브라우저 안에서만)
  // 도면 위에 겹친 창(`.sle-sheet` — 편집기 몸 안에 묶임)이다. 「고른 호기」 는 도면에서 고른 호기의 칸(21칸 —
  // 모듈이면 같은 Main 설비 줄 전부, 편집에서 여럿 고르면 여러 줄), 「필터」 는 칸 머리 ▾ 로 거른(엑셀 자동 필터 꼴 — 칸 안 OR,
  // 칸끼리 AND, 날짜·숫자 칸은 범위도) 호기 목록이다. 필터가 걸린 동안 맞는 호기에 테(`is-filter-hit`)를 두르고 나머지를
  // 흐린다(`is-filter-out` — 필요 단축 흐림과 곱해진다). 편집에서는 오른쪽 미배치 칸 칩도 테를 두르고 칸 머리에 맞는 수를 단다.
  // 창을 닫으면 강조를 끄고 필터는 남긴다(다시 열면 돌아온다), 접으면 강조는 남는다. 목록 줄을 누르면 그 호기를 고르고 화면을
  // 그리로 옮긴다(보기는 필요 단축 칸으로도 알린다 — `notePick`). 읽기만이라 편집 권한과 상관없이 같다.
  function sheetLoad() {
    if (!S.sheetState) {
      let raw = null
      try {
        raw = window.sessionStorage.getItem(SHEET_STATE_KEY)
      } catch {
        raw = null
      }
      S.sheetState = storedSheetState(raw)
    }
    if (!S.sheetWin) {
      let raw = null
      try {
        raw = window.localStorage.getItem(SHEET_WIN_KEY)
      } catch {
        raw = null
      }
      S.sheetWin = storedSheetWin(raw)
    }
  }
  function sheetSaveState() {
    try {
      window.sessionStorage.setItem(SHEET_STATE_KEY, JSON.stringify(S.sheetState))
    } catch {
      // 이 마운트 안에서만 기억한다.
    }
  }
  function sheetSaveWin() {
    try {
      window.localStorage.setItem(SHEET_WIN_KEY, JSON.stringify(S.sheetWin))
    } catch {
      // 이 마운트 안에서만 기억한다.
    }
  }
  // data `sheet` 를 받는다 — 같은 값이면 그대로(회차마다 오지만 기준일·필터·편집본이 바뀐 회차에만 다르다).
  function adoptSheet() {
    const key = SHEET ? JSON.stringify(SHEET) : ''
    if (S.sheetDataKey === key) return
    S.sheetDataKey = key
    S.sheetView = ''
    S.sheetChipKey = ''
    S.sheet = SHEET
      ? {
          columns: SHEET.columns,
          rows: SHEET.rows,
          cut: Number(SHEET.cut) || 0,
          placeIdx: SHEET.columns.findIndex((column) => column.name === SHEET_PLACE),
          // 도면에 선 호기 CSV(파이썬이 지은 글 그대로 — 옛 도면 아래 내려받기와 같은 칸·줄). 없으면 그 줄이 꺼진다.
          csv: SHEET.csv && typeof SHEET.csv.text === 'string' && typeof SHEET.csv.file === 'string' ? SHEET.csv : null,
          csvHidden: sheetCsvHidden(SHEET),
        }
      : null
  }
  // 창의 줄 — 배치 편집에서는 「도면」 칸을 브라우저가 쥔 편집으로 덮어 쓴다(트레이로 뺀 호기는 미배치, 다른 층으로 보낸 호기는
  // 「→ 그 층」). 보기는 받은 그대로다.
  function sheetRows() {
    const sheet = S.sheet
    if (!sheet) return []
    if (VIEW || sheet.placeIdx < 0) return sheet.rows
    return sheet.rows.map((row) => {
      const item = S.items.get(row.id)
      if (!item || !isUnit(item)) return row
      const place = item.moveTo ? `→ ${item.moveTo}` : onCanvas(item) ? '배치' : '미배치'
      if (row.cells[sheet.placeIdx] === place) return row
      const cells = row.cells.slice()
      cells[sheet.placeIdx] = place
      return { ...row, cells }
    })
  }
  // 고른 호기 id(고른 차례 — 마지막에 누른 것이 앞) — 보기 · 편집 모두 Ctrl · Shift+누르기로 여럿(모듈 묶음은 묶음에 하나 — 줄은
  // 형제까지 `pickedRows` 가 붙인다). 창 「고른 호기」 탭이 이 가운데 무엇을 보이나는 `sheetPickIds`.
  function pickedUnitIds() {
    const ids = [...S.selection].filter((id) => isUnit(S.items.get(id) || {}))
    if (S.selected && ids.includes(S.selected)) return [S.selected, ...ids.filter((id) => id !== S.selected)]
    return ids
  }
  // 도면 강조 — 창이 열려 있고(접힘 포함) 「도면에서 강조」 가 켜졌고 필터가 걸렸을 때 맞는 호기 id 묶음, 아니면 null.
  function currentHits() {
    const state = S.sheetState
    if (!S.sheet || !state || !state.open || !state.hl) return null
    return sheetHits(sheetRows(), S.sheet.columns, state.filters)
  }
  function paintFilter(group, id) {
    const item = S.items.get(id)
    if (!group || !item || !isUnit(item)) return
    const hits = S.filterHits
    const state = !hits ? '' : hits.has(id) ? 'hit' : 'out'
    if (group.__filter === state) return
    group.__filter = state
    group.classList.toggle('is-filter-hit', state === 'hit')
    group.classList.toggle('is-filter-out', state === 'out')
    if (group.__watchRing) group.__watchRing.classList.toggle('is-filter-out', state === 'out')
  }
  function paintChipFilter(chip) {
    const hits = S.filterHits
    const hit = Boolean(hits && chip.__ids && chip.__ids.some((id) => hits.has(id)))
    chip.classList.toggle('is-filter-hit', hit)
  }
  // fromUser — 사람이 거른 손길(칸 필터 · 칩 지우기 · 모두 지우기 · 「도면에서 강조」)의 회차다. 그 손길이 바꾼 맞음에만 시선을
  // 끈다(`attractHits`) — 회차 · 페이더 · 받은 표(`adoptSheet`)가 바꾼 강조는 걸지 않는다. 칸 필터 펼침이 열린 동안의 체크는 처음
  // 맞음을 쥐고 있다가 펼침을 닫을 때 한 번 견준다(`closeMenu` → `settleAttract`).
  function refreshHits(fromUser) {
    const before = S.filterHits
    S.filterHits = currentHits()
    for (const [id, group] of S.groups) paintFilter(group, id)
    let inTray = 0
    for (const chip of trayList.children) {
      paintChipFilter(chip)
      if (chip.classList.contains('is-filter-hit')) inTray += chip.__ids.filter((id) => S.filterHits.has(id)).length
    }
    trayHits.hidden = !S.filterHits
    setText(trayHits, S.filterHits ? `· 필터 맞음 ${inTray}` : '')
    if (!fromUser) return
    if (S.sheetMenu) {
      if (S.attractBase === undefined) S.attractBase = before || null
      return
    }
    const base = S.attractBase !== undefined ? S.attractBase : before
    S.attractBase = undefined
    attractHits(base, S.filterHits)
  }
  // 펼침을 닫은 뒤 쥐고 있던 맞음과 지금 맞음을 견준다. 닫은 손길이 이어서 다시 걸렀으면(칩 · 모두 지우기) 그 회차가 이미
  // 견주어 쥔 것이 없다.
  function settleAttract() {
    if (S.attractBase === undefined) return
    const base = S.attractBase
    S.attractBase = undefined
    attractHits(base, S.filterHits)
  }
  // ---- 시선 끌기(2026-11-12 Space 시안 보드 답 5-2 · 5-3, 설계 규칙 UI-NAV-02) — 알림 칸 `attract` 와 같은 꼴 · 같은 값(data
  // `attention`). 무대 가장자리(4px 안쪽, 둥글기 14)의 테두리 한 겹이 닿을 테(화면 사각형 — 대상 하나에 하나) 둘레(5px 밖, 둥글기
  // 9)로 모이고(앞 12% 에서 불투명), 닿으면 그 테가 빛 고리로 잠깐 선 뒤 걷힌다. 움직임 줄이기 설정이면 움직이지 않는 윤곽만
  // 선다. 화면 밖 테에는 걸지 않는다. 테는 무대 안 층(`.sle-attract` — 누름을 받지 않음)에 화면 좌표로 서므로 확대 · 이동 · 크기
  // 바뀜(`applyView`) · 새 도면(epoch)이면 곧바로 걷는다(`stopAttract`). tone 은 닿는 테의 색 — 'pick' 선택 강조색 · 'filter'
  // 필터 테 색. 도는 움직임은 `S.attractMotions` 에 둔다(걷을 때 멈춘다).
  const attractKeyOf = (id) => {
    const item = S.items.get(id)
    return item && isUnit(item) && item.group ? `g:${groupKeyOf(item)}` : `u:${id}`
  }
  const attractSeen = (id) => {
    const item = S.items.get(id)
    return Boolean(item) && isUnit(item) && seenModule(item)
  }
  const attractBox = (rects) => ({
    left: Math.min(...rects.map((r) => r.left)), top: Math.min(...rects.map((r) => r.top)),
    right: Math.max(...rects.map((r) => r.right)), bottom: Math.max(...rects.map((r) => r.bottom)),
  })
  function attractStill() {
    if (typeof attractLayer.animate !== 'function') return true
    try {
      return window.matchMedia('(prefers-reduced-motion: reduce)').matches
    } catch {
      return false
    }
  }
  function stopAttract() {
    S.attractRun = (S.attractRun || 0) + 1
    clearTimeout(S.attractTimer)
    S.attractTimer = 0
    for (const motion of S.attractMotions || []) motion.cancel()
    S.attractMotions = []
    if (attractLayer && attractLayer.firstChild) attractLayer.replaceChildren()
  }
  function attractTo(boxes, tone) {
    stopAttract()
    if (!attractLayer || !ATTENTION) return
    const port = stage.getBoundingClientRect()
    const shown = boxes.filter((b) => b.right > port.left && b.left < port.right && b.bottom > port.top && b.top < port.bottom)
    if (!shown.length) return
    const run = S.attractRun
    const ox = port.left + stage.clientLeft
    const oy = port.top + stage.clientTop
    const at = (b, grow) => ({
      left: `${b.left - ox - grow}px`, top: `${b.top - oy - grow}px`,
      width: `${b.right - b.left + grow * 2}px`, height: `${b.bottom - b.top + grow * 2}px`,
    })
    const make = (name, b) => {
      const node = document.createElement('div')
      node.className = tone === 'filter' ? `${name} is-filter` : name
      Object.assign(node.style, at(b, 0))
      attractLayer.append(node)
      return node
    }
    if (attractStill()) {
      for (const b of shown) make('sle-attract-still', b)
      S.attractTimer = setTimeout(() => {
        if (S.attractRun === run) stopAttract()
      }, ATTENTION.still_ms)
      return
    }
    const edge = 4
    const pad = 5
    const w = stage.clientWidth
    const h = stage.clientHeight
    for (const b of shown) {
      const frame = make('sle-attract-frame', b)
      const motion = frame.animate(
        [
          { left: `${edge}px`, top: `${edge}px`, width: `${w - 2 * edge}px`, height: `${h - 2 * edge}px`, borderRadius: '14px', opacity: 0, offset: 0 },
          { opacity: 1, offset: 0.12 },
          { ...at(b, pad), borderRadius: '9px', opacity: 1, offset: 1 },
        ],
        { duration: ATTENTION.attention_ms, easing: ATTENTION.easing, fill: 'both' },
      )
      S.attractMotions.push(motion)
      motion.finished
        .then(() => {
          if (S.attractRun !== run) return null
          const hit = make('sle-attract-hit', b)
          setTimeout(() => hit.remove(), ATTENTION.hit_ms)
          const fade = frame.animate([{ opacity: 1 }, { opacity: 0 }], { duration: ATTENTION.fade_ms, fill: 'forwards' })
          S.attractMotions.push(fade)
          return fade.finished
        })
        .then(() => frame.remove())
        .catch(() => frame.remove())
    }
  }
  // 필터 강조 — 사람이 거른 손길이 바꾼 맞음(`// <attract-pick>` — 이 층 도면에 보이는 대상 5대 이하, 묶음 1대). 닿을 테는 그
  // 대상의 맞은 호기 필터 테(`.sle-filter-ring` — `paintFilter` 가 칠한 뒤라 보인다)를 두른 사각형이다.
  function attractHits(before, after) {
    const keys = new Set(attractPick(before, after, attractKeyOf, attractSeen, ATTRACT_MOST))
    if (!keys.size) return
    const rings = new Map()
    for (const id of after) {
      const key = attractKeyOf(id)
      const ring = keys.has(key) && attractSeen(id) ? S.groups.get(id)?.querySelector('.sle-filter-ring') : null
      if (!ring) continue
      if (!rings.has(key)) rings.set(key, [])
      rings.get(key).push(ring.getBoundingClientRect())
    }
    attractTo([...rings.values()].map(attractBox), 'filter')
  }
  // 줄 누르기 — 고른 것(대상 = 묶음 열쇠)이 바뀌었으면 그 강조 테로. 묶음은 묶음 상자(보기 실선 · 편집 범위 테두리), 낱 호기는
  // 상자다. 같은 묶음의 다른 모듈 줄 · 같은 줄을 다시 누르면 걸지 않는다.
  function attractPicked(before, item) {
    const after = [...S.selection]
    if (attractPick(before, after, attractKeyOf, () => true, ATTRACT_MOST).length) attractRing(item)
  }
  // 지금 고른 것의 강조 테(묶음 상자 · 낱 호기 상자)로 시선을 한 번 끈다 — 「설비 찾기」 는 같은 호기를 다시 골라도 부른다(`applyFocus`).
  function attractRing(item) {
    const ring = overlay.querySelector('.sle-group-box') || S.groups.get(item.id)?.querySelector('.sle-rect')
    if (ring) attractTo([ring.getBoundingClientRect()], 'pick')
  }
  // 창 처음 자리·크기 — 무대 왼쪽 아래, 720×320(무대·몸이 작으면 줄인다).
  function sheetDefault() {
    const bodyH = bodyBox.clientHeight || 0
    const w = Math.min(SHEET_DEF_W, Math.max(SHEET_MIN_W, (stage.clientWidth || 0) - 16))
    const h = Math.min(SHEET_DEF_H, Math.max(SHEET_MIN_H, bodyH - 16))
    return { x: (stage.offsetLeft || 0) + 8, y: bodyH - h - 8, w, h }
  }
  function layoutSheet() {
    if (!sheetBox || sheetBox.hidden) return
    const head = sheetHead.offsetHeight || SHEET_HEAD_PX
    const geom = clampSheet(S.sheetWin, sheetDefault(), bodyBox.clientWidth || 0, bodyBox.clientHeight || 0, SHEET_MIN_W, SHEET_MIN_H, head)
    S.sheetGeom = geom
    sheetBox.classList.toggle('is-min', Boolean(S.sheetWin.min))
    sheetMin.setAttribute('aria-expanded', String(!S.sheetWin.min))
    sheetMin.setAttribute('aria-label', S.sheetWin.min ? '호기 정보 창 펴기' : '호기 정보 창 접기')
    sheetMin.textContent = S.sheetWin.min ? '□' : '–'
    sheetBox.style.left = `${geom.x}px`
    sheetBox.style.top = `${geom.y}px`
    sheetBox.style.width = `${geom.w}px`
    sheetBox.style.height = S.sheetWin.min ? '' : `${geom.h}px`
    if (S.sheetMenu) placeMenu()
  }
  function setSheetNote(text) {
    setText(sheetNote, text || '')
  }
  // 창을 그린다. 같은 그림(탭·줄·필터·칸 값)이면 표를 다시 만들지 않고 고른 줄 표시만 고친다. 끄는 동안은 쉰다(놓으면
  // 상태 줄과 함께 다시 부른다).
  function renderSheet(fromUser) {
    if (!sheetBox) return
    sheetLoad()
    const state = S.sheetState
    const open = Boolean(S.sheet && state.open)
    sheetToggle.hidden = !S.sheet
    sheetToggle.setAttribute('aria-pressed', String(open))
    if (sheetBox.hidden === open) {
      sheetBox.hidden = !open
      if (open) layoutSheet()
    }
    if (!open) {
      closeMenu()
      closeCsvMenu()
      refreshHits(fromUser)
      return
    }
    if (S.drag) return
    const rows = sheetRows()
    const columns = S.sheet.columns
    const ids = sheetPickIds(pickedUnitIds(), VIEW)
    const picked = pickedRowsMany(rows, ids)
    const active = sheetActive(columns, state.filters)
    const matched = active.length ? sheetMatch(rows, columns, state.filters) : rows
    const filterTab = state.tab === 'filter'
    sheetBox.dataset.tab = state.tab
    for (const tab of sheetTabs) {
      const on = tab.dataset.tab === state.tab
      tab.setAttribute('aria-selected', String(on))
      tab.tabIndex = on ? 0 : -1
      const n = tab.dataset.tab === 'filter' ? (active.length ? matched.length : '') : picked.length || ''
      setText(tab.querySelector('.sle-sheet-tab-n'), String(n))
    }
    // 위 줄 — 필터: 걸린 칸 칩(누르면 그 칸 필터를 지움)·모두 지우기·강조 체크·맞는 수, 고른 호기: 고른 수.
    const shown = filterTab ? matched : picked
    // 「CSV」 의 「보이는 줄」 은 지금 탭에 보이는 줄이다.
    S.sheetShown = shown
    if (filterTab) {
      const counts = S.sheet.placeIdx >= 0 ? countBy(matched, S.sheet.placeIdx) : new Map()
      const parts = [`${active.length ? '맞음' : '전체'} ${matched.length}줄`]
      for (const [place, n] of counts) parts.push(`${place || '자리 모름'} ${n}`)
      setText(sheetCount, parts.join(' · '))
    } else setText(sheetCount, picked.length ? `고른 호기 ${ids.length}개 · ${picked.length}줄` : '')
    const chipKey = JSON.stringify(active.map((name) => [name, state.filters[name]]))
    if (S.sheetChipKey !== chipKey) {
      S.sheetChipKey = chipKey
      sheetChips.replaceChildren(...active.map((name) => {
        const rule = state.filters[name]
        const chip = document.createElement('button')
        chip.type = 'button'
        chip.className = 'sle-sheet-chip'
        chip.dataset.col = name
        // 값은 열쇠(소문자)가 아니라 이 층에서 처음 만난 꼴로 보인다(이 층에 없는 값은 열쇠 그대로).
        const index = columns.findIndex((column) => column.name === name)
        const shownAs = new Map(index >= 0 ? distinctValues(rows, index, columns[index].type).map((value) => [value.key, value.text]) : [])
        const words = []
        if (Array.isArray(rule.values)) words.push(rule.values.length ? rule.values.map((key) => shownAs.get(key) || (key === '' ? '(빈칸)' : key)).join(', ') : '없음')
        if (sheetRangeOn(rule)) words.push(`${rule.from || ''}~${rule.to || ''}`)
        chip.textContent = `${name}: ${words.join(' · ')} ×`
        chip.title = `${name} 필터 지우기`
        return chip
      }))
    }
    sheetClear.disabled = !active.length
    sheetHl.checked = Boolean(state.hl)
    // 표 — 같은 그림이면 고른 줄 표시만 고친다(받은 표가 바뀌면 `adoptSheet` 가 그림 열쇠를 지운다).
    const placeSig = !VIEW && S.sheet.placeIdx >= 0 ? rows.map((row) => row.cells[S.sheet.placeIdx]).join('|') : ''
    // 칸을 고치는 배치 편집의 「고른 호기」 는 보이는 줄 id 모음(정렬)이 열쇠다 — 같은 묶음 안의 줄을 눌러 고른 호기가 바뀌어도 표를
    // 다시 만들지 않는다(두 번 누르기가 끊기지 않게). 열린 칸이 있으면 닫을 때까지 미룬다(`closeSheetCell`).
    const pickKey = SHEET_EDIT ? shown.map((row) => row.id).sort() : ids
    const viewKey = JSON.stringify([state.tab, filterTab ? state.filters : pickKey, placeSig])
    if (S.sheetView !== viewKey && !S.sheetOpen) {
      S.sheetView = viewKey
      drawSheetTable(columns, shown, filterTab)
      sheetEmpty.hidden = shown.length > 0
      // 빈 결과는 결론 한 줄이다 — 하는 법(필터 바꾸기·호기 누르기)은 Guide 「호기 정보」 창이 말한다(설계 규칙
      // UI-TXT-03 · UI-TXT-04).
      setText(sheetEmpty, filterTab
        ? (rows.length ? '맞는 호기가 없습니다.' : '이 층에 호기가 없습니다.')
        : '고른 호기가 없습니다.')
      // 잘린 줄 수는 값이고, 모든 줄을 받는 자리(「CSV」 펼침)는 풍선이다.
      sheetCut.hidden = !S.sheet.cut
      setText(sheetCut, S.sheet.cut ? `${S.sheet.cut}줄 더 있음` : '')
      setAttr(sheetCut, 'title', S.sheet.cut ? '모든 줄은 제목 줄 「CSV」 → 「도면에 선 호기 · 모든 칸」' : '')
    }
    const current = new Set(ids)
    for (const tr of sheetBodyRows.children) tr.classList.toggle('is-current', current.has(tr.dataset.id))
    paintSheetCells(false)
    if (S.sheetMenu) renderMenu()
    refreshHits(fromUser)
  }
  function drawSheetTable(columns, rows, menus) {
    const filters = S.sheetState.filters
    const head = document.createElement('tr')
    for (const [index, column] of columns.entries()) {
      const th = document.createElement('th')
      th.scope = 'col'
      const name = document.createElement('span')
      name.textContent = column.name
      th.append(name)
      if (menus) {
        const on = sheetRuleOn(filters[column.name])
        const button = document.createElement('button')
        button.type = 'button'
        button.className = on ? 'sle-sheet-funnel is-on' : 'sle-sheet-funnel'
        button.dataset.col = String(index)
        button.setAttribute('aria-haspopup', 'dialog')
        button.setAttribute('aria-label', `${column.name} 필터${on ? ' — 걸림' : ''}`)
        button.title = on ? `${column.name} 필터가 걸렸습니다 — 눌러서 바꾸기` : `${column.name} 필터`
        button.textContent = on ? '▼' : '▾'
        th.append(button)
        if (on) th.classList.add('is-filtered')
      }
      head.append(th)
    }
    sheetHeadRow.replaceChildren(head)
    const body = document.createDocumentFragment()
    for (const row of rows) {
      const tr = document.createElement('tr')
      tr.dataset.id = row.id
      tr.tabIndex = 0
      for (const [index, value] of row.cells.entries()) {
        const td = document.createElement('td')
        const text = sheetText(value)
        td.textContent = text
        if (text.length > 18) td.title = text
        if (typeof value === 'number') td.className = 'is-num'
        // 칸 고치기 표지가 칸 이름 · 받은 글을 읽는다(`paintSheetCell`).
        if (SHEET_EDIT) {
          td.dataset.col = columns[index].name
          td.dataset.shown = text
        }
        tr.append(td)
      }
      body.append(tr)
    }
    sheetBodyRows.replaceChildren(body)
    paintSheetCells(true)
  }
  function openSheet(tab) {
    sheetLoad()
    if (!S.sheet) return
    S.sheetState.open = true
    if (tab) S.sheetState.tab = tab
    if (S.sheetWin.min && tab) {
      S.sheetWin.min = false
      sheetSaveWin()
    }
    sheetSaveState()
    S.sheetView = ''
    renderSheet()
    layoutSheet()
  }
  function closeSheet() {
    sheetLoad()
    S.sheetState.open = false
    sheetSaveState()
    setSheetNote('')
    renderSheet()
  }
  // 도면 점 p(화면 좌표 {x, top})에 선 호기(겹치면 위에 그린 것) — 두 번 누르기가 호기 위였는가(포인터 캡처로 dblclick 의
  // target 은 캔버스다). 보기에서 기준일에 숨은 호기는 건너뛴다.
  function unitAt(p) {
    if (!p) return null
    const y = H() - p.top
    let found = null
    for (const item of S.items.values()) {
      if (!isUnit(item) || !onCanvas(item)) continue
      const group = S.groups.get(item.id)
      if (VIEW && group && group.__visible === false) continue
      if (p.x >= item.x && p.x <= item.x + item.w && y >= item.y && y <= item.y + item.h) found = item
    }
    return found
  }
  // 목록 줄 → 그 호기. 도면에 선 호기는 고르고 화면을 그리로(「고른 곳 보기」 와 같은 여백, 배율은 LIST_ROW_ZOOM 까지),
  // 편집에서 도면에 선 묶음의 좌표 없는 모듈(서랍에 따로 서지 않는다 — `trayKeep`)은 그 모듈을 고르고 화면은 그 묶음으로, 편집의
  // 미배치 호기는 오른쪽 칸 그 칩으로, 그 밖은 창 아래 한 줄로 알린다.
  function goToUnit(id) {
    const own = S.items.get(id)
    const lead = own && isUnit(own) && !VIEW && !onCanvas(own) && !own.moveTo ? placedMembers(own)[0] || null : null
    const item = lead || own
    const row = S.sheet ? sheetRows().find((one) => one.id === id) : null
    const place = row && S.sheet.placeIdx >= 0 ? sheetText(row.cells[S.sheet.placeIdx]) : ''
    setSheetNote('')
    if (item && isUnit(item) && onCanvas(item)) {
      const group = S.groups.get(item.id)
      if (VIEW && group && group.__visible === false) {
        setSheetNote(`${id} — 이 기준일에는 도면에 보이지 않습니다(반입 전 겹침·도면 이탈)`)
        return
      }
      const picked = [...S.selection]
      const keep = Boolean(SHEET_EDIT && S.sheetState && S.sheetState.tab === 'picked')
      setSelection(sheetRowPick(picked, id, keep), id)
      if (VIEW) notePick()
      zoomToBox(bbox(VIEW ? [item] : expanded([item])), LIST_ROW_ZOOM)
      // 창이 그 호기를 덮으면 창이 덮지 않은 띠로 화면을 민다(옮길 수 있는 만큼).
      const rect = group && group.querySelector('.sle-rect').getBoundingClientRect()
      const shift = rect && !S.sheetWin.min ? clearOfSheet(stage.getBoundingClientRect(), sheetBox.getBoundingClientRect(), rect) : null
      if (shift) panBy(shift.dx * unitsPerPx(), shift.dy * unitsPerPx())
      // 화면을 다 옮긴 뒤 바뀐 강조 테에 시선을 끈다.
      attractPicked(picked, item)
      if (lead) setSheetNote(`${id} — 도면에 없음 · Main 설비 ${own.group}`)
      return
    }
    if (item && isUnit(item) && !VIEW && !item.moveTo) {
      select(id)
      setPanelOpen('right', true)
      const chip = [...trayList.children].find((one) => one.__ids && one.__ids.includes(id))
      if (chip) {
        if (chip.hidden && traySearch.value) {
          traySearch.value = ''
          S.trayQuery = ''
          applyTrayFilter()
        }
        const top = chip.offsetTop - trayScroll.offsetTop
        if (top < trayScroll.scrollTop || top + chip.offsetHeight > trayScroll.scrollTop + trayScroll.clientHeight) {
          trayScroll.scrollTop = Math.max(0, top - trayScroll.clientHeight / 3)
        }
        chip.classList.remove('is-flash')
        void chip.offsetWidth
        chip.classList.add('is-flash')
      }
      setSheetNote(`${id} — 오른쪽 미배치 칸에 있습니다`)
      return
    }
    setSheetNote(`${id} — 도면에 없음(${place || '미배치'})`)
  }
  function setRule(name, rule) {
    const kept = {}
    if (Array.isArray(rule.values)) kept.values = rule.values
    if (rangeEnd(rule.from)) kept.from = rangeEnd(rule.from)
    if (rangeEnd(rule.to)) kept.to = rangeEnd(rule.to)
    if (sheetRuleOn(kept)) S.sheetState.filters[name] = kept
    else delete S.sheetState.filters[name]
    sheetSaveState()
    renderSheet(true)
  }
  // ---- 칸 필터 펼침(엑셀 자동 필터 꼴) — 값 목록 체크(개수·찾기), 날짜·숫자 칸은 「부터·까지」 범위. 값 목록은 다른 칸 필터만 지난
  // 줄에서 센다. 모든 값을 고르면 그 칸 값 필터는 풀린다.
  function menuColumn() {
    return S.sheetMenu && S.sheet ? S.sheet.columns[S.sheetMenu.index] || null : null
  }
  function menuValues() {
    const column = menuColumn()
    if (!column) return []
    const base = sheetMatch(sheetRows(), S.sheet.columns, S.sheetState.filters, column.name)
    return distinctValues(base, S.sheetMenu.index, column.type)
  }
  function openMenu(index, anchor) {
    S.sheetMenu = { index, anchor: Number(index), find: '' }
    sheetMenuFind.value = ''
    sheetMenu.hidden = false
    renderMenu()
    placeMenu()
    sheetMenuFind.focus({ preventScroll: true })
  }
  function placeMenu() {
    if (!S.sheetMenu || sheetMenu.hidden) return
    const button = sheetHeadRow.querySelector(`.sle-sheet-funnel[data-col="${S.sheetMenu.index}"]`)
    const box = sheetBox.getBoundingClientRect()
    const at = button ? button.getBoundingClientRect() : box
    const width = Math.min(260, Math.max(200, box.width - 12))
    const left = Math.max(6, Math.min(box.width - width - 6, at.right - box.left - width))
    const top = Math.max(6, at.bottom - box.top + 2)
    sheetMenu.style.left = `${Math.round(left)}px`
    sheetMenu.style.top = `${Math.round(top)}px`
    sheetMenu.style.width = `${Math.round(width)}px`
    sheetMenu.style.maxHeight = `${Math.max(120, Math.round(box.height - top - 6))}px`
  }
  function closeMenu(focusBack) {
    if (!S.sheetMenu) return
    const index = S.sheetMenu.index
    S.sheetMenu = null
    sheetMenu.hidden = true
    if (S.attractBase !== undefined) queueMicrotask(settleAttract)
    if (focusBack) {
      const button = sheetHeadRow.querySelector(`.sle-sheet-funnel[data-col="${index}"]`)
      if (button) button.focus({ preventScroll: true })
    }
  }
  function renderMenu() {
    const column = menuColumn()
    if (!column) { closeMenu(); return }
    const rule = S.sheetState.filters[column.name] || {}
    setText(sheetMenuName, column.name)
    const chosen = Array.isArray(rule.values) ? new Set(rule.values) : null
    const find = S.sheetMenu.find.trim().toLowerCase()
    const nodes = []
    for (const value of menuValues()) {
      if (find && !value.text.toLowerCase().includes(find)) continue
      const label = document.createElement('label')
      label.className = 'sle-sheet-menu-item'
      const box = document.createElement('input')
      box.type = 'checkbox'
      box.dataset.key = value.key
      box.checked = !chosen || chosen.has(value.key)
      const text = document.createElement('span')
      text.textContent = value.text
      const count = document.createElement('span')
      count.className = 'sle-sheet-menu-n'
      count.textContent = String(value.count)
      label.append(box, text, count)
      nodes.push(label)
    }
    if (!nodes.length) {
      const none = document.createElement('p')
      none.className = 'sle-sheet-empty'
      none.textContent = '찾는 값이 없습니다.'
      nodes.push(none)
    }
    // 선 줄과 글 · 값 · 체크가 모두 같으면(회차가 다시 와도 칸 값이 그대로) 다시 세우지 않는다 — 초점을 새 칸에 돌려주면 화면
    // 읽기가 같은 이름을 또 읽는다.
    const shown = [...sheetMenuList.children]
    const boxOf = (row) => row.querySelector('input')
    const same = shown.length === nodes.length && nodes.every((row, at) => shown[at].className === row.className
      && shown[at].textContent === row.textContent && boxOf(shown[at])?.dataset.key === boxOf(row)?.dataset.key
      && boxOf(shown[at])?.checked === boxOf(row)?.checked)
    if (!same) {
      const active = host.getRootNode().activeElement
      const focusedKey = active && sheetMenuList.contains(active) ? active.dataset.key : undefined
      sheetMenuList.replaceChildren(...nodes)
      if (focusedKey !== undefined) {
        const again = [...sheetMenuList.querySelectorAll('input')].find((one) => one.dataset.key === focusedKey)
        if (again) again.focus({ preventScroll: true })
      }
    }
    const ranged = column.type === 'date' || column.type === 'number'
    sheetMenuRange.hidden = !ranged
    if (ranged) {
      const kind = column.type === 'date' ? 'date' : 'number'
      for (const [input, end] of [[sheetMenuFrom, rule.from], [sheetMenuTo, rule.to]]) {
        if (input.type !== kind) input.type = kind
        if (!isFocused(input)) input.value = end || ''
      }
    }
  }
  // 고른 값 묶음 → 그 칸 규칙. 지금 목록 값을 모두 고르면 값 필터를 푼다.
  function setMenuValues(keys) {
    const column = menuColumn()
    if (!column) return
    const all = menuValues().map((value) => value.key)
    const rule = { ...(S.sheetState.filters[column.name] || {}) }
    const every = all.every((key) => keys.has(key))
    if (every) delete rule.values
    else rule.values = all.filter((key) => keys.has(key))
    setRule(column.name, rule)
  }
  function menuChosen() {
    const column = menuColumn()
    const rule = column ? S.sheetState.filters[column.name] || {} : {}
    return Array.isArray(rule.values) ? new Set(rule.values) : new Set(menuValues().map((value) => value.key))
  }
  function visibleMenuKeys() {
    return [...sheetMenuList.querySelectorAll('input')].map((box) => box.dataset.key)
  }
  // ---- 「CSV」 — 도면에 선 호기(파이썬이 지은 글, 모든 칸)와 보이는 줄(창의 칸 — `sheetCsv`). 파일은 브라우저 안에서 만든다(BOM + UTF-8 —
  // 엑셀에서 한글이 깨지지 않게). 접힌 창에서 누르면 창을 편다(펼침이 제목 줄 밑에 선다).
  function closeCsvMenu(focusBack) {
    if (!sheetCsvMenu || sheetCsvMenu.hidden) return
    sheetCsvMenu.hidden = true
    sheetCsvButton.setAttribute('aria-expanded', 'false')
    if (focusBack) sheetCsvButton.focus({ preventScroll: true })
  }
  function openCsvMenu() {
    if (sheetCsvHidden(S.sheet)) return
    closeMenu()
    if (S.sheetWin.min) {
      S.sheetWin.min = false
      sheetSaveWin()
      layoutSheet()
      renderSheet()
    }
    const shown = Array.isArray(S.sheetShown) ? S.sheetShown.length : 0
    sheetCsvAll.disabled = !(S.sheet && S.sheet.csv)
    sheetCsvShown.disabled = !shown
    setText(sheetCsvShown, `보이는 줄 ${shown}줄 · 창의 칸`)
    sheetCsvMenu.hidden = false
    // 펼침 오른쪽 끝을 CSV 단추 오른쪽 끝에 맞춘다(제목 줄 꼴 — 보기 · 편집 · 좁은 창 — 과 상관없이 단추 바로 밑).
    const frame = sheetBox.getBoundingClientRect()
    const anchor = sheetCsvButton.getBoundingClientRect()
    const inner = frame.left + sheetBox.clientLeft + sheetBox.clientWidth
    sheetCsvMenu.style.right = `${Math.max(0, Math.round(inner - anchor.right))}px`
    sheetCsvButton.setAttribute('aria-expanded', 'true')
    const first = [sheetCsvAll, sheetCsvShown].find((button) => !button.disabled)
    if (first) first.focus({ preventScroll: true })
  }
  function saveCsv(text, file) {
    const blob = new Blob([`\ufeff${text}`], { type: 'text/csv;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = file
    link.hidden = true
    sheetBox.append(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(url), 0)
  }
  function downloadCsv(which) {
    const sheet = S.sheet
    if (!sheet) return
    if (sheetCsvHidden(sheet)) {
      closeCsvMenu(false)
      return
    }
    if (which === 'all' && sheet.csv) saveCsv(sheet.csv.text, sheet.csv.file)
    else if (which === 'shown' && Array.isArray(S.sheetShown) && S.sheetShown.length) {
      const base = sheet.csv ? sheet.csv.file.replace(/\.csv$/i, '') : 'space'
      saveCsv(sheetCsv(sheet.columns, S.sheetShown), `${base}_보이는줄.csv`)
    }
    closeCsvMenu(true)
  }
  // Esc 의 창 차례 — 펼침(CSV · 칸 필터)을 먼저, 그다음 창을 닫는다. 창이 닫혀 있으면 false. 창 안의 초점은 창과 함께 사라지니
  // 곁 단추로 옮기고(`focusToggle`), 창 밖의 초점(도면 · 도구 줄)은 제자리에 둔다.
  function escapeSheet(focusToggle) {
    if (!sheetBox || sheetBox.hidden) return false
    if (!sheetCsvMenu.hidden) closeCsvMenu(true)
    else if (S.sheetMenu) closeMenu(true)
    else {
      closeSheet()
      if (focusToggle) sheetToggle.focus({ preventScroll: true })
    }
    return true
  }
  // 창이 열린 동안 초점이 편집기 밖으로 나가면 키가 오지 않아 Esc 가 창에 닿지 않는다 — 그때 초점을 창에 둔다.
  function keepKeysInSheet() {
    if (sheetBox && !sheetBox.hidden && !host.contains(host.getRootNode().activeElement)) sheetBox.focus({ preventScroll: true })
  }
  if (sheetBox) {
    sheetToggle.onclick = () => (S.sheetState && S.sheetState.open ? closeSheet() : openSheet())
    sheetClose.onclick = () => {
      closeSheet()
      sheetToggle.focus({ preventScroll: true })
    }
    sheetMin.onclick = () => {
      sheetLoad()
      S.sheetWin.min = !S.sheetWin.min
      sheetSaveWin()
      closeMenu()
      closeCsvMenu()
      layoutSheet()
    }
    sheetCsvButton.onclick = () => (sheetCsvMenu.hidden ? openCsvMenu() : closeCsvMenu(true))
    sheetCsvMenu.onclick = (event) => {
      const button = event.target.closest ? event.target.closest('[data-csv]') : null
      if (button && !button.disabled) downloadCsv(button.dataset.csv)
    }
    for (const tab of sheetTabs) {
      tab.onclick = () => {
        sheetLoad()
        S.sheetState.tab = tab.dataset.tab === 'filter' ? 'filter' : 'picked'
        sheetSaveState()
        closeMenu()
        closeCsvMenu()
        if (S.sheetWin.min) {
          S.sheetWin.min = false
          sheetSaveWin()
          layoutSheet()
        }
        renderSheet()
      }
    }
    sheetClear.onclick = () => {
      S.sheetState.filters = {}
      sheetSaveState()
      closeMenu()
      renderSheet(true)
    }
    sheetHl.onchange = () => {
      S.sheetState.hl = sheetHl.checked
      sheetSaveState()
      renderSheet(true)
    }
    sheetChips.onclick = (event) => {
      const chip = event.target.closest ? event.target.closest('.sle-sheet-chip') : null
      if (!chip) return
      closeMenu()
      setRule(chip.dataset.col, {})
    }
    sheetHeadRow.onclick = (event) => {
      const button = event.target.closest ? event.target.closest('.sle-sheet-funnel') : null
      if (!button) return
      const index = Number(button.dataset.col)
      if (S.sheetMenu && S.sheetMenu.index === index) closeMenu()
      else openMenu(index, button)
    }
    sheetBodyRows.onclick = (event) => {
      const row = event.target.closest ? event.target.closest('tr[data-id]') : null
      if (!row) return
      // 배치 편집은 한 번 누름이 칸 고르기 + 그 줄 호기로 가기, 같은 칸을 두 번 누르면 연다(`pressSheetCell`).
      const cell = SHEET_EDIT && event.target.closest ? event.target.closest('td[data-col]') : null
      if (cell && pressSheetCell(row.dataset.id, cell.dataset.col)) return
      goToUnit(row.dataset.id)
    }
    // 배치 편집 표 칸의 풍선이 떠 있거나 뜨기를 기다리는 중인가.
    const sheetTipHeld = () => [S.tipFor, S.tipWaitFor].some((spot) => Boolean(spot && spot.matches && spot.matches('.sle-sheet-table td')))
    sheetBodyRows.onpointerover = (event) => {
      const cell = SHEET_EDIT && event.target.closest ? event.target.closest('td[data-tip]') : null
      if (cell) hoverTip(cell)
      else if (sheetTipHeld()) hideTip()
    }
    sheetBodyRows.onpointerleave = () => {
      if (sheetTipHeld()) hideTip()
    }
    sheetBodyRows.onkeydown = (event) => {
      const row = event.target.closest ? event.target.closest('tr[data-id]') : null
      if (!row) return
      if (SHEET_EDIT && keySheetCell(event, row)) return
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault()
        goToUnit(row.dataset.id)
      } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        event.preventDefault()
        const next = event.key === 'ArrowDown' ? row.nextElementSibling : row.previousElementSibling
        if (next) next.focus({ preventScroll: false })
      }
    }
    sheetMenuFind.oninput = () => {
      if (!S.sheetMenu) return
      S.sheetMenu.find = sheetMenuFind.value
      renderMenu()
    }
    sheetMenuList.onchange = (event) => {
      const box = event.target
      if (!box || box.type !== 'checkbox') return
      const keys = menuChosen()
      if (box.checked) keys.add(box.dataset.key)
      else keys.delete(box.dataset.key)
      setMenuValues(keys)
    }
    q('.sle-sheet-menu-every').onclick = () => {
      const keys = menuChosen()
      for (const key of visibleMenuKeys()) keys.add(key)
      setMenuValues(keys)
    }
    q('.sle-sheet-menu-none').onclick = () => {
      const keys = menuChosen()
      for (const key of visibleMenuKeys()) keys.delete(key)
      setMenuValues(keys)
    }
    for (const [input, end] of [[sheetMenuFrom, 'from'], [sheetMenuTo, 'to']]) {
      input.onchange = () => {
        const column = menuColumn()
        if (!column) return
        setRule(column.name, { ...(S.sheetState.filters[column.name] || {}), [end]: input.value })
      }
    }
    q('.sle-sheet-menu-reset').onclick = () => {
      const column = menuColumn()
      if (!column) return
      setRule(column.name, {})
      sheetMenuFind.value = ''
      if (S.sheetMenu) S.sheetMenu.find = ''
      renderMenu()
    }
    q('.sle-sheet-menu-done').onclick = () => closeMenu(true)
    // 창 안의 키는 도면 단축키(호기 옮기기·지우기 …)로 새지 않는다. 배치 편집의 Ctrl(⌘)+Z 만은 입력 칸 밖이면 「되돌리기」
    // 단추와 같은 실행 취소다 — 창 칸 고침도 되돌리기 기록에 든다(입력 칸 안의 Ctrl+Z 는 그 칸의 글 되돌리기 그대로).
    sheetBox.onkeydown = (event) => {
      if (event.key === 'Escape') {
        event.preventDefault()
        // 단축키 판 · 레이아웃 인쇄 판이 열려 있으면 판이 먼저다(도구 줄에서 Tab 으로 창에 들어온 때) — 편집기 몸의 차례와 같다.
        if (keysOpen()) setKeysOpen(false, true)
        else if (printOpen()) setPrintOpen(false, true)
        else escapeSheet(true)
      } else if (sheetEditUndoKey(VIEW, { ctrl: event.ctrlKey, meta: event.metaKey, key: event.key, tag: event.target && event.target.tagName })) {
        event.preventDefault()
        undo()
        keepKeysInSheet()
      }
      event.stopPropagation()
    }
    // 줄 · 단추에서 창 밖으로 초점이 나가면 묶어 두던 칸 확인을 곧바로 보낸다(`sheetLeftSoon`).
    sheetBox.onfocusout = () => sheetLeftSoon()
    // 창의 빈 곳을 누르면 창이 초점을 받는다. 편집기의 초점 못 받는 자리(도구 줄 · 칸의 빈 곳)를 누른 때도 창에 둔다.
    sheetBox.tabIndex = -1
    host.onclick = keepKeysInSheet
    // 펼침 밖을 누르면 펼침을 닫는다(창 안에서).
    sheetBox.onpointerdown = (event) => {
      if (S.sheetMenu && !sheetMenu.contains(event.target) && !(event.target.closest && event.target.closest('.sle-sheet-funnel'))) closeMenu()
      if (!sheetCsvMenu.hidden && !sheetCsvMenu.contains(event.target) && event.target !== sheetCsvButton) closeCsvMenu()
    }
    // 창 옮기기(제목 줄 끌기)·크기 바꾸기(오른쪽 아래 손잡이) — 편집기 몸 안으로 묶고 놓을 때 기억한다.
    const startSheetDrag = (kind) => (event) => {
      if (event.button !== 0) return
      if (kind === 'move' && event.target.closest && event.target.closest('button')) return
      event.preventDefault()
      const handle = kind === 'move' ? sheetHead : sheetGrip
      handle.setPointerCapture(event.pointerId)
      const geom = S.sheetGeom || sheetDefault()
      S.sheetDrag = { kind, pointerId: event.pointerId, x: event.clientX, y: event.clientY, geom: { ...geom } }
      sheetBox.classList.add(kind === 'move' ? 'is-moving' : 'is-sizing')
    }
    const moveSheetDrag = (event) => {
      const drag = S.sheetDrag
      if (!drag || event.pointerId !== drag.pointerId) return
      const dx = event.clientX - drag.x
      const dy = event.clientY - drag.y
      if (drag.kind === 'move') {
        S.sheetWin.x = drag.geom.x + dx
        S.sheetWin.y = drag.geom.y + dy
        S.sheetWin.w = drag.geom.w
        S.sheetWin.h = drag.geom.h
      } else {
        S.sheetWin.x = drag.geom.x
        S.sheetWin.y = drag.geom.y
        S.sheetWin.w = Math.min(drag.geom.w + dx, (bodyBox.clientWidth || 0) - drag.geom.x)
        S.sheetWin.h = Math.min(drag.geom.h + dy, (bodyBox.clientHeight || 0) - drag.geom.y)
      }
      layoutSheet()
    }
    const endSheetDrag = (event) => {
      const drag = S.sheetDrag
      if (!drag || (event && event.pointerId !== undefined && event.pointerId !== drag.pointerId)) return
      S.sheetDrag = null
      sheetBox.classList.remove('is-moving', 'is-sizing')
      if (S.sheetGeom) Object.assign(S.sheetWin, S.sheetGeom)
      sheetSaveWin()
    }
    sheetHead.onpointerdown = startSheetDrag('move')
    sheetGrip.onpointerdown = startSheetDrag('size')
    for (const handle of [sheetHead, sheetGrip]) {
      handle.onpointermove = moveSheetDrag
      handle.onpointerup = handle.onpointercancel = endSheetDrag
      handle.onlostpointercapture = endSheetDrag
    }
    // 제목 줄을 두 번 누르면 접기·펴기(엑셀 창처럼).
    sheetHead.ondblclick = (event) => {
      if (event.target.closest && event.target.closest('button')) return
      sheetMin.onclick()
    }
  }
  adoptSheet()
  renderSheet()
  adoptSheetEdit()

  // ---------------------------------------------------------------- 「호기 정보」 창 칸 고치기(배치 편집 — 2026-11-12 시안 보드 답 5-4 ~ 5-6)
  // 설비 마스터 표와 같은 칸 · 같은 잠금(data `sheetEdit`, 판정 `// <sheet-edit>`). 칸을 한 번 누르면 칸 커서 + 그 줄 호기로 가기,
  // 같은 칸을 두 번 누르기 · F2 · Enter · 글자 치기로 열고 Enter · Tab 은 확정, Esc 는 취소, 열지 않은 칸의 Delete 는 비우기다(빈 값을
  // 받는 칸만). 고친 칸(`S.sheetCells`)은 적용 전 편집이다 — 「적용」 이 배치 편집과 함께 보내고 「되돌리기」 · 「처음 상태로」 에 든다.
  // 고친 칸과 같이 바뀌는 묶음 형제 칸은 설비 마스터 「바뀐 칸」 꼴, 잠긴 칸은 회색 + 까닭 풍선, 막힌 칸(서버 판정)은 빨강 + 까닭
  // 풍선이다. 날짜는 설비 마스터 표처럼 글(YYYY-MM-DD)로 친다(설계 규칙 UI-INP-03 예외 「표의 칸」).
  function sheetEditCells() {
    if (!(S.sheetCells instanceof Map)) S.sheetCells = new Map()
    return S.sheetCells
  }
  function resetSheetEdit() {
    closeSheetCell(false, null, true)
    S.sheetCells = new Map()
    // 묶어 두던 확인과 판정 기다림은 버린다(새 도면 · 처음 상태로 — 보낼 칸이 없다).
    sheetSendStop(S.sheetSend, S.sheetEnv)
    S.sheetEnv.settled()
    // 칸이 0개가 된 자리 — 늦게 온 앞 판정은 받지 않고, 다음 확인은 앞 판정을 「이미 알린 칸」 으로 쓰지 않는다(`sheetEditSend`).
    S.sheetSeq = (S.sheetSeq || 0) + 1
    S.sheetBase = S.sheetSeq
    S.sheetVerdict = null
    S.sheetCursor = null
    S.sheetPress = null
    S.sheetEditRev = (S.sheetEditRev || 0) + 1
  }
  // 그려진 줄의 그 칸(td). 없으면 null.
  function sheetEditTd(id, col) {
    if (!S.sheet) return null
    const index = S.sheet.columns.findIndex((column) => column.name === col)
    if (index < 0) return null
    for (const tr of sheetBodyRows.children) if (tr.dataset.id === id) return tr.children[index] || null
    return null
  }
  function sheetEditRow(id) {
    for (const tr of sheetBodyRows.children) if (tr.dataset.id === id) return tr
    return null
  }
  function paintSheetCell(td) {
    if (!SHEET_EDIT || !td || !td.dataset.col || td.classList.contains('is-open')) return
    const id = td.parentElement ? td.parentElement.dataset.id : ''
    const col = td.dataset.col
    const mark = sheetEditMark(SHEET_EDIT, sheetEditCells(), S.sheetVerdict || null, id, col, td.dataset.shown || '')
    setText(td, mark.text)
    // 긴 글의 브라우저 풍선은 지금 글이다(고친 칸이 옛 글을 보이지 않게).
    if (mark.text.length > 18) td.title = mark.text
    else td.removeAttribute('title')
    td.classList.toggle('is-editable', !mark.locked)
    td.classList.toggle('is-locked', mark.locked)
    td.classList.toggle('is-edited', mark.edited && !mark.blocked)
    td.classList.toggle('is-blocked', mark.blocked)
    td.classList.toggle('is-bundle', Boolean(mark.group))
    const cursor = S.sheetCursor
    td.classList.toggle('is-cursor', Boolean(cursor) && cursor.id === id && cursor.col === col)
    if (mark.tip) setAttr(td, 'data-tip', mark.tip)
    else td.removeAttribute('data-tip')
    if (S.tipFor === td) showTip(td)
  }
  // 그려진 칸을 칠한다 — 고친 칸 · 판정이 바뀌었거나(`S.sheetEditRev`) 표를 새로 그렸을 때만(`force`).
  function paintSheetCells(force) {
    if (!SHEET_EDIT || !sheetBox || sheetBox.hidden) return
    const key = `${S.sheetEditRev || 0}|${S.sheetView}`
    if (!force && S.sheetPainted === key) return
    S.sheetPainted = key
    for (const tr of sheetBodyRows.children) for (const td of tr.children) paintSheetCell(td)
  }
  function setSheetCursor(id, col) {
    const before = S.sheetCursor
    S.sheetCursor = id && col ? { id, col } : null
    for (const spot of [before, S.sheetCursor]) if (spot) paintSheetCell(sheetEditTd(spot.id, spot.col))
  }
  // 칸을 창 굴림 안으로(머리 줄에 가리지 않게). 페이지는 굴리지 않는다.
  function revealSheetCell(td) {
    const box = td.getBoundingClientRect()
    const port = sheetScroll.getBoundingClientRect()
    const head = sheetHeadRow.getBoundingClientRect().height || 0
    if (box.left < port.left) sheetScroll.scrollLeft -= port.left - box.left
    else if (box.right > port.right) sheetScroll.scrollLeft += box.right - port.right
    if (box.top < port.top + head) sheetScroll.scrollTop -= port.top + head - box.top
    else if (box.bottom > port.bottom) sheetScroll.scrollTop += box.bottom - port.bottom
  }
  // 칸 한 번 누름 — 칸 커서를 둔다. 같은 칸을 두 번 누르면(`isDoublePress`) 열고 참이다(그 누름은 줄 누르기를 하지 않는다). 표를 다시
  // 그려도 칸 열쇠로 견주므로 두 번 누르기가 끊기지 않는다.
  function pressSheetCell(id, col) {
    const key = sheetEditKey(id, col)
    const now = Date.now()
    const again = isDoublePress(S.sheetPress, key, now)
    S.sheetPress = again ? null : { id: key, at: now }
    setSheetCursor(id, col)
    if (!again) return false
    openSheetCell(id, col)
    return true
  }
  // 줄에 초점이 있을 때의 칸 키 — 칸 커서가 그 줄에 있으면 F2 · Enter · 글자는 열기, Delete · Backspace 는 비우기, 방향키는 커서
  // 옮기기다. 참이면 그 키를 썼다.
  function keySheetCell(event, row) {
    const cursor = S.sheetCursor
    if (!cursor || cursor.id !== row.dataset.id || event.ctrlKey || event.metaKey || event.altKey) return false
    const moves = { ArrowLeft: 'left', ArrowRight: 'right', ArrowUp: 'up', ArrowDown: 'down' }
    if (event.key === 'F2' || event.key === 'Enter') {
      event.preventDefault()
      openSheetCell(cursor.id, cursor.col)
    } else if (moves[event.key]) {
      event.preventDefault()
      moveSheetCursor(moves[event.key])
    } else if (event.key === 'Delete' || event.key === 'Backspace') {
      event.preventDefault()
      const choices = sheetEditChoices(SHEET_EDIT, cursor.col)
      if (!choices || choices.includes('')) commitSheetCell(cursor.id, cursor.col, '')
    } else if (event.key.length === 1) {
      event.preventDefault()
      openSheetCell(cursor.id, cursor.col, event.key)
    } else return false
    return true
  }
  function moveSheetCursor(dir) {
    const cursor = S.sheetCursor
    if (!cursor || !S.sheet) return
    let tr = sheetEditRow(cursor.id)
    let col = cursor.col
    if (dir === 'left' || dir === 'right') {
      const names = S.sheet.columns.map((column) => column.name)
      const at = names.indexOf(col) + (dir === 'left' ? -1 : 1)
      if (at < 0 || at >= names.length) return
      col = names[at]
    } else if (tr) {
      tr = dir === 'up' ? tr.previousElementSibling : tr.nextElementSibling
    }
    if (!tr) return
    setSheetCursor(tr.dataset.id, col)
    tr.focus({ preventScroll: true })
    const td = sheetEditTd(tr.dataset.id, col)
    if (td) revealSheetCell(td)
  }
  // 칸을 연다 — 고르기 칸(반입상태 · Qual상태)은 목록, 그 밖은 글 칸이다. 잠긴 칸은 열지 않고 까닭 풍선을 띄운다. `seed` 는 친 글자.
  function openSheetCell(id, col, seed) {
    if (!SHEET_EDIT) return
    if (S.sheetOpen) closeSheetCell(true)
    const td = sheetEditTd(id, col)
    if (!td) return
    setSheetCursor(id, col)
    if (sheetEditLock(SHEET_EDIT, id, col)) {
      showTip(td)
      return
    }
    const held = sheetEditCells().get(sheetEditKey(id, col))
    const value = held ? held.text : sheetEditOriginal(SHEET_EDIT, id, col)
    const choices = sheetEditChoices(SHEET_EDIT, col)
    let input
    if (choices) {
      input = document.createElement('select')
      const values = choices.includes(value) ? choices : [...choices, value]
      input.replaceChildren(...values.map((one) => new Option(one || '(비움)', one)))
      input.value = value
    } else {
      input = document.createElement('input')
      input.type = 'text'
      input.spellcheck = false
      input.autocomplete = 'off'
      input.value = seed === undefined ? value : seed
    }
    input.className = 'sle-sheet-input'
    input.setAttribute('aria-label', `${id} ${col}`)
    hideTip()
    td.classList.add('is-open')
    td.replaceChildren(input)
    S.sheetOpen = { id, col, input, td }
    reportEdits()
    revealSheetCell(td)
    input.focus({ preventScroll: true })
    if (!choices && seed === undefined) input.select()
    // 칸 안의 키는 창 · 도면 단축키(Delete 로 호기 빼기 등)로 새지 않는다.
    input.onkeydown = (event) => {
      event.stopPropagation()
      if (event.key === 'Enter') {
        event.preventDefault()
        closeSheetCell(true, event.shiftKey ? 'up' : 'down')
      } else if (event.key === 'Tab') {
        event.preventDefault()
        closeSheetCell(true, event.shiftKey ? 'left' : 'right')
      } else if (event.key === 'Escape') {
        event.preventDefault()
        closeSheetCell(false, 'stay')
      }
    }
    // 다른 곳 누름은 확정이다. 입력 칸은 이 처리기 안에서 걷혀 창의 focusout 이 닿지 않으므로 칸 떠남도 여기서 본다.
    input.onblur = () => {
      closeSheetCell(true)
      sheetLeftSoon()
    }
    input.onclick = input.ondblclick = input.onpointerdown = (event) => event.stopPropagation()
  }
  // 열린 칸을 닫는다 — `keep` 이면 확정. `move` 는 커서를 옮길 쪽('stay' 는 제자리에 초점만). `quiet` 이면 칠하지 않는다(새 도면).
  function closeSheetCell(keep, move, quiet) {
    const open = S.sheetOpen
    if (!open) return
    S.sheetOpen = null
    reportEdits()
    open.input.onblur = null
    const text = String(open.input.value)
    open.td.classList.remove('is-open')
    open.td.replaceChildren(document.createTextNode(open.td.dataset.shown || ''))
    if (quiet) return
    if (keep) commitSheetCell(open.id, open.col, text)
    paintSheetCell(open.td)
    // 열린 동안 미룬 표 다시 그리기.
    renderSheet()
    if (!move) return
    if (move !== 'stay') moveSheetCursor(move)
    const row = S.sheetCursor ? sheetEditRow(S.sheetCursor.id) : null
    if (row) row.focus({ preventScroll: true })
  }
  // 칸 하나를 확정한다 — 원래 글과 같으면 고친 칸에서 뺀다. 바뀌었으면 되돌리기에 든다.
  function commitSheetCell(id, col, text) {
    const put = sheetEditPut(sheetEditCells(), SHEET_EDIT, id, col, text)
    if (!put.changed) return
    // 고친 칸이 없던 창의 첫 칸은 묶지 않는다(첫 op — AGENTS 9장 「구역 회차 규칙」 묶음 길이).
    const first = sheetEditCells().size === 0
    S.sheetCells = put.cells
    S.sheetEditRev = (S.sheetEditRev || 0) + 1
    pushUndo([{ op: 'cell', key: sheetEditKey(id, col), before: put.before }])
    updateStatus()
    sheetEditSend(first)
  }
  // 칸을 고치면 서버에 「확인만」 묻는다(2026-11-12 시안 보드 답 5-6 · 2026-11-20 사용자 결정 Q3 — 설계 규칙집 7-1). 잇달아 고친
  // 칸은 마지막 고침 뒤 묶음 쉼에 한 번이고, 첫 칸 · 되돌리기(`now`) · 창 밖으로 초점이 나감 · 「적용」 직전 · 떠나기 신호 · 창
  // 숨김은 곧바로다(`// <sheet-send>`). 고친 칸 전부를 보내 마지막 상태로 판정받으므로 입력 차례를
  // 타지 않고, 편집본에는 넣지 않는다. 판정은 data `sheetVerdict`(같은 마운트 · seq)로 와 막힌 칸이 친 값 그대로 빨갛게 서고(알림은
  // 파이썬이 낸다) 「적용」 이 잠긴다. seq 는 고칠 때마다 오르고 보낼 때의 seq 가 요청에 실린다. 고친 칸이 없으면 묻지 않고 판정을
  // 걷는다. 고친 칸이 0개가 된 자리의 seq 는 다음 요청들의 `base` 다 — 서버는 그보다 뒤의 판정만 「이미 알린 칸」 으로 쓴다(칸을
  // 비운 뒤 같은 막힌 값을 다시 치면 다시 알린다. 앞 판정을 받기 전에 잇달아 친 확인은 같은 base 라 두 번 알리지 않는다).
  function sheetEditSend(now) {
    if (!SHEET_EDIT) return
    const cells = sheetEditCells()
    S.sheetSeq = (S.sheetSeq || 0) + 1
    if (!cells.size) {
      sheetSendStop(S.sheetSend, S.sheetEnv)
      S.sheetEnv.settled()
      S.sheetBase = S.sheetSeq
      S.sheetVerdict = null
      S.sheetEditRev = (S.sheetEditRev || 0) + 1
      updateStatus()
      return
    }
    sheetSendQueue(S.sheetSend, S.sheetEnv, Boolean(now) || leavingNow(S.sheetLeave))
  }
  // 초점이 창 밖으로 나갔으면(칸 떠남 — 도면 · 도구 줄 · 화면 밖을 누름) 묶어 두던 확인을 곧바로 보낸다. 창 안에서 칸을 옮기면
  // (Enter · Tab · 다른 칸 누름) 묶는다. 열린 칸을 닫으며 입력 칸을 걷는 순간 초점이 잠깐 빠졌다가 같은 처리기 안에서 줄로
  // 돌아오므로, 처리기가 다 끝난 뒤(`setTimeout` 0) 지금 초점으로 본다.
  function sheetLeftSoon() {
    window.setTimeout(() => {
      if (!sheetBox || sheetBox.contains(host.getRootNode().activeElement)) return
      sheetSendFlush(S.sheetSend, S.sheetEnv)
    }, 0)
  }
  // 적용 거부(data `sheetRefused` — {epoch, nonce, blocked, follow}, 파이썬 `verdict_payload`)를 한 번 받는다 — 막힌 칸이 빨강 + 까닭
  // 풍선으로 서고 「적용」 이 잠긴다. 고친 칸은 그대로다(같은 epoch). 「적용」 때의 seq(`S.sheetApplySeq`)까지의 확인 기다림도 걷는다.
  // 칸 확인의 판정(data `sheetVerdict` — {epoch, mount, seq, blocked, follow})은 이 마운트가 마지막으로 보낸 요청의 것(seq 짝)만
  // 받는다 — 그 사이 다시 고쳤으면 다음 판정을 기다린다. 이 마운트가 보낸 seq 까지의 판정이 오면 다시 보냄 · busy 기다림을 걷는다.
  function adoptSheetEdit() {
    if (!SHEET_EDIT) return
    let changed = false
    const verdict = data.sheetVerdict
    const mine = Boolean(verdict) && verdict.epoch === S.epoch && verdict.mount === S.sheetMount
    if (mine && sheetSendHeard(S.sheetSend, S.sheetEnv, verdict.seq)) S.sheetEnv.settled()
    if (mine && verdict.seq === S.sheetSeq && verdict.seq !== S.sheetVerdictSeq) {
      S.sheetVerdictSeq = verdict.seq
      S.sheetVerdict = sheetEditVerdict(verdict)
      changed = true
    }
    const refused = data.sheetRefused
    if (refused && refused.epoch === S.epoch && refused.nonce !== S.sheetRefusedNonce) {
      S.sheetRefusedNonce = refused.nonce
      S.sheetVerdict = sheetEditVerdict(refused)
      // 거부는 「적용」 때 고친 칸 전부의 판정이다 — 그 seq 까지의 확인 기다림을 걷는다(그 뒤 고친 칸의 확인은 그대로 기다린다).
      if (sheetSendHeard(S.sheetSend, S.sheetEnv, S.sheetApplySeq || 0)) S.sheetEnv.settled()
      changed = true
    }
    if (!changed) return
    S.sheetEditRev = (S.sheetEditRev || 0) + 1
    updateStatus()
  }

  // ---------------------------------------------------------------- 기준일 줄(층 도면)·FAB 기준일
  // 층 상세 보기의 맨 위 줄은 페이더다(오늘 ±12개월, 하루 단위, 가운데 오늘). 끄는 동안 서버 회차는 없다 — 프레임마다
  // (requestAnimationFrame) 판정 부호가 바뀐 상자만 칠하고(`paintAsOf`), 손을 떼면(키는 멈춘 뒤) `setStateValue` 로
  // 기준일을 **한 번** 보낸다. 그 회차에 파이썬이 세션 기준일을 바꿔 범례·요약·「호기 정보」 창을 맞춘다. 배치 편집(층) 중에는
  // 이 줄이 걷히고 도구 줄 칩이 기준일을 말한다(결정 D12). 같은 자리·같은 높이의 고정 줄(`.sle-pinned`)은 「필요 단축」
  // 보기의 「기준일 … · 오늘 고정」 이다. FAB 전체에는 페이더 없이 도구 줄에 기준일·「오늘로」·미확인 대수가 선다.
  const faderInput = q('.sle-fader-input')
  const faderTicks = q('.sle-fader-ticks')
  const faderDate = q('.sle-fader-date')
  const faderRel = q('.sle-fader-rel')
  const faderNote = q('.sle-fader-note')
  const faderToday = q('.sle-fader-today')
  const pinnedDate = q('.sle-pinned-date')
  const pinnedRow = q('.sle-pinned')
  const pinnedNote = q('.sle-pinned-note')
  // 고정 줄 뒷글 — 「필요 단축」 보기는 표지 「오늘 고정」 이고 왜 고정인지는 그 줄 풍선 `data.asOfPinned` 다(설계 규칙
  // UI-TXT-01). 그 밖의 회차는 HTML 기본 글로 돌리지만 줄이 서지 않아 그 글은 화면에 나오지 않는다 — 층 편집은 기준일 줄째
  // 걷히고 도구 줄 칩이다(결정 D12).
  if (S.pinnedNoteDefault === undefined) S.pinnedNoteDefault = pinnedNote ? pinnedNote.textContent : ''
  const fabAsOf = q('.sle-asof')
  const fabAsOfDate = q('.sle-asof-date')
  const fabToToday = q('.sle-totoday')
  const flagNote = q('.sle-flagnote')
  const flagCount = q('.sle-flagnote-count')
  // 오늘에서 얼마나 떨어졌나 — 「오늘」, 「+3개월 2주」, 「−1개월 3일」.
  function relText(T) {
    if (!T || T === TODAY) return '오늘'
    const t = dayNumber(T)
    const d = dayNumber(TODAY)
    const [a, b] = t < d ? [t, d] : [d, t]
    let months = 0
    while (addMonths(a, months + 1) <= b) months += 1
    const rest = b - addMonths(a, months)
    const parts = []
    if (months) parts.push(`${months}개월`)
    if (Math.floor(rest / 7)) parts.push(`${Math.floor(rest / 7)}주`)
    if (rest % 7) parts.push(`${rest % 7}일`)
    return `${t > d ? '+' : '−'}${parts.join(' ')}`
  }
  const lowDay = () => dayNumber(RANGE.min)
  const highDay = () => dayNumber(RANGE.max)
  // 트랙 위 자리(손잡이 가운데와 맞춘다 — 손잡이는 양 끝에서 반지름만큼 들어와 선다).
  const along = (n) => `calc(${THUMB_PX / 2}px + ${(n - lowDay()) / Math.max(highDay() - lowDay(), 1)} * (100% - ${THUMB_PX}px))`

  // 눈금 — 달마다 짧은 눈금, 분기(1·4·7·10월)는 조금 길게 「YY.MM」 글자, 가운데 오늘은 굵게 「오늘」. 범위·오늘이
  // 바뀔 때만(날이 지나면) 다시 그린다.
  function buildFader() {
    const key = `${RANGE.min}|${TODAY}|${RANGE.max}`
    if (S.faderKey === key && faderTicks.childElementCount) return
    S.faderKey = key
    const lo = lowDay()
    const hi = highDay()
    const today = dayNumber(TODAY)
    faderInput.min = '0'
    faderInput.max = String(hi - lo)
    const nodes = []
    const mark = (className, n, text) => {
      const node = document.createElement('span')
      node.className = className
      node.style.left = along(n)
      if (text) {
        node.textContent = text
        // 글자를 트랙 폭에 맞춰 솎을 때(`fitFaderTicks`) 그 자리를 다시 셈한다.
        node.dataset.day = String(n)
      }
      nodes.push(node)
    }
    const start = new Date(lo * DAY_MS)
    for (let n = Date.UTC(start.getUTCFullYear(), start.getUTCMonth() + 1, 1) / DAY_MS; n <= hi; n = addMonths(n, 1)) {
      const d = new Date(n * DAY_MS)
      const quarter = d.getUTCMonth() % 3 === 0
      mark(quarter ? 'sle-tick is-quarter' : 'sle-tick', n)
      // 오늘 글자·트랙 양 끝과 겹치는 분기 글자는 뺀다.
      if (quarter && Math.abs(n - today) > 40 && n - lo > 20 && hi - n > 20) {
        mark('sle-tick-label', n, `${String(d.getUTCFullYear()).slice(2)}.${String(d.getUTCMonth() + 1).padStart(2, '0')}`)
      }
    }
    mark('sle-tick is-today', today)
    mark('sle-tick-label is-today', today, '오늘')
    faderTicks.replaceChildren(...nodes)
  }

  // 눈금 글자 솎기(순수 함수). `tests/test_space_fader_ticks_js.py` 가 아래 두 표시 줄 사이를 떼어 node 로 돌린다 — 바깥
  // 이름을 쓰지 않는다.
  // <fader-ticks>
  // 숨길 눈금 글자(`spots` 차례의 참·거짓). 글자마다 {at: 트랙 위 가운데(px), w: 글자 폭(px), today: 「오늘」 글자인가},
  // width 는 트랙 폭(px), gap 은 글자 사이 최소 틈(px)이다. 「오늘」 을 먼저 세우고, 나머지는 왼쪽부터 트랙 안(양 끝)에 들고
  // 이미 세운 글자와 gap 안으로 붙지 않을 때만 세운다. 좁은 트랙(390px 창)에서 분기 글자가 서로 겹쳐 「26.0126.04…」 로
  // 뭉개졌다(E2E 결함). 넓은 트랙에서는 날짜 거리로 이미 뺀 글자(`buildFader`)뿐이라 하나도 숨기지 않는다.
  function crowdedTicks(spots, width, gap) {
    const hidden = spots.map(() => true)
    const kept = []
    const apart = (a, b) => a.at + a.w / 2 + gap <= b.at - b.w / 2 || b.at + b.w / 2 + gap <= a.at - a.w / 2
    const inside = (s) => s.at - s.w / 2 >= 0 && s.at + s.w / 2 <= width
    const order = spots.map((_, index) => index)
      .sort((a, b) => Number(Boolean(spots[b].today)) - Number(Boolean(spots[a].today)) || spots[a].at - spots[b].at)
    for (const index of order) {
      const spot = spots[index]
      if (!spot.today && !(inside(spot) && kept.every((other) => apart(spot, other)))) continue
      kept.push(spot)
      hidden[index] = false
    }
    return hidden
  }
  // </fader-ticks>

  // 눈금 글자 사이 최소 틈(px).
  const FADER_TICK_GAP_PX = 2
  // 눈금 글자를 지금 트랙 폭에 맞춰 솎는다(`crowdedTicks` — 숨긴 글자는 자리를 지킨 채 `is-crowded`). 회차마다 페이더를 그린
  // 뒤와 크기가 바뀔 때(`S.onResize`) 다시 잰다. 트랙이 그려지지 않았으면(고정 줄·편집) 그대로 둔다.
  function fitFaderTicks() {
    if (!FADER) return
    const width = faderTicks.clientWidth
    if (!width) return
    const labels = [...faderTicks.querySelectorAll('.sle-tick-label')]
    const lo = lowDay()
    const span = Math.max(highDay() - lo, 1)
    const spots = labels.map((node) => ({
      at: THUMB_PX / 2 + ((Number(node.dataset.day) - lo) / span) * (width - THUMB_PX),
      w: node.offsetWidth,
      today: node.classList.contains('is-today'),
    }))
    crowdedTicks(spots, width, FADER_TICK_GAP_PX).forEach((hide, index) => {
      labels[index].classList.toggle('is-crowded', hide)
    })
  }

  // 페이더 줄을 칠한 날에 맞춘다 — 손잡이 자리·오늘과 사이 구간·날짜 칩, 그리고 범례·요약이 아직 이전 날 값이면 그 날.
  function showFader() {
    if (!FADER) return
    const now = dayNumber(S.asOf || TODAY)
    const today = dayNumber(TODAY)
    const value = String(now - lowDay())
    if (faderInput.value !== value) faderInput.value = value
    faderInput.style.setProperty('--fd-a', along(Math.min(now, today)))
    faderInput.style.setProperty('--fd-b', along(Math.max(now, today)))
    const isToday = !S.asOf || S.asOf === TODAY
    setText(faderDate, S.asOf || TODAY)
    setText(faderRel, `· ${relText(S.asOf)}`)
    faderRel.classList.toggle('is-today', isToday)
    // 초점은 누를 때 페이더로 먼저 옮긴다(`faderToday.onclick`) — 칸으로 넘길 일이 없다.
    faderToday.disabled = isToday
    setTip(faderToday.parentElement, isToday ? '이미 오늘' : '')
    setAttr(faderInput, 'aria-valuetext', `${S.asOf || TODAY} (${relText(S.asOf)})`)
    setText(faderNote, !S.dataAsOf || S.asOf === S.dataAsOf
      ? ''
      : S.sent.size
        ? `범례·요약 맞추는 중 · 지금 ${S.dataAsOf}`
        : `범례·요약 ${S.dataAsOf} 기준 · 놓으면 맞춤`)
  }

  // 끄는 동안의 날 — 프레임마다 한 번만 칠한다(마지막 날만).
  function setAsOf(T) {
    S.faderTarget = T < RANGE.min ? RANGE.min : T > RANGE.max ? RANGE.max : T
    if (!S.faderFrame) S.faderFrame = requestAnimationFrame(flushAsOf)
  }
  function flushAsOf() {
    S.faderFrame = 0
    const T = S.faderTarget
    if (T && T !== S.asOf) {
      const previous = S.asOf
      S.asOf = T
      paintAsOf(previous)
    }
    showFader()
  }
  // 놓을 때 한 번 보낸다. 파이썬이 이미 쥐었거나 곧 쥘 날(보낸 날)과 같으면 보내지 않는다.
  function commitAsOf() {
    if (S.commitTimer) clearTimeout(S.commitTimer)
    S.commitTimer = 0
    if (S.faderFrame) {
      cancelAnimationFrame(S.faderFrame)
      flushAsOf()
    }
    S.faderBusy = false
    const T = S.asOf
    const expected = S.sent.size ? S.lastSent : S.dataAsOf
    if (T && T !== expected) {
      S.sent.add(T)
      S.lastSent = T
      setStateValue('asOf', T)
    }
    showFader()
  }
  const jumpTo = (T) => {
    setAsOf(T)
    commitAsOf()
  }

  if (FADER) {
    buildFader()
    faderInput.oninput = () => {
      S.faderBusy = true
      setAsOf(isoOf(lowDay() + Number(faderInput.value)))
    }
    faderInput.onchange = () => commitAsOf()
    // 바꾸지 않고 놓았거나(값 그대로라 change 가 없다) 키를 누른 채 초점을 옮겨도 남은 날을 보낸다.
    faderInput.onpointerup = faderInput.onpointercancel = faderInput.onblur = () => {
      if (S.faderBusy || S.commitTimer) commitAsOf()
    }
    faderInput.ondblclick = (event) => {
      event.preventDefault()
      jumpTo(TODAY)
    }
    // 오늘이 되면 이 단추가 꺼진다(disabled) — 키보드로 누른 초점이 문서 맨 앞으로 떨어지지 않게 먼저 페이더로
    // 옮긴다.
    faderToday.onclick = () => {
      if (faderToday.matches(':focus')) faderInput.focus({ preventScroll: true })
      jumpTo(TODAY)
    }
    // ←/→(↓/↑) 하루, PageDown/PageUp 한 달, Home/End 범위 끝. 도면 단축키(화면 이동·확대)로 새지 않게 여기서 멈춘다.
    faderInput.onkeydown = (event) => {
      if (event.key === 'Tab' || event.key === 'Escape') return
      event.stopPropagation()
      if (event.ctrlKey || event.metaKey || event.altKey) return
      const now = dayNumber(S.faderTarget || S.asOf || TODAY)
      const next = {
        ArrowLeft: now - 1, ArrowDown: now - 1, ArrowRight: now + 1, ArrowUp: now + 1,
        PageDown: addMonths(now, -1), PageUp: addMonths(now, 1), Home: lowDay(), End: highDay(),
      }[event.key]
      if (next === undefined) return
      event.preventDefault()
      setAsOf(isoOf(next))
      if (S.commitTimer) clearTimeout(S.commitTimer)
      S.commitTimer = setTimeout(commitAsOf, KEY_COMMIT_MS)
    }
    showFader()
    fitFaderTicks()
  }
  if (PINNED) setText(pinnedDate, `기준일 ${S.asOf || '—'}`)
  // 층 편집 도구 줄 칩 「YYYY-MM-DD 고정」(핀 아이콘 — 결정 D12, 풍선이 「기준일은 편집하는 동안 고정」 을 말한다).
  if (!VIEW && !FAB) setText(pinChipDate, S.asOf || '—')
  if (pinnedNote) setText(pinnedNote, ASOF_PINNED ? ' · 오늘 고정' : S.pinnedNoteDefault)
  if (pinnedRow) setAttr(pinnedRow, 'title', ASOF_PINNED ? data.asOfPinned : '')
  if (VIEW && FAB) {
    // 좁은 도구 줄에서는 「기준일」 말머리를 접고 날짜도 말줄임으로 줄 수 있어(CSS) 풍선에 온 글을 둔다.
    fabAsOf.hidden = !S.asOf
    setText(fabAsOfDate, S.asOf || '')
    setAttr(fabAsOf, 'title', S.asOf ? `블록 대수의 기준일 ${S.asOf} — 층 상세 도면 위 페이더로 바꿉니다` : '')
    fabToToday.hidden = !TODAY || !S.asOf || S.asOf === TODAY
    fabToToday.disabled = false
    fabToToday.onclick = () => {
      if (!TODAY || S.asOf === TODAY) return
      // 단추는 곧 꺼지고 다음 회차에 숨는다 — 초점을 먼저 도면으로 옮겨 키보드 초점을 잃지 않게 한다.
      if (fabToToday.matches(':focus')) svg.focus({ preventScroll: true })
      fabToToday.disabled = true
      setStateValue('asOf', TODAY)
    }
    const flagged = Math.max(Number(data.unconfirmed) || 0, 0)
    flagNote.hidden = flagged === 0
    setText(flagCount, `${flagged.toLocaleString('ko-KR')}대`)
    setAttr(flagNote, 'title', `미확인 ${flagged.toLocaleString('ko-KR')}대 — 오늘 기준으로 반입·Qual 일정이 지났는데 실적이 `
      + '비고 상태가 계획·확정인 설비입니다. 가용설비 현황 설비 마스터에서 고칩니다.')
  }
  // 도구 줄이 넘치면 접는 차례를 하나씩 더한다. FAB 보기는 `is-fit1`~`is-fit3` 다음 둘째 줄 `is-fit6`(CSS 「FAB 도구 줄」)
  // 이다 — 말머리만 접고 제목·날짜·요약은 줄이지 않는다. 층 보기는 `is-vfit1`(「레이아웃 인쇄」 는 아이콘만 — 낭독기용 글은
  // 남김, 단추 하나가 늘어 둘째 줄로 가는 창 폭이 넓어지지 않게) 다음 둘째 줄(⑥)이다 — 390px 에서 확대 묶음 뒤 「배치 n대 ·
  // 미배치 · 점유율」 이 줄 밖으로 밀려 보이지 않았다(E2E r1). 편집은
  // `is-efit1`(「호기 정보」·「화면 고정」 은 아이콘만, 기준일 칩은 날짜만 — 낭독기용 글은 남김) 다음 ⑥(빈 칸 뒤 「호기 정보」·
  // 「화면 고정」·「적용」 을 둘째 줄로)이다 — 사이드바를 연 1100px 창의 층 편집에서 「화면 고정」 이 줄 밖으로 밀려 스크롤 고정을
  // 켤 길이 없었다(도구 줄은 굴림 막대를 숨겨 옆으로 밀 수도 없다). 크기가 바뀔 때(`S.onResize` — 무대 높이를 재기 전)
  // 다시 잰다.
  const toolbar = q('.sle-toolbar')
  const FIT_STEPS = ['is-fit1', 'is-fit2', 'is-fit3', 'is-fit6']
  const EDIT_FIT_STEPS = ['is-efit1', 'is-fit6']
  const VIEW_FIT_STEPS = ['is-vfit1', 'is-fit6']
  // 저장 줄 깃발(FAB 보기 · 첫 줄 왼쪽 끝에 켜기가 비친 동안 — `has-lead`) — 켜기 몫만큼 접는 차례를 늘려 두 줄로 접혀 도면이
  // 내려가지 않게 한다: ① 다음 「단축키」 · 「화면 고정」 을 아이콘만으로(`is-hfit1` — 편집 ① 과 같은 꼴, 미확인 대수 글보다 먼저),
  // ② · ③, 「설비 찾기」 칸 최소 폭 120 → 100(`is-hfit2`), 그래도 넘치면 ⑥. ⑥ 에서는 찾기 칸이 120 에서 제 폭(200)까지 남는 몫만
  // 넓어진다 — 켜기 · 제목 · 찾기 · 확대 묶음이 첫 줄 하나에 남는다(세 줄로 접히지 않게). 켜기가 비치지 않으면 FAB 보기 차례 그대로다.
  const LEAD_FIT_STEPS = ['is-fit1', 'is-hfit1', 'is-fit2', 'is-fit3', 'is-hfit2', 'is-fit6']
  // 「설비 찾기」 칸이 선 층 보기(`has-floor-find`) — 「레이아웃 인쇄」 ① 다음에 위 두 걸음(`is-hfit1` · `is-hfit2`)을 더 접고 나서 ⑥.
  // 고른 호기 한 줄(`sle-pick`)은 `is-hfit2` 앞까지 120px(설비명 몫)을 지킨다. `is-hfit2` 부터는 칸을 120 으로 줄인 나머지뿐이라 더 좁은
  // 창에서는 이름도 말줄임된다 — 온 글은 그 줄의 풍선이고, 찾은 호기는 도면의 고른 테가 짚는다.
  const FIND_FIT_STEPS = ['is-vfit1', 'is-hfit1', 'is-hfit2', 'is-fit6']
  function fitToolbar() {
    toolbar.classList.remove(...FIT_STEPS, ...EDIT_FIT_STEPS, ...VIEW_FIT_STEPS)
    toolbar.classList.remove('is-hfit1', 'is-hfit2')
    const lead = FAB && leadSlot !== null && leadSlot.assignedElements().length > 0
    toolbar.classList.toggle('has-lead', lead)
    toolbar.classList.toggle('has-floor-find', FLOOR_FIND)
    if (!toolbar.clientWidth) return
    const steps = !VIEW ? EDIT_FIT_STEPS : FAB ? FIT_STEPS : FLOOR_FIND ? FIND_FIT_STEPS : VIEW_FIT_STEPS
    for (const step of lead ? LEAD_FIT_STEPS : steps) {
      if (toolbar.scrollWidth <= toolbar.clientWidth) return
      toolbar.classList.add(step)
    }
  }

  // ---------------------------------------------------------------- 높이 손잡이
  // 끌기·키는 브라우저 안에서만 무대 높이를 바꾼다(재실행 없음). 방향키는 편집기 단축키(화면 옮기기·호기 이동)로
  // 새지 않게 여기서 멈춘다.
  resizeHandle.onpointerdown = (event) => {
    if (event.button !== 0) return
    event.preventDefault()
    resizeHandle.setPointerCapture(event.pointerId)
    S.heightDrag = { pointerId: event.pointerId, startY: event.clientY, startH: S.stageH || stage.clientHeight, moved: false }
  }
  resizeHandle.onpointermove = (event) => {
    const drag = S.heightDrag
    if (!drag || event.pointerId !== drag.pointerId) return
    const dy = event.clientY - drag.startY
    if (!drag.moved && Math.abs(dy) < DRAG_THRESHOLD_PX) return
    drag.moved = true
    resizeHandle.classList.add('is-dragging')
    setStageHeight(clamp(drag.startH + dy, MIN_DRAG_H, maxHeight()))
  }
  resizeHandle.onpointerup = resizeHandle.onpointercancel = (event) => {
    const drag = S.heightDrag
    if (!drag || (event && event.pointerId !== undefined && event.pointerId !== drag.pointerId)) return
    S.heightDrag = null
    resizeHandle.classList.remove('is-dragging')
    if (drag.moved) chooseHeight(S.stageH)
  }
  resizeHandle.onlostpointercapture = (event) => { if (S.heightDrag) resizeHandle.onpointerup(event) }
  resizeHandle.ondblclick = (event) => {
    event.preventDefault()
    resetHeight()
  }
  resizeHandle.onkeydown = (event) => {
    const step = HEIGHT_KEY_STEP * (event.shiftKey ? 4 : 1)
    if (event.key === 'ArrowUp') chooseHeight((S.stageH || stage.clientHeight) - step)
    else if (event.key === 'ArrowDown') chooseHeight((S.stageH || stage.clientHeight) + step)
    else if (event.key === 'Home' || event.key === 'Enter') resetHeight()
    else return
    event.preventDefault()
    event.stopPropagation()
  }

  // ---------------------------------------------------------------- 「설비 찾기」 칸(FAB 도구 줄 — 보기 · 편집, React 판은 층 보기도)
  // 도면 머리 — 제목 오른쪽 · 확대 묶음 왼쪽(2026-12-08 사용자 요청 — 사이드바 「Space 도면」 상자 자리 줄 밑에서 옮김, 보이게).
  // 후보는 data `find`(epoch 밖 — 파이썬 `_find_payload`), 거름은 `// <unit-find>`. 칸을 누르거나 치면 몸 안 판에 후보가 뜨고
  // 첫 후보가 고른 줄이다(Streamlit 고르기 칸처럼 Enter 가 첫 후보를 고른다). ↑/↓ 로 옮기고 Enter · 누르기로 고르면 `find`
  // ({epoch, name, discard})를 보낸다 — 파이썬이 그 층을 열고 맞춤 대상을 둔다. 칸은 고를 때마다 비운다(같은 설비를 다시 골라도
  // 움직인다). 버려질 층 사용 편집이 있으면 블록 열기와 같은 확인 창을 먼저 띄운다(`openConfirm` — `{target}` 은 그 설비의 층).
  // 편집에서는 적용하지 않은 FAB 편집이 있는 동안 잠긴다(선택 칸 [열기] 와 같다 — 열면 이 편집기가 내려가 그 편집이 사라진다).
  // 칸의 키는 도면 단축키(− 축소 · 0 · 방향키 · Esc · Delete)로 새지 않고, 한글 조합 중 Enter 는 고르지 않는다. 판 열림 · 친 글은
  // 보기 상태라 보내지 않는다. 후보가 많으면 판은 앞 `FIND_CHUNK` 줄만 그리고 굴리거나 ↓ 로 내려가면 더 그린다.
  // 층 보기 칸(`FLOOR_FIND`)은 같은 칸 · 같은 거름 · 같은 후보(모든 동 · 층)다. 이 층 도면에 보이는 호기를 고르면 층을 열 것이 없으므로
  // 보내지 않고 그 자리에서 맞춘다(`applyFocus` — 확인 창도 없다). 다른 층 호기와, 이 층이라도 도면에 없거나 그 날 숨은 호기는 FAB 처럼
  // `find` 를 보낸다 — 까닭(미배치 · 제외 · 반출 마침 · 겹쳐 숨김)은 받은 쪽이 말한다.
  // <unit-find>
  // 거름은 Streamlit 1.63 고르기 칸의 기본 퍼지 거름(번들 `fuzzyFilterSelectOptions` — fzy 점수)을 옮겼다(2026-11-27 결정 「거름은
  // 기본 퍼지 그대로」). 친 글자가 차례대로 든 이름만 남기고(대소문자 무시), 맞음 점수가 높은 차례 — 같으면 받은 차례다. 점수는
  // 낱말 머리(이름 처음 · / · - · _ · 빈칸 · . 뒤 · 소문자 뒤 대문자)와 붙은 글자에 더 주고 사이 빈 글자마다 조금 깎는다.
  function findBonus(name) {
    const bonus = new Array(name.length)
    let last = '/'
    for (let i = 0; i < name.length; i += 1) {
      const ch = name[i]
      if (last === '/') bonus[i] = 0.9
      else if (last === '-' || last === '_' || last === ' ') bonus[i] = 0.8
      else if (last === '.') bonus[i] = 0.6
      else if (last.toLowerCase() === last && ch.toUpperCase() === ch) bonus[i] = 0.7
      else bonus[i] = 0
      last = ch
    }
    return bonus
  }
  function findHas(query, name) {
    const needle = query.toLowerCase()
    const hay = name.toLowerCase()
    for (let i = 0, at = 0; i < needle.length; i += 1) {
      at = hay.indexOf(needle[i], at) + 1
      if (at === 0) return false
    }
    return true
  }
  function findScore(query, name) {
    const n = query.length
    const m = name.length
    if (!n || !m) return -Infinity
    if (query === name || n === m) return Infinity
    if (m > 1024) return -Infinity
    const needle = query.toLowerCase()
    const hay = name.toLowerCase()
    const bonus = findBonus(name)
    const D = []
    const M = []
    for (let i = 0; i < n; i += 1) {
      D[i] = new Array(m)
      M[i] = new Array(m)
      let best = -Infinity
      const gap = i === n - 1 ? -0.005 : -0.01
      for (let j = 0; j < m; j += 1) {
        if (needle[i] === hay[j]) {
          let score = -Infinity
          if (!i) score = j * -0.005 + bonus[j]
          else if (j) score = Math.max(M[i - 1][j - 1] + bonus[j], D[i - 1][j - 1] + 1)
          D[i][j] = score
          M[i][j] = best = Math.max(score, best + gap)
        } else {
          D[i][j] = -Infinity
          M[i][j] = best += gap
        }
      }
    }
    return M[n - 1][m - 1]
  }
  function findMatches(query, names) {
    const text = String(query || '')
    if (!text) return names.slice()
    const hits = []
    names.forEach((name, at) => { if (findHas(text, name)) hits.push([-findScore(text, name), at, name]) })
    hits.sort((a, b) => (a[0] === b[0] ? a[1] - b[1] : a[0] < b[0] ? -1 : 1))
    return hits.map((hit) => hit[2])
  }
  // data `find`({floors: [층 이름], units: [[설비명, 층 번호]]}) → {names, floors: Map(설비명 → 층 이름)}. 꼴이 다른 줄 · 거듭된
  // 이름은 버린다(앞 줄이 이긴다).
  function findUnits(raw) {
    const floors = raw && Array.isArray(raw.floors) ? raw.floors.map((floor) => (typeof floor === 'string' ? floor : '')) : []
    const names = []
    const where = new Map()
    for (const unit of raw && Array.isArray(raw.units) ? raw.units : []) {
      if (!Array.isArray(unit) || typeof unit[0] !== 'string' || !unit[0] || where.has(unit[0])) continue
      const floor = Number.isInteger(unit[1]) ? floors[unit[1]] : ''
      if (!floor) continue
      names.push(unit[0])
      where.set(unit[0], floor)
    }
    return { names, floors: where }
  }
  // 후보 판 자리(몸 `.sle-body` 기준 px) — 칸 바로 아래 4px, 왼쪽은 칸 왼쪽(판이 몸 오른쪽 8px 안에 들게). 도구 줄이 둘째 줄
  // 이상으로 접히면 칸이 몸보다 위라 위쪽 값이 음수다 — 판은 접힌 줄 위로 겹쳐 칸 바로 아래에 뜬다(몸은 넘침을 자르지 않는다).
  function findPlace(frame, anchor, width) {
    return {
      left: Math.round(Math.max(8, Math.min(anchor.left - frame.left, frame.width - width - 8))),
      top: Math.round(anchor.bottom - frame.top + 4),
    }
  }
  // </unit-find>
  const FIND_CHUNK = 100
  function findOpen() {
    return !findList.hidden
  }
  function placeFind() {
    findList.style.left = ''
    const frame = bodyBox.getBoundingClientRect()
    const anchor = findInput.getBoundingClientRect()
    findList.style.minWidth = `${Math.round(Math.max(200, anchor.width))}px`
    const at = findPlace(frame, anchor, findList.offsetWidth)
    findList.style.left = `${at.left}px`
    findList.style.top = `${at.top}px`
  }
  function findRow(at) {
    const row = document.createElement('div')
    row.className = 'sle-find-opt'
    row.id = `sle-find-opt-${at}`
    row.setAttribute('role', 'option')
    row.setAttribute('aria-selected', 'false')
    row.dataset.index = String(at)
    row.textContent = S.findHits[at]
    return row
  }
  function moreFindRows(upTo) {
    const end = Math.min(S.findHits.length, Math.max(upTo + 1, S.findShown + FIND_CHUNK))
    for (let at = S.findShown; at < end; at += 1) findList.append(findRow(at))
    S.findShown = end
  }
  function markFindActive(reveal) {
    for (const row of findList.querySelectorAll('.sle-find-opt.is-active')) {
      row.classList.remove('is-active')
      row.setAttribute('aria-selected', 'false')
    }
    const row = S.findActive >= 0 ? findList.querySelector(`#sle-find-opt-${S.findActive}`) : null
    if (!row) { findInput.removeAttribute('aria-activedescendant'); return }
    row.classList.add('is-active')
    row.setAttribute('aria-selected', 'true')
    findInput.setAttribute('aria-activedescendant', row.id)
    if (!reveal) return
    // 판 안에서만 굴린다(`scrollIntoView` 는 페이지까지 굴린다).
    if (row.offsetTop < findList.scrollTop) findList.scrollTop = row.offsetTop
    else if (row.offsetTop + row.offsetHeight > findList.scrollTop + findList.clientHeight) {
      findList.scrollTop = row.offsetTop + row.offsetHeight - findList.clientHeight
    }
  }
  // 친 글로 다시 거른다. `keep` 이면 고른 줄을 이름으로 이어 쥔다(회차가 와 후보가 바뀐 때), 아니면 첫 후보다. 회차가 와도 거른
  // 후보가 그대로면 줄을 다시 세우지 않는다 — 고른 줄(aria-activedescendant)이 새 줄로 바뀌어 화면 읽기가 또 읽거나 굴린 자리가
  // 맨 위로 튀지 않게.
  function renderFind(keep) {
    const hits = findMatches(findInput.value, FIND.names)
    if (keep && S.findHits && hits.length === S.findHits.length && hits.every((name, at) => name === S.findHits[at])) return
    const before = keep && S.findHits && S.findActive >= 0 ? S.findHits[S.findActive] : null
    S.findHits = hits
    S.findShown = Math.min(S.findHits.length, FIND_CHUNK)
    const again = before === null ? -1 : S.findHits.indexOf(before)
    S.findActive = S.findHits.length ? Math.max(again, 0) : -1
    if (S.findActive >= S.findShown) S.findShown = Math.min(S.findHits.length, S.findActive + 1)
    const rows = []
    if (!S.findHits.length) {
      const none = document.createElement('div')
      none.className = 'sle-find-opt'
      none.setAttribute('role', 'option')
      none.setAttribute('aria-disabled', 'true')
      none.textContent = '결과 없음'
      rows.push(none)
    }
    for (let at = 0; at < S.findShown; at += 1) rows.push(findRow(at))
    findList.replaceChildren(...rows)
    findList.scrollTop = 0
    markFindActive(true)
  }
  function setFindOpen(open) {
    const opened = Boolean(open) && !findInput.disabled && FIND.names.length > 0
    findList.hidden = !opened
    findInput.setAttribute('aria-expanded', String(opened))
    if (!opened) {
      findInput.removeAttribute('aria-activedescendant')
      findList.replaceChildren()
      S.findHits = null
      return
    }
    renderFind(false)
    placeFind()
  }
  function pickFind(name) {
    const floor = FIND.floors.get(name)
    setFindOpen(false)
    findInput.value = ''
    if (!floor || findInput.disabled || (!VIEW && hasPendingEdits())) return
    const here = FLOOR_FIND && floor === FLOOR
    if (here && S.items.has(name) && isUnit(S.items.get(name)) && S.groups.get(name)?.__visible !== false) {
      findInput.blur()
      S.findHere = (S.findHere || 0) + 1
      applyFocus({ id: name, token: `here-${S.findHere}` })
      notePick()
      return
    }
    const discard = Boolean(OPEN_CONFIRM) && !here
    if (discard && !window.confirm(OPEN_CONFIRM.replace('{target}', floor))) return
    findInput.blur()
    // 이미 연 층이면 「여는 중…」 을 적지 않는다 — 도면이 다시 서지 않아 그 글이 남는다.
    if (VIEW && !here) {
      pickBox.textContent = `${floor} 여는 중…`
      pickBox.title = pickBox.textContent
    } else if (!VIEW) {
      S.note = `${floor} 여는 중…`
      updateStatus()
    }
    setTriggerValue('find', { epoch: S.epoch, name, discard })
  }
  // 잠금 — 찾을 설비가 없거나(공정 필터 안에 동 · 층이 정해진 설비가 없음), 편집에서 적용하지 않은 FAB 편집이 있을 때. 층 보기 칸은
  // 후보를 아직 받지 못한 동안에도 잠긴다. 까닭은 감싼 칸 풍선이다(설계 규칙 UI-INP-07).
  function syncFindLock() {
    if (!FAB && !FLOOR_FIND) return
    const waiting = FLOOR_FIND && !data.find
    const reason = waiting
      ? '설비 목록을 아직 받지 못했습니다'
      : !FIND.names.length
        ? '찾을 설비가 없습니다 — 지금 공정 필터 안에 동 · 층이 정해진 설비가 없습니다'
        : !VIEW && hasPendingEdits()
          ? '먼저 적용하세요 — 적용하지 않은 FAB 편집이 있습니다'
          : ''
    if (reason && findOpen()) setFindOpen(false)
    lockWith(findInput, reason)
  }
  findInput.onclick = () => { if (!findOpen()) setFindOpen(true) }
  findInput.oninput = () => {
    if (!findOpen()) setFindOpen(true)
    else renderFind(false)
  }
  findInput.onblur = () => setFindOpen(false)
  findInput.onkeyup = (event) => event.stopPropagation()
  findInput.onkeydown = (event) => {
    event.stopPropagation()
    if (event.isComposing || event.keyCode === 229) return
    const open = findOpen()
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      if (!open) { setFindOpen(true); return }
      if (!S.findHits.length) return
      const next = clamp(S.findActive + (event.key === 'ArrowDown' ? 1 : -1), 0, S.findHits.length - 1)
      if (next >= S.findShown) moreFindRows(next)
      S.findActive = next
      markFindActive(true)
    } else if (event.key === 'Enter') {
      if (!open || S.findActive < 0) return
      event.preventDefault()
      pickFind(S.findHits[S.findActive])
    } else if (event.key === 'Escape') {
      if (!open && !findInput.value) return
      event.preventDefault()
      if (open) setFindOpen(false)
      else findInput.value = ''
    } else if (event.key === 'Tab' && open) setFindOpen(false)
  }
  // 판을 누르면 초점은 칸에 남는다(칸이 초점을 잃으면 판이 닫힌다).
  findList.onpointerdown = (event) => event.preventDefault()
  findList.onmousedown = (event) => event.preventDefault()
  findList.onclick = (event) => {
    const row = event.target.closest('.sle-find-opt')
    if (!row || row.getAttribute('aria-disabled') === 'true' || !S.findHits) return
    pickFind(S.findHits[Number(row.dataset.index)])
  }
  findList.onpointermove = (event) => {
    const row = event.target.closest('.sle-find-opt')
    if (!row || row.getAttribute('aria-disabled') === 'true') return
    const at = Number(row.dataset.index)
    if (at === S.findActive) return
    S.findActive = at
    markFindActive(false)
  }
  findList.onscroll = () => {
    if (!S.findHits || S.findShown >= S.findHits.length) return
    if (findList.scrollTop + findList.clientHeight >= findList.scrollHeight - 40) moreFindRows(S.findShown)
  }
  // 회차마다 — 후보가 바뀌었을 수 있다(기준일 · 공정 필터). 열린 판은 친 글 그대로 다시 거르고 고른 줄을 이어 쥔다.
  for (const node of [findInput.closest('.sle-find'), findList]) node.classList.toggle('sle-fab-only', !FLOOR_FIND)
  syncFindLock()
  if (findOpen()) {
    renderFind(true)
    placeFind()
  }

  // ---------------------------------------------------------------- 「설비 찾기」 맞춤(층 도면 — 토큰마다 한 번)
  // FAB 전체 「설비 찾기」 로 연 층의 첫 회차에 data `focus`({id, token} — epoch 밖, 파이썬 `_clean_focus`)가 온다. 무대 크기를 잰
  // 뒤(`S.onResize` 다음 — 새 층은 위에서 전체 보기로 섰다) 그 호기를 고르고 둘레가 보이게 맞춘다 — 배율은 「호기 정보」 목록 줄
  // 찾아가기와 같은 LIST_ROW_ZOOM 까지(설계 규칙 UI-NAV-03)이고 모듈 묶음이면 이 층 도면에 선 묶음 전체(`expanded`)다. 창이 그 호기를
  // 덮으면 목록 줄 찾아가기처럼 덮지 않은 띠로 민다. 같은 토큰은 다시 맞추지 않는다(뒤 회차 · 같은 epoch 다시 그리기 — 파이썬도 연
  // 첫 회차에만 싣는다). 이 도면에 없는 id 는 조용히 둔다 — 도면에 없는 까닭은 파이썬이 층을 열 때 알림창으로 말한다. 보기에서 그 날
  // 숨은 호기(겹친 반입 예정 — 파이썬은 겹침을 모른다)는 「호기 정보」 목록 줄 찾아가기(`goToUnit`)처럼 고르지도 맞추지도 않고, 그린
  // 뒤에 `focusHidden`({epoch, id, token, covered})을 한 번 보내 파이썬이 알림창으로 까닭을 말한다. 편집의 미배치 칸 호기는 고르기만
  // 한다(칩이 고른 표지). 고른 호기를 서버로 보내지 않는다 — 필요 단축 칸은 같은 콜백이 파이썬에서 쥐었다(`notePick` 규칙 그대로).
  // React 판 층 보기(`FLOOR_FIND`)는 화면을 다 옮긴 뒤 그 호기 테에 시선을 한 번 끈다(`attractRing` — 설계 규칙 UI-NAV-02). 그 층 보기의
  // 칸에서 이 층 호기를 고르면 받은 신호 대신 그 호기를 넘겨 부른다(`focus` — 고를 때마다 새 토큰).
  // <search-focus>
  function focusPlan(focus, seen, known, hidden) {
    if (!focus || typeof focus !== 'object') return null
    const id = typeof focus.id === 'string' ? focus.id : ''
    const token = typeof focus.token === 'string' ? focus.token : ''
    if (!id || !token || seen.has(token)) return null
    const isKnown = Boolean(known(id))
    return { id, token, known: isKnown, hidden: isKnown && Boolean(hidden(id)) }
  }
  // </search-focus>
  function applyFocus(focus = data.focus) {
    if (FAB) return
    const plan = focusPlan(
      focus,
      S.focusSeen,
      (id) => S.items.has(id) && isUnit(S.items.get(id)),
      (id) => VIEW && S.groups.get(id)?.__visible === false,
    )
    if (!plan) return
    S.focusSeen.add(plan.token)
    if (!plan.known) return
    if (plan.hidden) {
      const body = { epoch: S.epoch, id: plan.id, token: plan.token, covered: S.covered.has(plan.id) }
      const later = typeof queueMicrotask === 'function' ? queueMicrotask : setTimeout
      later(() => setTriggerValue('focusHidden', body))
      return
    }
    const item = S.items.get(plan.id)
    select(plan.id)
    if (!onCanvas(item)) return
    zoomToBox(bbox(expanded([item])), LIST_ROW_ZOOM)
    const rect = S.groups.get(item.id)?.querySelector('.sle-rect')?.getBoundingClientRect()
    const shift = rect && sheetBox && !sheetBox.hidden && S.sheetWin && !S.sheetWin.min
      ? clearOfSheet(stage.getBoundingClientRect(), sheetBox.getBoundingClientRect(), rect)
      : null
    if (shift) panBy(shift.dx * unitsPerPx(), shift.dy * unitsPerPx())
    if (FLOOR_FIND) attractRing(item)
  }

  // ---------------------------------------------------------------- 크기 바뀜
  // 관찰자는 한 번만 만든다(S.ro). 실행마다 새로 정의되는 S.onResize 를 부르므로 첫 실행의 낡은 값(데이터·
  // 팔레트·VIEW)을 쥐지 않는다. rAF 로 묶고, 바뀐 px 크기로 viewBox 비율과 화면 px 에 기대는 값(손잡이·글자
  // 크기)을 다시 맞춘다. 창 높이만 바뀌어도 기본 높이·상한이 바뀌므로 창 크기도 듣는다.
  S.onResize = () => {
    // 도구 줄을 먼저 접는다 — 둘째 줄로 내리면 무대가 내려가 고정 높이(`alignLock`)가 달라진다.
    fitToolbar()
    layoutPanels()
    layoutSheet()
    if (keysOpen()) placeKeys()
    if (printOpen()) placePrint()
    if (findOpen()) placeFind()
    if (S.tipFor) placeTip(S.tipFor)
    if (S.lock) alignLock()
    else {
      const changed = S.heightDrag ? measurePort() : fitStage()
      if (changed) applyView()
    }
    fitFaderTicks()
  }
  if (!S.ro && typeof ResizeObserver === 'function') {
    const schedule = () => {
      if (S.resizeFrame) return
      S.resizeFrame = requestAnimationFrame(() => {
        S.resizeFrame = 0
        if (S.onResize) S.onResize()
      })
    }
    S.ro = new ResizeObserver(schedule)
    S.ro.observe(stage)
    S.onWindowResize = schedule
    window.addEventListener('resize', schedule)
  }
  // 이번 실행에서 무대 크기가 달라졌으면(첫 실행·열 폭 변화) 바로 맞춘다. 고정 중이면 위 칸이 바뀌었을 수 있어 다시 맞춘다.
  S.onResize()
  applyFocus()
  applyImproveFocus()
  updateStatus()
  showLockMark()
  // Streamlit 은 마지막 실행이 돌려준 정리 함수를 컴포넌트를 내릴 때 부른다.
  return () => {
    if (S.ro) S.ro.disconnect()
    if (S.onWindowResize) window.removeEventListener('resize', S.onWindowResize)
    if (S.onKeysPointer) document.removeEventListener('pointerdown', S.onKeysPointer, true)
    S.onKeysPointer = null
    // 레이아웃 인쇄 — 판 밖 누르기 듣기와 남은 인쇄 틀을 걷는다.
    if (S.onPrintPointer) document.removeEventListener('pointerdown', S.onPrintPointer, true)
    S.onPrintPointer = null
    if (S.printFrame) S.printFrame.remove()
    S.printFrame = null
    if (S.onHostCommand) parentElement.removeEventListener(HOST_COMMAND, S.onHostCommand)
    S.onHostCommand = null
    if (S.resizeFrame) cancelAnimationFrame(S.resizeFrame)
    S.ro = null
    S.onWindowResize = null
    S.resizeFrame = 0
    // 스크롤 고정은 이 마운트에만 — 내려가면 풀린다(속성을 걷지 못해도 페이지 서식이 사라지면 막지 않는다).
    if (S.lock) document.documentElement.removeAttribute(LOCK_ATTR)
    holdScroller(false)
    S.lock = false
    if (S.mainRo) S.mainRo.disconnect()
    S.mainRo = null
    if (S.lockFrame) cancelAnimationFrame(S.lockFrame)
    S.lockFrame = 0
    // 「호기 정보」 창 칸 확인 — 묶음 · 판정 기다림을 걷고(보내지 않는다 — 창 칸은 적용 전 편집이다) 떠나기 명부 · 창 숨김에서 내린다.
    // <sheet-send-unbind>
    sheetSendStop(S.sheetSend, S.sheetEnv)
    if (S.sheetLeave) S.sheetLeave.drop()
    S.sheetLeave = null
    if (S.sheetRunWatch) S.sheetRunWatch.disconnect()
    S.sheetRunWatch = null
    S.sheetRunRoot = null
    if (S.onSheetHidden) document.removeEventListener('visibilitychange', S.onSheetHidden)
    S.onSheetHidden = null
    // </sheet-send-unbind>
  }
}
