// Purpose: 카드 목록 화면 — 탭 줄 바로 아래 작업 줄(오른쪽 끝 「엑셀」 · 관리자 「분류 목록」) → 읽기 표(대표 미리보기 · 번호 · 제목 · 층 · 자리 · 분류 · 상태 · 날짜 · 쓴 사람 · 도면 밖).
// 조건은 사이드바 조회 조건 패널(CardsConditions)이고 값은 화면 값(메모리)이다. 줄을 누르면 개선 지도의 그 층 · 그 카드로 간다(숨긴 · 도면 밖 카드도 — 지도가 카드 창을 연다).
// 개선 지도 가장자리(도면 밖 카드)에서 넘어오면 찾기 = 번호 · 층 · 기간이 그 값으로 선다.
// 표 막대 CSV 는 끄고 내려받기는 「엑셀」 하나다. 빈 표는 무엇이 없는지 한 줄 · 저장소를 못 읽으면 「데이터 Error」 표지, 끈 서버는 멈춤 글 + 「HOME 으로」.
import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { IMPROVE_KEY, downloadCardsXlsx, loadPhoto, readCards } from '../../improve/api.ts'
import { dropCardsLink, mapHref, readCardsLink } from '../../improve/link.ts'
import { cardsQuery, localDay, type CardsFilter } from '../../improve/query.ts'
import { HOME_TEXT, MARK_TEXT, storeMark, useStoreAlarm } from '../../improve/storeState.ts'
import type { ImproveCardsView } from '../../improve/types.ts'
import { openAddress } from '../../shell/navigate.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'
import { DataTable } from '../../ui/DataTable.tsx'
import { ActionRow } from '../../ui/kit/ActionBar.tsx'
import { Button } from '../../ui/kit/Button.tsx'
import { EmptyLine } from '../../ui/kit/StateLine.tsx'
import { staleMark } from '../../ui/stale.ts'
import { UnfinishedStop } from '../pending/index.tsx'
import { CardsConditions } from './CardsConditions.tsx'
import { CategoriesWindow } from './CategoriesWindow.tsx'
import { FIRST_FILTER, linkedFilter, linkOf, queryFilter } from './filter.ts'
import { notifyRefusal, notifyText, notify } from './notify.ts'
import { cardsTable, cellMarks, rowMarks, ROW_PX, seenFloors, THUMB_COLUMN } from './table.ts'
import { ACTION, CARDS_PATH, EMPTY, PAGE, SCREEN, THUMB_FAILED } from './texts.ts'
import { ThumbShelf } from './thumbs.ts'
import '../../improve/catColors.css'
import './improve_cards.css'

const CARDS_KEY = [...IMPROVE_KEY, 'cards'] as const
const NO_FLOORS: ReadonlyMap<string, string> = new Map()

