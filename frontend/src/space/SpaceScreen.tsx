// Purpose: Space 현황 — 편집기 섬(지금 editor.js 그대로)을 얹은 화면.
// 섬이 보내던 이벤트를 지금 화면의 콜백과 같은 뜻으로 받는다:
//   asOf(상태 값)      → 기준일을 바꿔 같은 층을 다시 묻는다(섬은 같은 epoch 로 바뀐 것만 다시 칠한다)
//   navigate(트리거)   → 그린 epoch 의 블록이면 그 층을 연다(비활성 층은 열지 않는다 — `_open_unless_inactive`)
//   pick(트리거)       → 고른 호기를 쥔다(서버로 보내지 않는다). **이 판에서는 오지 않는다** — 창구가 pickToServer 를 끄고
//                        (필요 단축 보기 몫) 편집기는 그때만 보낸다. 받는 길은 프런트 시험이 지킨다
//   focusHidden(트리거) → 알림(onNotice). **이 판에서는 오지 않는다** — 설비 찾기 맞춤(focus)이 없다
//   printNote(트리거)  → 층 보기 「레이아웃 인쇄」 의 빠진 설비명 · 실패 — 그린 epoch 값만 서버가 지은 글로 알림(onNotice)
//   apply(트리거)      → 적용 창구(지금 검증만 — 편집본 꼴을 받아 쥔다, 쓰지 않음). 「호기 정보」 창 칸이 막혀 받지 않은 적용은 막힌 칸
//                        판정을 같은 epoch 섬 data `sheetRefused` 로 돌려주고 EQ-25 만 알린다(적용 거부 알림 없음 — 지금 화면)
//   sheetCheck(트리거) → 「호기 정보」 창 칸 「확인만」 창구 — 판정을 같은 epoch 섬 data `sheetVerdict` 로, 새로 막힌 칸 EQ-25 를 알림으로.
//                        「적용」 은 답을 받지 못한 확인 뒤에 보낸다(Space 현황 화면과 같은 차례)
// 그 밖의 이름도 onIslandEvent 로 그대로 넘긴다(이름을 가리지 않는다). 조건 칸은 지금 앱의 사이드바 「Space 도면」 상자(자리 줄 ·
// 배치 편집 · 견주기 · 반입 일정)와 「Space 조건」 카드(색 기준) 몫이다 — 껍데기가 placeControls 로 그 자리에 꽂는다(없으면
// 화면 맨 위 임시 한 줄).
import { useCallback, useMemo, useRef, useState, type ReactNode } from 'react'
import {
  postApply,
  postPrintNote,
  postSheetCheck,
  type IslandAlert,
  useEditorAssets,
  useSpaceView,
  type ApplyAnswer,
  type SpaceQuery,
  type SpaceTarget,
  type ToggleMeta,
} from './api.ts'
import type { IslandEvent, ModuleLoader } from './bridge.ts'
import { SpaceIsland } from './SpaceIsland.tsx'
import { TipBubble, useTip } from '../ui/Tip.tsx'

export type SpaceNotice = { kind: 'info' | 'warning' | 'error'; code: string; text: string }

export type SpaceScreenProps = {
  initialFloor?: string | null
  onFloorChange?: (floor: string | null) => void
  onNotice?: (notice: SpaceNotice) => void
  onIslandEvent?: (event: IslandEvent) => void
  onDraft?: (answer: ApplyAnswer) => void
  loadModule?: ModuleLoader
  /** 조건 칸을 놓을 자리 — 껍데기가 「Space 도면」 상자 · 「Space 조건」 카드(사이드바 SidebarCard 포털)에 꽂는다. 없으면
   *  화면 맨 위 한 줄(확인판 · 껍데기 자리가 서기 전 임시 자리). */
  placeControls?: (parts: { box: ReactNode; conditions: ReactNode }) => ReactNode
}

