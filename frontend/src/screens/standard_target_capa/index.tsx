// Purpose: 표준 목표 — 지금 앱 app_pages/standard_target_capa.py 와 같은 화면.
// 사이드바 조회 조건 패널에 「공정」 줄(공용 공정 — 주차 표 · CSV 만 좁힘, SharedProcess.tsx)을 더하고, 「표준 목표 조건」 카드(조회일 ·
// 공정 필터(한 줄 값 칸 + 고르기 판 — 필요 단축 일정 카드와 같은 부품) +
// 공용 기본값 배지 · 복원 · 상세 · 제품 분류 수준 · PKG 기준, 로직 분석이면 고르는 일곱 칸), 본문 결과 상자(맨 위 「표시 항목」
// 전환 줄 + 오른쪽 끝 「가용설비 붙여넣기」 · 「입력 지우기」, 주차 표 · 빈 결과 한 줄 · 로직 분석), 「예외 처리 공정」 펼침,
// 팝업 둘. 그리는 수 · 글 · 알림은 모두 서버 덩이 그대로다(결정 4). 화면 값은 이 탭이 들고(결정 7) 요청마다 싣는다.
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { ApiError } from '../../api/client.ts'
import type { Source } from '../../api/queries.ts'
import type { AlertNote, Conditions as ShellConditions } from '../../api/types.ts'
import { SidebarCard } from '../../shell/slots.tsx'
import { alertsStore } from '../../state/alerts.ts'
import { useApp } from '../../state/app.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { Badge } from '../../ui/kit/Badge.tsx'
import { staleMark, useReadingNote } from '../../ui/stale.ts'
import { DateRangeField } from '../../ui/stlike/DateRangeField.tsx'
import {
  clearSaved,
  openClearForm,
  openPasteForm,
  savePaste,
  SCREEN,
  templateCsvHref,
  useTargetView,
  weeklyCsvHref,
  writeKey,
  type Conditions,
  type ErrorBlock,
  type TargetData,
  type WriteAnswer,
} from './api.ts'
import { noteResolved, useConditions, weekDates } from './conditions.ts'
import { ClearDialog, PasteDialog } from './dialogs.tsx'
import { noteProcessRow, SHARED_NAME, useSharedAsk } from './SharedProcess.tsx'
import '../required_shortening/shortening.css'
import { SharedProcessPicker } from '../../shell/processField.tsx'
import { ProcessPicker as CardProcessPicker } from '../required_shortening/dialogs.tsx'
import './standard_target.css'
import { asTable, ErrorMark, LogicBody, WeeklyBody } from './views.tsx'
import { Expander, HelpTip, Segmented, Select, Toggle, WithReason } from './widgets.tsx'

const TITLE = '표준 목표'

function block<T>(data: TargetData | undefined, name: string): T | undefined {
  return data?.blocks[`${SCREEN}/${name}`] as T | undefined
}

function ingest(note: AlertNote | undefined) {
  if (note) alertsStore.getState().ingest([note], { title: TITLE, href: SCREEN })
}

function same(left: readonly unknown[], right: readonly unknown[]): boolean {
  return left.length === right.length && left.every((item, index) => item === right[index])
}

