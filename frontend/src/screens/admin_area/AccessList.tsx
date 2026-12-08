// Purpose: Admin 「접속 명단」 펼침 — 지금 access_list_admin.render_access_list_admin 차례(작업 줄 저장 · 편집 취소 · 다시 읽기 · 끝 캡션 → 곁 거절
// 상자 → 명단 표 → 새로 넣을 사람 → 접힌 「최근 등록 · 빼기」). 고침은 업무 키(견주는 꼴 loginid) 단위 초안으로 화면 값 칸에 두어 명단이 다시
// 와도 제 줄에 붙고, 저장 판 · 벽 · 쓰는 차례는 서버(PUT /admin/access-list)가 지금 함수로 본다. 편집 표 바닥은 칸 단위 잠금만 있어 뺄 사람은
// 줄 지우기 대신 「빼기」 고르기 칸으로 고르고, 나 자신 · 환경변수 개발자 줄은 칸을 잠그지 못해 저장 판이 「바꾸거나 지울 수 없는 줄」 로 막는다
// (화면에 까닭 줄을 따로 세우지 않는다 — 서버 locked 는 칸 단위 줄 잠금이 바닥에 들 때 쓴다).
import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { DataTable } from '../../ui/DataTable.tsx'
import { useScreenValue } from '../../state/screenValues.ts'
import { ACCESS_KEY, SCREEN, send, type AccessSection } from './api.ts'
import { Button, Expander, flash, Notice } from './parts.tsx'
import { RowEditor, type EditColumn, type Row } from './RowEditor.tsx'
import { toTable } from './tabs.tsx'

/** 업무 키 단위 초안 — 등급 바꿈 · 빼기 · 새 사람 줄, 고친 줄의 처음 (등급, 등록 시각). */
export type AccessDraft = {
  grades: Record<string, string>
  removed: string[]
  added: Row[]
  origins: Record<string, [string, string]>
}

export const EMPTY_DRAFT: AccessDraft = { grades: {}, removed: [], added: [], origins: {} }

type Listed = Extract<AccessSection, { read: true }>

const GRADE = '등급'

function filled(row: Row): boolean {
  return row.some((cell) => cell !== null && cell !== undefined && String(cell).trim() !== '')
}

/** 명단 표 줄(서버 줄 위에 초안을 업무 키로 덮음) — 등급 칸은 고친 글, 빼기 칸은 표지. */
export function listedRows(section: Listed, draft: AccessDraft): Row[] {
  const at = section.columns.indexOf(GRADE)
  return section.rows.map((row, r) => {
    const key = section.keys[r] ?? ''
    const line: Row = [...row.slice(0, section.columns.length - 1)]
    if (key in draft.grades) line[at] = draft.grades[key] === '' ? null : (draft.grades[key] ?? null)
    line.push(draft.removed.includes(key) ? section.remove_mark : null)
    return line
  })
}

/** 표가 바꾼 줄 → 업무 키 초안(처음 값은 그 줄을 처음 고친 때의 것을 지킨다). */
export function draftFrom(section: Listed, draft: AccessDraft, next: readonly Row[]): AccessDraft {
  const at = section.columns.indexOf(GRADE)
  const remove = section.columns.length - 1
  const grades: Record<string, string> = {}
  const removed: string[] = []
  const origins: Record<string, [string, string]> = {}
  next.forEach((line, r) => {
    const key = section.keys[r]
    const base = section.rows[r]
    if (key === undefined || base === undefined) return
    const grade = line[at] === null || line[at] === undefined ? '' : String(line[at])
    if (grade !== (base[at] ?? '')) grades[key] = grade
    if (line[remove] === section.remove_mark) removed.push(key)
    if (key in grades || removed.includes(key)) {
      const origin = draft.origins[key] ?? section.origins[r]
      if (origin) origins[key] = origin
    }
  })
  return { ...draft, grades, removed, origins }
}

/** 저장에 보낼 본문 — 빈 새 줄은 뺀다(차례가 서버 새 줄 키 `+1` … 다). */
export function saveBody(draft: AccessDraft) {
  const added = draft.added.filter(filled).map((row) => ({
    account: String(row[0] ?? ''),
    name: String(row[1] ?? ''),
    dept: String(row[2] ?? ''),
    grade: String(row[3] ?? ''),
  }))
  return { grades: draft.grades, removed: draft.removed, added, origins: draft.origins }
}

/** 쓴 줄(서버 done — 업무 키 · 새 줄 `+n`)의 고침만 걷는다(앞 쓰기가 남고 뒤 쓰기가 막힌 회차 — 지금 access_list_grid.forget). */
export function forgetDone(draft: AccessDraft, done: readonly string[]): AccessDraft {
  const gone = new Set(done)
  const sent = draft.added.filter(filled)
  const keepAdded = draft.added.filter((row) => !filled(row) || !gone.has(`+${sent.indexOf(row) + 1}`))
  const keep = (key: string) => !gone.has(key)
  return {
    grades: Object.fromEntries(Object.entries(draft.grades).filter(([key]) => keep(key))),
    removed: draft.removed.filter(keep),
    added: keepAdded,
    origins: Object.fromEntries(Object.entries(draft.origins).filter(([key]) => keep(key))),
  }
}