const DAY = /^\d{4}-\d{2}-\d{2}$/
const BASES = ['공정구분', '투자Capa'] as const

/** 「C1 3F」 → 「C1-3F」(주소 낱말). */
export function floorParam(label: string): string {
  return label.trim().replace(/\s+/, '-')
}

function record(value: unknown): Record<string, unknown> | null {
  return value !== null && typeof value === 'object' && !Array.isArray(value) ? (value as Record<string, unknown>) : null
}

/** 잠길 수 있는 토글 — 잠기면 끈 채 꺼진 칸이고 풍선이 까닭이다(브라우저 title 이 아니라 공용 풍선 — 지금 st.toggle(help=) 의 Streamlit
 *  풍선). 켜 둔 값은 그대로 쥐어 잠김이 풀리면 돌아온다(지금 화면: 잠긴 회차에는 다른 key 의 꺼진 토글을 세우고 세션 값은 그대로 둔다). */
function LockableToggle(props: {
  item: ToggleMeta
  checked: boolean
  onChange: (value: boolean) => void
  testId: string
}) {
  const { item } = props
  const locked = item.lock !== null
  const why = item.lock ?? item.help
  const tip = useTip('center')
  return (
    <>
      <label aria-describedby={why ? tip.id : undefined} {...(why ? tip.handlers : {})}>
        <input
          type="checkbox"
          data-testid={props.testId}
          checked={locked ? false : props.checked}
          disabled={locked}
          onChange={(change) => props.onChange(change.currentTarget.checked)}
        />
        <span>{item.label}</span>
      </label>
      {why ? <TipBubble tip={tip} text={why} /> : null}
    </>
  )
}

