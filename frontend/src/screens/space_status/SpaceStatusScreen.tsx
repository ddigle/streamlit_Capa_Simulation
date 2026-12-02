// Space 현황 — 편집기 섬(지금 editor.js 그대로) 위의 화면 전체: 사이드바 「Space 도면」 상자(FAB 전체 · 층 바로 가기 · 설비 찾기 ·
// 배치 편집 · 공식과 견주기 · 반입 일정)와 「Space 조건」 카드(색 기준 · 그룹), 본문(저장 안 한 배치 상자 · 도면 · 반출/이설 한 마디 ·
// 층 목록과 층 사용 편집). 섬 이벤트는 지금 화면 콜백과 같은 뜻으로 받는다:
//   asOf → 기준일을 바꿔 다시 묻는다 · navigate → 그 층을 연다(비활성 층은 열지 않음, 층 사용 초안을 버리고 열기면 버림) ·
//   apply → 서버 편집본에 얹는다(새 epoch 로 편집기가 다시 선다) · focusHidden → 알림 · pick → 쥔다(이 판에서는 오지 않음) ·
//   printNote(층 보기 「레이아웃 인쇄」 — 빠진 설비명 · 인쇄 실패) → 그린 epoch 값만 서버가 지은 글로 알림(지금 `_print_note`).
// 쓰기 결과 글은 알림 칸(알림창 · Alarm)으로, 저장 거절 · 층 사용 충돌은 그 자리 알림 상자로 낸다(지금 화면과 같다).
import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { useDocumentTheme } from '../../charts/theme.ts'
import { postPrintNote } from '../../space/api.ts'
import type { IslandEvent, ModuleLoader } from '../../space/bridge.ts'
import { SpaceIsland } from '../../space/SpaceIsland.tsx'
import { appStore, useApp } from '../../state/app.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { sharedProcessStore, useSharedProcess } from '../../state/sharedProcess.ts'
import { useShellStatus } from '../../api/queries.ts'
import { ProcessPicker } from '../calculation_result/ProcessPicker.tsx'
// 공용 공정 판 꼴(calc- 접두 규칙만 — 다른 화면에 닿지 않는다).
import '../calculation_result/calc.css'
import {
  applyPath,
  refusalText,
  sendJson,
  useDraftSummary,
  useDrawing,
  useEditorAssets,
  useFloorStateEditor,
  useScreenView,
  type ApplyAnswer,
  type DrawingQuery,
  type FloorStateAnswer,
  type SaveAnswer,
  type SpaceTarget,
} from './api.ts'
import { changedCount, FloorList, savedDraft, type FloorDraft } from './FloorList.tsx'
import { UnsavedPanel } from './UnsavedPanel.tsx'
import { StButton, StCaption, StCheckbox, StNotice, StPopover, StRadio, StSelect, StToggle } from './widgets.tsx'
import { invalidateSharedData } from '../../api/queries.ts'
import { noteEquipmentEdits } from '../../api/equipmentScenario.ts'

const SCREEN = 'space_status'
// 색 기준 「필요 단축」(지금 space_color_basis.SPACE_SHORTENING_BASIS) — 공통 줄을 읽는 보기.
const SHORTENING_BASIS = '필요 단축'
const DAY = /^\d{4}-\d{2}-\d{2}$/

export type SpaceNotice = { kind: 'info' | 'warning' | 'error' | 'success'; code: string; text: string }

export type SpaceStatusProps = {
  initialFloor?: string | null
  onFloorChange?: (floor: string | null) => void
  onNotice?: (notice: SpaceNotice) => void
  loadModule?: ModuleLoader
  /** 조건 칸을 놓을 자리 — 껍데기가 「Space 도면」 상자 · 「Space 조건」 카드(사이드바 포털)에 꽂는다. */
  placeControls?: (parts: { box: ReactNode; conditions: ReactNode }) => ReactNode
}

/** 「C1 3F」 → 「C1-3F」(주소 낱말). */
export function floorParam(label: string): string {
  return label.trim().replace(/\s+/, '-')
}

