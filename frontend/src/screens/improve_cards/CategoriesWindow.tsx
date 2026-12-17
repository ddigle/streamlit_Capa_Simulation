// Purpose: 관리자 「분류 목록」 창(양식 창 한 꼴 — UI-INP-08) — 공용 붙여넣기 창 안에 줄마다 색 점 · 이름 · 글자 · 위아래 · 숨김을 두고, 제목 옆 칠한 「적용」 이 판(rev)과 함께 저장한다.
// 거부 · 결과는 창에 두지 않고 알림창이다 — 서버 거부가 줄(beside.index)을 짚으면 그 줄 칸에 초점을 둔다. 판이 어긋나면(409) 알림 뒤 창을 다시 읽는다.
import { useQuery } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { lostAnswer, ResendKey } from '../../api/write.ts'
import { IMPROVE_KEY, readCategories, saveCategories } from '../../improve/api.ts'
import type { ImproveCategoriesAnswer, ImproveWriteResult } from '../../improve/types.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { Button } from '../../ui/kit/Button.tsx'
import { PasteWindow } from '../../ui/kit/PasteWindow.tsx'
import { Toggle } from '../../ui/kit/Toggle.tsx'
import { addRow, CATEGORY_ITEMS, changed, draftOf, editRow, itemsOf, LETTER_MAX, moveRow, NAME_MAX, type DraftRow } from './categories.ts'
import { noticesOf, notify, notifyRefusal, notifyText } from './notify.ts'
import { WINDOW } from './texts.ts'

export const CATEGORIES_KEY = [...IMPROVE_KEY, 'categories'] as const

