// Purpose: 개선 보고 화면 — 탭 줄 바로 아래 작업 줄(칠한 「PDF · 인쇄」 · 「메일 글 복사」 · 「엑셀」) → 줄인 A4 미리 보기. 조건은 사이드바(ReportConditions)이고 값은 화면 값(메모리)이다.
// 쪽 나눔은 숨은 문서에서 잰 값 하나를 미리 보기와 인쇄가 함께 쓴다. 인쇄는 숨은 인쇄 문서(frame.ts)에서만이고 머리 띠 Print 도 이 화면에서는 같은 보고 인쇄다(printHook).
// 사진은 완료 카드의 대표 전 · 후(photos.ts) — 일시 실패가 남으면 찍지 않고(IM-09 장 수), 없는 장은 「사진 못 읽음」 마크로 찍는다(IM-10 장 수). 글을 못 읽은 카드는
// 「글 못 읽음」 표지 + IM-08. 저장소를 못 읽으면 「데이터 Error」 표지(짝 알림 UI-NTF-08), 끈 서버는 멈춤 글 + 「HOME 으로」. 엑셀 · 메일 글 · 보고는 같은 판(ver) ·
// 같은 조건이다 — 엑셀은 보이는 보고를 지은 질의로 받는다(조건을 바꾼 뒤 새 답이 오기 전 · 새 답이 거절이어도). 쪽 재기가 실패하면 그 보고는 「데이터 Error」 자리이고
// 인쇄를 누르면 다시 잰 뒤 찍는다.
import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { IMPROVE_KEY, downloadReportXlsx, fetchPhoto, readReport, saveBlob } from '../../improve/api.ts'
import { localDay, reportQuery } from '../../improve/query.ts'
import { HOME_TEXT, MARK_TEXT, storeMark, useStoreAlarm } from '../../improve/storeState.ts'
import type { ImproveReportView } from '../../improve/types.ts'
import { useScreenPrint } from '../../shell/printHook.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { writeClipboard } from '../../ui/clipboard.ts'
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'
import { ActionRow } from '../../ui/kit/ActionBar.tsx'
import { Button } from '../../ui/kit/Button.tsx'
import { Dialog } from '../../ui/kit/Dialog.tsx'
import { EmptyLine } from '../../ui/kit/StateLine.tsx'
import { StateBox } from '../../ui/StateBox.tsx'
import { staleMark } from '../../ui/stale.ts'
import { UnfinishedStop } from '../pending/index.tsx'
import { measureReport, printReport } from './frame.ts'
import { notifyEvent, notifyRefusal, notifyText } from './notify.ts'
import { paginate, type Page } from './paginate.ts'
import { countCells, decodes, PhotoBook } from './photos.ts'
import { PREVIEW_SCALE, ReportPreview } from './Preview.tsx'
import { FIRST_FILTER, ReportConditions, type ReportFilter } from './ReportConditions.tsx'
import { buildPage, lineOf, sheetBodyPx, specIndex, type PhotoCell, type SheetInput } from './sheet.ts'
import { coverPaths, reportSpecs, type Spec, type SpecWords } from './specs.ts'
import { ACTION, EMPTY, MAIL_WINDOW, NOTICE, PAGE, PREVIEW_LABEL, SCREEN, SHEET } from './texts.ts'
import './improve_report.css'

const REPORT_KEY = [...IMPROVE_KEY, 'report'] as const
const WORDS: SpecWords = {
  sketches: SHEET.sketches,
  doneList: SHEET.doneList,
  doingList: SHEET.doingList,
  listed: SHEET.listed,
  noDone: SHEET.noDone,
  noDoing: SHEET.noDoing,
}
/** 「복사함」 을 보이는 동안(ms). */
const COPIED_MS = 1_600
/** 미리 보기 자리 높이(처음 읽는 동안 · 재는 동안) — 줄인 쪽 한 줄. */
const PREVIEW_PX = Math.round((297 / 25.4) * 96 * PREVIEW_SCALE)
const NO_PHOTOS: ReadonlyMap<string, PhotoCell> = new Map()