export function SpaceScreen(props: SpaceScreenProps) {
  const { onFloorChange, onNotice, onIslandEvent, onDraft } = props
  const [target, setTarget] = useState<SpaceTarget>(() =>
    props.initialFloor ? { scope: 'floor', floor: props.initialFloor } : { scope: 'fab' },
  )
  // 배치 편집은 층 · FAB 이 따로다(지금 화면 EDIT_MODE_KEY · FAB_EDIT_MODE_KEY) — FAB 편집 중 층을 열면 그 층은 층 편집
  // 값대로(처음은 보기) 열린다.
  const [floorEdit, setFloorEdit] = useState(false)
  const [fabEdit, setFabEdit] = useState(false)
  const mode: 'view' | 'edit' = (target.scope === 'fab' ? fabEdit : floorEdit) ? 'edit' : 'view'
  const [asOf, setAsOf] = useState<string | null>(null)
  const [basis, setBasis] = useState<string | null>(null)
  const [compare, setCompare] = useState(false)
  const [arrival, setArrival] = useState(false)
  const [picked, setPicked] = useState<string | null>(null)
  // 잠긴 토글의 값은 쥔 채 보내지 않는다 — 반입 일정은 층 보기에서만, 견주기는 편집 중이 아닐 때만(서버 잠김과 같은 규칙.
  // 공식 세션의 견주기 잠김은 칸이 꺼져 켤 수 없다).
  const query: SpaceQuery = useMemo(
    () => ({
      target,
      mode,
      asOf,
      basis,
      compare: compare && mode === 'view',
      arrival: arrival && mode === 'view' && target.scope === 'floor',
    }),
    [target, mode, asOf, basis, compare, arrival],
  )
  const assets = useEditorAssets()
  const view = useSpaceView(query)
  const call = view.data?.editor
  const meta = view.data?.meta
  const epoch = typeof call?.data['epoch'] === 'string' ? call.data['epoch'] : null
  // 「호기 정보」 창 칸 판정 · 막힌 칸 거부 — 그린 섬(key) · epoch 의 것만 섬 data 에 얹는다(새 epoch 의 섬은 고친 칸이 비었다).
  const [sheetBack, setSheetBack] = useState<{ key: string; epoch: string; verdict: unknown; refused: unknown } | null>(null)
  const pendingCheck = useRef<Promise<void> | null>(null)
  const islandData = useMemo(() => {
    if (!call) return null
    if (!sheetBack || sheetBack.key !== call.key || sheetBack.epoch !== epoch) return call.data
    return {
      ...call.data,
      ...(sheetBack.verdict ? { sheetVerdict: sheetBack.verdict } : {}),
      ...(sheetBack.refused ? { sheetRefused: sheetBack.refused } : {}),
    }
  }, [call, epoch, sheetBack])
  const hold = useCallback(
    (key: string, held: string, part: { verdict: unknown } | { refused: unknown }) =>
      setSheetBack((before) => ({ ...(before && before.key === key && before.epoch === held ? before : { key, epoch: held, verdict: null, refused: null }), ...part })),
    [],
  )
  const alarm = useCallback(
    (alerts: readonly IslandAlert[] | undefined) => {
      for (const alert of alerts ?? []) onNotice?.({ kind: 'warning', code: alert.code, text: alert.short ?? alert.text ?? '' })
    },
    [onNotice],
  )

  const openTarget = useCallback(
    (next: SpaceTarget) => {
      setTarget(next)
      setPicked(null)
      onFloorChange?.(next.scope === 'floor' ? next.floor : null)
    },
    [onFloorChange],
  )

  const onEvent = useCallback(
    (event: IslandEvent) => {
      onIslandEvent?.(event)
      if (event.kind === 'state') {
        if (event.name === 'asOf' && typeof event.value === 'string' && DAY.test(event.value)) setAsOf(event.value)
        return
      }
      const value = record(event.value)
      if (event.name === 'navigate') {
        if (!value || value['epoch'] !== epoch || typeof value['target'] !== 'string') return
        const param = floorParam(value['target'])
        const entry = meta?.floors.find((floor) => floor.param === param)
        if (!entry || entry.inactive) return
        openTarget({ scope: 'floor', floor: param })
      } else if (event.name === 'pick') {
        if (!value || value['epoch'] !== epoch) return
        setPicked(typeof value['id'] === 'string' && value['id'] ? value['id'] : null)
      } else if (event.name === 'focusHidden') {
        if (!value || value['epoch'] !== epoch) return
        onNotice?.({ kind: 'info', code: 'space-focus-hidden', text: String(value['id'] ?? '') })
      } else if (event.name === 'printNote') {
        if (!value || value['epoch'] !== epoch || target.scope !== 'floor') return
        postPrintNote(target.floor, value).then(
          (answer) => {
            if (answer.text && answer.code) onNotice?.({ kind: answer.kind, code: answer.code, text: answer.text })
          },
          (error: unknown) => onNotice?.({ kind: 'error', code: 'FL-04', text: String(error) }),
        )
      } else if (event.name === 'apply') {
        const drawnKey = call?.key ?? null
        const checking = pendingCheck.current ?? Promise.resolve()
        void checking
          .then(() => postApply(query, event.value))
          .then(
            (answer) => {
              onDraft?.(answer)
              const refused = record(answer.sheetRefused)
              if (refused && drawnKey && typeof refused['epoch'] === 'string') hold(drawnKey, refused['epoch'], { refused })
              else onNotice?.({ kind: answer.accepted ? 'info' : 'error', code: 'space-apply', text: answer.message })
              alarm(answer.alerts)
            },
            (error: unknown) => onNotice?.({ kind: 'error', code: 'space-apply', text: String(error) }),
          )
      } else if (event.name === 'sheetCheck') {
        // 그린 epoch 와 다른 요청(다시 서기 전에 보낸 옛 요청)은 버린다(지금 `_dispatch_sheet_check`). 닿지 못한 확인은 조용히 둔다 —
        // 편집기가 판정을 못 받으면 한 번 다시 보내고, 「적용」 이 같은 판정을 한 번 더 한다.
        if (!value || value['epoch'] !== epoch || target.scope !== 'floor' || !call) return
        const drawnKey = call.key
        const checking = postSheetCheck(query, target.floor, value).then(
          (answer) => {
            alarm(answer.alerts)
            const verdict = record(answer.verdict)
            if (verdict && typeof verdict['epoch'] === 'string') hold(drawnKey, verdict['epoch'], { verdict })
          },
          () => undefined,
        )
        pendingCheck.current = checking
        void checking.finally(() => {
          if (pendingCheck.current === checking) pendingCheck.current = null
        })
      }
    },
    [alarm, call, epoch, hold, meta, onDraft, onIslandEvent, onNotice, openTarget, query, target],
  )

  const floors = meta?.floors ?? []
  // 「Space 도면」 상자(지금 앱 사이드바 상자 — 자리 줄 · 배치 편집 · 견주기 · 반입 일정)와 「Space 조건」 카드(색 기준).
  const box = (
    <>
      <button
        type="button"
        aria-pressed={target.scope === 'fab'}
        onClick={() => openTarget({ scope: 'fab' })}
        data-testid="capa-space-fab"
      >
        FAB 전체
      </button>
      {/* 층 바로 가기 — 선택지는 사용 층과 지금 연 층(selectable). FAB 에서는 비어 있고 글이 이름이다(지금 화면 자리표). */}
      <select
        data-testid="capa-space-floor"
        aria-label={meta?.floorJump ?? '층 바로 가기'}
        value={target.scope === 'floor' ? target.floor : ''}
        onChange={(change) => {
          const next = change.currentTarget.value
          if (next) openTarget({ scope: 'floor', floor: next })
        }}
      >
        {target.scope === 'fab' && (
          <option value="" disabled hidden>
            {meta?.floorJump ?? '층 바로 가기'}
          </option>
        )}
        {floors
          .filter((floor) => floor.selectable)
          .map((floor) => (
            <option key={floor.param} value={floor.param}>
              {floor.label}
            </option>
          ))}
      </select>
      {meta && meta.toggles.edit.visible !== false && (
        <LockableToggle
          item={meta.toggles.edit}
          checked={target.scope === 'fab' ? fabEdit : floorEdit}
          onChange={target.scope === 'fab' ? setFabEdit : setFloorEdit}
          testId="capa-space-edit"
        />
      )}
      {meta && (
        <>
          <LockableToggle item={meta.toggles.compare} checked={compare} onChange={setCompare} testId="capa-space-compare" />
          <LockableToggle item={meta.toggles.arrival} checked={arrival} onChange={setArrival} testId="capa-space-arrival" />
        </>
      )}
    </>
  )
  const conditions = (
    <label>
      <span>색 기준</span>
      <select
        data-testid="capa-space-basis"
        value={basis ?? BASES[0]}
        onChange={(change) => setBasis(change.currentTarget.value === BASES[0] ? null : change.currentTarget.value)}
      >
        {BASES.map((name) => (
          <option key={name} value={name}>
            {name}
          </option>
        ))}
      </select>
    </label>
  )
  return (
    <div className="capa-space-screen" data-testid="capa-space-screen" data-picked={picked ?? undefined}>
      {props.placeControls ? (
        props.placeControls({ box, conditions })
      ) : (
        <div className="capa-space-controls" role="toolbar" aria-label="Space 도면">
          {box}
          {conditions}
        </div>
      )}
      {view.isError && (
        <div className="capa-space-island-error" role="alert">
          {view.error instanceof Error ? view.error.message : '불러오지 못했습니다'}
        </div>
      )}
      {assets.data && call && islandData && (
        <SpaceIsland
          key={call.key}
          islandKey={call.key}
          assets={assets.data}
          data={islandData}
          onEvent={onEvent}
          {...(props.loadModule ? { loadModule: props.loadModule } : {})}
        />
      )}
    </div>
  )
}