/** 받은 파일을 서버 이름으로 저장한다(화면 상태를 바꾸지 않는다). */
function saveBlob(blob: Blob, name: string): void {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.style.display = 'none'
  document.body.append(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export default function ImproveCards() {
  const client = useQueryClient()
  const [filter, setFilter] = useScreenValue<CardsFilter>(SCREEN, 'filter', FIRST_FILTER)
  const [floors, setFloors] = useScreenValue<ReadonlyMap<string, string>>(SCREEN, 'floors', NO_FLOORS)
  // 지도 가장자리에서 넘어옴 — 처음 그릴 때 · 주소가 바뀔 때(popstate) 이 화면 주소면 읽고 걷는다.
  useEffect(() => {
    const take = () => {
      if (!window.location.pathname.replace(/\/+$/, '').endsWith(CARDS_PATH)) return
      const link = readCardsLink(window.location.search)
      if (!link) return
      dropCardsLink()
      setFilter(linkedFilter(link))
    }
    take()
    window.addEventListener('popstate', take)
    return () => window.removeEventListener('popstate', take)
  }, [setFilter])
  // 마지막으로 받은 보기 — 다시 받다 거절 · 실패가 와도 앞 표를 둔다(알림은 알림창).
  const [view, setView] = useState<ImproveCardsView | null>(null)
  const manage = view?.can.manage ?? false
  const query = cardsQuery(queryFilter(filter, manage))
  const reading = useQuery({
    queryKey: [...CARDS_KEY, query],
    queryFn: () => readCards(query),
    placeholderData: keepPreviousData,
  })
  const answer = reading.data
  if (answer?.ok && answer.data !== view) setView(answer.data)
  const off = answer && !answer.ok && answer.status === 404 && answer.code === 'improve_off' ? { text: answer.message ?? '', home: HOME_TEXT } : null

  // 「데이터 Error」 표지의 짝 — 까닭은 오류 사건 알림(UI-NTF-08).
  useStoreAlarm(view?.store ?? null, PAGE)
  // 거절 · 실패는 알림창에 한 번(끈 서버 멈춤은 화면이 그린다).
  useEffect(() => {
    if (answer && !answer.ok && !(answer.status === 404 && answer.code === 'improve_off')) notifyRefusal(answer)
  }, [answer])
  useEffect(() => {
    if (reading.isError) notifyText(SHELL_TEXT.failed, false)
  }, [reading.isError])
  // 층 고르기 판의 층 — 본 답들의 층을 모은다.
  useEffect(() => {
    if (view) setFloors(seenFloors(floors, view.rows))
  }, [view, floors, setFloors])

  // 대표 미리보기 — 표가 그린 줄만 받고, 새 표에서 빠진 줄 · 화면을 떠나면 걷는다.
  const [, setShelfTurn] = useState(0)
  const shelf = useMemo(
    () =>
      new ThumbShelf(
        loadPhoto,
        () => setShelfTurn((turn) => turn + 1),
        () => notify([{ id: `${SCREEN}-thumb`, code: 'IM-09', kind: 'event', level: 'check', short: THUMB_FAILED, full: THUMB_FAILED }]),
      ),
    [],
  )
  useEffect(() => {
    shelf.open()
    return () => shelf.close()
  }, [shelf])
  useEffect(() => {
    if (view) shelf.keep(view.rows)
  }, [shelf, view])

  const [windowOpen, setWindowOpen] = useState(false)
  const [xlsxBusy, setXlsxBusy] = useState(false)
  const refresh = useCallback(() => void client.invalidateQueries({ queryKey: IMPROVE_KEY }), [client])
  const saveXlsx = async () => {
    if (!view || view.ver === null || xlsxBusy) return
    setXlsxBusy(true)
    try {
      const got = await downloadCardsXlsx(query, view.ver)
      if (got.ok) {
        saveBlob(got.blob, got.name)
        return
      }
      notifyRefusal(got.answer)
      if (got.answer.status === 409) void client.invalidateQueries({ queryKey: CARDS_KEY })
    } catch {
      notifyText(SHELL_TEXT.failed, false)
    } finally {
      setXlsxBusy(false)
    }
  }

  if (off) {
    return (
      <div className="imc" data-testid="improve-cards">
        <UnfinishedStop stop={off} />
      </div>
    )
  }

  const today = view?.meta.today ?? localDay()
  const rows = view?.rows ?? []
  const categories = view?.categories ?? []
  const mark = view ? storeMark(view.store) : null
  // 「엑셀」 잠김 — 「데이터 Error」 표지(풍선은 서버 까닭) · 저장소 없음 · 판을 아직 못 읽음. 보기만 · 신원 없음은 잠그지 않는다(표 · 엑셀은 누구나).
  let xlsxWhy: string | null = null
  if (view && mark) xlsxWhy = view.store.why ?? mark.text
  else if (view && view.store.state === 'off') xlsxWhy = view.can.why ?? EMPTY.off
  else if (view && view.ver === null) xlsxWhy = view.can.why ?? MARK_TEXT
  const table = cardsTable(rows, categories)
  const stale = staleMark(reading)
  let body = null
  if (view && view.store.state === 'off') body = <EmptyLine testId="improve-cards-empty">{EMPTY.off}</EmptyLine>
  else if (mark) body = <DataErrorMark code={mark.code} text={mark.text} next={mark.next} testId="improve-cards-mark" />
  else if (!view && (reading.isError || (answer && !answer.ok))) body = <DataErrorMark code="FL-04" text={MARK_TEXT} next={null} testId="improve-cards-mark" />
  else if (view && !rows.length) body = <EmptyLine testId="improve-cards-empty">{EMPTY.none}</EmptyLine>
  else if (view)
    body = (
      <DataTable
        screen={SCREEN}
        name="cards"
        table={table}
        label={PAGE.title}
        csv={null}
        rowPx={ROW_PX}
        pageHead
        rowMarks={(index) => rowMarks(rows[index])}
        cellMarks={(index, column) => cellMarks(rows[index], column, categories)}
        cellPicture={(index, column) => {
          const row = rows[index]
          if (column !== THUMB_COLUMN || !row) return null
          const src = shelf.picture(row.no, row.thumb)
          return src ? { src, alt: `${row.no} ${row.title}` } : null
        }}
        rowLink={(index) => {
          const row = rows[index]
          return row ? () => void openAddress(mapHref(linkOf(row, filter))) : null
        }}
        rowLinkLabel={(index) => `${rows[index]?.no ?? ''} ${rows[index]?.title ?? ''}`}
      />
    )

  return (
    <div className="imc" data-testid="improve-cards">
      <CardsConditions filter={filter} onChange={setFilter} today={today} categories={categories} floors={floors} manage={manage} stale={Boolean(stale)} />
      <ActionRow
        name="improve_cards_actions"
        tools={
          <>
            <Button
              label={ACTION.xlsx}
              icon="download"
              kind="tertiary"
              busy={xlsxBusy || (!view && reading.isFetching)}
              disabled={!view || xlsxWhy !== null}
              why={xlsxWhy}
              name="improve_cards_xlsx"
              testId="improve-cards-xlsx"
              onClick={() => void saveXlsx()}
            />
            {view?.can.categories ? (
              <Button label={ACTION.categories} icon="category" kind="tertiary" name="improve_cards_categories" testId="improve-cards-categories" onClick={() => setWindowOpen(true)} />
            ) : null}
          </>
        }
      >
        {null}
      </ActionRow>
      <div className="imc-body" data-stale={stale}>
        {body}
      </div>
      {windowOpen ? <CategoriesWindow onClose={() => setWindowOpen(false)} onSaved={refresh} /> : null}
    </div>
  )
}
