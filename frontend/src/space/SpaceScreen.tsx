// Space 현황 — 편집기 섬(지금 editor.js 그대로)을 얹은 화면. 섬이 보내던 이벤트를 지금 화면의 콜백과 같은 뜻으로 받는다:
//   asOf(상태 값)      → 기준일을 바꿔 같은 층을 다시 묻는다(섬은 같은 epoch 로 바뀐 것만 다시 칠한다)
//   navigate(트리거)   → 그린 epoch 의 블록이면 그 층을 연다(비활성 층은 열지 않는다 — `_open_unless_inactive`)
//   pick(트리거)       → 고른 호기를 쥔다(서버로 보내지 않는다 — 필요 단축 칸이 없는 판)
//   focusHidden · printNote(트리거) → 알림(onNotice)
//   apply(트리거)      → 적용 창구(지금 검증만 — 편집본 꼴을 받아 쥔다, 쓰지 않음)
// 그 밖의 이름도 onIslandEvent 로 그대로 넘긴다(이름을 가리지 않는다). 조건 칸(층 · 보기/편집 · 색 기준 · 견주기 · 반입 일정)은
// 지금 앱의 사이드바 「Space 조건」 카드 · 「Space 도면」 상자 몫이다 — 껍데기에 사이드바 카드 자리가 서면 그리로 옮긴다.
import { useCallback, useMemo, useState } from 'react'
import {
  postApply,
  useEditorAssets,
  useSpaceView,
  type ApplyAnswer,
  type SpaceQuery,
  type SpaceTarget,
  type ToggleMeta,
} from './api.ts'
import type { IslandEvent, ModuleLoader } from './bridge.ts'
import { SpaceIsland } from './SpaceIsland.tsx'

export type SpaceNotice = { kind: 'info' | 'warning' | 'error'; code: string; text: string }

export type SpaceScreenProps = {
  initialFloor?: string | null
  onFloorChange?: (floor: string | null) => void
  onNotice?: (notice: SpaceNotice) => void
  onIslandEvent?: (event: IslandEvent) => void
  onDraft?: (answer: ApplyAnswer) => void
  loadModule?: ModuleLoader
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

/** 잠길 수 있는 토글 — 잠기면 끈 채 꺼진 칸이고 풍선(title)이 까닭이다. 켜 둔 값은 그대로 쥐어 잠김이 풀리면 돌아온다
 *  (지금 화면: 잠긴 회차에는 다른 key 의 꺼진 토글을 세우고 세션 값은 그대로 둔다). */
function LockableToggle(props: {
  item: ToggleMeta
  checked: boolean
  onChange: (value: boolean) => void
  testId: string
}) {
  const { item } = props
  const locked = item.lock !== null
  return (
    <label title={item.lock ?? item.help}>
      <input
        type="checkbox"
        data-testid={props.testId}
        checked={locked ? false : props.checked}
        disabled={locked}
        onChange={(change) => props.onChange(change.currentTarget.checked)}
      />
      <span>{item.label}</span>
    </label>
  )
}

export function SpaceScreen(props: SpaceScreenProps) {
  const { onFloorChange, onNotice, onIslandEvent, onDraft } = props
  const [target, setTarget] = useState<SpaceTarget>(() =>
    props.initialFloor ? { scope: 'floor', floor: props.initialFloor } : { scope: 'fab' },
  )
  const [mode, setMode] = useState<'view' | 'edit'>('view')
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
        onNotice?.({ kind: 'warning', code: 'space-print', text: JSON.stringify(event.value) })
      } else if (event.name === 'apply') {
        postApply(query, event.value).then(
          (answer) => {
            onDraft?.(answer)
            onNotice?.({ kind: answer.accepted ? 'info' : 'error', code: 'space-apply', text: answer.message })
          },
          (error: unknown) => onNotice?.({ kind: 'error', code: 'space-apply', text: String(error) }),
        )
      }
    },
    [epoch, meta, onDraft, onIslandEvent, onNotice, openTarget, query],
  )

  const floors = meta?.floors ?? []
  return (
    <div className="capa-space-screen" data-testid="capa-space-screen" data-picked={picked ?? undefined}>
      <div className="capa-space-controls" role="toolbar" aria-label="Space 도면">
        <button
          type="button"
          aria-pressed={target.scope === 'fab'}
          onClick={() => openTarget({ scope: 'fab' })}
          data-testid="capa-space-fab"
        >
          FAB 전체
        </button>
        <label>
          <span>층</span>
          <select
            data-testid="capa-space-floor"
            value={target.scope === 'floor' ? target.floor : ''}
            onChange={(change) => {
              const next = change.currentTarget.value
              openTarget(next ? { scope: 'floor', floor: next } : { scope: 'fab' })
            }}
          >
            <option value="">—</option>
            {floors.map((floor) => (
              <option key={floor.param} value={floor.param} disabled={floor.inactive}>
                {floor.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          <input
            type="checkbox"
            data-testid="capa-space-edit"
            checked={mode === 'edit'}
            onChange={(change) => setMode(change.currentTarget.checked ? 'edit' : 'view')}
          />
          <span>배치 편집</span>
        </label>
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
        {meta && (
          <>
            <LockableToggle
              item={meta.toggles.compare}
              checked={compare}
              onChange={setCompare}
              testId="capa-space-compare"
            />
            <LockableToggle
              item={meta.toggles.arrival}
              checked={arrival}
              onChange={setArrival}
              testId="capa-space-arrival"
            />
          </>
        )}
      </div>
      {view.isError && (
        <div className="capa-space-island-error" role="alert">
          {view.error instanceof Error ? view.error.message : '불러오지 못했습니다'}
        </div>
      )}
      {assets.data && call && (
        <SpaceIsland
          key={call.key}
          islandKey={call.key}
          assets={assets.data}
          data={call.data}
          onEvent={onEvent}
          {...(props.loadModule ? { loadModule: props.loadModule } : {})}
        />
      )}
    </div>
  )
}
