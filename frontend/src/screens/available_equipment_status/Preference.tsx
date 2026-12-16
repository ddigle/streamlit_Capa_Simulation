// Purpose: Preference — 입력 비가동(공정 × 생산월 대수).
// 값은 설비 시나리오마다 따로다(일정 리비전이 든다). 지금 manual_downtime_tab 과 같은 꼴: 제목 줄(제목 · 곁 ⓘ 풍선 · 바로 뒤 「「시나리오」
// rN · 저장자 · 메모 · 시각」) → (잠김이면 자물쇠 표지) → 테두리 상자[저장 줄(「입력 비가동 저장」 · 「되돌리기」 · 저장자 · 변경 메모 — 라벨 없이
// 칸 안 자리 글) → 알림 칸 → 편집 표] → 저장 이력(테두리 펼침).
// 칸 고침은 편집 표 바닥(EditGrid)이 서버 편집본(결정 7 — 번호 뒤 초안)으로 보내고, 저장은 그 편집본의 보이는 칸을 그 시나리오의 새
// 리비전으로 쓴다(공식이면 바로 공식). 저장한 탭은 새 리비전으로 옮긴다(follow). 지금 보는 리비전이 그 시나리오 최신이
// 아니면 잠근다(상자는 남고 단추 · 칸이 잠김 — 적던 중에 남이 일정만 저장한 것은 빼고). 「되돌리기」 는 고친 칸이 없어도 늘 선다(지금 앱처럼 —
// preference-like-now (가), 칸 없음 갈래만 남은 초안이 있을 때). 표에 올리면 표 위 막대(칸 보이기 · 숨기기 · CSV · 찾기 · 전체 화면 —
// 지금 st.data_editor 막대, 열람 등급은 CSV 없음 — 지금 toolbar_scope)가 선다.
import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import { ApiError } from '../../api/client.ts'
import { followPair } from '../../api/equipmentScenario.ts'
import { invalidateSharedData, type Source } from '../../api/queries.ts'
import type { TableBlock } from '../../api/types.ts'
import { EditGrid, GridServerError, GridStore, OpSender, discardDraft, draftTransport, type DraftState } from '../../grid/index.ts'
import { useApp } from '../../state/app.ts'
import { Box, Expander, Help } from '../../ui/controls.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { StButton, TextInput } from '../../ui/stlike/stlike.tsx'
import { DataTable } from '../../ui/DataTable.tsx'
import { block, periodQuery, saveManual, SCREEN, send, type ViewData } from './api.ts'
import { HeadingValue, headingParts } from './controls.tsx'
import { flash as notify } from './masterTypes.ts'
import { TEXT } from './text.ts'

const P = `${SCREEN}@Preference`

type Meta = {
  /** 화면이 보는 값 — 「설비 시나리오/값 지문」. 바뀌면(다른 시나리오 · 다른 값을 든 리비전) 편집본을 다시 연다. */
  value: string
  /** 공식 설비 시나리오인가 — 저장이 되싣는다. */
  official: boolean
  help: string
  save_help: string
  revert_help: string
  locked: string | null
  /** 넣을 칸이 없는 화면(공정 없는 설비 시나리오 · 달 없음) — 표 · 저장 줄 · 이력 대신 평문 한 줄과 풍선. */
  no_cells?: { text: string; help: string } | null
}
type ManualDraft = DraftState & { value: string; dropped: string | null }
type Loaded = { store: GridStore; sender: OpSender; draftId: string }
/** 저장 줄 아래 결과 글. `stays` 는 다음에 설비 시나리오가 바뀌어도 한 번 남는다 — 그 바뀜이 이 글의 까닭이다. */
type Flash = { kind: 'success' | 'info' | 'warning' | 'error'; text: string; stays?: boolean }

