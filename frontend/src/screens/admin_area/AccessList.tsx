// Purpose: Admin 「접속 명단」 면 — 지금 access_list_admin.render_access_list_admin 차례(작업 줄 저장 · 편집 취소 · 다시 읽기 · 「고칠 칸 n개」 ·
// 끝 캡션 → 곁 거절 상자 → 명단 표 → 접힌 「최근 등록 · 빼기」). 표는 지금 access_list_grid 처럼 하나다 — 분류 칸 「No.」(명단 줄 1…n · 새 줄
// 「새 n」), 명단 줄 뒤 빈 새 줄(채운 가장 뒤 새 줄 + 10), 줄 규칙(명단 줄은 등급만 · 나 자신 · 환경변수 개발자 줄은 모두 잠금 · 새 줄은 등록일
// · 등록 길 잠금 — 고치려 하면 그 까닭), 읽지 못한 칸은 빨갛게 남아 「고칠 칸 n개」 로 세고 저장을 막는다. 고침은 업무 키(견주는 꼴 loginid)
// 단위 초안으로 화면 값 칸에 두어 명단이 다시 와도 제 줄에 붙고, 저장 판 · 벽 · 쓰는 차례는 서버(PUT /admin/access-list)가 지금 함수로 본다.
// 편집 표에 줄 지우기 op 가 없어 뺄 사람은 「빼기」 고르기 칸으로 고른다(비우면 되살림). 받아 둔 명단 파일이 저장소에서 사라졌다고 읽힌 동안만
// 작업 줄에 「기억한 명단으로 파일 다시 만들기」(새 화면 몫 — POST /admin/access-list/restore)가 선다.
import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { parseInput } from '../../grid/core/format.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { useScreenValue } from '../../state/screenValues.ts'
import { ACCESS_KEY, SCREEN, send, type AccessSection } from './api.ts'
import { Button, Expander, flash, Notice } from './parts.tsx'
import { fmtOf, RowEditor, type EditColumn, type Row } from './RowEditor.tsx'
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

/** 새 줄 수 — 채운 새 줄 가운데 가장 뒤 번호 + 새 줄 수(지금 access_list_grid.fresh_count). */
export function freshCount(section: Listed, draft: AccessDraft): number {
  let last = 0
  draft.added.forEach((row, at) => {
    if (filled(row)) last = at + 1
  })
  return last + section.fresh_rows
}

/** 표 하나의 줄 — 명단 줄(listedRows) 뒤에 새 줄(새 사람 칸은 이름으로 짝 — 등록일 · 등록 길 · 빼기는 빈칸). */
export function tableRows(section: Listed, draft: AccessDraft): Row[] {
  const fresh = Array.from({ length: freshCount(section, draft) }, (_none, at) => {
    const row = draft.added[at] ?? []
    return section.columns.map((name) => {
      const index = section.new_columns.indexOf(name)
      return index < 0 ? null : (row[index] ?? null)
    })
  })
  return [...listedRows(section, draft), ...fresh]
}

/** 표가 바꾼 줄 → 초안 — 명단 줄은 업무 키 초안(draftFrom), 새 줄은 새 사람 칸만(끝의 빈 줄은 걷음 — 채운 줄 번호는 그대로). */
export function draftFromTable(section: Listed, draft: AccessDraft, next: readonly Row[]): AccessDraft {
  const listed = draftFrom(section, draft, next.slice(0, section.rows.length))
  const added = next.slice(section.rows.length).map((line) => section.new_columns.map((name) => line[section.columns.indexOf(name)] ?? null))
  while (added.length && !filled(added[added.length - 1] ?? [])) added.pop()
  return { ...listed, added }
}

/** 줄마다 붙는 것 — 분류 칸 글(1…n · 「새 n」) · 잠긴 칸(지금 줄 규칙 LISTED · SELF · ENV · FRESH) · 그 까닭. */
export function tableShape(section: Listed, rows: number) {
  const listedCount = section.rows.length
  const remove = section.columns.length - 1
  const texts: string[] = []
  const locks: boolean[][] = []
  const why: string[] = []
  for (let r = 0; r < rows; r += 1) {
    if (r < listedCount) {
      const key = section.keys[r] ?? ''
      const held = section.locked[key]
      texts.push(String(r + 1))
      locks.push(section.columns.map((name, c) => Boolean(held) || (c !== remove && section.listed_locked.includes(name))))
      why.push(held ?? section.listed_why)
    } else {
      texts.push(section.fresh_label.replace('{n}', String(r - listedCount + 1)))
      locks.push(section.columns.map((name, c) => c === remove || section.fresh_locked.includes(name)))
      why.push(section.fresh_why)
    }
  }
  return { keyColumn: { name: section.key_column, texts }, locks, why }
}

/** 고칠 칸 수 — 잠기지 않은 칸 가운데 칸 형식으로 읽지 못하는 글(지금 범용 그리드 못 읽은 칸 — 명단 줄은 받은 값을 양식으로). */
export function badCount(section: Listed, columns: readonly EditColumn[], rows: readonly Row[], locks: readonly (readonly boolean[])[]): number {
  let count = 0
  rows.forEach((row, r) => {
    columns.forEach((column, c) => {
      const cell = row[c]
      if (cell === null || cell === undefined || cell === '' || locks[r]?.[c]) return
      if (parseInput(cell, fmtOf(column), section.rows[r]?.[c] ?? null).error) count += 1
    })
  })
  return count
}