type Laid = { view: ImproveReportView; pages: Page[]; specs: ReadonlyMap<string, Spec>; line: number }
/** 받은 보기와 그 보기를 지은 질의 — 엑셀이 보이는 보고와 같은 조건으로 받게 함께 쥔다. */
type Read = { answer: Awaited<ReturnType<typeof readReport>>; query: string }

/** 숨은 문서에서 쪽을 잰다(사진 칸은 크기가 정해져 있어 사진을 기다리지 않는다). */
async function layOut(view: ImproveReportView): Promise<Laid> {
  const specs = reportSpecs(view, WORDS)
  const sections = await measureReport(specs, { view, photos: NO_PHOTOS })
  return { view, pages: paginate(sections, sheetBodyPx()), specs: specIndex(specs), line: lineOf(sections) }
}

/** 복사가 막힌 곳 — 메일 글을 고른 읽기 전용 칸(UI-NTF-04). */
function MailWindow(props: { text: string; onClose: () => void }) {
  const area = useRef<HTMLTextAreaElement>(null)
  useEffect(() => {
    const node = area.current
    if (!node) return
    node.focus({ preventScroll: true })
    node.select()
  }, [])
  return (
    <Dialog open size="md" kind="viewer" title={MAIL_WINDOW.title} icon="mail" onClose={props.onClose} name="improve_report_mail_window" testId="improve-report-mail-window">
      <textarea ref={area} className="imr-mail-area" readOnly rows={8} aria-label={MAIL_WINDOW.field} value={props.text} data-testid="improve-report-mail-area" />
    </Dialog>
  )
}

