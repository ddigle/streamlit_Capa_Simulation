// Purpose: Preference — 입력 비가동(공정 × 생산월 대수).
// 지금 manual_downtime_tab 과 같은 꼴: 제목 줄(제목 · 공용 버전 줄 · 풍선) → 저장 줄
// (저장자 · 메모 · 「입력 비가동 저장」 · 「되돌리기」) → 편집 표 → 저장 이력(펼침). 칸 고침은 편집 표 바닥(EditGrid)이 서버
// 편집본(결정 7 — 번호 뒤 초안)으로 보내고, 저장은 그 편집본의 보이는 칸을 버전 대조로 쓴다. 가정 설비 시나리오면 잠근다.
import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useState, useSyncExternalStore } from 'react'
import { ApiError } from '../../api/client.ts'
import type { Source } from '../../api/queries.ts'
import type { TableBlock } from '../../api/types.ts'
import { EditGrid, GridServerError, GridStore, OpSender, discardDraft, draftTransport, type DraftState } from '../../grid/index.ts'
import { Help } from '../../ui/controls.tsx'
import { DataTable } from '../../ui/DataTable.tsx'
import { block, periodQuery, saveManual, SCREEN, send, type ViewData } from './api.ts'
import { HeadingValue, headingParts } from './controls.tsx'
import { TEXT } from './text.ts'

const P = `${SCREEN}@Preference`

type Meta = {
  version: number
  help: string
  save_help: string
  revert_help: string
  locked: string | null
  /** 넣을 칸이 없는 화면(공정 없는 설비 시나리오 · 달 없음) — 표 · 저장 줄 · 이력 대신 평문 한 줄과 풍선. */
  no_cells?: { text: string; help: string } | null
}
type ManualDraft = DraftState & { version: number; dropped: string | null }
type Loaded = { store: GridStore; sender: OpSender; draftId: string; version: number }
type Flash = { kind: 'success' | 'info' | 'warning' | 'error'; text: string }

