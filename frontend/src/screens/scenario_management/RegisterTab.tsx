// Purpose: 「DB 등록」 탭 — 지금 bigdataquery_registration · source_csv_registration 의 모습.
// 작업 줄 맨 앞 원천 종류 단추(DB 조회 ·
// CSV 파일)가 길을 가른다. DB 조회 길은 조회일 · 「시뮬레이션 코드 조회」 → (조회 뒤) 작업 줄 찾기 칸 · 표시 범위 → 목록 줄 · 코드
// 목록(한 행 고르기) · 「선택 해제 · 입력 지우기」 → 고른 코드의 원천 등록일 줄 · 상세 조회 기간 → 등록 칸 · 저장 단추 → 저장 결과 칸
// (목록 · 고름은 서버가 그 탭마다 쥔다 — 거부 글 · 처음 값도 서버가 짓는다), CSV 파일 길은 올림 칸 → (못 읽으면 거부 한 줄) →
// 값 줄 · 코드 목록(한 행 고르기) → 등록 칸 · 저장 단추 → 저장 결과 칸. BigDataQuery 설정 상태 알림 AD-04 는 이 탭이 열린
// 때만 낸다(두 길 모두). 저장하면 새 시나리오의 초기 리비전을 불러온다(지금 finish_registration 의 활성화).
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useId, useRef, useState } from 'react'
import { ApiError } from '../../api/client.ts'
import { forgetEditCopies } from '../../api/scenarioEdits.ts'
import { postJson } from '../../api/scenarioMgmt.ts'
import { alertsStore } from '../../state/alerts.ts'
import { appStore } from '../../state/app.ts'
import { readScreenValue, useScreenValue } from '../../state/screenValues.ts'
import { Icon } from '../../ui/Icon.tsx'
import { LoadingLine } from '../../ui/kit/StateLine.tsx'
import { Tipped } from '../../ui/Tip.tsx'
import { DateRangeField } from '../../ui/stlike/DateRangeField.tsx'
import { freeLimits } from '../../ui/stlike/dateRange.ts'
import { Badge, Caption, Help, Notice as Place, Segmented, Spinner, StButton, TextArea, TextInput } from '../../ui/stlike/stlike.tsx'
import { announce, errorText, SCREEN, TITLE } from './common.ts'
import { inspectCsv, useRegisterTab, type Inspected, type Listing, type Picked, type Prefill, type RegisterTexts, type Saved } from './registerApi.ts'
import { useRevealNotice } from './revealNotice.ts'

type Form = { code?: string; source_name: string; scenario_name: string; revision_name: string; registered_at: string; note: string }

const NO_SEARCH = { keyword: '', scope: '' }
const NO_DETAIL: [string, string] = ['', '']

/** 지금 QueryWindow.label — 「2026-10-06 ~ 2026-11-05」. */
function windowLabel(start: string, end: string): string {
  return `${start} ~ ${end}`
}

function dayOf(text: string): Date | null {
  const found = /^(\d{4})-(\d{2})-(\d{2})/.exec(text.trim())
  if (!found) return null
  const day = new Date(Date.UTC(Number(found[1]), Number(found[2]) - 1, Number(found[3])))
  return Number.isNaN(day.getTime()) ? null : day
}

function isoDay(day: Date): string {
  return day.toISOString().slice(0, 10)
}

/** DB 저장 중 글의 상세 조회 기간 — 칸이 차 있으면 그 기간, 비었으면 원천 DB 등록시점 앞 · 뒤 날 수(지금 registration_detail_window —
 *  끝은 오늘을 넘지 않는다). 기간을 정할 수 없으면 null(저장 창구가 곧바로 거부한다). 판정은 서버가 하고 이것은 글만 짓는다. */
export function savingWindow(detail: [string, string], registeredAt: string, days: [number, number], today: string): { label: string; days: number } | null {
  let start = detail[0] ? dayOf(detail[0]) : null
  let end = detail[1] ? dayOf(detail[1]) : null
  if (!start || !end) {
    if (detail[0] || detail[1]) return null
    const registered = dayOf(registeredAt)
    const cap = dayOf(today)
    if (!registered || !cap) return null
    const back = new Date(registered.getTime() - days[0] * 86_400_000)
    const forth = new Date(registered.getTime() + days[1] * 86_400_000)
    start = back < cap ? back : cap
    const capped = forth < cap ? forth : cap
    end = capped > start ? capped : start
  }
  if (start > end) return null
  return { label: windowLabel(isoDay(start), isoDay(end)), days: Math.round((end.getTime() - start.getTime()) / 86_400_000) + 1 }
}