export default function StandardTarget() {
  const revision = useApp((state) => state.revision)
  const period = useApp((state) => state.period)
  const resolved = useApp((state) => state.resolved)
  const source: Source = { revision, period }
  const [values, update] = useConditions(revision)
  const shared = useSharedAsk()
  const view = useTargetView(source, values, shared, resolved)
  const data = view.data
  const queryClient = useQueryClient()
  const [exceptionsOpen, setExceptionsOpen] = useScreenValue(SCREEN, 'exceptions.open', false)
  // 「예외 처리 공정」 펼침은 이 화면이 숨거나(다른 화면 — <Activity hidden>) 걷히면 접힌다 — 지금 앱은 키 없는 st.expander 라 다른
  // 화면에 다녀오면 새로 서 접힌 채다(두 앱 장면 w9-fx9 trip-a — 키를 단 VOC 글 · 필요 단축 · 공정 상세 펼침은 지금 앱도 남음).
  useEffect(() => () => setExceptionsOpen(false), [setExceptionsOpen])
  const [dialog, setDialog] = useState<'paste' | 'clear' | null>(null)
  // 창 열기가 거절된 붙여넣기 창(제목 줄만) — 지금 앱은 본문이 거절(FL-04)하고 돌아가도 st.dialog 틀은 선다.
  const [pasteRefused, setPasteRefused] = useState(false)
  const [templateName, setTemplateName] = useState('')
  const [busy, setBusy] = useState(false)
  // 한 창의 쓰기 열쇠 — 창을 열 때마다 새로, 같은 창의 겹친 누름은 같은 열쇠(서버가 한 번만 쓴다).
  const keyRef = useRef(writeKey())

  // 화면이 계산에 쓴 조회 조건 줄 · 상태 알림을 껍데기에 알리고, 서버가 푼 화면 값을 이 탭 칸에 맞춘다(옵션에 없는 값은
  // 서버가 떨어낸다 — 지금 prune_choice · prune_list_selection 이 세션에 되쓰는 것과 같다).
  const placeholder = view.isPlaceholderData
  useEffect(() => {
    // 앞 결과를 잠시 보이는 동안(placeholder)에는 맞추지 않는다 — 그 답은 지금 화면 값의 답이 아니다.
    if (!data || placeholder) return
    noteProcessRow(block<ShellConditions>(data, 'conditions'), data.view.process)
    const notes = block<{ items: AlertNote[] }>(data, 'alerts')?.items ?? []
    alertsStore.getState().ingest(notes, { title: TITLE, href: SCREEN })
    const shown = data.view
    if (shown.dates && shown.filter && shown.output && shown.detail && shown.level) {
      noteResolved(revision, {
        start: shown.dates.start,
        end: shown.dates.end,
        processes: shown.filter.selected,
        show_detail: shown.detail.value,
        detail_level: shown.level.value,
        output_metric: shown.output.value,
      })
    }
    const patch: Partial<Conditions> = {}
    if (values.processes !== null && shown.filter && !same(values.processes, shown.filter.selected)) {
      patch.processes = shown.filter.selected
    }
    const body = shown.body
    if (body.kind === 'logic' && body.chain) {
      const chosen = body.chain.map((link) => link.value)
      if (values.logic.some((item) => item !== null) && !same(values.logic, chosen)) patch.logic = chosen
    }
    if (body.kind === 'weekly' && values.page && (body.table.page?.index ?? 0) !== values.page) {
      patch.page = body.table.page?.index ?? 0
    }
    if (Object.keys(patch).length) update(patch)
  }, [data, placeholder, revision, values.processes, values.logic, values.page, update])

  const shown = data?.view
  const texts = shown?.texts
  const error = block<ErrorBlock>(data, 'error')
  const exceptions = block<Parameters<typeof asTable>[0]>(data, 'exceptions')
  const body = shown?.body

  const openPaste = async () => {
    try {
      const answer = await openPasteForm(source, values)
      ingest(answer.note)
      if (answer.ok) {
        keyRef.current = writeKey()
        setTemplateName(answer.template ?? '')
      }
      setPasteRefused(!answer.ok)
      setDialog('paste')
    } catch (failure) {
      reportFailure(failure)
    }
  }
  const openClear = async () => {
    try {
      const answer = await openClearForm(source, values)
      ingest(answer.note)
      if (answer.ok) {
        keyRef.current = writeKey()
        setDialog('clear')
      }
    } catch (failure) {
      reportFailure(failure)
    }
  }
  const finish = async (run: () => Promise<WriteAnswer>) => {
    if (busy) return
    setBusy(true)
    try {
      const answer = await run()
      ingest(answer.note)
      if (answer.ok) {
        setDialog(null)
        // 원본(설비 DB)이 바뀌었다 — 이 화면의 모든 결과를 다시 묻는다(지금 「앱 전체 회차」).
        await queryClient.invalidateQueries({ queryKey: [SCREEN] })
      }
    } catch (failure) {
      reportFailure(failure)
    } finally {
      setBusy(false)
    }
  }

  // 다시 읽는 동안 사이드바 화면 줄 — 사이드바 화면 줄이 있으면 다시 읽는 동안 앞 줄을 남긴다(ui/stale.ts 「다시 읽는 중」).
  useReadingNote(SCREEN, staleMark(view), 'keep')
  return (
    <div className="stc-screen" data-testid="standard-target">
      <h1 className="capa-sr-only">{block<{ items: string[] }>(data, 'title')?.items[0] ?? TITLE}</h1>
      {shown?.card ? (
        <SidebarCard screen={SCREEN} name="standard_target" label={shown.card.label} icon={shown.card.icon}>
          <div className="stc-card">
            {shown.dates ? (
              <DateRangeField
                label={shown.dates.label}
                start={shown.dates.start}
                end={shown.dates.end}
                min={shown.dates.min}
                max={shown.dates.max}
                today={data?.meta.today ?? shown.dates.start}
                name="standard_target_start_date_date_panel"
                testId="stc-dates"
                onApply={(range) => {
                  // 조회일은 비울 수 없는 칸이다(clearable 아님) — 「적용」 은 늘 두 날을 싣는다.
                  if (range.start && range.end) update({ start: range.start, end: range.end, page: 0 })
                }}
              />
            ) : null}
            {shown.filter ? (
              <>
                <CardProcessPicker
                  name={shown.filter.label}
                  help={shown.filter.help}
                  empty={shown.filter.placeholder}
                  clearLabel={shown.filter.clear}
                  options={shown.filter.options}
                  selected={shown.filter.selected}
                  onApply={(processes) => update({ processes, page: 0 })}
                  dataKey="stc-filter"
                />
                <p className="stc-caption stc-badge-line" data-testid="stc-filter-badge">
                  <Badge look="stc" mark={shown.filter.badge.color}>
                    {shown.filter.badge.text}
                  </Badge>{' '}
                  {shown.filter.caption}
                </p>
                {shown.filter.override ? (
                  <button
                    type="button"
                    className="stc-button stc-button-stretch"
                    onClick={() => update({ processes: shown.filter?.public_default ?? [], page: 0 })}
                    data-testid="stc-restore"
                  >
                    <Icon name="restart_alt" />
                    <span>{shown.filter.restore}</span>
                  </button>
                ) : null}
              </>
            ) : null}
            {shown.detail?.shown ? (
              <Toggle
                label={shown.detail.label}
                checked={shown.detail.value}
                onChange={(detail) => update({ detail, page: 0 })}
                testId="stc-detail"
              />
            ) : null}
            {shown.level?.shown ? (
              <Select
                label={shown.level.label}
                options={shown.level.options}
                value={shown.level.value}
                onChange={(level) => update({ level, page: 0 })}
                testId="stc-level"
              />
            ) : null}
            {shown.pkg?.shown ? (
              <Toggle label={shown.pkg.label} checked={shown.pkg.value} onChange={(pkg) => update({ pkg })} testId="stc-pkg" />
            ) : null}
            {body?.kind === 'logic'
              ? body.chain?.map((link, index) => (
                  <Select
                    key={link.field}
                    label={link.label}
                    options={link.options}
                    value={link.value}
                    placeholder={link.placeholder}
                    disabled={link.disabled}
                    help={link.help}
                    onChange={(value) => {
                      const next = (body.chain ?? []).map((item) => item.value)
                      next[index] = value
                      update({ logic: next })
                    }}
                    testId={`stc-logic-${index}`}
                  />
                ))
              : null}
          </div>
        </SidebarCard>
      ) : null}
      <SharedProcessPicker row={shown?.process?.row} screen={SHARED_NAME} whole={(shown?.filter?.options ?? []).map((option) => option.value)} />
      {view.isError ? (
        <div className="capa-data-error" role="alert">
          {(view.error instanceof ApiError ? view.error.detail : null) ?? SHELL_TEXT.failed}
        </div>
      ) : null}
      {data && !(body?.kind === 'error' && !shown?.output) ? (
        // 다시 읽는 동안 앞 결과를 0.3초 뒤 흐린다 — 지금 앱 낡음 흐림(ui/stale.ts). 결과 상자는 표시 항목 줄이 설 때만 — 그 앞에서
        // 멈춘 회차(공정 선택지 전 ST-20)는 지금 앱이 결과 상자(st.container(border=True))를 짓기 전에 멈춘다.
        <section className="stc-result" data-testid="stc-result" aria-busy={view.isFetching || undefined} data-stale={staleMark(view)}>
          {shown?.output ? (
            <div className="stc-output-row">
              <Segmented
                label={shown.output.label}
                options={shown.output.options}
                value={shown.output.value}
                onChange={(metric) => update({ metric, page: 0 })}
              />
              <HelpTip text={shown.output.help} testId="stc-output-help" />
              {shown.actions?.shown && texts ? (
                <div className="stc-action-row" data-testid="stc-actions">
                  <button type="button" className="stc-button stc-button-primary stc-button-row" onClick={openPaste} data-testid="stc-paste">
                    <Icon name={shown.actions.paste.icon} />
                    <span>{shown.actions.paste.label}</span>
                  </button>
                  <WithReason reason={shown.actions.clear.help}>
                    <button
                      type="button"
                      className="stc-button stc-button-row"
                      disabled={shown.actions.clear.disabled}
                      onClick={openClear}
                      data-testid="stc-clear"
                    >
                      <Icon name={shown.actions.clear.icon} />
                      <span>{shown.actions.clear.label}</span>
                    </button>
                  </WithReason>
                </div>
              ) : null}
            </div>
          ) : null}
          {body?.kind === 'empty' ? (
            <>
              <h3 className="stc-subheader">{body.heading}</h3>
              <p className="stc-caption" data-testid="stc-empty">
                {body.line}
              </p>
            </>
          ) : null}
          {body?.kind === 'weekly' && texts ? (
            <WeeklyBody
              body={body}
              texts={texts}
              csvHref={weeklyCsvHref(source, values, shared)}
              onPage={(page) => update({ page })}
              dates={weekDates(values, shown?.dates, { period, answered: placeholder ? data?.meta.period : period, preset: shown?.preset, data: shown?.data_months })}
            />
          ) : null}
          {body?.kind === 'logic' ? <LogicBody body={body} /> : null}
        </section>
      ) : null}
      {/* 「데이터 Error」 마크는 결과 상자 밖 — 지금 render_data_error 는 상자(weekly_output_container) 밖 본문 흐름에 선다(상자가 있으면 그 아래). */}
      {error && body?.kind === 'error' ? <ErrorMark error={error} /> : null}
      {exceptions && shown?.exceptions ? (
        <Expander
          label={shown.exceptions.label}
          open={exceptionsOpen}
          onToggle={setExceptionsOpen}
          testId="stc-exceptions"
          staleSlow={staleMark(view)}
        >
          <DataTable screen={SCREEN} name="exceptions" table={asTable(exceptions)} label={shown.exceptions.label} />
        </Expander>
      ) : null}
      {texts ? (
        <>
          <PasteDialog
            open={dialog === 'paste'}
            refused={pasteRefused}
            texts={texts}
            templateHref={templateCsvHref(source, values)}
            templateName={templateName}
            busy={busy}
            onApply={(text) => finish(() => savePaste(source, values, text, keyRef.current))}
            onClose={() => setDialog(null)}
          />
          <ClearDialog
            open={dialog === 'clear'}
            texts={texts}
            busy={busy}
            onClear={() => finish(() => clearSaved(source, values, keyRef.current))}
            onClose={() => setDialog(null)}
          />
        </>
      ) : null}
    </div>
  )
}

function reportFailure(failure: unknown) {
  const detail = failure instanceof ApiError ? failure.detail : null
  ingest({
    code: 'FL-04',
    kind: 'event',
    level: 'error',
    short: detail ?? SHELL_TEXT.failed,
    full: detail ?? SHELL_TEXT.failed,
    page: TITLE,
    href: SCREEN,
  })
}