/** 표 칸 — 등급 · 빼기는 고르기 칸, 글 칸은 서버 칸 형식(계정 꼴 · 글자 수 상한). 칸 잠금은 줄 규칙(tableShape)이 맡는다. */
export function accessColumns(section: Listed): EditColumn[] {
  return section.columns.map((name, at) => {
    if (name === GRADE) return { name, label: name, kind: 'select', options: section.grade_options }
    if (at === section.columns.length - 1) return { name, label: name, kind: 'select', options: [section.remove_mark] }
    const own = section.formats[name]
    return { name, label: name, kind: 'text', ...(own?.pattern ? { pattern: own.pattern } : {}), ...(own?.max_length ? { maxLength: own.max_length } : {}) }
  })
}

/** 초안의 고칠 칸 수(작업 줄 · 저장 막음이 같이 쓴다). */
export function draftErrors(section: Listed, draft: AccessDraft): number {
  const rows = tableRows(section, draft)
  return badCount(section, accessColumns(section), rows, tableShape(section, rows.length).locks)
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

export function AccessListBody(props: { section: Extract<AccessSection, { visible: true }> }) {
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
    // 고칠 칸이 남으면 쓰지 않는다 — 지금 저장 판 문제(「저장하지 않았습니다 — 고칠 칸 n개」)와 같은 곁 상자.
    const errors = section.read ? draftErrors(section, draft) : 0
    if (section.read && errors) {
      setProblem(section.problems_lead + section.errors_text.replace('{n}', errors.toLocaleString('en-US')))
      return
    }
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

  // 기억한 명단으로 파일 다시 만들기 — 서버가 저장소에 파일이 없는지 다시 보고 쓴다(표의 고침은 그대로 — 명단 사람 · 등급이 바뀌지 않는다).
  const restore = async () => {
    if (busy) return
    setBusy(true)
    try {
      const answer = await send('POST', '/admin/access-list/restore', {})
      const data = answer.data ?? {}
      flash(answer.message, answer.ok && String(data.level) === 'success' ? 'success' : 'error')
      reload()
    } finally {
      setBusy(false)
    }
  }

  const discard = () => {
    setDraft(EMPTY_DRAFT)
    setProblem(null)
  }

  // 작업 줄(지금 _render_actions) — 저장 · 편집 취소(고친 것이 있을 때) · 다시 읽기 · 빨간 「고칠 칸 n개」 · 끝 캡션.
  const actionRow = (errorsLine: string | null) => (
    <div className="adm-row adm-access-actions" data-key="admin_area_access_action_row">
      <Button label={section.save} icon="save" kind="primary" help={section.save_help} onClick={save} name="admin_area_access_list_save" />
      {dirty(draft) && section.read ? (
        <Button label={section.discard} icon="delete_sweep" help={section.discard_help} onClick={discard} name="admin_area_access_list_discard" />
      ) : null}
      <Button label={section.reread} icon="refresh" onClick={reread} name="admin_area_access_list_reread" />
      {section.read && section.restore ? (
        <Button label={section.restore.label} icon="restore_page" help={section.restore.help} onClick={restore} name="admin_area_access_list_restore" />
      ) : null}
      {errorsLine ? (
        <span className="adm-access-errors" data-key="admin_area_access_list_errors">
          {errorsLine}
        </span>
      ) : null}
      {section.read ? <span className="adm-caption">{section.caption}</span> : null}
    </div>
  )

  if (!section.read) {
    return (
      <div className="adm-pane-body" data-key="access_list">
        {actionRow(null)}
        <p className="adm-caption">{section.unread}</p>
      </div>
    )
  }

  const columns = accessColumns(section)
  const rows = tableRows(section, draft)
  const shape = tableShape(section, rows.length)
  const errors = badCount(section, columns, rows, shape.locks)

  return (
    <div className="adm-pane-body" data-key="access_list">
      {actionRow(errors ? section.errors_text.replace('{n}', errors.toLocaleString('en-US')) : null)}
      {problem ? (
        <Notice kind="error" icon="error">
          {problem}
        </Notice>
      ) : null}
      <RowEditor
        label={section.title}
        name="access_list_table"
        columns={columns}
        rows={rows}
        keyColumn={shape.keyColumn}
        rowLocks={shape.locks}
        rowWhy={shape.why}
        keepBad
        status
        texts={section.grid_texts}
        onChange={(next) => setDraft(draftFromTable(section, draft, next))}
      />
      <Expander title={section.recent} icon="history" name="access_list_recent">
        {section.recent_table ? (
          <DataTable screen={SCREEN} name="access_list_recent" table={toTable(section.recent_table)} label={section.recent} />
        ) : (
          <p className="adm-caption">{section.recent_empty}</p>
        )}
      </Expander>
    </div>
  )
}