/** 다시 읽기가 짚은 그 사이 바뀐 줄의 고침을 걷는다(지금 access_list_grid.drop_stale). */
export function dropStale(draft: AccessDraft, stale: readonly string[]): AccessDraft {
  const gone = new Set(stale)
  const keep = (key: string) => !gone.has(key)
  return {
    ...draft,
    grades: Object.fromEntries(Object.entries(draft.grades).filter(([key]) => keep(key))),
    removed: draft.removed.filter(keep),
    origins: Object.fromEntries(Object.entries(draft.origins).filter(([key]) => keep(key))),
  }
}

function dirty(draft: AccessDraft): boolean {
  return Object.keys(draft.grades).length > 0 || draft.removed.length > 0 || draft.added.some(filled)
}

export function AccessListPanel(props: { section: Extract<AccessSection, { visible: true }>; onOpen?: () => void }) {
  const { section } = props
  const client = useQueryClient()
  const [draft, setDraft] = useScreenValue<AccessDraft>(SCREEN, 'access_list.draft', EMPTY_DRAFT)
  const [problem, setProblem] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const reload = () => void client.invalidateQueries({ queryKey: ACCESS_KEY })

  const save = async () => {
    if (busy) return
    // 고친 것이 없는 누름은 아무것도 하지 않는다 — 쓰기 · 감사 줄 · 알림 없음(지금 _save · UI-INP-07).
    if (!dirty(draft)) return
    setBusy(true)
    try {
      const answer = await send('PUT', '/admin/access-list', saveBody(draft))
      const data = answer.data ?? {}
      if (!answer.ok && data.refused) {
        // 저장 판의 문제 — 표에서 고칠 일이라 작업 줄 바로 아래 곁 상자(지금 queue_flash kind=error, popup_only 아님).
        setProblem(answer.message)
        return
      }
      setProblem(null)
      if (!answer.ok) {
        flash(answer.message, 'error')
        return
      }
      const level = String(data.level ?? 'success')
      if (level === 'success') setDraft(EMPTY_DRAFT)
      else setDraft(forgetDone(draft, (data.done as string[] | undefined) ?? []))
      flash(answer.message, level === 'success' ? 'success' : level === 'info' ? 'info' : 'error')
      if (data.saved || level !== 'info') reload()
    } finally {
      setBusy(false)
    }
  }

  const reread = async () => {
    if (busy) return
    setBusy(true)
    try {
      const answer = await send('POST', '/admin/access-list/reread', { origins: draft.origins })
      const data = answer.data ?? {}
      if (answer.ok && String(data.level) === 'success') {
        setDraft(dropStale(draft, (data.stale as string[] | undefined) ?? []))
        flash(answer.message, 'success')
      } else flash(answer.message, 'error')
      reload()
    } finally {
      setBusy(false)
    }
  }

  const discard = () => {
    setDraft(EMPTY_DRAFT)
    setProblem(null)
  }

  const actions = (
    <div className="adm-row adm-access-actions" data-key="admin_area_access_action_row">
      <Button label={section.save} icon="save" kind="primary" help={section.save_help} onClick={save} name="admin_area_access_list_save" />
      {dirty(draft) && section.read ? (
        <Button label={section.discard} icon="delete_sweep" help={section.discard_help} onClick={discard} name="admin_area_access_list_discard" />
      ) : null}
      <Button label={section.reread} icon="refresh" onClick={reread} name="admin_area_access_list_reread" />
      {section.read ? <span className="adm-caption">{section.caption}</span> : null}
    </div>
  )

  if (!section.read) {
    return (
      <Expander title={section.title} icon="group" name="access_list" {...(props.onOpen ? { onOpen: props.onOpen } : {})}>
        {actions}
        <p className="adm-caption">{section.unread}</p>
      </Expander>
    )
  }

  const listedColumns: EditColumn[] = section.columns.map((name) => {
    if (name === GRADE) return { name, label: name, kind: 'select', options: section.grade_options }
    if (name === section.columns[section.columns.length - 1]) return { name, label: name, kind: 'select', options: [section.remove_mark] }
    return { name, label: name, kind: 'text', readOnly: section.listed_locked.includes(name) }
  })
  const newColumns: EditColumn[] = section.new_columns.map((name) =>
    name === GRADE ? { name, label: name, kind: 'select', options: section.grade_options } : { name, label: name, kind: 'text' },
  )

  return (
    <Expander title={section.title} icon="group" name="access_list" {...(props.onOpen ? { onOpen: props.onOpen } : {})}>
      {actions}
      {problem ? (
        <Notice kind="error" icon="error">
          {problem}
        </Notice>
      ) : null}
      <RowEditor
        label={section.title}
        name="access_list_table"
        columns={listedColumns}
        rows={listedRows(section, draft)}
        onChange={(next) => setDraft(draftFrom(section, draft, next))}
      />
      <h4 className="adm-heading">{section.new_title}</h4>
      <RowEditor
        label={section.new_title}
        name="access_list_new"
        columns={newColumns}
        rows={draft.added}
        dynamic
        onChange={(next) => setDraft({ ...draft, added: next })}
      />
      <Expander title={section.recent} icon="history" name="access_list_recent">
        {section.recent_table ? (
          <DataTable screen={SCREEN} name="access_list_recent" table={toTable(section.recent_table)} label={section.recent} />
        ) : (
          <p className="adm-caption">{section.recent_empty}</p>
        )}
      </Expander>
    </Expander>
  )
}
