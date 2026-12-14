// Purpose: 기준 정보 — 지금 앱 app_pages/reference_data.py 와 같은 꼴.
// 종류 단추 한 줄(편집 표 아홉 + 「STEP 구성」 · 적용 전 편집이 있는
// 종류 옆 주황 점) → 작업 줄(「변경사항 적용」 · 「Excel 붙여넣기」 · 「편집 취소」 · 고칠 칸) → 표지(거름 밖 · 큰 표 · 측정률 빈 기간)
// → 편집 표(바닥 EditGrid — 서버 편집본 · 표 도구 막대 · UPEH 월 칸 머리 풍선) → 상태 줄 편집 범위. 넓은 창에서는 표 도구 막대가 작업 줄
// 오른쪽에 함께 선다(지금 edit_grid.one_line_style — 작업 줄 뒤에 표지 · 알림이 서면 풀린다). 「STEP 구성」 은 요약 표와 「STEP 추가·삭제」 팝업. 사이드바에는
// 조회 조건 「공정」 칸(공용 공정 — 누르면 고르는 판)과 「표 조건」 카드(공정 밖 거름)를 둔다. 글 · 판정은 서버 값 그대로다(결정 4).
import { Activity, useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore, type CSSProperties } from 'react'
import type { Source } from '../../api/queries.ts'
import type { AlertNote, Conditions, TableBlock } from '../../api/types.ts'
import { EditGrid } from '../../grid/view/EditGrid.tsx'
import { HideColumnsButton, useHiddenColumns } from '../../grid/view/HideColumns.tsx'
import { GridServerError, postScreen } from '../../grid/model/server.ts'
import { discardDraft } from '../../grid/model/server.ts'
import { SidebarCard } from '../../shell/slots.tsx'
import { alertsStore } from '../../state/alerts.ts'
import { appStore, useApp } from '../../state/app.ts'
import { draftStore } from '../../state/draftSource.ts'
import { readScreenValue, useScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { appliedProcesses, sharedProcess, useSharedProcess } from '../../state/sharedProcess.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { Help as TipHelp, TipBubble, useTip } from '../../ui/Tip.tsx'
import { useOneLine } from '../../ui/oneLine.ts'
import { newMonthColumns } from '../../ui/newColumns.ts'
import { staleMark, useReadingNote } from '../../ui/stale.ts'
import { applyReferenceGrid, errorText, SCREEN, useReferenceView, type ReferenceDraft, type ReferenceView, type TableInfo } from './api.ts'
import { editMarkMoved, GridBook, type EditMark, type LoadedGrid } from './grids.ts'
import { MultiPick, ProcessDialog } from './pickers.tsx'
import { PasteDialog } from './PasteDialog.tsx'
import { StepDialog } from './StepDialog.tsx'
import './reference.css'
import { StateBox } from '../../ui/StateBox.tsx'

const TITLE = '기준 정보'
const STEP = 'STEP'
const DEFAULT_DATASET = 'RQ_UPEH'
const PROCESS_FIELD = 'sidebar_process_field'
const KEY_SEPARATOR = '\u001f'
const DUPLICATE_SEPARATOR = '\u001e'
// 표 도구 막대 칸 폭 저장 열쇠의 호스트(지금 reference_grid_keys.GRID_HOST).
const GRID_HOST = 'reference_grid'
// 편집 표 상자 높이(재기 전 첫 값 — fitHeight) · 상태 그릇(빈 · 읽는 중 · 못 그림)이 지키는 그 자리 높이.
const GRID_BOX_HEIGHT = 520
// 작업 칸과 그리드 칸 사이(.capa-reference 의 gap).
const ONE_LINE_GAP = 12

type Notice = { kind: 'error' | 'warning'; text: string } | null

function block<T>(data: ReferenceView | undefined, name: string): T | undefined {
  return data?.blocks[`${SCREEN}/${name}`] as T | undefined
}

function fill(text: string | undefined, values: Record<string, string | number>): string {
  let out = text ?? ''
  for (const [name, value] of Object.entries(values)) {
    out = out.replace(`{${name}}`, typeof value === 'number' ? value.toLocaleString('en-US') : value)
    out = out.replace(`{${name}:,}`, typeof value === 'number' ? value.toLocaleString('en-US') : value)
  }
  return out
}

/** 업무 키(분류 칸 원값을 \x1f 로 이음 · 같은 키 둘째부터 \x1e<n>) → 분류 칸 원값. */
function keyParts(key: string): string[] {
  return (key.split(DUPLICATE_SEPARATOR, 1)[0] ?? '').split(KEY_SEPARATOR)
}

function useBook(book: GridBook): number {
  return useSyncExternalStore(book.subscribe, book.version)
}

/** 보일 줄 — 공용 공정(이 표에 있는 것) · 「표 조건」 카드 고른 값으로 거른 원본 줄. 거름이 없으면 null. */
function visibleRowsOf(grid: LoadedGrid, table: TableInfo, process: readonly string[], card: Record<string, string[]>): Int32Array | null {
  const picks: [number, Set<string>][] = []
  if (process.length && table.dims[0] === '공정') picks.push([0, new Set(process)])
  table.dims.forEach((column, position) => {
    const chosen = card[column]
    if (chosen && chosen.length) picks.push([position, new Set(chosen)])
  })
  if (!picks.length) return null
  const keys = grid.store.shell.keys
  const out: number[] = []
  for (let r = 0; r < keys.length; r += 1) {
    const parts = keyParts(keys[r] ?? '')
    if (picks.every(([position, set]) => set.has(parts[position] ?? ''))) out.push(r)
  }
  return Int32Array.from(out)
}

/** 공용 공정 거름에 가려 안 보이는 공정 가운데 초안이 있는 수(지금 reference_grid.outside_count). */
function outsideCount(grid: LoadedGrid, process: readonly string[]): number {
  if (!process.length) return 0
  const shown = new Set(process)
  const drafted = new Set<string>()
  const store = grid.store
  for (let r = 0; r < store.rows; r += 1) {
    const name = keyParts(store.rowKey(r))[0] ?? ''
    if (shown.has(name) || drafted.has(name)) continue
    for (let vc = 0; vc < store.valueCount; vc += 1) {
      if (store.isDirty(r, vc)) {
        drafted.add(name)
        break
      }
    }
  }
  return drafted.size
}

export default function ReferenceData() {
  const revision = useApp((state) => state.revision)
  const period = useApp((state) => state.period)
  const resolved = useApp((state) => state.resolved)
  const source: Source = useMemo(() => ({ revision, period }), [revision, period])
  const [dataset, setDataset] = useScreenValue<string>(SCREEN, 'dataset', DEFAULT_DATASET)
  const [epoch, setEpoch] = useState(0)
  const shared = useSharedProcess((state) => state.selected)
  const origin = useSharedProcess((state) => state.origin)
  const view = useReferenceView(source, dataset, dataset === STEP ? [] : shared, origin, epoch, resolved)
  const data = view.data
  // 종류를 바꾼 직후 받는 동안은 앞 종류 값이 남아 있다(placeholderData) — 표 정의는 그 종류의 것만 쓴다(앞에 받았으면 그것).
  const fresh = data?.table && data.table.name === dataset ? data.table : null
  const [book] = useState(() => new GridBook())
  const editsGen = useApp((state) => state.editsGen)
  // 시나리오 편집본만 버리거나 저장으로 비운 횟수(버리고 불러오기 · 되돌리기 · 새 리비전 저장 · 편집본을 버린 등록) — 설비 편집 세대와 따로 든다.
  const bookGen = useApp((state) => state.bookGen)
  // 불러오기 횟수 — 같은 리비전 · 같은 조회기간으로 다시 불러와도 열린 표를 새로 연다(서버가 다시 서면 표가 쥔 편집본 번호를 모른다).
  const loads = useApp((state) => state.loads)
  // 다른 화면(생산 계획)의 적용이 이 탭 편집본을 바꾼 횟수 — 열린 편집 표를 다시 연다(서버가 양식이 바뀐 표의 초안만 버리고 알린다 —
  // 지금 _grid_survivors). 제 쓰기(적용 · 붙여넣기 · STEP)로 바뀐 것은 세지 않는다.
  const [otherGen, setOtherGen] = useState(0)
  const knownMark = useRef<EditMark | null>(null)
  const ownWrite = useRef(false)
  book.follow(source, `${editsGen}.${bookGen}.${loads}.${otherGen}`)
  useBook(book)
  const [notice, setNotice] = useState<Notice>(null)
  const [pasteOpen, setPasteOpen] = useState(false)
  const [stepOpen, setStepOpen] = useState(false)
  const [processOpen, setProcessOpen] = useState(false)
  const kinds = block<{ items: [string, string][] }>(data, 'kinds')?.items ?? []
  const pending = book.pending()
  // 표마다 마지막으로 받은 표 정의 — 숨긴 표의 그리드도 같은 꼴로 살아 있게(부품 나무가 바뀌면 다시 세워진다).
  if (fresh) book.remember(fresh)
  const table = dataset === STEP ? null : (fresh ?? book.info(dataset))
  const stepData = dataset === STEP && !view.isPlaceholderData ? data?.step ?? null : null

  // 조회 조건 줄(「✓ 적용 · …」 · 공정 칸)과 상태 알림을 껍데기에 알린다.
  useEffect(() => {
    if (!data) return
    const conditions = block<Conditions>(data, 'conditions')
    if (conditions) appStore.getState().noteConditions(SCREEN, conditions)
    const notes = block<{ items: AlertNote[] }>(data, 'alerts')?.items ?? []
    alertsStore.getState().ingest(notes, { title: TITLE, href: SCREEN })
  }, [data])

  // 편집본 내용 토큰이 제 쓰기 없이 바뀌었으면 다른 화면의 적용이고, 공용 표시순서 지문이 바뀌었으면 줄 차례가 바뀐 것이다 — 둘 다
  // 열린 편집 표를 다시 연다(차례만 바뀐 표는 서버가 새 차례로 세우고 초안을 제 업무 키 줄에 남긴다 · 알리지 않음).
  const token = view.isPlaceholderData ? null : (data?.edit?.content_token ?? null)
  const order = view.isPlaceholderData ? null : (data?.edit?.order_digest ?? '')
  useEffect(() => {
    if (token === null || order === null) return
    const next = { token, order }
    // oxlint-disable-next-line react/set-state-in-effect
    if (editMarkMoved(knownMark.current, next, ownWrite.current)) setOtherGen((value) => value + 1)
    knownMark.current = next
    ownWrite.current = false
  }, [token, order])

  // 다른 화면(생산 계획)이 적용을 되돌려 편집본이 리비전과 같아지면 표지가 「-」 가 되고(판은 오름) 화면 값 질의는 낡혀지지 않는다 — 표지
  // 「-」 는 저장 · 버리기로 편집본이 사라진 때와 같다(draftSource keepsEditQuery). 화면이 다시 보일 때(살려 둔 화면은 effect 가 다시 돈다)
  // 받은 화면 값이 아직 적용한 편집을 든 편집본이면 다시 받는다 — 내용 토큰이 바뀐 것을 보고 열린 편집 표를 다시 연다(otherGen).
  const editHeld = !view.isPlaceholderData && (data?.edit?.changed.length ?? 0) > 0
  const { refetch: refetchView } = view
  useEffect(() => {
    if (editHeld && draftStore.getState().mark === null) void refetchView()
  }, [editHeld, refetchView])

  // 고른 표를 연다(이미 열렸으면 그것) — 서버 편집본 번호 뒤 초안 · 이력은 서버가 든다.
  const isTable = dataset !== STEP
  useEffect(() => {
    if (!resolved || !isTable || !table) return
    void book.ensure(dataset, source, SHELL_TEXT.failed, (notes) => alertsStore.getState().ingest(notes, { title: TITLE, href: SCREEN }))
    // 편집본을 버렸거나(editsGen · bookGen) 다시 불러왔거나(loads) 다른 화면 적용으로 책을 비웠으면(otherGen) 고른 표를 다시 연다.
    // oxlint-disable-next-line react/exhaustive-effect-dependencies -- 네 세대는 book.follow 가 책을 비운 표지다.
  }, [book, dataset, source, resolved, isTable, table, editsGen, bookGen, loads, otherGen])

  // 조회 조건 「공정」 칸 — 바깥 틀의 값 칸을 누르면 이 화면이 고르는 판을 연다(공용 공정 판은 바깥 틀 몫 — 그 전까지).
  useEffect(() => {
    if (!isTable) return
    const onClick = (event: MouseEvent) => {
      const target = event.target instanceof Element ? event.target.closest(`[data-key="${PROCESS_FIELD}"]`) : null
      if (target) setProcessOpen(true)
    }
    document.addEventListener('click', onClick)
    return () => document.removeEventListener('click', onClick)
  }, [isTable])

  // 종류를 바꾸면 그 자리 알림(오류 · 경고)을 걷는다 — 지금 화면도 다른 종류의 작업 줄 칸에 앞 표의 알림이 남지 않는다.
  const pick = useCallback(
    (next: string) => {
      setNotice(null)
      setDataset(next)
    },
    [setDataset],
  )

  const grid = isTable ? book.get(dataset) : undefined
  const loadError = isTable ? book.error(dataset) : undefined
  // 다시 읽는 동안(조회기간 · 리비전을 바꿔 그리드를 다시 열거나 화면 값을 다시 받는 동안) 작업 줄 · 그리드를 0.3초 뒤 흐린다 — 지금 앱은
  // 종류 단추 줄을 새로 그린 뒤 표 계산 동안 작업 줄 · 표 · 상태 줄이 낡음으로 흐린 채 같은 자리에 선다(ui/stale.ts).
  const heldShown = isTable && !grid && book.isHeld(dataset)
  const reading = staleMark(view, { isFetching: heldShown, data: heldShown || undefined })
  // 사이드바 「공정」 칸도 — 지금 앱은 표 계산 뒤에 그 칸을 그려 회차 동안 흐린다(ui/stale.ts 「다시 읽는 중」).
  useReadingNote(SCREEN, reading, 'dim')
  const processOptions = useMemo(() => (table?.process ?? []).map((option) => String(option.value)), [table])
  const process = useMemo(() => appliedProcesses(shared, processOptions), [shared, processOptions])
  // 바깥 틀 표지(머리 공정 칩 · 탭 깔때기)가 읽는 이 화면 선택지 — 표 정의가 선 때 적는다(지금 note_drawn).
  useEffect(() => {
    if (isTable && processOptions.length) sharedProcess.getState().noteDrawn(TITLE, 'multi', processOptions)
  }, [isTable, processOptions])

  const ingest = useCallback((notes: readonly AlertNote[] | undefined) => {
    if (notes?.length) alertsStore.getState().ingest(notes, { title: TITLE, href: SCREEN })
  }, [])

  const changed = useCallback(() => {
    ownWrite.current = true
    setEpoch((value) => value + 1)
  }, [])

  const apply = useCallback(async () => {
    if (!grid) return
    await grid.sender.settled()
    const now = grid.sender.snapshot()
    if (now.state === 'refused' || !now.counts.cells) return
    try {
      const state = await applyReferenceGrid(grid.draftId, now.rev)
      if (!state.applied_now) {
        // 다른 화면의 적용이 이 표 양식을 바꿔 서버가 초안을 버리고 새 양식으로 다시 지었다 — 그 표를 갈아 끼우고 알린다.
        if (state.notes?.length) {
          book.applied(grid.table, state)
          ingest(state.notes)
        }
        return
      }
      book.applied(grid.table, state)
      setNotice(null)
      ingest(state.notes)
      changed()
    } catch (error) {
      setNotice({ kind: 'error', text: errorText(error, SHELL_TEXT.failed) })
    }
  }, [grid, book, ingest, changed])

  // 적용 되돌리기(grid-09 apply-undo (가)) — 그 표 바로 앞 적용을 서버가 앞 값으로 다시 적용한다(알림창 한 줄). 거절이면 false.
  const undoApply = useCallback(
    async (item: LoadedGrid): Promise<boolean> => {
      await item.sender.settled()
      try {
        const state = await postScreen<ReferenceDraft>(`/reference-data/grids/${item.draftId}/undo-apply`, {})
        book.applied(item.table, state)
        setNotice(null)
        ingest(state.notes)
        changed()
        return true
      } catch (error) {
        if (error instanceof GridServerError && error.code === 'nothing') return false
        setNotice({ kind: 'error', text: errorText(error, SHELL_TEXT.failed) })
        return true
      }
    },
    [book, ingest, changed],
  )

  const discard = useCallback(async () => {
    if (!grid) return
    await grid.sender.settled()
    try {
      const state = await discardDraft(grid.draftId)
      grid.store.applyPatch(state.patch ?? [])
      grid.store.replaceDraft(state.draft)
      grid.sender.reset(state)
      setNotice(null)
    } catch (error) {
      setNotice({ kind: 'error', text: errorText(error, SHELL_TEXT.failed) })
    }
  }, [grid])

  const counts = grid ? grid.sender.snapshot().counts : null
  const error = block<{ code: string; mark: string | null; next: string | null; line: string | null }>(data, 'error')
  const ratioEmpty = block<{ items: string[]; help: string }>(data, `${dataset}.ratio_empty`)
  const steps = block<TableBlock>(data, 'steps.summary')
  const stepsEmpty = block<{ items: string[]; help: string }>(data, 'steps.empty')
  const routes = block<{ items: { id: string; text: string; variants: number }[] }>(data, 'steps.routes')?.items ?? []
  // 작업 줄이 작업 칸의 끝 칸일 때만 한 줄(표지 · 알림이 그 뒤에 서면 풀린다 — 지금 one_line_style 의 :last-child).
  const cells = counts?.cells ?? 0
  const lastIsRow = Boolean(table) && !notice && !(isTable && loadError) && !(grid && cells && outsideCount(grid, process)) && !table?.cap.over
  const [actionRow, oneLine] = useOneLine(table?.oneLine, isTable && lastIsRow, ONE_LINE_GAP)

  return (
    <div className="capa-reference" data-testid="reference-data">
      <h1 className="capa-sr-only">{block<{ items: string[] }>(data, 'title')?.items[0] ?? TITLE}</h1>
      <div className="capa-segments" role="radiogroup" aria-label="기준 정보 종류" data-key="reference_dataset">
        {kinds.map(([name, label]) => (
          <button
            key={name}
            type="button"
            // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
            role="radio"
            aria-checked={dataset === name}
            className="capa-segment"
            data-active={dataset === name || undefined}
            data-pending={pending.has(name) || undefined}
            data-value={name}
            onClick={() => pick(name)}
          >
            {label}
            {pending.has(name) ? <span className="capa-segment-dot" aria-hidden="true" /> : null}
          </button>
        ))}
      </div>
      {view.isError ? (
        <div className="capa-data-error" role="alert">
          {errorText(view.error, SHELL_TEXT.failed)}
        </div>
      ) : null}
      {error?.mark ? (
        // 자리에는 마크만 — 글은 ST-20 알림(알림창 · Alarm)으로만 간다(지금 data_error_mark). 편집 표 자리면 상태 그릇의 못 그림 상태로
        // 그 표 상자 높이 안에 선다(STEP 구성 · 화면 멈춤은 높이를 주지 않음 — 지금 꼴).
        <StateBox state="error" height={isTable ? GRID_BOX_HEIGHT : undefined} mark={{ code: error.code, text: error.mark, next: error.next }} />
      ) : null}
      {error?.line ? <p className="capa-empty-line">{error.line}</p> : null}
      {isTable && table && !error ? (
        <TableArea
          key={dataset}
          stale={reading}
          table={table}
          grid={grid}
          loadError={loadError}
          counts={counts}
          notice={notice}
          process={process}
          ratioEmpty={ratioEmpty}
          onApply={apply}
          onDiscard={discard}
          onPaste={() => setPasteOpen(true)}
          actionRow={actionRow}
        />
      ) : null}
      {isTable && table && !error && !grid && !heldShown && !loadError ? (
        // 처음 읽기 — 편집 표 자리 높이의 빈 자리(상태 그릇 — 스피너 없음).
        <StateBox state="loading" height={GRID_BOX_HEIGHT} dataKey="reference_grid_state" />
      ) : null}
      {/* 표를 바꿔도 앞 표의 그리드는 살려 둔다(보기 상태 · 스크롤이 표마다 남는다). */}
      {!error
        ? book.all().map((item) => (
            <Activity key={`${item.table}:${item.mount}`} mode={isTable && item.table === dataset ? 'visible' : 'hidden'}>
              <GridHost
                item={item}
                table={book.info(item.table)}
                shared={shared}
                oneLine={item.table === dataset ? oneLine : undefined}
                stale={item.table === dataset ? reading : undefined}
                held={book.stale(item)}
                period={period}
                onUndoApply={undoApply}
              />
            </Activity>
          ))
        : null}
      {!isTable && !error && stepData ? (
        <div className="capa-reference-steps" data-key="reference_view" data-stale={staleMark(view)}>
          {stepsEmpty ? (
            <p className="capa-caption capa-caption-help">
              {stepsEmpty.items[0]}
              <CaptionHelp text={stepsEmpty.help} />
            </p>
          ) : (
            <div className="capa-action-row">
              <button type="button" className="capa-button capa-button-primary" data-key="open_capacity_step_dialog" onClick={() => setStepOpen(true)}>
                <Icon name="edit_road" />
                {stepData.texts.open}
              </button>
            </div>
          )}
          {steps ? <DataTable screen={SCREEN} name="capacity_step_summary" table={steps} label={stepData.texts.title ?? ''} /> : null}
        </div>
      ) : null}
      {isTable && table ? <TableConditions table={table} /> : null}
      {pasteOpen && table ? (
        <PasteDialog
          table={table}
          source={source}
          pendingCells={counts?.cells ?? 0}
          editId={data?.edit?.edit_id ?? null}
          onClose={() => setPasteOpen(false)}
          onDone={(notes) => {
            setPasteOpen(false)
            book.drop(table.name)
            ingest(notes)
            changed()
          }}
        />
      ) : null}
      {stepOpen && !isTable && stepData ? (
        <StepDialog
          texts={stepData.texts}
          routes={routes}
          source={source}
          dropped={['RQ_UPEH', 'RQ_LOT_RATIO', 'RQ_WF_RATIO']
            .map((name) => ({ name, cells: book.counts(name)?.cells ?? 0, label: kinds.find(([id]) => id === name)?.[1] ?? name }))
            .filter((item) => item.cells > 0)}
          onClose={() => setStepOpen(false)}
          onDone={(reply) => {
            setStepOpen(false)
            for (const name of reply.dropped ?? []) book.drop(name)
            for (const name of ['RQ_UPEH', 'RQ_LOT_RATIO', 'RQ_WF_RATIO']) book.drop(name)
            ingest(reply.notes)
            changed()
          }}
        />
      ) : null}
      {processOpen && isTable && table?.process ? (
        <ProcessDialog
          options={table.process}
          selected={process}
          onClose={() => setProcessOpen(false)}
          onApply={(values) => {
            // 지금 shared_process.apply_from_screen 규칙 — 이 화면에 없는 공용 값은 남기고, 이 화면 공정을 모두 켜면 이 화면 몫은 전체.
            const options = table.process ?? []
            sharedProcess.getState().applyFromScreen(
              values,
              options.map((option) => String(option.value)),
              TITLE,
              Object.fromEntries(options.map((option) => [String(option.value), option.text])),
            )
            setProcessOpen(false)
          }}
        />
      ) : null}
    </div>
  )
}


/** 작업 줄 단추 — 풍선(help=)은 브라우저 title 이 아니라 공용 풍선(지금 st.button(help=) 의 Streamlit 풍선 — 마우스 1초 · 초점 0.8초 · Esc 닫힘). */
/** 캡션 끝 ⓘ — 지금 st.caption(help=) 의 Streamlit 풍선(마크다운 · 마우스 1초 · 초점 0.8초)을 공용 풍선 부품으로(title 풍선 대신). */
function CaptionHelp(props: { text: string | null | undefined }) {
  return <TipHelp text={props.text} />
}

export function TipButton(props: {
  className: string
  dataKey: string
  help: string | null | undefined
  onClick: () => void
  disabled?: boolean | undefined
  icon: string
  label: string | undefined
}) {
  const tip = useTip('center')
  return (
    <>
      <button
        type="button"
        className={props.className}
        data-key={props.dataKey}
        aria-describedby={props.help ? tip.id : undefined}
        onClick={props.onClick}
        disabled={props.disabled}
        {...(props.help ? tip.handlers : {})}
      >
        <Icon name={props.icon} />
        {props.label}
      </button>
      {props.help ? <TipBubble tip={tip} text={props.help} /> : null}
    </>
  )
}

function TableArea(props: {
  stale: 'true' | undefined
  table: TableInfo
  grid: LoadedGrid | undefined
  loadError: string | undefined
  counts: { cells: number; errors: number } | null
  notice: Notice
  process: readonly string[]
  ratioEmpty: { items: string[]; help: string } | undefined
  onApply: () => void
  onDiscard: () => void
  onPaste: () => void
  actionRow: (node: HTMLElement | null) => void
}) {
  const { table, grid, counts, notice, actionRow } = props
  const texts = table.texts
  const pendingCells = counts?.cells ?? 0
  // 열 숨김 — 작업 줄 「열 n개 숨김」 과 편집 표(GridHost)가 같은 기억(이 브라우저 · 표마다 — grid-21).
  const columns = useHiddenColumns(GRID_HOST, grid?.store ?? null)
  const outside = grid && pendingCells ? outsideCount(grid, props.process) : 0
  return (
    <div className="capa-reference-actions" data-key="reference_actions" data-stale={props.stale} aria-busy={props.stale ? true : undefined}>
      {props.ratioEmpty ? (
        <p className="capa-caption capa-caption-help">
          {props.ratioEmpty.items[0]}
          <CaptionHelp text={props.ratioEmpty.help} />
        </p>
      ) : null}
      <div ref={actionRow} className="capa-action-row" data-key="reference_action_row">
        <TipButton
          className="capa-button capa-button-primary"
          dataKey={`${table.editorKey}_apply`}
          help={texts.applyHelp}
          onClick={props.onApply}
          disabled={!grid}
          icon="check"
          label={texts.apply}
        />
        <button type="button" className="capa-button" data-key={`${table.editorKey}_open_paste`} onClick={props.onPaste}>
          <Icon name="content_paste" />
          {texts.paste}
        </button>
        {grid ? <HideColumnsButton store={grid.store} texts={grid.store.shell.texts ?? null} columns={columns} dataKey={`${table.editorKey}_hide_cols`} /> : null}
        {pendingCells ? (
          /* 편집 취소 아이콘은 지금 edit_grid.DISCARD_ICON(delete_sweep) — 생산 계획 편집 취소와 같은 표지. */
          <TipButton
            className="capa-button"
            dataKey={`${table.editorKey}_discard`}
            help={texts.discardHelp}
            onClick={props.onDiscard}
            icon="delete_sweep"
            label={texts.discard}
          />
        ) : null}
        {pendingCells && counts?.errors ? <span className="capa-error-count">{fill(texts.errors, { n: counts.errors })}</span> : null}
      </div>
      {outside ? (
        <p className="capa-caption capa-caption-help">
          <Icon name="filter_alt_off" />
          {fill(texts.outside, { n: outside })}
          <CaptionHelp text={fill(texts.outsideHelp, { n: outside })} />
        </p>
      ) : null}
      {table.cap.over ? (
        <p className="capa-caption capa-caption-help">
          <Icon name="filter_alt" />
          {fill(texts.capHead, { shown: Math.min(table.rows, table.cap.rows), rows: table.rows, cells: table.cells })}
          <CaptionHelp text={texts.capHelp} />
        </p>
      ) : null}
      {notice ? (
        <div className="capa-notice" data-kind={notice.kind} role="alert">
          <Icon name={notice.kind === 'error' ? 'error' : 'warning'} />
          <span>{notice.text}</span>
        </div>
      ) : null}
      {props.loadError ? (
        <div className="capa-notice" data-kind="error" role="alert">
          <Icon name="error" />
          <span>{props.loadError}</span>
        </div>
      ) : null}
    </div>
  )
}

function GridHost(props: {
  item: LoadedGrid
  table: TableInfo | null
  shared: readonly string[]
  oneLine: CSSProperties | undefined
  /** 다시 읽는 동안 흐림 표지(보이는 표만). */
  stale: 'true' | undefined
  /** 다시 여는 동안 남긴 앞 그리드 — 흐린 채 두고 누름 · 입력은 받지 않는다(그 보내기 장치는 앞 기간 편집본을 겨눈다). */
  held: boolean
  /** 지금 조회기간 — 다시 여는 동안 늘어난 달 칸을 뼈대로 먼저 세운다(ui/newColumns). */
  period?: readonly [number, number] | null | undefined
  /** 적용 되돌리기(grid-09) — 그 표 편집본으로 화면이 서버에 청한다. */
  onUndoApply?: ((item: LoadedGrid) => Promise<boolean>) | undefined
}) {
  const { item, table } = props
  const process = useMemo(
    () => appliedProcesses(props.shared, (table?.process ?? []).map((option) => String(option.value))),
    [props.shared, table],
  )
  const [card, setCard] = useState<Record<string, string[]>>(() => cardValues(item.table, table))
  // 「표 조건」 카드 고른 값은 화면 값 칸(표마다)이라 카드에서 바꾸면 여기로 온다.
  useEffect(() => {
    const read = () => setCard(cardValues(item.table, table))
    window.addEventListener('capa-reference-card', read)
    return () => window.removeEventListener('capa-reference-card', read)
  }, [item.table, table])
  const visible = useMemo(
    () => (table ? capped(table, visibleRowsOf(item, table, process, card)) : null),
    [item, table, process, card],
  )
  const filtered = visible !== null && visible.length !== item.store.rows
  const columns = useHiddenColumns(GRID_HOST, item.store)
  const scope = table?.scope ? `${table.scope}${filtered && visible ? fill(table.texts.scopeFiltered, { n: visible.length }) : ''}` : null
  return (
    <div
      className="capa-reference-grid"
      data-key="reference_grid_box"
      data-one-line={props.oneLine ? true : undefined}
      style={props.oneLine}
      data-stale={props.stale}
      inert={props.held || undefined}
    >
      <EditGrid
        store={item.store}
        sender={item.sender}
        label={table?.title ?? item.store.shell.title}
        height={GRID_BOX_HEIGHT}
        fitHeight
        visibleRows={visible}
        scope={scope}
        toolbar
        valueHelp={table?.valueHelp ?? null}
        widthHost={GRID_HOST}
        hiddenCols={columns.hidden}
        onUndoApply={props.onUndoApply ? () => props.onUndoApply?.(item) ?? Promise.resolve(false) : undefined}
        pendingCols={props.held ? newMonthColumns(item.store.shell.valueCols, props.period, true) : undefined}
      />
    </div>
  )
}

/** 큰 표 상한 — 칸이 아주 많으면 거른 줄만, 거름이 없으면 앞 줄만 싣는다(지금 _capped_rows). */
function capped(table: TableInfo, visible: Int32Array | null): Int32Array | null {
  if (!table.cap.over) return visible
  const months = table.months.length || 1
  if (visible && visible.length * months <= table.cap.cells) return visible
  const base = visible ?? Int32Array.from({ length: table.rows }, (_value, index) => index)
  return base.slice(0, table.cap.rows)
}

function cardKey(table: string, column: string): string {
  return `filter.${table}.${column}`
}

function cardValues(name: string, table: TableInfo | null): Record<string, string[]> {
  const out: Record<string, string[]> = {}
  for (const column of table?.dims ?? []) out[column] = readScreenValue<string[]>(SCREEN, cardKey(name, column), [])
  return out
}

function TableConditions(props: { table: TableInfo }) {
  const { table } = props
  const [, bump] = useState(0)
  if (!table.cardColumns.length) return null
  const set = (column: string, values: string[]) => {
    writeScreenValue(SCREEN, cardKey(table.name, column), values)
    bump((value) => value + 1)
    window.dispatchEvent(new Event('capa-reference-card'))
  }
  return (
    <SidebarCard screen={SCREEN} name={SCREEN} label={table.texts.card ?? ''} icon={table.texts.cardIcon ?? 'filter_alt'}>
      <button
        type="button"
        className="capa-button capa-button-wide"
        data-key={`${table.editorKey}_filter_reset`}
        onClick={() => {
          for (const item of table.cardColumns) set(item.column, [])
        }}
      >
        <Icon name="filter_alt_off" />
        {table.texts.cardReset}
      </button>
      {table.cardColumns.map((item) => (
        <MultiPick
          key={item.column}
          label={item.label}
          options={item.options}
          placeholder={table.texts.cardAll ?? ''}
          selectAll={table.texts.cardSelectAll}
          selectMatches={table.texts.cardSelectMatches}
          selected={readScreenValue<string[]>(SCREEN, cardKey(table.name, item.column), [])}
          onChange={(values) => set(item.column, values)}
          dataKey={`${table.editorKey}_filter__${item.column}`}
        />
      ))}
    </SidebarCard>
  )
}