export default function ImproveReport() {
  const client = useQueryClient()
  const [filter, setFilter] = useScreenValue<ReportFilter>(SCREEN, 'filter', FIRST_FILTER)
  // 마지막으로 받은 보기와 그 질의 — 다시 받다 거절 · 실패가 와도 앞 보고를 둔다(알림은 알림창).
  const [shown, setShown] = useState<{ view: ImproveReportView; query: string } | null>(null)
  const view = shown?.view ?? null
  const query = reportQuery({ range: filter.range ?? { start: null, end: null }, floors: filter.floors, cats: filter.cats })
  const reading = useQuery({
    queryKey: [...REPORT_KEY, query],
    queryFn: async (): Promise<Read> => ({ answer: await readReport(query), query }),
    placeholderData: keepPreviousData,
  })
  const answer = reading.data?.answer
  const unread = reading.isError || (answer !== undefined && !answer.ok)
  if (reading.data && answer?.ok && answer.data !== view) setShown({ view: answer.data, query: reading.data.query })
  const off = answer && !answer.ok && answer.status === 404 && answer.code === 'improve_off' ? { text: answer.message ?? '', home: HOME_TEXT } : null

  // 「데이터 Error」 표지의 짝 — 까닭은 오류 사건 알림(UI-NTF-08).
  useStoreAlarm(view?.store ?? null, PAGE)
  useEffect(() => {
    if (answer && !answer.ok && !(answer.status === 404 && answer.code === 'improve_off')) notifyRefusal(answer)
  }, [answer])
  useEffect(() => {
    if (reading.isError) notifyText(SHELL_TEXT.failed, false)
  }, [reading.isError])
  // 글을 못 읽은 카드 — 같은 판 · 같은 카드 묶음이면 한 줄(IM-08).
  const unreadable = view?.unreadable.length ?? 0
  const unreadableKey = view && unreadable ? `${SCREEN}-unreadable-${view.ver ?? ''}-${view.unreadable.join('.')}` : null
  useEffect(() => {
    if (unreadableKey) notifyEvent('IM-08', 'error', NOTICE.unreadable(unreadable), unreadableKey)
  }, [unreadableKey, unreadable])

  // 대표 사진 — 보고의 완료 카드 전 · 후만 받고, 새 보고에서 빠진 장 · 화면을 떠나면 놓는다.
  const [photos, setPhotos] = useState<ReadonlyMap<string, PhotoCell>>(NO_PHOTOS)
  const [book] = useState(() => {
    const made: PhotoBook = new PhotoBook(fetchPhoto, decodes, () => setPhotos(made.snapshot()))
    return made
  })
  useEffect(() => {
    book.open()
    return () => book.close()
  }, [book])
  useEffect(() => {
    if (view) book.keep(coverPaths(view))
  }, [book, view])

  // 쪽 나눔 — 숨은 문서에서 잰 값. 재기가 실패한 보기는 measureFailed 에 쥐고(그 보고 자리는 「데이터 Error」), 인쇄를 누르면 다시 잰다.
  const [laid, setLaid] = useState<Laid | null>(null)
  const [measureFailed, setMeasureFailed] = useState<ImproveReportView | null>(null)
  useEffect(() => {
    if (!view) return
    let live = true
    layOut(view).then(
      (made) => {
        if (!live) return
        setMeasureFailed(null)
        setLaid(made)
      },
      () => {
        if (!live) return
        setMeasureFailed(view)
        notifyText(NOTICE.printFailed, false)
      },
    )
    return () => {
      live = false
    }
  }, [view])
  const input: SheetInput | null = useMemo(() => (laid ? { view: laid.view, photos } : null), [laid, photos])

  const mark = view ? storeMark(view.store) : null
  // 잠김 — 「데이터 Error」 표지(풍선은 서버 까닭) · 저장소 없음 · 판을 아직 못 읽음. 보기만 · 신원 없음은 잠그지 않는다(보고는 누구나). 쪽 재기 실패는
  // 잠그지 않는다 — 인쇄가 다시 잰다.
  let why: string | null = null
  if (view && mark) why = view.store.why ?? mark.text
  else if (view && view.store.state === 'off') why = EMPTY.off
  else if (view && view.ver === null) why = MARK_TEXT

  // 인쇄 — 보이는 보고의 쪽(아직 못 쟀거나 앞 보고의 쪽이면 다시 잼)으로, 받는 중 · 일시 실패 장을 한 번 더 받고 끝나기를 기다린 뒤 일시가 남으면 찍지 않는다.
  const [printBusy, setPrintBusy] = useState(false)
  const busy = useRef(false)
  const print = useCallback(() => {
    if (why !== null) {
      notifyText(why, true)
      return
    }
    if (!view) {
      notifyText(unread ? NOTICE.unread : NOTICE.reading, true)
      return
    }
    if (busy.current) return
    busy.current = true
    setPrintBusy(true)
    void (async () => {
      try {
        let sheetLaid = laid && laid.view === view ? laid : null
        if (!sheetLaid) {
          try {
            sheetLaid = await layOut(view)
          } catch {
            notifyText(NOTICE.printFailed, false)
            return
          }
          setMeasureFailed(null)
          setLaid(sheetLaid)
        }
        const done = sheetLaid
        await book.settle(true)
        const cells = book.snapshot()
        setPhotos(cells)
        const paths = coverPaths(done.view)
        const later = countCells(cells, paths, 'later') + countCells(cells, paths, 'wait')
        if (later) {
          notifyEvent('IM-09', 'check', NOTICE.later(later))
          return
        }
        const sheet: SheetInput = { view: done.view, photos: cells }
        const result = await printReport((doc) => {
          doc.body.append(...done.pages.map((page, index) => buildPage(doc, sheet, page, { index, count: done.pages.length }, done.specs, done.line)))
        })
        if (result === 'failed') notifyText(NOTICE.printFailed, false)
        else {
          const missing = countCells(cells, paths, 'missing')
          if (missing) notifyEvent('IM-10', 'check', NOTICE.missing(missing))
        }
      } finally {
        busy.current = false
        setPrintBusy(false)
      }
    })()
  }, [book, laid, unread, view, why])
  // 머리 띠 Print 도 이 화면에서는 같은 보고 인쇄다 — 보고가 서기 전에는 찍지 않고 알림 한 줄(앱 화면 · 줄인 미리 보기가 종이로 나가지 않게).
  // 끈 서버 멈춤 화면에는 보고가 없어 갈고리를 걸지 않는다(머리 띠 Print 는 앱 인쇄 그대로).
  useScreenPrint(SCREEN, off ? null : print)

  // 메일 글 복사 — 되면 단추 글이 잠깐 「복사함」, 막히면 글을 고른 읽기 전용 칸.
  const [copied, setCopied] = useState(false)
  const [mailOpen, setMailOpen] = useState(false)
  useEffect(() => {
    if (!copied) return
    const timer = window.setTimeout(() => setCopied(false), COPIED_MS)
    return () => window.clearTimeout(timer)
  }, [copied])
  const copyMail = () => {
    if (!view) return
    writeClipboard(
      view.mail,
      () => setCopied(true),
      () => setMailOpen(true),
    )
  }

  const [xlsxBusy, setXlsxBusy] = useState(false)
  const saveXlsx = async () => {
    if (!shown || shown.view.ver === null || xlsxBusy) return
    setXlsxBusy(true)
    try {
      const got = await downloadReportXlsx(shown.query, shown.view.ver)
      if (got.ok) {
        saveBlob(got.blob, got.name)
        return
      }
      notifyRefusal(got.answer)
      if (got.answer.status === 409) void client.invalidateQueries({ queryKey: REPORT_KEY })
    } catch {
      notifyText(SHELL_TEXT.failed, false)
    } finally {
      setXlsxBusy(false)
    }
  }

  if (off) {
    return (
      <div className="imr" data-testid="improve-report">
        <UnfinishedStop stop={off} />
      </div>
    )
  }

  // 첫 쪽 재기 중(앞 쪽도 재기 실패도 없음) — 단추만 잠깐 잠근다(까닭 없음). 앞 보고의 쪽이 있거나 재기가 실패했으면 누르면 다시 잰다.
  const measuring = view !== null && laid === null && measureFailed !== view
  const today = view?.meta.today ?? localDay()
  // 낡음 — 다시 받는 중이거나, 미리 보기가 앞 보고의 쪽인 동안(새 보고를 재는 중 · 재기 실패).
  const stale = staleMark(reading) ?? (laid && view && laid.view !== view ? 'true' : undefined)
  let body = null
  if (view && view.store.state === 'off') body = <EmptyLine testId="improve-report-empty">{EMPTY.off}</EmptyLine>
  else if (mark) body = <DataErrorMark code={mark.code} text={mark.text} next={mark.next} testId="improve-report-mark" />
  else if (!view && unread) body = <DataErrorMark code="FL-04" text={MARK_TEXT} next={null} testId="improve-report-mark" />
  else if (laid && input) body = <ReportPreview pages={laid.pages} input={input} specs={laid.specs} line={laid.line} label={PREVIEW_LABEL} />
  else if (view && measureFailed === view) body = <DataErrorMark code="FL-04" text={MARK_TEXT} next={null} testId="improve-report-mark" />
  else body = <StateBox state="loading" height={PREVIEW_PX} dataKey="improve_report_state" />

  return (
    <div className="imr" data-testid="improve-report">
      <ReportConditions filter={filter} onChange={setFilter} today={today} categories={view?.categories ?? []} floors={view?.floor_list ?? []} stale={Boolean(stale)} />
      <ActionRow name="improve_report_actions">
        <Button
          label={ACTION.print}
          icon="print"
          kind="primary"
          busy={printBusy}
          disabled={!view || why !== null || measuring}
          why={why}
          name="improve_report_print"
          testId="improve-report-print"
          onClick={print}
        />
        <Button
          label={copied ? ACTION.copied : ACTION.mail}
          icon={copied ? 'check' : 'content_copy'}
          disabled={!view || why !== null}
          why={why}
          name="improve_report_mail"
          testId="improve-report-mail"
          onClick={copyMail}
        />
        <Button
          label={ACTION.xlsx}
          icon="download"
          busy={xlsxBusy}
          disabled={!view || why !== null}
          why={why}
          name="improve_report_xlsx"
          testId="improve-report-xlsx"
          onClick={() => void saveXlsx()}
        />
      </ActionRow>
      <div className="imr-body" data-stale={stale}>
        {body}
      </div>
      {mailOpen && view ? <MailWindow text={view.mail} onClose={() => setMailOpen(false)} /> : null}
    </div>
  )
}