export function Preference(props: { data: ViewData | undefined; source: Source; onDirty: (dirty: boolean) => void }) {
  const { data, source, onDirty } = props
  const queryClient = useQueryClient()
  const meta = block<Meta>(data, `${P}/downtime.meta`)
  const heading = block<{ items: string[] }>(data, `${P}/downtime.heading`)?.items[0] ?? ''
  const caption = block<{ items: string[] }>(data, `${P}/downtime.caption`)?.items[0] ?? null
  const history = block<TableBlock>(data, `${P}/history.table`)
  const historyLabel = block<{ items: string[] }>(data, `${P}/history.label`)?.items[0] ?? TEXT.history
  const texts = block<Record<string, string>>(data, `${SCREEN}/texts`)
  const placeholder = texts?.note_placeholder ?? ''
  const savedByPlaceholder = texts?.saved_by_placeholder ?? TEXT.savedBy
  const lockedMark = texts?.manual_locked_mark ?? ''
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  const [flash, setFlash] = useState<Flash | null>(null)
  const [savedBy, setSavedBy] = useState('')
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [opening, setOpening] = useState(0)
  const [historyOpen, setHistoryOpen] = useState(false)
  const period = source.period ? `${source.period[0]}-${source.period[1]}` : ''
  const official = meta?.official ?? false
  // 서버가 이 탭 편집본을 모두 잃은 횟수(재시작 · 수명) — 쥔 번호가 없어졌으니 저장된 값으로 새로 연다.
  const lostGen = useApp((state) => state.lostGen)

  // 편집본 열기 — 처음 · 조회기간이 바뀔 때 · 다른 값을 보게 될 때(설비 시나리오 바꿈 · 저장 뒤) · 서버가 편집본을 잃은 뒤. 같은 사람 · 탭 ·
  // 값이면 서버가 같은 번호 · 같은 초안을 준다. 연 편집본이 이미 그 값의 것이면(저장 뒤 화면 값이 뒤따라 옴) 다시 열지 않는다.
  const value = meta?.value ?? null
  const openedFor = useRef('')
  // 저장 줄 아래 알림은 그 저장의 결과다 — 다른 설비 시나리오를 열면 앞 시나리오의 글을 걷는다(제 저장이 값만 바꾼 것은 남긴다 · 시나리오가
  // 사라져 저장하지 못한 까닭은 그 뒤 공식으로 바뀔 때까지 남긴다).
  const scenario = value === null ? null : (value.split('/')[0] ?? null)
  useEffect(() => setFlash((held) => (held?.stays ? { ...held, stays: false } : null)), [scenario])
  useEffect(() => {
    const round = `${period}|${opening}|${lostGen}|`
    if (value === null || openedFor.current === round + value) return
    let alive = true
    send<ManualDraft>('POST', '/equipment/manual-downtime/draft', {}, periodQuery(source))
      .then((state) => {
        if (!alive || !state.shell) return
        const store = new GridStore(state.shell)
        store.replaceDraft(state.draft)
        const sender = new OpSender(store, draftTransport(state.draft_id), { rev: state.rev, gen: state.gen, counts: state.counts })
        openedFor.current = round + state.value
        setLoaded({ store, sender, draftId: state.draft_id })
        // 남의 저장이 버린 초안 칸 수는 알림창 · Alarm 으로만(지금 `_settle_draft` 의 popup_only — 그 자리에 고칠 입력이 없는 상태 글이라
        // 저장 줄 아래 곁 칸에는 세우지 않는다, 설계 규칙 UI-NTF-03).
        if (state.dropped) notify(state.dropped, 'warning')
      })
      .catch((error: unknown) => {
        if (alive) setFlash({ kind: 'error', text: error instanceof ApiError || error instanceof GridServerError ? (error as { message: string }).message : TEXT.failed })
      })
    return () => {
      alive = false
    }
    // 원본 글(period) · 보는 값(value)이 바뀌거나 저장 뒤(opening) · 서버가 편집본을 잃은 뒤(lostGen)에만 다시 연다.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [period, opening, lostGen, value])

  const subscribe = useMemo(() => (loaded ? loaded.sender.subscribe.bind(loaded.sender) : () => () => {}), [loaded])
  const snapshot = useMemo(() => (loaded ? loaded.sender.snapshot.bind(loaded.sender) : () => null), [loaded])
  const status = useSyncExternalStore(subscribe, snapshot)
  const dirty = Boolean(status && (status.counts.cells || status.pending))
  useEffect(() => onDirty(dirty), [dirty, onDirty])

  const save = useCallback(async () => {
    if (!loaded || busy) return
    setBusy(true)
    try {
      await loaded.sender.settled()
      const answer = await saveManual(source, {
        draft_id: loaded.draftId,
        expected_rev: loaded.sender.snapshot().rev,
        saved_by: savedBy,
        note,
        official,
      })
      setFlash({ kind: answer.saved ? 'success' : 'info', text: answer.message })
      if (answer.saved) {
        setNote('')
        // 저장은 그 시나리오의 새 일정 리비전이다(공식이면 공식 발행) — 쌍을 먼저 옮기고, 설비 저장본 · 공식 번호를 읽는 질의를 다시 받게
        // 한다.
        followPair(queryClient, answer.follow)
        void queryClient.invalidateQueries({ queryKey: ['shell'] })
        await invalidateSharedData(queryClient)
        setOpening((count) => count + 1)
      }
    } catch (error) {
      const text = error instanceof ApiError ? (error.detail ?? TEXT.failed) : TEXT.failed
      // 화면이 아직 사라진 시나리오의 값을 보이면 공식으로 바뀌는 것은 이 뒤다.
      const leaving = error instanceof ApiError && error.code === 'draft_gone' && value !== null && openedFor.current.endsWith(`|${value}`)
      setFlash({ kind: 'warning', text, stays: leaving })
      if (error instanceof ApiError && (error.code === 'conflict' || error.code === 'locked')) {
        // 남이 먼저 이 시나리오의 입력 비가동을 저장했거나(또는 공식이 바뀜) 보는 리비전이 최신이 아니게 됐다 — 잠금 · 배지가 지금
        // 목록으로 서게 다시 받는다.
        void queryClient.invalidateQueries({ queryKey: ['shell'] })
        await queryClient.invalidateQueries({ queryKey: [SCREEN] })
        setOpening((count) => count + 1)
      }
    } finally {
      setBusy(false)
    }
  }, [loaded, busy, source, savedBy, note, official, queryClient, value])

  const revert = useCallback(async () => {
    if (!loaded) return
    await loaded.sender.settled()
    try {
      const state = await discardDraft(loaded.draftId)
      loaded.store.applyPatch(state.patch ?? [])
      loaded.sender.reset(state)
      setFlash(null)
    } catch (error) {
      setFlash({ kind: 'error', text: error instanceof ApiError || error instanceof GridServerError ? error.message : TEXT.failed })
    }
  }, [loaded])

  const locked = meta?.locked ?? null
  // 열람 등급은 읽기 표(지금 화면 — 저장 줄 없이 값만). 벽은 저장 창구다.
  const editable = block<Record<string, boolean>>(data, `${SCREEN}/grades`)?.manual_downtime ?? true
  const parts = headingParts(heading)
  const noCells = meta?.no_cells ?? null
  // 잠김 표지 — 자리에는 자물쇠 한 마디, 까닭은 풍선(지금 st.caption(":material/lock: 입력 비가동 잠김", help=까닭)).
  const lockMark = locked ? (
    <p className="capa-caption eq-lock-mark" data-key="equipment_manual_downtime_locked">
      <Icon name="lock" />
      <span>{lockedMark}</span>
      <Help text={locked} />
    </p>
  ) : null
  if (noCells) {
    // 지금 화면 갈래 — 제목 · 잠금 표지 뒤 평문 한 줄이고, 남은 초안이 있으면 버릴 「되돌리기」 만 선다(점 · 칩이 말하는 칸을 이
    // 화면에서 지울 길).
    return (
      <div className="eq-preference" data-testid="equipment-preference">
        <HeadingValue title={parts.text} icon={parts.icon} value={caption} help={meta?.help ?? null} />
        {lockMark}
        <p className="capa-caption eqg-caption" data-key="equipment_manual_downtime_no_cells">
          <span>{noCells.text}</span>
          <Help text={noCells.help} />
        </p>
        {dirty && editable ? (
          <StButton icon="undo" help={meta?.revert_help} testId="equipment_manual_downtime_revert" onClick={() => void revert()}>
            {TEXT.manualRevert}
          </StButton>
        ) : null}
        {flash ? (
          <output className="eq-flash" data-kind={flash.kind}>
            {flash.text}
          </output>
        ) : null}
      </div>
    )
  }
  const table = loaded ? (
    <EditGrid store={loaded.store} sender={loaded.sender} readOnly={Boolean(locked) || !editable} label={parts.text} height={420} fitHeight keyWidth={200} valueWidth={76} editorLook={locked ? 'whole' : 'partial'} bar={{ name: 'equipment_manual_downtime', csv: editable, fullscreen: true }} />
  ) : null
  const notice = flash ? (
    <output className="eq-flash" data-kind={flash.kind}>
      {flash.text}
    </output>
  ) : null
  return (
    <div className="eq-preference" data-testid="equipment-preference">
      <HeadingValue title={parts.text} icon={parts.icon} value={caption} help={meta?.help ?? null} />
      {lockMark}
      {editable ? (
        // 지금 폼이 두르던 테두리 상자 — 저장 줄 · 알림 칸 · 표가 한 상자다(st.container(border=True)).
        <Box className="eq-pref-box" dataKey="equipment_manual_downtime_box">
          <div className="eq-pref-row" data-key="equipment_manual_downtime_save_row">
            <StButton kind="primary" icon="save" help={locked ?? meta?.save_help} disabled={!loaded || busy || Boolean(locked)} testId="equipment_manual_downtime_save" onClick={() => void save()}>
              {TEXT.manualSave}
            </StButton>
            {/* 고친 칸이 없어도 늘 선다(지금 앱 — 누르면 빈 초안을 버리는 일 · 알림 없음). */}
            <StButton icon="undo" help={meta?.revert_help} testId="equipment_manual_downtime_revert" onClick={() => void revert()}>
              {TEXT.manualRevert}
            </StButton>
            <span className="eq-pref-field" data-testid="equipment_manual_downtime_saved_by">
              <TextInput label={TEXT.savedBy} labelHidden placeholder={savedByPlaceholder} value={savedBy} onChange={setSavedBy} disabled={Boolean(locked)} />
            </span>
            <span className="eq-pref-field" data-testid="equipment_manual_downtime_note">
              <TextInput label={TEXT.note} labelHidden placeholder={placeholder} value={note} onChange={setNote} disabled={Boolean(locked)} />
            </span>
          </div>
          {notice}
          {table}
        </Box>
      ) : (
        <>
          {notice}
          {table}
        </>
      )}
      <Expander
        label={historyLabel}
        icon="history"
        open={historyOpen}
        onToggle={setHistoryOpen}
        dataKey="equipment_manual_downtime_history"
      >
        {history && history.rows.length ? (
          <DataTable screen={SCREEN} name="manual_history" table={history} label={historyLabel} />
        ) : (
          <p className="capa-caption">{TEXT.noHistory}</p>
        )}
      </Expander>
    </div>
  )
}