function sizeText(bytes: number): string {
  if (bytes < 1000) return `${bytes.toFixed(1)}B`
  if (bytes < 1_000_000) return `${(bytes / 1000).toFixed(1)}KB`
  return `${(bytes / 1_000_000).toFixed(1)}MB`
}

/** 날짜 범위 칸(지금 date_panel.date_range_field · optional_date_range_field — 폭 DATE_FIELD_WIDTH_PX 300) — 공용 기간 판(ui/stlike/DateRangeField,
 *  지금 date_panel 을 옮긴 것)이다. 판은 「적용」 때만 바뀌고, 고를 수 있는 범위는 지금 _limits 그대로(준 끝 · 주지 않은 끝은 오늘 앞뒤 십 년).
 *  `empty` 를 주면 비울 수 있는 칸(지금 optional_date_range_field — 「비움」 칩). */
export function RegisterDateField(props: {
  label: string
  start: string
  end: string
  today: string
  empty?: string
  help?: string
  max?: string
  name: string
  onApply: (start: string, end: string) => void
}) {
  const start = props.start || null
  const end = props.end || null
  const [low, high] = freeLimits([start, end], null, props.max ?? null, props.today)
  return (
    <div className="smg-date" data-key={props.name}>
      <DateRangeField
        label={props.label}
        start={start}
        end={end}
        min={low}
        max={high}
        today={props.today}
        clearable={props.empty !== undefined}
        bounded={false}
        help={props.help ?? null}
        {...(props.empty !== undefined ? { emptyText: props.empty } : {})}
        name={`${props.name}_date_panel`}
        onApply={(range) => props.onApply(range.start ?? '', range.end ?? '')}
      />
    </div>
  )
}