function record(value: unknown): Record<string, unknown> | null {
  return value !== null && typeof value === 'object' && !Array.isArray(value) ? (value as Record<string, unknown>) : null
}

/** 층 사용 초안이 있는 동안의 자리 고르기 — 「변경을 버리고 열기」 를 체크해야 고를 수 있다(지금 화면 팝오버 꼴). */
function Guarded(props: { pending: boolean; label: string; discardLabel: string; children: (locked: boolean) => ReactNode }) {
  const [checked, setChecked] = useState(false)
  if (!props.pending) return <>{props.children(false)}</>
  return (
    <StPopover label={props.label} icon="warning" stretch>
      <div className="capa-space-stack">
        <StCheckbox label={props.discardLabel} checked={checked} onChange={setChecked} />
        {props.children(!checked)}
      </div>
    </StPopover>
  )
}

export function SpaceStatusScreen(props: SpaceStatusProps) {
  const { onFloorChange, onNotice } = props
  const queries = useQueryClient()
  const [target, setTarget] = useState<SpaceTarget>(() =>
    props.initialFloor ? { scope: 'floor', floor: props.initialFloor } : { scope: 'fab' },
  )
  // 배치 편집은 층 · FAB 이 따로다(지금 화면 EDIT_MODE_KEY · FAB_EDIT_MODE_KEY).
  const [floorEdit, setFloorEdit] = useState(false)
  const [fabEdit, setFabEdit] = useState(false)
  const editing = target.scope === 'fab' ? fabEdit : floorEdit
  const [asOf, setAsOf] = useState<string | null>(null)
  const [basis, setBasis] = useScreenValue<string | null>(SCREEN, 'basis', null)
  // 공통 줄(Capa 시나리오 · 조회기간)은 색 기준이 「필요 단축」 일 때만 선다(지금 navigation SPACE_STATUS ConditionTabs) —
  // 그 밖에는 설비 시나리오 줄 · 화면 칸만.
  const readsCommon = basis === SHORTENING_BASIS
  useEffect(() => {
    appStore.getState().noteCommonRows(SCREEN, { scenario: readsCommon, period: readsCommon })
  }, [readsCommon])
  const [off, setOff] = useScreenValue<readonly string[]>(SCREEN, `off.${basis ?? ''}`, [])
  const [compare, setCompare] = useScreenValue(SCREEN, 'compare', false)
  const [arrival, setArrival] = useScreenValue(SCREEN, 'arrival', false)
  const [focus, setFocus] = useState<{ floor: string; id: string; token: string } | null>(null)
  const [floorEditing, setFloorEditing] = useScreenValue(SCREEN, 'floorState.editing', false)
  const [floorDraft, setFloorDraft] = useScreenValue<FloorDraft | null>(SCREEN, 'floorState.draft', null)
  const [floorNotice, setFloorNotice] = useState<{ kind: 'warning' | 'error' | 'info'; text: string } | null>(null)
  const [floorConfirm, setFloorConfirm] = useState<FloorStateAnswer['confirm'] | null>(null)
  const [saveError, setSaveError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const floorEditor = useFloorStateEditor(floorEditing && target.scope === 'fab')
  // 층 사용 초안이 있나 — 저장본과 다른 층이 하나라도 있을 때만(되돌려 같아진 초안은 잃을 것이 없다 — 지금 화면
  // `floor_state_draft_pending` 과 같은 뜻).
  const floorPending = useMemo(() => {
    if (!floorEditing || floorDraft === null || !floorEditor.data) return false
    return changedCount(floorDraft, savedDraft(floorEditor.data), floorEditor.data) > 0
  }, [floorDraft, floorEditing, floorEditor.data])
  const theme = useDocumentTheme()
  // 공용 공정 값(B7) — 이 화면 선택지에 있는 것만 서버가 도면에 건다(지금 render_process_filter · _space_rows).
  const processes = useSharedProcess((state) => state.values)
  const processOrigin = useSharedProcess((state) => state.origin)
  const [picking, setPicking] = useState(false)
  // 주소 낱말 `?floor=` 를 연 층에 맞춘다 — 탭을 옮겼다 돌아오면(<Activity> 가 효과를 다시 돌린다) 껍데기가 화면 path 만
  // 적은 주소에 연 층을 다시 단다(새로고침 · 즐겨찾기로 그 층이 열린다 — 지금 화면 FLOOR_PARAM).
  useEffect(() => {
    onFloorChange?.(target.scope === 'floor' ? target.floor : null)
  }, [onFloorChange, target])

  const query: DrawingQuery = useMemo(
    () => ({
      theme,
      target,
      mode: editing ? 'edit' : 'view',
      asOf,
      basis,
      off,
      // 잠긴 토글 값은 쥔 채 보내지 않는다 — 견주기는 편집 중이 아닐 때, 반입 일정은 층 보기에서만.
      compare: compare && !editing,
      arrival: arrival && !editing && target.scope === 'floor',
      openConfirm: floorPending,
      processes,
      origin: processOrigin,
    }),
    [theme, target, editing, asOf, basis, off, compare, arrival, floorPending, processes, processOrigin],
  )
  const focusQuery = focus && target.scope === 'floor' && focus.floor === target.floor && !editing ? focus : null
  const assets = useEditorAssets()
  const drawing = useDrawing(query, focusQuery)
  const meta = drawing.data?.meta
  const call = drawing.data?.editor
  const epoch = typeof call?.data['epoch'] === 'string' ? call.data['epoch'] : null
  const canEdit = meta?.toggles.edit.visible !== false
  const view = useScreenView(
    { theme, asOf, basis, off, compare: compare && !editing, arrival: false, processes, origin: processOrigin },
    true,
  )
  const screen = view.data?.screen
  const processRow = view.data?.process
  // 조회 조건 패널에 공용 공정 줄을 알린다 — 공통 줄(시나리오 · 조회기간)은 껍데기 상태 줄 그대로, 그 뒤에 공정 줄(설비 시나리오
  // 줄은 껍데기가 공통 줄 뒤 · 공정 줄 앞에 끼운다 — 지금 패널 차례).
  const revision = useApp((state) => state.revision)
  const period = useApp((state) => state.period)
  const shell = useShellStatus({ revision, period })
  const baseConditions = shell.data?.conditions
  useEffect(() => {
    if (!processRow || !baseConditions) return
    appStore.getState().noteConditions(SCREEN, {
      ...baseConditions,
      rows: [...baseConditions.rows.filter((row) => row.slug === 'scenario' || row.slug === 'period'), processRow],
    })
  }, [processRow, baseConditions])
  // 조회 조건 패널의 「공정」 칸(껍데기가 그린 단추)을 누르면 이 화면이 공용 공정 판을 띄운다 — 보일 때만 귀 기울인다.
  useEffect(() => {
    const onClick = (event: MouseEvent) => {
      const found = (event.target as Element | null)?.closest?.('[data-key="sidebar_process_field"]')
      if (!found) return
      event.preventDefault()
      setPicking(true)
    }
    document.addEventListener('click', onClick)
    return () => document.removeEventListener('click', onClick)
  }, [])
  const summary = useDraftSummary(canEdit && Boolean(meta))
  // 배치 편집본이 미저장 ↔ 저장됨으로 바뀌면 사이드바 설비 시나리오 줄 배지 · 머리 띠 꼬리를 다시 묻는다(3차 eq-scenario).
  const draftPending = summary.data?.pending
  useEffect(() => {
    if (draftPending !== undefined) noteEquipmentEdits(queries)
  }, [draftPending, queries])

  const notify = useCallback((kind: SpaceNotice['kind'], code: string, text: string) => onNotice?.({ kind, code, text }), [onNotice])
  const refresh = useCallback(() => queries.invalidateQueries({ queryKey: ['space'], refetchType: 'active' }), [queries])

  const forgetFloorDraft = useCallback(() => {
    setFloorDraft(null)
    setFloorEditing(false)
    setFloorConfirm(null)
    setFloorNotice(null)
  }, [setFloorDraft, setFloorEditing])

  const openTarget = useCallback(
    (next: SpaceTarget, options?: { discard?: boolean; focus?: { id: string } | null }) => {
      if (options?.discard) forgetFloorDraft()
      setTarget(next)
      setFocus(next.scope === 'floor' && options?.focus ? { floor: next.floor, id: options.focus.id, token: crypto.randomUUID().slice(0, 8) } : null)
      onFloorChange?.(next.scope === 'floor' ? next.floor : null)
    },
    [forgetFloorDraft, onFloorChange],
  )

  const apply = useCallback(
    async (payload: unknown) => {
      try {
        const answer = await sendJson<ApplyAnswer>('POST', applyPath(query), payload)
        if (answer.rebuilt) notify('warning', 'EQ-05', answer.rebuilt)
        notify(answer.accepted ? 'success' : 'error', answer.accepted ? 'FL-01' : 'FL-04', answer.message)
        if (answer.accepted) await refresh()
      } catch (error) {
        notify('error', 'FL-04', refusalText(error))
      }
    },
    [notify, query, refresh],
  )

  const onEvent = useCallback(
    (event: IslandEvent) => {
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
        openTarget({ scope: 'floor', floor: param }, { discard: value['discard'] === true })
      } else if (event.name === 'focusHidden') {
        if (!value || value['epoch'] !== epoch || !meta?.focusHidden) return
        const why = value['covered'] === true ? meta.focusHidden.covered : meta.focusHidden.hidden
        notify('info', 'SP-FOCUS', `「${String(value['id'] ?? '')}」 ${meta.focusHidden.where} ${why}`)
      } else if (event.name === 'printNote') {
        // 층 보기 「레이아웃 인쇄」 — 그린 epoch 와 다른 값은 버린다(지금 `_dispatch_print_note`). 글 · 종류 · 코드는 서버가 짓는다.
        if (!value || value['epoch'] !== epoch || target.scope !== 'floor') return
        postPrintNote(target.floor, value).then(
          (answer) => {
            if (answer.text && answer.code) notify(answer.kind, answer.code, answer.text)
          },
          (error: unknown) => notify('error', 'FL-04', refusalText(error)),
        )
      } else if (event.name === 'apply') {
        void apply(event.value)
      }
    },
    [apply, epoch, meta, notify, openTarget, target],
  )

  const [, setNote] = useScreenValue(SCREEN, 'unsaved.note', '')
  const saveLayout = useCallback(
    async (note: string, savedBy: string) => {
      setBusy(true)
      setSaveError(null)
      try {
        const answer = await sendJson<SaveAnswer>('POST', '/space/draft/save', { note, savedBy })
        if (answer.saved) {
          notify('success', 'SP-SAVE', answer.message)
          // 저장에 성공하면 메모 칸을 비운다(지금 화면은 메모 칸 key 의 세대를 올린다). 저장자는 남는다.
          setNote('')
          // 설비 저장본을 읽는 다른 화면(가용설비 현황 · 공정 Capa 상세 · 제약 시뮬 · 필요 단축)도 다시 받게.
          void invalidateSharedData(queries)
        } else setSaveError(answer.message)
        await refresh()
      } catch (error) {
        setSaveError(refusalText(error))
      } finally {
        setBusy(false)
      }
    },
    [notify, queries, refresh, setNote],
  )

  const discard = useCallback(
    async (scope: 'all' | 'fab' | 'layout') => {
      setSaveError(null)
      try {
        const answer = await sendJson<{ message: string | null }>('POST', '/space/draft/discard', { scope })
        if (answer.message) notify('success', 'SP-DISCARD', answer.message)
        await refresh()
      } catch (error) {
        notify('error', 'SP-DISCARD', refusalText(error))
      }
    },
    [notify, refresh],
  )

  const saveFloorStates = useCallback(
    async (confirmed: [string, number][] | null): Promise<FloorStateAnswer | null> => {
      const editor = floorEditor.data
      if (!editor) return null
      setBusy(true)
      setFloorNotice(null)
      try {
        const draft = floorDraft ?? Object.fromEntries(editor.rows.filter((row) => !row.use).map((row) => [row.floor, row.reason ?? '']))
        const answer = await sendJson<FloorStateAnswer>('PUT', '/space/floor-states', {
          floors: draft,
          expectedVersion: editor.version,
          confirmed,
        })
        if (answer.confirm) setFloorConfirm(answer.confirm)
        else setFloorConfirm(null)
        if (answer.saved) {
          notify('success', 'SP-FLOOR', answer.message ?? '')
          forgetFloorDraft()
          await refresh()
        } else if (answer.message && answer.kind) {
          setFloorNotice({ kind: answer.kind, text: answer.message })
          if (answer.restart) {
            setFloorDraft(null)
            await queries.invalidateQueries({ queryKey: ['space', 'floor-states'] })
          }
        }
        return answer
      } catch (error) {
        setFloorNotice({ kind: 'error', text: refusalText(error) })
        return null
      } finally {
        setBusy(false)
      }
    },
    [floorDraft, floorEditor.data, forgetFloorDraft, notify, queries, refresh, setFloorDraft],
  )

  const floors = meta?.floors ?? []
  const targets = screen?.search.targets ?? {}
  const names = Object.keys(targets)
  const jumpOptions = floors.filter((floor) => floor.selectable).map((floor) => floor.label)
  const currentLabel = target.scope === 'floor' ? floors.find((floor) => floor.param === target.floor)?.label ?? null : null
  const discardLabel = floorEditor.data?.openDiscardLabel ?? ''

  const box = (
    <>
      <div className="capa-space-row capa-space-place-row">
        <StButton
          label={screen?.fabButton.label ?? ''}
          icon="domain"
          kind={target.scope === 'fab' ? 'primary' : 'secondary'}
          help={screen?.fabButton.help}
          onClick={() => openTarget({ scope: 'fab' })}
          testId="capa-space-fab"
        />
        <div className="capa-space-grow">
          <Guarded pending={floorPending} label={meta?.floorJump ?? ''} discardLabel={discardLabel}>
            {(locked) => (
              <StSelect
                label={meta?.floorJump ?? ''}
                placeholder={meta?.floorJump}
                options={jumpOptions}
                value={floorPending ? null : currentLabel}
                disabled={locked || jumpOptions.length === 0}
                onChange={(label) => openTarget({ scope: 'floor', floor: floorParam(label) }, { discard: floorPending })}
                testId="capa-space-floor"
              />
            )}
          </Guarded>
        </div>
      </div>
      {target.scope === 'fab' && screen ? (
        <Guarded pending={floorPending} label={screen.search.label} discardLabel={discardLabel}>
          {(locked) => (
            <StSelect
              label={screen.search.label}
              placeholder={screen.search.label}
              options={names}
              value={null}
              disabled={locked || names.length === 0}
              onChange={(name) => {
                const found = targets[name]
                if (!found) return
                if (found.message) notify('info', 'SP-SEARCH', found.message)
                openTarget({ scope: 'floor', floor: found.floor }, { discard: floorPending, focus: found.focus ? { id: found.focus } : null })
              }}
              testId="capa-space-search"
            />
          )}
        </Guarded>
      ) : null}
      {meta && meta.toggles.edit.visible !== false ? (
        <StToggle
          label={meta.toggles.edit.label}
          checked={editing}
          disabled={meta.toggles.edit.lock !== null}
          help={meta.toggles.edit.lock || meta.toggles.edit.help}
          onChange={target.scope === 'fab' ? setFabEdit : setFloorEdit}
          testId="capa-space-edit"
        />
      ) : null}
      {meta ? (
        <>
          <StToggle
            label={meta.toggles.compare.label}
            checked={compare}
            disabled={meta.toggles.compare.lock !== null}
            help={meta.toggles.compare.lock ?? meta.toggles.compare.help}
            onChange={setCompare}
            testId="capa-space-compare"
          />
          <StToggle
            label={meta.toggles.arrival.label}
            checked={arrival}
            disabled={meta.toggles.arrival.lock !== null}
            help={meta.toggles.arrival.lock ?? meta.toggles.arrival.help}
            onChange={setArrival}
            testId="capa-space-arrival"
          />
        </>
      ) : null}
    </>
  )

  const card = screen?.card
  const conditions = card ? (
    <div className="capa-space-stack">
      <StRadio
        label={card.label}
        options={card.options}
        value={basis ?? card.value}
        help={card.help}
        disabledOptions={card.locked}
        onChange={(value) => setBasis(value === card.options[0] ? null : value)}
        testId="capa-space-basis"
      />
      {card.capaEmpty ? <StCaption text={card.capaEmpty.text} help={card.capaEmpty.help} /> : null}
      <div className="capa-space-row capa-space-groups">
        {card.groups.map((group) => (
          <StCheckbox
            key={group.name}
            label={group.name}
            checked={!off.includes(group.name)}
            swatch={group.fill}
            onChange={(on) => setOff(on ? off.filter((name) => name !== group.name) : [...off, group.name])}
            testId={`capa-space-group-${group.name}`}
          />
        ))}
      </div>
    </div>
  ) : null

  const panel =
    canEdit && summary.data ? (
      <UnsavedPanel
        summary={summary.data}
        reserve={editing}
        saving={busy}
        onSave={(note, savedBy) => void saveLayout(note, savedBy)}
        onDiscard={(scope) => void discard(scope)}
      />
    ) : null

  return (
    <div className="capa-space-screen" data-testid="capa-space-screen" data-scope={target.scope}>
      {props.placeControls ? (
        props.placeControls({ box, conditions })
      ) : (
        <div className="capa-space-controls" role="toolbar">
          {box}
          {conditions}
        </div>
      )}
      {picking && processRow && !processRow.disabled ? (
        <ProcessPicker
          texts={processRow.picker}
          options={processRow.options}
          labels={processRow.texts}
          selected={processRow.selected}
          onApply={(chosen) => {
            sharedProcessStore.getState().applyFromScreen(chosen, processRow.options, processRow.screen)
            setPicking(false)
          }}
          onClose={() => setPicking(false)}
        />
      ) : null}
      {panel}
      {saveError ? <StNotice kind="error" text={saveError} testId="capa-space-save-error" /> : null}
      {meta?.rebuilt ? <StNotice kind="warning" text={meta.rebuilt} /> : null}
      {target.scope === 'floor' && meta?.inactive ? (
        <StCaption icon="block" text={`${meta.inactive.mark} · ${meta.inactive.reason}`} help={meta.inactive.help} testId="capa-space-inactive" />
      ) : null}
      {drawing.isError ? (
        <div className="capa-space-island-error" role="alert">
          {refusalText(drawing.error)}
        </div>
      ) : null}
      {assets.data && call ? (
        <SpaceIsland
          key={call.key}
          islandKey={call.key}
          assets={assets.data}
          data={call.data}
          onEvent={onEvent}
          {...(props.loadModule ? { loadModule: props.loadModule } : {})}
        />
      ) : null}
      {target.scope === 'fab' && screen ? (
        <>
          {screen.exited ? <StCaption icon={screen.exited.icon} text={screen.exited.text} help={screen.exited.help} testId="capa-space-exited" /> : null}
          <FloorList
            data={screen.floorList}
            editor={floorEditor.data}
            editing={floorEditing}
            onEditing={(value) => {
              if (!value) forgetFloorDraft()
              else setFloorEditing(true)
            }}
            draft={floorDraft}
            onDraft={(draft) => {
              setFloorDraft(draft)
              setFloorConfirm(null)
            }}
            onOpen={(floor) => openTarget({ scope: 'floor', floor })}
            onSave={saveFloorStates}
            notice={floorNotice}
            confirm={floorConfirm}
            onCancelConfirm={() => setFloorConfirm(null)}
            saving={busy}
          />
        </>
      ) : null}
    </div>
  )
}