export function Preference(props: { data: ViewData | undefined; source: Source; onDirty: (dirty: boolean) => void }) {
  const { data, source, onDirty } = props
  const queryClient = useQueryClient()
  const meta = block<Meta>(data, `${P}/downtime.meta`)
  const heading = block<{ items: string[] }>(data, `${P}/downtime.heading`)?.items[0] ?? ''
  const caption = block<{ items: string[] }>(data, `${P}/downtime.caption`)?.items[0] ?? null
  const history = block<TableBlock>(data, `${P}/history.table`)
  const historyLabel = block<{ items: string[] }>(data, `${P}/history.label`)?.items[0] ?? TEXT.history
  const placeholder = block<Record<string, string>>(data, `${SCREEN}/texts`)?.note_placeholder ?? ''
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  const [flash, setFlash] = useState<Flash | null>(null)
  const [savedBy, setSavedBy] = useState('')
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [opening, setOpening] = useState(0)
  const period = source.period ? `${source.period[0]}-${source.period[1]}` : ''

  // 편집본 열기 — 처음 · 조회기간이 바뀔 때 · 저장 뒤(새 버전). 같은 사람 · 탭이면 서버가 같은 번호 · 같은 초안을 준다.
  useEffect(() => {
    let alive = true
    send<ManualDraft>('POST', '/equipment/manual-downtime/draft', {}, periodQuery(source))
      .then((state) => {
        if (!alive || !state.shell) return
        const store = new GridStore(state.shell)
        store.replaceDraft(state.draft)
        const sender = new OpSender(store, draftTransport(state.draft_id), { rev: state.rev, gen: state.gen, counts: state.counts })
        setLoaded({ store, sender, draftId: state.draft_id, version: state.version })
        if (state.dropped) setFlash({ kind: 'warning', text: state.dropped })
      })
      .catch((error: unknown) => {
        if (alive) setFlash({ kind: 'error', text: error instanceof ApiError || error instanceof GridServerError ? (error as { message: string }).message : TEXT.failed })
      })
    return () => {
      alive = false
    }
    // 원본 글(period)이 바뀌거나 저장 뒤(opening)에만 다시 연다.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [period, opening])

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
      })
      setFlash({ kind: answer.saved ? 'success' : 'info', text: answer.message })
      if (answer.saved) {
        setNote('')
        await queryClient.invalidateQueries({ queryKey: [SCREEN] })
        setOpening((value) => value + 1)
      }
    } catch (error) {
      const text = error instanceof ApiError ? (error.detail ?? TEXT.failed) : TEXT.failed
      setFlash({ kind: 'warning', text })
      if (error instanceof ApiError && error.code === 'conflict') {
        await queryClient.invalidateQueries({ queryKey: [SCREEN] })
        setOpening((value) => value + 1)
      }
    } finally {
      setBusy(false)
    }
  }, [loaded, busy, source, savedBy, note, queryClient])

  const revert = useCallback(async () => {
    if (!loaded) return
    await loaded.sender.settled()
    try {
      const state = await discardDraft(loaded.draftId)
      loaded.store.applyPatch(state.patch ?? [])
      loaded.sender.reset(state)
      setFlash(null)
    } catch (error) {
      setFlash({ kind: 'error', text: error instanceof GridServerError ? error.message : TEXT.failed })
    }
  }, [loaded])

  const locked = meta?.locked ?? null
  // 열람 등급은 읽기 표(지금 화면 — 저장 줄 없이 값만). 벽은 저장 창구다.
  const editable = block<Record<string, boolean>>(data, `${SCREEN}/grades`)?.manual_downtime ?? true
  const parts = headingParts(heading)
  const noCells = meta?.no_cells ?? null
  if (noCells) {
    // 지금 화면 갈래 — 제목 · 잠금 표지 뒤 평문 한 줄이고, 남은 초안이 있으면 버릴 「되돌리기」 만 선다(점 · 칩이 말하는 칸을 이
    // 화면에서 지울 길).
    return (
      <div className="eq-preference" data-testid="equipment-preference">
        <HeadingValue title={parts.text} icon={parts.icon} value={caption} help={meta?.help ?? null} />
        {locked ? (
          <p className="capa-caption" title={locked}>
            {locked}
          </p>
        ) : null}
        <p className="capa-caption eqg-caption" data-key="equipment_manual_downtime_no_cells">
          <span>{noCells.text}</span>
          <Help text={noCells.help} />
        </p>
        {dirty && editable ? (
          <button type="button" className="capa-button" title={meta?.revert_help} onClick={() => void revert()} data-testid="equipment_manual_downtime_revert">
            {TEXT.manualRevert}
          </button>
        ) : null}
        {flash ? (
          <output className="eq-flash" data-kind={flash.kind}>
            {flash.text}
          </output>
        ) : null}
      </div>
    )
  }
  return (
    <div className="eq-preference" data-testid="equipment-preference">
      <HeadingValue title={parts.text} icon={parts.icon} value={caption} help={meta?.help ?? null} />
      {!editable ? null : locked ? (
        <p className="capa-caption" title={locked}>
          {locked}
        </p>
      ) : (
        <div className="eq-save-row" data-key="equipment_manual_downtime_save_row">
          <label className="eq-input">
            <span className="eq-field-label">{TEXT.savedBy}</span>
            <input value={savedBy} onChange={(event) => setSavedBy(event.currentTarget.value)} data-testid="equipment_manual_downtime_saved_by" />
          </label>
          <label className="eq-input eq-input-wide">
            <span className="eq-field-label">{TEXT.note}</span>
            <input
              value={note}
              placeholder={placeholder}
              onChange={(event) => setNote(event.currentTarget.value)}
              data-testid="equipment_manual_downtime_note"
            />
          </label>
          <button
            type="button"
            className="capa-button capa-button-primary"
            title={meta?.save_help}
            disabled={!loaded || busy}
            onClick={() => void save()}
            data-testid="equipment_manual_downtime_save"
          >
            {TEXT.manualSave}
          </button>
          {dirty ? (
            <button type="button" className="capa-button" title={meta?.revert_help} onClick={() => void revert()} data-testid="equipment_manual_downtime_revert">
              {TEXT.manualRevert}
            </button>
          ) : null}
        </div>
      )}
      {flash ? (
        <output className="eq-flash" data-kind={flash.kind}>
          {flash.text}
        </output>
      ) : null}
      {loaded ? (
        <EditGrid store={loaded.store} sender={loaded.sender} readOnly={Boolean(locked) || !editable} label={parts.text} height={420} keyWidth={200} valueWidth={76} editorLook={locked ? 'whole' : 'partial'} />
      ) : null}
      <details className="eq-history" data-key="equipment_manual_downtime_history">
        <summary>{historyLabel}</summary>
        {history && history.rows.length ? (
          <DataTable screen={SCREEN} name="manual_history" table={history} label={historyLabel} />
        ) : (
          <p className="capa-caption">{TEXT.noHistory}</p>
        )}
      </details>
    </div>
  )
}