export function CategoriesWindow(props: { onClose: () => void; onSaved: () => void }) {
  const query = useQuery({ queryKey: CATEGORIES_KEY, queryFn: readCategories, staleTime: 0, gcTime: 0 })
  const answer = query.data
  const book: ImproveCategoriesAnswer | null = answer?.ok ? answer.data : null
  const [draft, setDraft] = useState<readonly DraftRow[] | null>(null)
  const [busy, setBusy] = useState(false)
  const resend = useRef(new ResendKey())
  const fields = useRef(new Map<string, HTMLInputElement>())
  // 받은 판이 바뀌면(처음 · 409 뒤 다시 읽기) 초안을 그 판으로 다시 편다.
  const [seen, setSeen] = useState<ImproveCategoriesAnswer | null>(null)
  if (book !== seen) {
    setSeen(book)
    setDraft(book ? draftOf(book.items) : null)
  }
  // 못 읽으면 알림창에 한 번(창은 빈 채 — 「적용」 잠김).
  useEffect(() => {
    if (answer && !answer.ok) notifyRefusal(answer)
  }, [answer])
  useEffect(() => {
    if (query.isError) notifyText(SHELL_TEXT.failed, false)
  }, [query.isError])

  const rows = draft ?? []
  const dirty = book !== null && draft !== null && changed(draft, book.items)
  // 「적용」 잠긴 까닭 — 받는 중은 까닭 없이 흐림(busy), 못 읽음은 서버 글, 고친 것이 없음.
  const locked = !answer ? null : !book ? (answer.message ?? SHELL_TEXT.failed) : dirty ? null : WINDOW.same
  const focusRow = (index: number | null, field: string | null) => {
    if (index === null) return
    const row = rows[index]
    const element = row ? fields.current.get(`${row.key}:${field === 'letter' ? 'letter' : 'name'}`) : undefined
    element?.focus()
  }

  const apply = async () => {
    if (!book || !draft || busy) return
    const body = { rev: book.rev, items: itemsOf(draft) }
    const key = resend.current.take(JSON.stringify(body))
    setBusy(true)
    try {
      const result = await saveCategories(body, key)
      resend.current.settle(false)
      if (result.ok) {
        notify(noticesOf(result.data))
        props.onSaved()
        props.onClose()
        return
      }
      notifyRefusal(result)
      const beside = (result.data as ImproveWriteResult | undefined)?.beside
      if (beside) focusRow(beside.index, beside.field)
      if (result.status === 409) await query.refetch()
    } catch (error) {
      resend.current.settle(lostAnswer(error))
      notifyText(SHELL_TEXT.failed, false)
    } finally {
      setBusy(false)
    }
  }

  const keep = (row: DraftRow, field: 'name' | 'letter') => (element: HTMLInputElement | null) => {
    const name = `${row.key}:${field}`
    if (element) fields.current.set(name, element)
    else fields.current.delete(name)
  }
  const editable = book?.can.edit ?? false
  return (
    <PasteWindow
      title={WINDOW.title}
      icon="category"
      onClose={props.onClose}
      sizeKey="improve-categories"
      name="improve_categories_window"
      testId="improve-categories-window"
      actions={
        <Button
          label={WINDOW.apply}
          kind="primary"
          icon="check"
          busy={busy || query.isFetching}
          disabled={!editable || locked !== null}
          why={locked}
          name="improve_categories_apply"
          testId="improve-categories-apply"
          onClick={() => void apply()}
        />
      }
    >
      <ol className="imc-cat-list" data-key="improve_categories_rows">
        {rows.map((row, index) => (
          <li key={row.key} className="imc-cat-row" data-retired={row.retired || undefined} aria-label={WINDOW.row(index)}>
            <span className="imc-cat-dot" data-cat-color={row.color ?? undefined} aria-hidden="true" />
            <input
              ref={keep(row, 'name')}
              className="st-input imc-cat-name"
              type="text"
              value={row.name}
              maxLength={NAME_MAX}
              disabled={!editable}
              autoComplete="off"
              aria-label={`${WINDOW.row(index)} ${WINDOW.name}`}
              data-key={`improve_category_${index}_name`}
              onChange={(event) => setDraft(editRow(rows, index, { name: event.currentTarget.value }))}
            />
            <input
              ref={keep(row, 'letter')}
              className="st-input imc-cat-letter"
              type="text"
              value={row.letter}
              maxLength={LETTER_MAX}
              disabled={!editable}
              autoComplete="off"
              aria-label={`${WINDOW.row(index)} ${WINDOW.letter}`}
              data-key={`improve_category_${index}_letter`}
              onChange={(event) => setDraft(editRow(rows, index, { letter: event.currentTarget.value }))}
            />
            <Button
              label={WINDOW.up}
              icon="arrow_upward"
              iconOnly
              kind="tertiary"
              size="sm"
              disabled={!editable || index === 0}
              name={`improve_category_${index}_up`}
              onClick={() => setDraft(moveRow(rows, index, -1))}
            />
            <Button
              label={WINDOW.down}
              icon="arrow_downward"
              iconOnly
              kind="tertiary"
              size="sm"
              disabled={!editable || index === rows.length - 1}
              name={`improve_category_${index}_down`}
              onClick={() => setDraft(moveRow(rows, index, 1))}
            />
            <Toggle
              label={WINDOW.retired}
              checked={row.retired}
              disabled={!editable}
              name={`improve_category_${index}_retired`}
              onChange={(retired) => setDraft(editRow(rows, index, { retired }))}
            />
          </li>
        ))}
      </ol>
      {book ? (
        <Button
          label={WINDOW.add}
          kind="tertiary"
          disabled={!editable || rows.length >= CATEGORY_ITEMS}
          why={rows.length >= CATEGORY_ITEMS ? WINDOW.full(CATEGORY_ITEMS) : null}
          name="improve_categories_add"
          testId="improve-categories-add"
          onClick={() => {
            const next = addRow(rows)
            setDraft(next)
            const added = next[next.length - 1]
            if (added) requestAnimationFrame(() => fields.current.get(`${added.key}:name`)?.focus())
          }}
        />
      ) : null}
    </PasteWindow>
  )
}