/** 올림 칸(지금 st.file_uploader — 라벨은 접고 접근성 이름으로만, 칸 안내 「50MB per file • CSV」, 고른 파일은 이름 · 크기 · ×). */
function UploadBox(props: { texts: RegisterTexts['csv']; file: { name: string; size: number } | null; busy: boolean; onPick: (file: File) => void; onClear: () => void }) {
  const input = useRef<HTMLInputElement>(null)
  const [over, setOver] = useState(false)
  return (
    <div
      className="smg-upload"
      data-key="source_csv_upload"
      data-over={over || undefined}
      onDragOver={(event) => {
        event.preventDefault()
        setOver(true)
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(event) => {
        event.preventDefault()
        setOver(false)
        const file = event.dataTransfer.files[0]
        if (file) props.onPick(file)
      }}
    >
      <input
        ref={input}
        type="file"
        accept=".csv,text/csv"
        className="capa-sr-only"
        aria-label={props.texts.upload_label}
        onChange={(event) => {
          const file = event.target.files?.[0]
          event.target.value = ''
          if (file) props.onPick(file)
        }}
      />
      {props.file ? (
        <div className="smg-upload-file">
          <span className="smg-upload-icon">{props.busy ? <span className="stl-spinner" aria-hidden="true" /> : <Icon name="table_view" />}</span>
          <span className="smg-upload-name">
            <span>{props.file.name}</span>
            <small>{sizeText(props.file.size)}</small>
          </span>
          <button type="button" className="smg-upload-x" aria-label={`${props.file.name} 지우기`} onClick={props.onClear}>
            <Icon name="cancel" />
          </button>
          <button type="button" className="smg-upload-add" aria-label="다른 파일 올리기" onClick={() => input.current?.click()}>
            <Icon name="add" />
          </button>
        </div>
      ) : (
        <div className="smg-upload-empty">
          <button type="button" className="smg-upload-button" onClick={() => input.current?.click()}>
            <Icon name="upload" />
            <span>Upload</span>
          </button>
          <small>{props.texts.limit_text}</small>
        </div>
      )}
    </div>
  )
}

/** 코드 목록(지금 st.dataframe 한 행 고르기 — 고른 행은 체크 · 바탕색). DB 목록은 표 높이(지금 CATALOG_LIST_HEIGHT_PX)를 준다. */
function PickTable(props: {
  table: NonNullable<Inspected['table']>
  picked: number | null
  onPick: (row: number | null) => void
  name?: string
  label?: string
  height?: number
}) {
  const numeric = props.table.columns.map((_, index) => props.table.rows.every((row) => typeof row[index]?.value === 'number'))
  return (
    <div className="smg-pick" data-key={props.name ?? 'source_csv_rows'} style={props.height ? { maxHeight: `${props.height}px` } : undefined}>
      <table aria-label={props.label ?? '원천 CSV 코드 목록'}>
        <thead>
          <tr>
            <th className="smg-pick-check" aria-label="고르기" />
            {props.table.columns.map((column, index) => (
              <th key={column.name} data-align={numeric[index] ? 'right' : undefined}>
                {column.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {props.table.rows.map((row, at) => {
            const chosen = at === props.picked
            return (
              <tr key={at} data-picked={chosen || undefined} onClick={() => props.onPick(chosen ? null : at)}>
                <td className="smg-pick-check">
                  <input
                    type="checkbox"
                    checked={chosen}
                    aria-label={`${at + 1}번째 행 고르기`}
                    onChange={() => props.onPick(chosen ? null : at)}
                    onClick={(event) => event.stopPropagation()}
                  />
                </td>
                {row.map((cell, index) => (
                  <td key={index} data-align={numeric[index] ? 'right' : undefined}>
                    {cell.text}
                  </td>
                ))}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

/** 목록 찾기 칸(지금 st.text_input(type="search", width=360) — 친 글자는 Enter · 칸을 떠날 때 서버로 가고, 지우기 단추로 비우면 곧바로).
 *  한글 조합 중 Enter 는 보내지 않는다. 칸 글은 이 칸이 쥐고(지금 persist_state — 다시 조회해도 남는다) `value` 는 서버에 보낸 값이다. */
export function SearchField(props: { label: string; help: string; value: string; onCommit: (value: string) => void; name: string }) {
  const id = useId()
  const [draft, setDraft] = useState(props.value)
  const commit = (value: string) => {
    if (value !== props.value) props.onCommit(value)
  }
  return (
    <div className="stl-field smg-search" data-key={props.name}>
      <div className="stl-label">
        <label htmlFor={id}>{props.label}</label>
        <Help text={props.help} />
      </div>
      <input
        id={id}
        className="stl-input"
        type="search"
        value={draft}
        autoComplete="off"
        onChange={(event) => {
          setDraft(event.target.value)
          if (event.target.value === '') commit('')
        }}
        onKeyDown={(event) => {
          if (event.key === 'Enter' && !event.nativeEvent.isComposing) commit(draft)
        }}
        onBlur={() => commit(draft)}
      />
    </div>
  )
}

/** 값 줄 「**원천 CSV** · 코드 k · n행」(지금 source_csv_value_line — 첫 낱말이 굵다). */
function ValueLine(props: { text: string }) {
  const at = props.text.indexOf(' · ')
  if (at < 0) return <>{props.text}</>
  return (
    <>
      <strong>{props.text.slice(0, at)}</strong>
      {props.text.slice(at)}
    </>
  )
}

function blankForm(texts: RegisterTexts): Form {
  return { source_name: '', scenario_name: '', revision_name: texts.revision_default, registered_at: '', note: '' }
}

function fromPrefill(prefill: Prefill): Form {
  return {
    source_name: prefill.source_name,
    scenario_name: prefill.scenario_name,
    revision_name: prefill.revision_name,
    registered_at: prefill.registered_at,
    note: prefill.note,
  }
}

/** 등록 칸(지금 st.form — 테두리 상자 · 칸 여섯 · 부대공정 판 칩 · 넓은 저장 단추). */
function RegisterForm(props: {
  texts: RegisterTexts
  labels: RegisterTexts['csv']['fields']
  code: string
  codeDisabled: boolean
  form: Form
  setForm: (form: Form) => void
  chip: { text: string; help: string } | null
  save: string
  saveIcon: string
  locked: string | null
  busy: boolean
  onSave: () => void
  name: string
}) {
  const { form, setForm, labels, texts } = props
  const [touched, setTouched] = useState(false)
  const pattern = new RegExp(texts.registered_at_pattern)
  const badTime = touched && form.registered_at.trim() !== '' && !pattern.test(form.registered_at)
  return (
    <div className="smg-reg-form" data-key={props.name}>
      <TextInput
        label={labels.code}
        value={props.codeDisabled ? props.code : (form.code ?? '')}
        onChange={(value) => setForm({ ...form, code: value })}
        disabled={props.codeDisabled}
        name={`${props.name}_code`}
      />
      <TextInput label={labels.source_name} value={form.source_name} onChange={(value) => setForm({ ...form, source_name: value })} name={`${props.name}_source_name`} />
      <TextInput label={labels.scenario_name} value={form.scenario_name} onChange={(value) => setForm({ ...form, scenario_name: value })} name={`${props.name}_scenario_name`} />
      <TextInput label={labels.revision_name} value={form.revision_name} onChange={(value) => setForm({ ...form, revision_name: value })} name={`${props.name}_revision_name`} />
      <div onBlur={() => setTouched(true)}>
        <TextInput
          label={labels.registered_at}
          value={form.registered_at}
          placeholder={texts.registered_at_placeholder}
          onChange={(value) => setForm({ ...form, registered_at: value })}
          name={`${props.name}_registered_at`}
        />
        {badTime ? <p className="smg-field-error">{texts.registered_at_error}</p> : null}
      </div>
      {/* 지금 st.text_area(height=90) 가 그린 글 상자는 테두리까지 62px(두 앱 장면 w12-fx12-1 dbform — 안 60 + 테 2). */}
      <TextArea label={labels.note} value={form.note} onChange={(value) => setForm({ ...form, note: value })} height={62} name={`${props.name}_note`} />
      {props.chip ? (
        // 지금 st.badge(help=) — 칩 자체에 풍선(마크다운, title 풍선 대신).
        <Tipped text={props.chip.help} markdown className="smg-chip-tip">
          <Badge color="gray" icon="extension">
            {props.chip.text}
          </Badge>
        </Tipped>
      ) : null}
      <StButton
        kind="primary"
        icon={props.saveIcon}
        stretch
        busy={props.busy}
        disabled={props.locked !== null || badTime}
        help={props.locked}
        name={`${props.name}_submit`}
        onClick={() => {
          setTouched(true)
          if (form.registered_at.trim() !== '' && !pattern.test(form.registered_at)) return
          props.onSave()
        }}
      >
        {props.save}
      </StButton>
    </div>
  )
}

export function RegisterTab(props: { active: boolean }) {
  const queryClient = useQueryClient()
  const tab = useRegisterTab(true)
  const data = tab.data
  const texts = data?.texts
  const [route, setRoute] = useScreenValue<string>(SCREEN, 'register_route', '')
  // CSV 길 — 올린 파일(브라우저는 이름 · 크기만, 바이트는 서버가 탭마다 한 벌 쥔다) · 요약 · 고른 행 · 등록 칸.
  const [file, setFile] = useState<{ name: string; size: number } | null>(null)
  const [inspected, setInspected] = useState<Inspected | null>(null)
  const [picked, setPicked] = useState<number | null>(null)
  const [applied, setApplied] = useState<string | null>(null)
  const [form, setForm] = useState<Form | null>(null)
  const [reading, setReading] = useState(false)
  const [uploadError, setUploadError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<string | null>(null)
  // 저장하지 못한 까닭이 선 누름마다 그 칸이 화면 밖이면 본문을 옮긴다(지금 REVEAL_NOTICE_SCRIPT — 같은 글이어도 누름마다).
  const [resultStamp, setResultStamp] = useState(0)
  const resultSlot = useRevealNotice<HTMLDivElement>(result, resultStamp)
  // DB 길 — 조회일 · 목록(서버가 그 탭마다 쥔 조회 결과를 찾기 · 표시 범위로 좁혀 낸 한 벌) · 찾기 · 표시 범위 · 고른 행의 저장 가능 ·
  // 고른 코드의 원천 등록일 줄 · 상세 조회 기간 · 등록 칸은 화면 값 칸에 둔다 — 저장이 새 리비전을 불러오는 동안 이 탭이 내려놓여도
  // (시나리오 관리 화면이 새 리비전 값을 받는 동안) 목록 · 친 글자가 남는다(지금 세션이 쥔 조회 결과 · 폼 값과 같은 꼴). 실패 · 조회 중 ·
  // 저장 중은 이 탭 안에만.
  const [catalogWindow, setCatalogWindow] = useScreenValue<[string, string] | null>(SCREEN, 'register_db_window', null)
  const [listing, setListing] = useScreenValue<Listing | null>(SCREEN, 'register_db_listing', null)
  const [search, setSearch] = useScreenValue<{ keyword: string; scope: string }>(SCREEN, 'register_db_search', NO_SEARCH)
  const [catalogError, setCatalogError] = useState<string | null>(null)
  const [querying, setQuerying] = useState(false)
  const [pickSavable, setPickSavable] = useScreenValue<boolean | null>(SCREEN, 'register_db_pick_savable', null)
  const [spanLine, setSpanLine] = useScreenValue<string | null>(SCREEN, 'register_db_span', null)
  const [detail, setDetail] = useScreenValue<[string, string]>(SCREEN, 'register_db_detail', NO_DETAIL)
  const [dbForm, setDbForm] = useScreenValue<Form | null>(SCREEN, 'register_db_form', null)
  const [saving, setSaving] = useState(false)

  // 이 탭이 열렸을 때만 상태 알림(AD-04)을 낸다(지금 open_tab_name — 닫힌 탭은 알리지 않음).
  useEffect(() => {
    if (!props.active || !data) return
    const notes = Object.values(data.blocks).flatMap((block) => block.items)
    alertsStore.getState().ingest(notes, { title: TITLE, href: SCREEN })
  }, [props.active, data])

  // 서버가 이 탭의 옛 올림(새로고침 · 다른 문서)을 쥐고 있으면 놓는다 — 브라우저에는 그 파일이 없다. 올리는 중(파일은 골랐고
  // 요약은 아직)에 탭 값이 다시 와도 방금 올린 바이트를 놓지 않게, 고른 파일이 없을 때만 놓는다.
  const heldId = data?.held?.file_id ?? null
  useEffect(() => {
    if (heldId && !file) void postJson('/scenario-mgmt/register/csv/drop', {}).catch(() => undefined)
  }, [heldId, file])

  // 서버가 이 탭의 DB 목록(새로고침 앞 조회)을 쥐었는데 화면 값 칸에 목록이 없으면(새로고침 — 메모리 칸이 비었다) 놓는다 — 화면에 없는
  // 고름 · 딸린 값으로 저장이 거부되지 않게(지금 앱은 새로고침이면 세션이 새로 서 아무것도 쥐지 않는다). 처음 받은 탭 값에서 한 번만 본다 —
  // 그 뒤의 탭 값은 이 화면이 조회한 목록이다.
  const dropChecked = useRef(false)
  useEffect(() => {
    if (!data || dropChecked.current) return
    dropChecked.current = true
    if (data.listed && !readScreenValue<Listing | null>(SCREEN, 'register_db_listing', null)) {
      void postJson('/scenario-mgmt/register/catalog/drop', {}).catch(() => undefined)
    }
  }, [data])

  if (!data || !texts) {
    if (tab.isError) return <Place kind="error">{errorText(tab.error)}</Place>
    return tab.isPending ? <LoadingLine /> : null
  }
  const current = texts.routes.includes(route) ? route : (texts.routes[0] ?? '')
  const csvRoute = current === texts.routes[1]
  const csvForm = form ?? blankForm(texts)
  const db = texts.db
  const csv = texts.csv
  const dbWindow = catalogWindow ?? db.default_window

  const forget = () => {
    if (inspected?.file_id) void postJson('/scenario-mgmt/register/csv/drop', {}).catch(() => undefined)
    setFile(null)
    setInspected(null)
    setPicked(null)
    setApplied(null)
    setForm(null)
    setUploadError(null)
  }

  // 고른 행을 적고, 고른 코드가 바뀌었으면 등록 칸을 그 코드의 처음 값으로 채운다(지금 _apply_pick — 같은 코드의 다른 PLAN
  // 행은 고친 글자를 덮지 않는다). 새 파일이면 앞 코드가 없다(`previous` null).
  const applyPick = (state: Inspected, row: number | null, previous: string | null = applied) => {
    const code = row !== null ? (state.codes?.[row] ?? null) : null
    setPicked(code !== null ? row : null)
    if (code === previous) return
    setApplied(code)
    const prefill = code ? state.prefill?.[code] : undefined
    setForm(prefill ? fromPrefill(prefill) : blankForm(texts))
  }

  const pick = async (chosen: File) => {
    setResult(null)
    setUploadError(null)
    if (chosen.size > csv.limit_mb * 1024 * 1024) {
      setUploadError(csv.too_large)
      return
    }
    setFile({ name: chosen.name, size: chosen.size })
    setInspected(null)
    setApplied(null)
    setPicked(null)
    setForm(null)
    setReading(true)
    try {
      const state = await inspectCsv(chosen)
      setInspected(state)
      if (!state.refusal) applyPick(state, state.pick ?? null, null)
    } catch (error) {
      setUploadError(errorText(error, '파일을 올리지 못했습니다.'))
    } finally {
      setReading(false)
    }
  }

  const code = applied ?? ''
  const csvLocked = !inspected || reading
    ? csv.no_file
    : inspected.refusal
      ? csv.unreadable
      : applied === null
        ? csv.no_pick
        : inspected.savable?.[applied] === false
          ? csv.unsavable
          : null

  const saveCsv = async () => {
    if (!inspected || applied === null) return
    setBusy(true)
    setResult(null)
    try {
      const done = await postJson<Saved>('/scenario-mgmt/register/csv/save', { ...csvForm, file_id: inspected.file_id, code: applied })
      announce(done.notices)
      // 새 시나리오가 된다 — 그 초기 리비전을 불러온다(지금 finish_registration 의 활성화). 올림 칸 · 등록 칸은 새로 선다.
      appStore.getState().activate(done.revision_id, done.period)
      // 서버가 이 탭의 편집본을 버렸다(지금 활성화가 세션 활성 시나리오를 갈아 끼움) — 편집본 번호를 쥔 질의를 새 리비전으로 다시 연다.
      if (done.discarded_edit) forgetEditCopies(queryClient, done.revision_id)
      setFile(null)
      setInspected(null)
      setPicked(null)
      setApplied(null)
      setForm(null)
      await queryClient.invalidateQueries({ queryKey: ['scenario_management'] })
    } catch (error) {
      setResult(error instanceof ApiError ? (error.detail ?? '저장하지 못했습니다.') : '저장하지 못했습니다.')
      setResultStamp((before) => before + 1)
    } finally {
      setBusy(false)
    }
  }

  // 사내 조회가 실패하면 껍데기 상태를 다시 묻는다 — 토큰 갈래 실패의 개발자 알림(AD-10 · AD-23 · AD-24)이 그 자리에서 다시 선다(지금
  // render_token_alert_late — 회차 끝 다시 내기).
  const refreshShell = () => void queryClient.invalidateQueries({ queryKey: ['shell'] })

  // 「시뮬레이션 코드 조회」 — 결과셋이 바뀌었으니 고름만 버린다. 등록 칸 · 상세 조회 기간 · 등록일 줄은 그대로다(지금 _clear_pick).
  // 실패하면 직전 목록을 그대로 둔다.
  const runCatalog = async () => {
    setQuerying(true)
    setCatalogError(null)
    try {
      const done = await postJson<{ listing: Listing }>('/scenario-mgmt/register/catalog', { start: dbWindow[0], end: dbWindow[1], ...search })
      setListing(done.listing)
      setPickSavable(null)
    } catch (error) {
      setCatalogError(errorText(error, '조회하지 못했습니다.'))
      refreshShell()
    } finally {
      setQuerying(false)
    }
  }

  // 찾기 칸 · 표시 범위 — 서버가 쥔 목록을 다시 좁힌다(사내 조회를 다시 하지 않는다).
  const viewList = async (next: { keyword: string; scope: string }) => {
    setSearch(next)
    try {
      const done = await postJson<{ listing: Listing | null }>('/scenario-mgmt/register/catalog/view', next)
      setListing(done.listing)
    } catch (error) {
      setCatalogError(errorText(error, '목록을 다시 읽지 못했습니다.'))
    }
  }

  // 행 고르기 · 풀기(같은 행을 다시 누름) — 새로 고른 행이면 등록 칸 · 상세 조회 기간 · 등록일 줄을 그 행의 처음 값으로(지금 _apply_pick).
  // 풀면 고름만 버린다(등록 칸 · 기간 · 등록일 줄은 그대로 — 지금 _clear_pick).
  const pickRow = async (row: number | null) => {
    if (!listing) return
    const signature = row === null ? '' : (listing.signatures[row] ?? '')
    try {
      const done = await postJson<{ pick: Picked | null }>('/scenario-mgmt/register/catalog/pick', { signature })
      const chosen = done.pick
      setListing({ ...listing, picked: chosen ? row : null, hidden: false })
      setPickSavable(chosen ? chosen.savable : null)
      if (chosen?.fresh && chosen.prefill) {
        setDbForm({ ...fromPrefill(chosen.prefill), code: chosen.prefill.simulation_code })
        setDetail(chosen.detail ?? NO_DETAIL)
        setSpanLine(chosen.span_line ?? null)
      }
    } catch (error) {
      setCatalogError(errorText(error, '행을 고르지 못했습니다.'))
    }
  }

  // 「선택 해제 · 폼 초기화」 — 목록은 두고 고름 · 등록 칸 · 상세 조회 기간 · 등록일 줄을 비운다(지금 _consume_reset_request).
  const clearPick = () => {
    const before = readScreenValue<Listing | null>(SCREEN, 'register_db_listing', null)
    if (before) setListing({ ...before, picked: null, hidden: false })
    setPickSavable(null)
    setSpanLine(null)
    setDetail(NO_DETAIL)
    setDbForm(null)
  }
  const resetPick = async () => {
    try {
      await postJson('/scenario-mgmt/register/catalog/reset', {})
      clearPick()
    } catch (error) {
      setCatalogError(errorText(error, '선택을 풀지 못했습니다.'))
    }
  }

  const dbLocked = db.save_locked ?? (pickSavable === false ? db.unsavable : null)
  const dbFormValue = dbForm ?? blankForm(texts)
  const dbSaving = saving ? savingWindow(detail, dbFormValue.registered_at, db.detail_days, db.default_window[1]) : null

  // 「DB 조회 후 시나리오 저장」 — 저장하면 새 시나리오의 초기 리비전을 불러오고, 목록은 남긴 채 고름 · 등록 칸을 비운다(지금
  // _request_reset). 저장한 코드가 「등록됨」 으로 서도록 목록을 다시 받는다.
  const saveDb = async () => {
    setSaving(true)
    setResult(null)
    try {
      const done = await postJson<Saved>('/scenario-mgmt/register/db/save', {
        ...dbFormValue,
        code: dbFormValue.code ?? '',
        detail_start: detail[0],
        detail_end: detail[1],
      })
      announce(done.notices)
      appStore.getState().activate(done.revision_id, done.period)
      if (done.discarded_edit) forgetEditCopies(queryClient, done.revision_id)
      clearPick()
      if (listing) await viewList(search)
      await queryClient.invalidateQueries({ queryKey: ['scenario_management'] })
    } catch (error) {
      setResult(error instanceof ApiError ? (error.detail ?? '저장하지 못했습니다.') : '저장하지 못했습니다.')
      setResultStamp((before) => before + 1)
      refreshShell()
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="smg-register" data-key="bigdataquery_registration">
      <div className="smg-reg-toolbar" data-key="bigdataquery_catalog_toolbar">
        <Segmented
          label={texts.route_label}
          options={texts.routes}
          value={current}
          onChange={(value) => {
            // DB 조회 길로 바꾸면 올린 원천 CSV 를 놓는다(지금 forget_source_csv — 돌아오면 올림 칸이 비어 있다).
            if (value !== texts.routes[1]) forget()
            // 저장 결과 칸은 두 길이 함께 쓴다 — 길을 바꾸면 앞 길의 까닭을 걷는다.
            setResult(null)
            setRoute(value)
          }}
          name="bigdataquery_source_route"
          manual
        />
        {csvRoute ? (
          <UploadBox texts={csv} file={file} busy={reading} onPick={(chosen) => void pick(chosen)} onClear={forget} />
        ) : (
          <>
            <RegisterDateField
              label={db.date_label}
              start={dbWindow[0]}
              end={dbWindow[1]}
              today={db.default_window[1]}
              name="bigdataquery_catalog_dates"
              onApply={(start, end) => setCatalogWindow([start, end])}
            />
            <StButton kind="primary" icon="search" busy={querying} disabled={db.query_locked !== null} help={db.query_locked} name="bigdataquery_catalog_query" onClick={() => void runCatalog()}>
              {db.query}
            </StButton>
            {/* 조회 결과에 행이 있으면 같은 줄에 찾기 칸 · 표시 범위(지금 _render_catalog_list 의 toolbar). */}
            {listing?.searchable ? (
              <>
                <SearchField
                  label={db.search_label}
                  help={db.search_help}
                  value={search.keyword}
                  onCommit={(keyword) => void viewList({ ...search, keyword })}
                  name="bigdataquery_catalog_keyword"
                />
                <Segmented
                  label={db.scope_label}
                  options={db.scopes}
                  value={search.scope || (db.scopes[0] ?? '')}
                  onChange={(scope) => void viewList({ ...search, scope })}
                  name="bigdataquery_catalog_scope"
                />
              </>
            ) : null}
          </>
        )}
      </div>
      {csvRoute ? (
        <>
          {uploadError ? <Place kind="error">{uploadError}</Place> : null}
          {inspected?.refusal ? <Place kind="error">{inspected.refusal}</Place> : null}
          {reading ? <Spinner text="파일을 읽는 중입니다..." /> : null}
          {inspected && !inspected.refusal && inspected.table ? (
            <>
              <Caption className="smg-reg-value">
                <ValueLine text={inspected.value_line ?? ''} />
              </Caption>
              <PickTable table={inspected.table} picked={picked} onPick={(row) => applyPick(inspected, row)} />
            </>
          ) : null}
          <RegisterForm
            texts={texts}
            labels={csv.fields}
            code={code}
            codeDisabled
            form={csvForm}
            setForm={setForm}
            chip={data.extra_chip}
            save={csv.save}
            saveIcon="upload_file"
            locked={csvLocked}
            busy={busy}
            onSave={() => void saveCsv()}
            name="source_csv_registration_form"
          />
          {busy && inspected && applied ? <Spinner text={csv.spinner.replace('{rows}', (inspected.rows?.[applied] ?? 0).toLocaleString())} /> : null}
          {/* 저장 결과 칸 — 저장 단추 바로 아래, 까닭이 서면 칸이 화면 밖일 때만 보이게 옮긴다. */}
          <div ref={resultSlot} data-key="source_csv_registration_result">
            {result ? <Place kind="error">{result}</Place> : null}
          </div>
        </>
      ) : (
        <>
          {catalogError ? <Place kind="error">{catalogError}</Place> : null}
          {querying ? <Spinner text={db.query_spinner.replace('{label}', windowLabel(dbWindow[0], dbWindow[1]))} /> : null}
          <Caption>{listing ? listing.caption : db.empty}</Caption>
          {listing?.empty ? <Caption>{listing.empty}</Caption> : null}
          {listing?.table ? (
            <>
              {/* 행이 많으면 행 수 표지(좁히는 법은 찾기 칸 풍선), 고른 행이 검색에 가려졌으면 그 표지 + 풍선 — 표 바로 위. */}
              {listing.busy ? (
                <Caption>
                  <strong>{db.busy_label}</strong> · <span className="smg-busy">{listing.busy}</span>
                </Caption>
              ) : null}
              {listing.hidden ? (
                <Caption className="smg-hidden-pick">
                  <strong>{db.hidden_label}</strong> · {db.hidden_value}
                  <Help text={db.hidden_help} />
                </Caption>
              ) : null}
              <PickTable
                table={listing.table}
                picked={listing.picked}
                onPick={(row) => void pickRow(row)}
                name="bigdataquery_catalog_rows"
                label="시뮬레이션 코드 목록"
                height={db.list_height}
              />
              <div className="smg-reg-reset">
                <StButton kind="secondary" icon="undo" name="bigdataquery_catalog_reset" onClick={() => void resetPick()}>
                  {db.reset}
                </StButton>
              </div>
            </>
          ) : null}
          {/* 고른 코드의 원천 등록일(상세 조회 기간을 채운 근거) — 기간 칸 바로 위 값 줄. */}
          {spanLine ? (
            <Caption className="smg-reg-value">
              <ValueLine text={spanLine} />
            </Caption>
          ) : null}
          <RegisterDateField
            label={db.detail_label}
            start={detail[0]}
            end={detail[1]}
            empty={db.detail_empty}
            help={db.detail_help}
            today={db.default_window[1]}
            max={db.default_window[1]}
            name="bigdataquery_form_detail"
            onApply={(start, end) => setDetail([start, end])}
          />
          <RegisterForm
            texts={texts}
            labels={db.fields}
            code=""
            codeDisabled={false}
            form={dbFormValue}
            setForm={setDbForm}
            chip={data.extra_chip}
            save={db.save}
            saveIcon="cloud_download"
            locked={dbLocked}
            busy={saving}
            onSave={() => void saveDb()}
            name="bigdataquery_registration_form"
          />
          {dbSaving ? <Spinner text={db.spinner.replace('{label}', dbSaving.label).replace('{days}', String(dbSaving.days))} /> : null}
          {/* 저장 결과 칸 — 두 원천 길이 같은 칸(지금 registration_result_slot)이다. */}
          <div ref={resultSlot} data-key="bigdataquery_registration_result">
            {result ? <Place kind="error">{result}</Place> : null}
          </div>
        </>
      )}
    </div>
  )
}

